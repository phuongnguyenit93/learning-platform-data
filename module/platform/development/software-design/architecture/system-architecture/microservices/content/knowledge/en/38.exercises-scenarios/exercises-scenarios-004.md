# Preventing Duplicate Notifications Using Outbox and Idempotent Consumers

> **Context:** Software Design Architecture → System Architecture → Microservices → Exercises and Scenarios. This README guides designing reliable notification flows when a business action commits to a database and must emit an event to a broker for sending email, SMS, push, or webhooks. Emphasis is placed on Transactional Outbox, polling or CDC relays, at-least-once delivery, consumer idempotency/Inbox, handling provider timeouts, ordering, retries, DLQs, replay, observability, and fault testing.

## 1. The Problem: One Business Action Can Produce Multiple Notifications

Suppose a customer places an order. Order Service writes the order to PostgreSQL and emits `OrderPlaced` to Kafka so Notification Service sends a confirmation email.

A naive implementation:

1. Open a database transaction.
2. Insert the Order.
3. Call the Kafka producer.
4. Commit the database.

This approach has two failure windows:

- Kafka receives the event, but the database commit fails. The consumer sends an email for a non-existent order.
- The database commit succeeds, but the process crashes before sending to Kafka. The order exists without an event, and the customer never gets an email.

Reversing the order—committing the database first and publishing afterward—still leaves a failure window: the process can crash after commit and before publish. Publishing first and committing afterward lets consumers see events before business data is durable.

This is the **dual-write problem**: two independent systems (database and message broker) must be updated as one logical operation, yet no shared atomic transaction guarantees both succeed or fail together.

Another problem arises when relays or consumers retry:

- The relay sends an event successfully but loses the response or crashes before marking the event published.
- The broker stores the message, but the publisher never receives the acknowledgement.
- The consumer finishes business processing but crashes before committing the offset/ack.
- The email provider receives the request, but the response times out, leaving the client uncertain whether the email was accepted.
- The broker redelivers the same message after a rebalance, network failure, or retry.

Consequently, distributed systems usually must accept that **a message can be delivered multiple times**. The design goal is that each business effect occurs only once per business definition, even if the message is received multiple times.

## 2. Two Coordinated Mechanisms: Outbox on Producer, Inbox on Consumer

Transactional Outbox solves writing business state and publication intent in the same database transaction. Consumer Inbox or an idempotency store handles duplicate event deliveries.

~~~text
Client
  |
  v
Order Service
  |
  | one DB transaction
  +--> INSERT orders
  +--> INSERT outbox_events
  |
  v
Outbox Relay / CDC
  |
  | at-least-once publish
  v
Message Broker
  |
  v
Notification Consumer
  |
  | one DB transaction
  +--> INSERT inbox_events (unique event_id)
  +--> INSERT notification_jobs
  |
  v
Notification Dispatcher
  |
  v
Email / SMS / Push Provider
~~~

Each part plays a distinct role:

- **Outbox:** prevents losing events between committing business data and publishing.
- **Inbox/idempotent consumer:** prevents applying the same business effect multiple times when the broker delivers duplicates.
- **Provider idempotency:** reduces duplicate-send risk when a provider request is accepted but the response is lost.
- **Reconciliation:** detects unknown states between internal systems and providers.

Outbox does not automatically make consumers idempotent. Inbox alone cannot guarantee an email is sent only once if the provider lacks idempotency or status lookup.

## 3. How Does Transactional Outbox Work?

Inside a single database transaction, the service writes:
1. The business change (e.g., Order).
2. An Outbox record describing the event to emit.

If the transaction rolls back, both Order and Outbox roll back. If it commits, both persist durably. An independent relay reads the Outbox and publishes events to the broker.

Example:

~~~text
BEGIN;

INSERT INTO orders (...);

INSERT INTO outbox_events (
  event_id, aggregate_type, aggregate_id,
  event_type, payload, occurred_at
);

COMMIT;
~~~

The key insight is that the service does not need a distributed transaction across PostgreSQL and Kafka. The database transaction guarantees only that **business state and publication intent** commit together. Turning that intent into a broker message happens asynchronously and is retryable.

If the broker is temporarily down, the Outbox retains events for the relay to resend upon recovery. If the service dies right after commit, another relay instance can still continue from the durable record.

## 4. Outbox Data Model

A general-purpose table might look like:

~~~sql
CREATE TABLE outbox_events (
    event_id          UUID PRIMARY KEY,
    aggregate_type    VARCHAR(120) NOT NULL,
    aggregate_id      VARCHAR(160) NOT NULL,
    aggregate_version BIGINT,
    event_type        VARCHAR(200) NOT NULL,
    schema_version    INTEGER NOT NULL,
    payload           JSONB NOT NULL,
    headers           JSONB,
    occurred_at       TIMESTAMPTZ NOT NULL,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    published_at      TIMESTAMPTZ,
    attempts          INTEGER NOT NULL DEFAULT 0,
    next_attempt_at   TIMESTAMPTZ,
    last_error_code   VARCHAR(100)
);

CREATE INDEX idx_outbox_unpublished
    ON outbox_events (created_at, event_id)
    WHERE published_at IS NULL;
~~~

Column meanings:

| Column | Purpose |
| --- | --- |
| `event_id` | Unique stable event ID used for dedup |
| `aggregate_type` | Aggregate type that emitted the event |
| `aggregate_id` | Aggregate ID, e.g., order ID |
| `aggregate_version` | Version/sequence for ordering control if needed |
| `event_type` | Name of the event that occurred |
| `schema_version` | Contract version |
| `payload` | Serialized event content |
| `headers` | Allowlisted metadata, e.g., correlation ID |
| `occurred_at` | Business occurrence timestamp |
| `created_at` | Timestamp when Outbox row was written |
| `published_at` | Timestamp when relay marked published |
| `attempts` | Publish attempt count |
| `next_attempt_at` | Earliest allowed retry timestamp |
| `last_error_code` | Last error code; never store secrets or sensitive payloads |

Actual schemas can vary. Some systems use a separate relay-status table, store payloads as text/bytea, or use partitioning or CDC. Pick a structure suited to your database and throughput.

`event_id` must be generated once when the transaction creates the event and remain unchanged across all retries. Never generate a new ID on relay retries; otherwise, consumers will mistake every redelivery for a brand-new event.

Avoid dumping arbitrary JPA objects or full entity graphs into the payload. Define an explicit event contract containing what consumers need, with a schema version.

## 5. Creating Outbox Rows in the Business Transaction in Java/Spring

Simple entity example:

~~~java
@Entity
@Table(name = "outbox_events")
public class OutboxEventEntity {
    @Id
    private UUID eventId;

    private String aggregateType;
    private String aggregateId;
    private Long aggregateVersion;
    private String eventType;
    private Integer schemaVersion;

    @Column(columnDefinition = "jsonb")
    private String payload;

    private Instant occurredAt;
    private Instant createdAt;
    private Instant publishedAt;
    private Integer attempts;

    protected OutboxEventEntity() {}

    public OutboxEventEntity(
        UUID eventId,
        String aggregateType,
        String aggregateId,
        Long aggregateVersion,
        String eventType,
        Integer schemaVersion,
        String payload,
        Instant occurredAt
    ) {
        this.eventId = eventId;
        this.aggregateType = aggregateType;
        this.aggregateId = aggregateId;
        this.aggregateVersion = aggregateVersion;
        this.eventType = eventType;
        this.schemaVersion = schemaVersion;
        this.payload = payload;
        this.occurredAt = occurredAt;
        this.createdAt = Instant.now();
        this.attempts = 0;
    }
}
~~~

Application service:

~~~java
@Service
public class OrderApplicationService {
    private final OrderRepository orders;
    private final OutboxRepository outbox;
    private final ObjectMapper objectMapper;

    public OrderApplicationService(
        OrderRepository orders,
        OutboxRepository outbox,
        ObjectMapper objectMapper
    ) {
        this.orders = orders;
        this.outbox = outbox;
        this.objectMapper = objectMapper;
    }

    @Transactional
    public OrderId placeOrder(PlaceOrder command) {
        Order order = Order.place(command);
        orders.save(order);

        OrderPlaced event = OrderPlaced.from(order);
        String payload = serialize(event);

        outbox.save(new OutboxEventEntity(
            event.eventId(),
            "Order",
            order.id().toString(),
            order.version(),
            "OrderPlaced",
            1,
            payload,
            event.occurredAt()
        ));

        return order.id();
    }

    private String serialize(Object value) {
        try {
            return objectMapper.writeValueAsString(value);
        } catch (JsonProcessingException ex) {
            throw new IllegalStateException("Cannot serialize outbox event", ex);
        }
    }
}
~~~

This assumes `orders` and `outbox` share the same datasource and transaction manager. Ensure both repositories participate in **the same database transaction**. If Outbox writes to a separate database, atomicity is lost.

Do not publish directly to Kafka inside this method assuming `@Transactional` covers the broker. A Spring JPA transaction does not automatically form an atomic transaction with Kafka. Transaction synchronization or `afterCommit` hooks can trigger the relay sooner, but cannot replace a durable Outbox: the process can still crash after commit and before the callback runs.

## 6. Event Contracts Should Represent Facts That Have Happened

Example event:

~~~json
{
  "eventId": "7df4d6ef-21c8-4d9b-b8b2-2adf09f44a11",
  "eventType": "OrderPlaced",
  "schemaVersion": 1,
  "occurredAt": "2026-11-12T03:15:00Z",
  "aggregate": {
    "type": "Order",
    "id": "ord-123",
    "version": 4
  },
  "data": {
    "customerReference": "cus-456",
    "notificationLocale": "vi-VN",
    "orderNumber": "A-2026-00123"
  }
}
~~~

Illustrative payload. Events need:
- A unique ID stable across retries.
- Event type and schema version.
- Occurrence timestamp with business semantics.
- Aggregate identity/version if ordering is needed.
- Minimal payload sufficient for consumers.
- Correlation/causation metadata when purposeful.
- Data classification and retention rules.
- Producer ownership and contract compatibility.

An `OrderPlaced` event expresses that the order was created. Avoid events like `SendEmailNow` when that is merely a technical command, unless command semantics are explicitly intended. Consumers can decide channels and templates per Notification domain policies.

Never put access tokens, passwords, payment card data, or full customer profiles into events. Events can reside in the broker for long retention periods, be replayed repeatedly, and be read by multiple consumers.

## 7. Polling Relay: Reading Outbox and Publishing

A polling relay periodically queries unpublished events, sends them to the broker, and updates their status. Pseudocode:

~~~text
loop:
  rows = claim unpublished rows
  for each row:
    publish message with stable event_id
    wait for broker acknowledgement
    mark row published
  wait briefly
~~~

The sequence must be:
1. Claim event.
2. Publish.
3. Wait for broker acknowledgement per configured semantics.
4. Mark Outbox row published.

Marking before publishing risks losing events on crash. Publishing and crashing before marking can resend the event—which is why consumers must be idempotent.

### 7.1. Safe Claiming With Multiple Relays

Multiple relays can run concurrently for throughput. Without row locking or claiming, two relays could read and publish the same event simultaneously.

With PostgreSQL, a common pattern is a short transaction using `FOR UPDATE SKIP LOCKED`:

~~~sql
BEGIN;

SELECT event_id
FROM outbox_events
WHERE published_at IS NULL
  AND (next_attempt_at IS NULL OR next_attempt_at <= now())
ORDER BY created_at, event_id
FOR UPDATE SKIP LOCKED
LIMIT 100;

-- Claim/update lease or hold lock during publish transaction
-- according to relay design.

COMMIT;
~~~

The snippet only illustrates row fetching. Avoid holding database transactions and row locks open while waiting on the broker if throughput or lock contention is a concern. Instead, acquire a claim lease (`claimed_by`, `lease_until`) and publish outside the transaction, with lease expiry and dead-worker reclamation.

A lease needs:
- Worker ID.
- Expiration timestamp.
- Claim attempt counter.
- Reclamation logic after worker crash.
- Fencing so an old worker cannot overwrite state after another worker took over the lease.
- Never marking published without broker confirmation.

`SKIP LOCKED` is database-specific, not universally portable SQL. For MySQL or other engines, choose the corresponding locking/claiming strategy.

### 7.2. Do Not Assume Batch Publishing Is Atomic

If a batch has 100 events, the broker might accept 97 and reject 3. The relay must track acknowledgements per event or per batch API semantics; never mark an entire batch published merely because the batch call returned.

## 8. Polling Relay: Retries and Backoff

When the broker is unavailable or returns transient errors:
- Leave the Outbox event unpublished.
- Increment `attempts`.
- Set `next_attempt_at` using exponential backoff.
- Add jitter so multiple relays do not retry in lockstep.
- Record a normalized `last_error_code`.
- Alert when unpublished event age exceeds business thresholds.

Example backoff:

\[
delay_n = \min(delay_{max}, delay_{base} \times 2^n) + jitter
\]

All parameters must be bounded. Do not tight-loop retries every few milliseconds during a broker outage; that causes load and log storms. Do not retry infinitely without alerts or poison-event handling.

Distinguish error classes:
- Transient errors: timeouts, throttling, leader elections, network interruptions.
- Config/permission errors: missing topic, bad ACLs, expired credentials.
- Data errors: malformed serialization, invalid schema.
- Logic errors: event violates contract.

Transient errors are retryable. Config errors require alerting and fixing. Invalid payloads should not hot-loop forever; move them to a quarantine/parking state with an investigation process, without silently dropping events.

## 9. The Outbox Relay Duplicate Window

A critical scenario:

1. Relay sends event `E1`.
2. Broker persists the event successfully.
3. Broker sends an acknowledgement, but the network drops before the relay receives it.
4. Relay times out, unsure whether the broker received it.
5. Relay retries `E1`.
6. Broker may now hold two deliveries sharing the same event ID.

Another scenario: the relay receives the acknowledgement, then crashes before updating `published_at`. Upon restart, the event is sent again.

You cannot eliminate this window solely by ordering database and broker updates without an end-to-end shared transaction. The standard design is **at-least-once publication + idempotent consumption**.

Broker producer idempotence can reduce duplicates from retries within a specific producer session/semantics, but does not replace event identity and consumer deduplication across process restarts, relay reprocessing, or multiple publishers.

## 10. CDC Relay: Using Change Data Capture

Instead of polling the Outbox table, CDC reads the database transaction log (e.g., PostgreSQL WAL or MySQL binlog) and forwards events to the broker.

~~~text
Business transaction
  |
  +--> orders table
  +--> outbox_events table
           |
           v
      DB transaction log
           |
           v
       CDC connector
           |
           v
       Kafka topic
~~~

Advantages:
- Reduces polling queries and row-lock contention.
- Preserves commit order within appropriate connector/partition scopes.
- Leverages the database's log stream.
- Fits high throughput or multiple Outbox tables.

Additional operational responsibilities:
- Connector lifecycle and offset management.
- Replication slot/binlog retention.
- Schema history and schema evolution.
- Initial snapshot loading.
- Connector lag and restarts.
- WAL/binlog disk growth if the connector stops.
- Duplicates after restarts or offset replays.
- Routing/partitioning and transformations.
- Monitoring and configuration backups.

CDC does not make delivery exactly-once to every consumer either. Connectors can replay after restarts or uncommitted offsets; consumers still require idempotency.

### 10.1. Polling or CDC?

| Criterion | Polling Relay | CDC Relay |
| --- | --- | --- |
| Initial complexity | Typically lower | Higher |
| Database load | Batched queries/claims/updates | Reads transaction log |
| Ordering | Must design queries/partitions/aggregates | Leverages log order, still subject to partition semantics |
| Throughput | Good for low-to-medium; scalable | Suited to high workloads if connectors are well-operated |
| Operations | Workers, retries, leases, cleanup | Connectors, offsets, replication slots, schema history |
| Latency | Based on polling interval and batches | Near real-time from log stream |
| Recovery | Reclaim rows and retry | Replay from offset/checkpoint, manage log retention |

Choose based on throughput, latency, database capabilities, and operational maturity. Do not adopt CDC solely because it sounds modern if the team cannot manage connectors and transaction-log retention.

## 11. Consumer Idempotency: Same Event, Same Business Effect

Consumers can receive the same event multiple times. An idempotent consumer ensures reprocessing the same event produces no unintended extra business effects.

For example, Notification Service receives `OrderPlaced`. If the same event is delivered three times, it should create one notification job per policy rather than three email jobs.

A common approach is an **Inbox table** keyed uniquely by consumer and event ID:

~~~sql
CREATE TABLE inbox_events (
    consumer_name VARCHAR(120) NOT NULL,
    event_id      UUID NOT NULL,
    received_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    processed_at  TIMESTAMPTZ,
    status        VARCHAR(30) NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
~~~

Inside one database transaction, the consumer:
1. Inserts the Inbox record.
2. On unique conflict, the event has already been processed or recorded; ignore the duplicate per policy.
3. On a new insert, persists the business effect or notification job.
4. Commits Inbox and business effect together.
5. Acks/commits the message offset only after the transaction succeeds.

If the transaction rolls back, Inbox and business effect roll back together, allowing broker redelivery. If the transaction commits and the ack is lost, the broker redelivers and the unique key catches the duplicate.

## 12. Consumer Inbox in Java/Spring

Example event-handling service:

~~~java
@Service
public class OrderPlacedConsumer {
    private final InboxRepository inbox;
    private final NotificationJobRepository jobs;

    public OrderPlacedConsumer(
        InboxRepository inbox,
        NotificationJobRepository jobs
    ) {
        this.inbox = inbox;
        this.jobs = jobs;
    }

    @Transactional
    public void handle(OrderPlaced event) {
        int inserted = inbox.insertIfAbsent(
            "notification-order-placed",
            event.eventId()
        );

        if (inserted == 0) {
            return;
        }

        jobs.save(NotificationJob.pending(
            event.eventId(),
            event.orderId(),
            "ORDER_CONFIRMATION"
        ));
    }
}
~~~

`insertIfAbsent` must be implemented as an atomic database operation, not an unlocked `SELECT` followed by `INSERT`. In PostgreSQL:

~~~sql
INSERT INTO inbox_events (
    consumer_name, event_id, status
)
VALUES (:consumer, :eventId, 'RECEIVED')
ON CONFLICT (consumer_name, event_id) DO NOTHING;
~~~

Check the affected row count. Zero means a unique conflict occurred because the event already exists; one means the current transaction owns first-time processing.

An Inbox entity might track `status=RECEIVED/PROCESSED/FAILED`, but the state machine must be airtight. If an Inbox row is committed as `PROCESSED` before the business effect finishes in another transaction, a crash can skip the event permanently. Prefer committing the dedup record and effect in the same transaction when they share a database.

## 13. Why `SELECT` Then `INSERT` Is Insufficient

A naive check:

~~~java
if (!inbox.existsByEventId(event.eventId())) {
    inbox.save(new InboxEvent(event.eventId()));
    createNotification();
}
~~~

Two consumer threads can race concurrently:

~~~text
Consumer A: SELECT -> not found
Consumer B: SELECT -> not found
Consumer A: INSERT
Consumer B: INSERT
Consumer A: create job
Consumer B: create job
~~~

Both see no existing record. Only a database unique constraint serves as the final barrier against race conditions.

You can catch duplicate-key exceptions, though in some ORM/transaction managers an exception marks the transaction rollback-only. Using `INSERT ... ON CONFLICT DO NOTHING` or an equivalent atomic API provides cleaner control flow.

**Never rely solely on in-memory checks, caches, or `ConcurrentHashMap`.** Those do not hold across processes, restarts, multiple replicas, or regions.

## 14. Consumer Transaction Boundaries

Be exact about what lives inside the transaction:

~~~text
Broker delivers event
        |
        v
BEGIN DB transaction
  INSERT inbox (unique consumer + event ID)
  INSERT notification_job
  UPDATE notification state
COMMIT
        |
        v
ACK / commit broker offset
~~~

If the consumer commits the broker offset before the database commits, a crash prevents redelivery even though the business effect was never saved.

If the database commits before the broker ack, a crash in between triggers redelivery, and Inbox dedup safely ignores the second attempt.

This is the standard choice: **commit DB effects first, ACK broker afterward**, accepting redelivery and handling it via idempotency.

Spring Kafka and JPA transaction managers can be configured in various ways, but never assume transactions automatically span both broker and database atomically. Verify the exact transaction boundary, ack mode, offset commit timing, and failure behavior for your versions and configuration.

## 15. Separating Notification Jobs and Dispatchers From Event Consumers

Avoid blocking Kafka consumer threads while waiting on slow email/SMS providers or retrying multiple times. A resilient design:

1. Consumer writes Inbox + Notification Job in one transaction.
2. Dispatcher claims `PENDING` jobs.
3. Dispatcher calls the provider.
4. Saves the outcome or unknown status.
5. Retries in a controlled manner on transient failures.
6. Updates delivery receipts when callbacks arrive.

Example table:

~~~sql
CREATE TABLE notification_jobs (
    job_id            UUID PRIMARY KEY,
    source_event_id   UUID NOT NULL,
    channel           VARCHAR(30) NOT NULL,
    recipient_ref     VARCHAR(160) NOT NULL,
    template_key      VARCHAR(120) NOT NULL,
    payload           JSONB NOT NULL,
    status            VARCHAR(30) NOT NULL,
    provider_key      VARCHAR(200) NOT NULL,
    attempts          INTEGER NOT NULL DEFAULT 0,
    next_attempt_at   TIMESTAMPTZ,
    provider_message_id VARCHAR(200),
    created_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    sent_at           TIMESTAMPTZ,
    last_error_code   VARCHAR(100),
    UNIQUE (source_event_id, channel, template_key, recipient_ref)
);
~~~

Business unique keys must align with notification definitions. An Order may legitimately need both a confirmation email and a push notification; those are two valid jobs because the channels differ. If the same event sends an email to multiple recipients, the recipient reference belongs in the uniqueness scope.

Not every system needs a separate job table. If a consumer executes a fast, idempotent effect inside the same DB transaction, Inbox + effect can suffice. For external provider calls, separating jobs gives much better control over retries and unknown outcomes.

## 16. Provider Timeouts: Did They Receive the Request?

A tricky scenario:

1. Dispatcher sends an email request with idempotency key `N-123`.
2. Provider accepts and creates the message.
3. The response is lost on the network.
4. Dispatcher times out without knowing whether the provider accepted it.
5. Resending without provider idempotency could deliver the email twice.

Inbox only stops the consumer from creating two jobs. It cannot prevent a provider from processing a retried HTTP request twice.

Follow this priority order:
- Use provider APIs supporting stable idempotency keys.
- Retry with the same key for the same logical notification.
- If the provider supports status lookup by client reference, query before resending.
- Persist provider message IDs and outcomes on the job.
- If neither idempotency nor lookup exists, define a policy trading off duplicate vs. lost notifications.
- For webhook callbacks, deduplicate by provider event ID.

Never generate a new idempotency key for each retry. The key must represent **one notification intent** and remain fixed across all retry attempts.

If the provider offers no deduplication mechanism, you cannot claim exactly-once delivery. Document actual semantics and maintain a reconciliation/support workflow for `UNKNOWN` states.

## 17. Distinguishing Event ID, Notification ID, and Provider Message ID

| Identifier | Identifies | Example |
| --- | --- | --- |
| `event_id` | A business event emitted by a producer | `OrderPlaced` |
| `notification_id` / `job_id` | A specific notification intent | Order confirmation email |
| `provider_idempotency_key` | One logical send operation to provider | Key stable across retries |
| `provider_message_id` | Message ID returned by provider | ID for status lookups |
| `provider_event_id` | Callback/delivery event emitted by provider | Delivered/Bounced |
| `correlation_id` | Related workflow | Checkout flow |

One event can spawn multiple notification jobs: email, push, and SMS. Do not use `event_id` as the sole uniqueness key if each channel/recipient is a separate effect. Conversely, never use `provider_message_id` to deduplicate incoming events, as that ID exists only after provider acceptance.

## 18. Idempotency Keys Should Reflect Business Semantics

Options include:
- Event ID if one event produces one consumer effect.
- `(consumer_name, event_id)` if each consumer processes independently.
- `(event_id, channel, recipient, template)` if one event creates multiple notification intents.
- Business command ID if clients retry commands.
- Provider idempotency key for external API calls.

Avoid using:
- Current timestamps.
- Random UUIDs generated per retry.
- Trace IDs (sampling/replay can alter them).
- Payload hashes when two distinct valid events share identical payloads.
- A bare Order ID if an order can legitimately trigger multiple notifications of the same type over time.

The idempotency scope must answer: **which two requests represent the same logical action?** This is a business decision, not purely a database one.

## 19. Ordering: Preventing Duplicates Does Not Fix Out-of-Order Delivery

Suppose an Order emits:
1. `OrderPlaced` version 1.
2. `OrderPaid` version 2.
3. `OrderCancelled` version 3.

If the relay or broker delivers `OrderCancelled` before `OrderPaid`, consumers could send misleading notifications or show stale state.

Mitigations:
- Record `aggregate_version`/sequence in the Outbox.
- Use aggregate ID as the partition key when per-aggregate ordering is needed.
- Ensure relays do not publish later events ahead of earlier ones for the same aggregate.
- Consumers store processed versions and detect gaps/out-of-order arrivals.
- Buffer/retry/defer events when versions are missing.
- Base notifications on current state where semantics allow, without inferring stale events as newer state.

Global ordering is expensive and rarely necessary. Most domains only require per-aggregate ordering. Kafka guarantees order within a single partition, not across multiple partitions or topics.

If multiple relays claim events for the same aggregate concurrently, querying by `created_at` is insufficient. Partition relays by aggregate, lock aggregate streams, use sequence gates, or apply an equivalent mechanism.

## 20. Consumer Retries and Poison Messages

Classify retries carefully:
- **Transient:** broker/database timeouts, network resets, provider throttling.
- **Permanent:** invalid schema, missing required fields, unsupported event version.
- **Business rejection:** valid event that violates current policy; record rejection rather than retrying.
- **Unknown:** undetermined outcome; bound retries and escalate for investigation.

A typical policy:
1. Short bounded in-process retries.
2. Delayed/backoff retry topics.
3. Dead-letter queue after max attempts or max age.
4. Log error codes and event IDs for investigation.
5. Audited replay tooling with access control.
6. Preserve the original event ID when replaying the same logical event.

Do not infinitely retry a poison message at the head of a partition if it blocks all subsequent messages. Moving to a DLQ, however, can break business ordering; decide based on aggregate and event semantics.

A DLQ is not a trash bin. It requires an owner, retention policy, alerts, dashboards, runbooks, and a fix/replay process. Never delete messages merely to clear lag.

## 21. Inbox Retention and Deduplication Horizon

Deleting Inbox records too early allows later broker replays to reprocess old events.

Retention must cover at least:
- Broker topic retention and replay window.
- Retry topic/DLQ retention.
- Maximum supported outage duration.
- Backup/restore windows that might roll a consumer back.
- Provider callback/reconciliation windows.
- Business/legal audit requirements.

You do not necessarily keep every Inbox row forever. You can archive, partition, or compact per policy, provided the deduplication horizon aligns with replay capabilities.

For high-volume consumers, estimate storage growth:
- Events/day.
- Row/index size.
- Number of logical consumer groups.
- Retention days.
- Backup and replication overhead.

Compact tombstones/dedup ledgers or per-aggregate state can help if semantics permit. Never purge records based solely on `processed_at` without checking how far back events can be replayed.

## 22. Inbox State Machine and Crash Handling

A simple state machine:

~~~text
ABSENT
  |
  | atomic insert
  v
RECEIVED
  |
  | business effect committed
  v
PROCESSED
  |
  +--> duplicate delivery: ignore
~~~

When handled in a single transaction, `RECEIVED` and `PROCESSED` need not commit in two separate steps; insert and update together or write only the processed record.

For longer-running work:
- First transaction claims the event and creates a durable job.
- Dispatcher processes jobs via leases.
- Jobs track `PENDING`/`IN_PROGRESS`/`SUCCEEDED`/`RETRY`/`UNKNOWN`.
- Leases expire so crashed workers can be reclaimed.
- Every side effect carries an idempotency key.
- Unknown outcomes go to reconciliation rather than false success.

Never leave an Inbox row stuck in `RECEIVED` indefinitely without an owner or recovery rule. Alert on stuck processing and define safe retry criteria.

## 23. When a Consumer Must Update a Database and Emit Another Event

A consumer might receive `OrderPlaced`, create a notification job, and emit `NotificationScheduled`. Updating Inbox/jobs and publishing directly creates another dual-write problem.

Solution:
- Write Inbox + business state + new Outbox row in the same transaction.
- Relay publishes the new event.
- Downstream consumers remain idempotent.

~~~text
Incoming event
   |
   v
BEGIN transaction
  INSERT inbox
  UPDATE notification state
  INSERT outbox (NotificationScheduled)
COMMIT
   |
   v
Relay publishes NotificationScheduled
~~~

Outbox can be used across multiple services. Each service owns its own Outbox in its own database; never create one shared table written to by every service.

## 24. When Notification Must Call a Provider: Adding Outbound Outbox/Jobs

If the dispatcher calls the provider after reading a job, you must still handle provider timeouts and crashes. One model:

~~~text
Kafka OrderPlaced
    |
    v
Notification consumer
    |
    | transaction
    +--> Inbox(event_id)
    +--> NotificationJob(PENDING)
    |
    v
Dispatcher claims job
    |
    +--> provider API with stable idempotency key
    |
    +--> update job result
    |
    v
Provider callback / reconciliation
~~~

Jobs need meaningful states:
- `PENDING`: not yet started.
- `IN_PROGRESS`: claimed by a worker with a lease.
- `SENT/ACCEPTED`: provider acknowledged receipt per API semantics.
- `DELIVERED`: delivery receipt received if supported by provider.
- `FAILED_PERMANENT`: non-retryable failure.
- `RETRY_WAIT`: transient failure awaiting backoff.
- `UNKNOWN`: request may have been accepted by provider, outcome uncertain.

Distinguish `ACCEPTED` from `DELIVERED`: provider acceptance does not guarantee the email reached an inbox or the SMS reached a handset. Dashboards must reflect accurate semantics.

## 25. Java/Spring: Lease-Based Dispatcher

Pseudocode:

~~~java
@Component
public class NotificationDispatcher {
    private final NotificationJobRepository jobs;
    private final NotificationProvider provider;

    public void dispatchBatch() {
        List<ClaimedNotification> batch = jobs.claimBatch(
            "notification-worker-1",
            50,
            Instant.now()
        );

        for (ClaimedNotification job : batch) {
            dispatchOne(job);
        }
    }

    private void dispatchOne(ClaimedNotification job) {
        try {
            ProviderResult result = provider.send(
                job.payload(),
                job.providerIdempotencyKey()
            );
            jobs.markAccepted(
                job.jobId(),
                job.leaseToken(),
                result.messageId()
            );
        } catch (TransientProviderException ex) {
            jobs.scheduleRetry(
                job.jobId(),
                job.leaseToken(),
                backoff(job.attempts()),
                classify(ex)
            );
        } catch (UnknownProviderOutcomeException ex) {
            jobs.markUnknown(
                job.jobId(),
                job.leaseToken(),
                classify(ex)
            );
        }
    }
}
~~~

Illustrative skeleton, not production-ready code. `claimBatch`, `markAccepted`, and `scheduleRetry` need conditional updates checked against the lease token/version so an expired worker cannot overwrite a newer worker's state.

Avoid holding database transactions open while waiting on provider network calls. Claim the job in a short transaction, invoke the provider outside the transaction, and persist the outcome in a new transaction. The provider idempotency key protects against crashes occurring between provider acceptance and result persistence.

## 26. Kafka Consumer Acknowledgment and Spring Configuration

With Spring Kafka, understand:
- Ack modes (`RECORD`, `BATCH`, manual modes).
- Offset commit timing.
- Listener exception handling.
- Retry topics or error handlers.
- Concurrency and partition assignment.
- Rebalance behavior.
- Transaction managers in use.
- Dead-letter publishing.
- Consumer group ID and offset reset policy.

Conceptual configuration:

~~~yaml
spring:
  kafka:
    consumer:
      enable-auto-commit: false
      group-id: notification-service
      auto-offset-reset: earliest
    listener:
      ack-mode: record
~~~

Property names and semantics depend on Spring Kafka/Spring Boot versions. With container-managed offset commits, `enable-auto-commit=false` is generally appropriate so the listener container controls acknowledgements. Never copy configuration without checking version specifics and error handlers.

Listener:

~~~java
@KafkaListener(
    topics = "orders.events",
    groupId = "notification-service"
)
public void onOrderPlaced(OrderPlaced event) {
    consumer.handle(event);
}
~~~

`consumer.handle` should perform Inbox + Notification Job persistence in one transaction. Verify transaction propagation between the listener container and service; `@Transactional` on a method does not automatically govern broker offset commits if the listener container is configured otherwise.

An integration test must prove:
1. If the DB transaction rolls back, the offset is not committed per policy.
2. If DB commits and the process crashes before ack, redelivery does not create a second job.
3. Duplicate event IDs are ignored.
4. Distinct event IDs for the same order can create valid effects when business rules require.

## 27. Event Identity and Schema Evolution

Event-ID deduplication is trustworthy only if producers keep identity stable.

Rules:
- Generate `event_id` when the business transaction writes the Outbox row.
- Persist the ID in both Outbox and payload/headers.
- Every relay retry uses the same ID.
- CDC restarts/replays never change the ID.
- DLQ/replays of the same logical event keep the original ID.
- If a business action legitimately generates a new event later, assign a new ID and link causation/references to the prior event.
- Never use raw offsets alone as global event identity.
- Never use payload hashes as IDs if two distinct valid events can share identical payloads.

Schema evolution:
- Consumers must tolerate optional/unknown fields per contract.
- Producers must not alter semantics while keeping an old schema version.
- Consumers should log/store event ID and schema version for debugging.
- Replays of older events must remain compatible or pass through an upcaster/translator.
- Never change the `event_id` when upcasting a payload.

## 28. Ordering and Partitioning for the Outbox Relay

If business requirements demand per-aggregate event ordering:
- Record `aggregate_version` inside the transaction.
- Use aggregate ID as the broker message key.
- Relay publishes in ascending version order per aggregate.
- Advance cursors/mark published only after confirmed publication per policy.
- Consumers detect version gaps and defer or reconcile.

A query fetching 100 events ordered by `created_at` could fetch Order A's version 5 before version 4 if two relays run concurrently or timestamps do not reflect commit order. Use aggregate/database-assigned sequences within the same transaction rather than relying solely on wall-clock time.

Partition the Outbox by aggregate ID hash or shard relay workers accordingly. Prevent two workers from publishing the same aggregate simultaneously when strict ordering is a hard requirement.

If ordering is not required, avoid adding costly global serialization mechanisms. Explicitly document which events can be processed independently.

## 29. Exactly-Once: Specify the Exact Scope

"Exactly once" is used to mean several different things:
- Producer does not write duplicates to the broker.
- Broker delivers only once.
- Consumer commits effects only once.
- Provider sends an email only once.
- Recipient sees a notification only once.

These are distinct boundaries. Broker transactions or idempotent producers provide guarantees within Kafka transaction/producer semantics, but do not automatically extend across databases and email providers.

A realistic set of guarantees:
- Business state + Outbox intent: atomic inside the database transaction.
- Broker publication: at-least-once with a stable event ID.
- Consumer DB effect: effectively-once via Inbox unique key and transaction.
- Provider call: at-least-once attempt using a provider idempotency key if supported.
- Final delivery: subject to provider guarantees and receipts, backed by reconciliation.

State guarantees explicitly at each boundary. Avoid claiming "exactly-once email" if the provider lacks strong idempotency or status-lookup semantics.

## 30. Transactional Outbox and Sagas

Outbox is commonly a building block in sagas or event-driven workflows:
- Order Service writes Order + `OrderPlaced`.
- Inventory Service reserves stock and writes Inbox + state + `InventoryReserved`.
- Payment Service authorizes and writes Inbox + state + `PaymentAuthorized`.
- Order Service updates state from incoming events.

Each service uses Outbox to emit events post-commit and Inbox to handle duplicates. Sagas still require:
- Idempotent commands.
- Compensation on step failures.
- Timeouts and deadlines.
- Correlation/causation tracking.
- Explicit state machines.
- Reconciliation for unknown outcomes.

Outbox does not solve business compensation. It only preserves publication intent and supports durable delivery.

## 31. Business-Level Notification Deduplication

One order can legitimately spawn multiple notifications:
- Order confirmation email.
- Payment success push.
- Shipment delivery SMS.
- Invoice email.
- Cancellation/refund notice.

Keying uniqueness solely by `order_id` can accidentally block legitimate notifications. Keying solely by `event_id` can still produce duplicates if a non-idempotent command retry causes the producer to emit a second event.

Define uniqueness keys by notification intent:
- Event ID.
- Notification type/template.
- Channel.
- Recipient reference.
- Locale or version if applicable.
- Business sequence/version if the same notification type can legitimately repeat over time.

Example:

~~~sql
CREATE UNIQUE INDEX uq_notification_intent
ON notification_jobs (
    source_event_id,
    channel,
    template_key,
    recipient_ref
);
~~~

Include columns in the unique key only when they distinguish genuinely distinct intents. Avoid raw email addresses in keys if privacy policy mandates tokenized references; use a stable recipient ID or keyed hash per policy.

## 32. Handling Duplicate Events Caused by Producer Command Retries

Outbox ensures an event is stored when the business transaction commits. However, clients can submit the same command multiple times due to HTTP timeouts:

1. Client sends `PlaceOrder`.
2. Server commits Order and Outbox.
3. Response is lost.
4. Client retries `PlaceOrder`.
5. Server creates a second Order and second Outbox row if the command is not idempotent.

Therefore, producers also need command idempotency:
- Clients send an `Idempotency-Key` or command ID.
- Server persists command receipt/response inside the transaction.
- Unique constraint scoped by caller + key.
- Same key with identical request semantics returns the stored outcome.
- Same key with a different payload is rejected or handled per policy.
- Order + Outbox are created at most once per logical command.

Outbox solves dual-writes after the domain decides to emit an event; it does not prevent duplicate incoming business commands.

## 33. Observability: Measuring Outbox Age, Duplicates, and Delivery Lag

Useful metrics:

| Metric | Meaning |
| --- | --- |
| `outbox_pending_count` | Unpublished event count |
| `outbox_oldest_pending_age_seconds` | Age of oldest unpublished event |
| `outbox_publish_attempts_total` | Relay publish attempts |
| `outbox_publish_failures_total` | Publish failures by error class |
| `outbox_publish_latency_seconds` | Time from claim to broker acknowledgement |
| `inbox_duplicates_total` | Events caught by deduplication |
| `inbox_processing_failures_total` | Consumer processing errors |
| `notification_jobs_pending` | Jobs awaiting dispatch |
| `notification_job_age_seconds` | Age of pending jobs |
| `provider_timeout_total` | Timeouts calling providers |
| `provider_unknown_outcome_total` | Uncertain provider outcomes |
| `notification_accepted_total` | Requests accepted by providers |
| `notification_delivered_total` | Delivery receipts if available |
| `notification_bounced_total` | Bounce/failure receipts |

Metric labels must have bounded cardinality such as service, controlled event type, channel, outcome, and provider. Never use event ID, order ID, recipient ID, or message ID as metric labels.

Logs/traces can carry event IDs/job IDs under access control for investigation. Dashboards should distinguish:
- Broker publish succeeded.
- Consumer processed event.
- Notification job created.
- Provider accepted.
- Provider reported delivered.

A metric named `notification_sent_total` is ambiguous unless "sent" is explicitly defined as request dispatched, provider accepted, or delivered.

## 34. Alerts and Runbooks

Alerts should focus on actionable conditions:
- Outbox oldest pending age exceeds business threshold.
- Outbox backlog growing continuously.
- Relay publish failures rising.
- CDC connector lag or replication-slot WAL growth high.
- Consumer lag/oldest message age exceeding threshold.
- Inbox processing stuck.
- `UNKNOWN` notification jobs rising.
- Provider throttling or timeouts increasing.
- New messages entering DLQ.
- Unusual spike in dedup rates (may indicate ack/offset/relay issues).

Runbooks should cover:
1. Identify affected service, topic, event type, and start time.
2. Check DB availability, Outbox backlog, and event age.
3. Check broker topic/ACL/partition health.
4. Check relay workers/leases or CDC connectors/offsets.
5. Classify errors as transient or permanent.
6. Check consumer lag and Inbox transaction errors.
7. Check provider status and `UNKNOWN` jobs.
8. Never delete Outbox/Inbox records just to turn dashboards green.
9. Replay using original event IDs with auditing.
10. Reconcile business effects and provider receipts post-recovery.

## 35. Testing Outbox: Verifying Failure Windows

A strong test suite simulates failure points:

| Scenario | Expected Outcome |
| --- | --- |
| Order insert fails | No Outbox event |
| Outbox insert fails | Order transaction rolls back |
| Transaction rollback | Neither business state nor event persists |
| Commit succeeds, relay has not run | Outbox row remains durable |
| Broker unavailable | Event stays pending, retries later |
| Broker receives event, relay crashes before marking | Event may republish; consumer deduplicates |
| Relay marks after ack | No lost events from premature marking |
| Two relays run concurrently | No lost events; duplicates handled cleanly |
| Consumer DB rollback | Inbox/effect roll back together |
| Consumer commits, ack lost | Redelivery produces no second effect |
| Two consumer threads receive same event | Unique key allows single execution |
| Provider accepts, response times out | Retry with same idempotency key or transition to `UNKNOWN` |
| DLQ replay | Event identity preserved, duplicates safe |

Do not mock every dependency. Use integration tests with real database engines or Testcontainers to validate unique constraints, transaction isolation, row locks, and `ON CONFLICT` semantics.

## 36. Testing Consumer Idempotency

A test can:
1. Create event `E1`.
2. Invoke consumer once.
3. Assert one Inbox row and one Notification Job exist.
4. Invoke consumer a second time with the same `E1`.
5. Assert still only one job exists.
6. Invoke with a different event `E2` for the same order.
7. Assert outcome matches business uniqueness policy.
8. Run two parallel invocations with the same `E1`.
9. Assert the unique constraint prevents duplicates.
10. Force a rollback after Inbox insert and before job insert.
11. Retry the event and assert the job is created exactly once.

Verify database state after commits/rollbacks rather than only counting Mockito method invocations. Concurrent tests should use barriers/latches to trigger intentional race conditions.

## 37. Testing Provider Timeouts and Callbacks

Provider adapters should be tested for:
- First request accepted by provider, client times out.
- Retry with the same idempotency key returns the same provider result or existing status.
- Provider rejects reusing the key with a different payload.
- Provider callback arrives twice.
- Callback arrives before the worker saves the provider message ID.
- Callback arrives late after the job already retried.
- Provider reports delivered, then webhook replays.
- Provider reports bounce/failed after accepted status.
- Status lookup returns `UNKNOWN` or is unsupported.

Webhook callbacks require signature verification, timestamp/replay protection, and a dedicated Inbox keyed by provider event ID. Never trust callbacks solely because the endpoint URL was called.

## 38. Reconciliation for Unknown States

When provider outcome is `UNKNOWN`:
- Do not automatically mark `FAILED` if the provider may have sent it.
- Do not create a new notification with a different idempotency key.
- Query provider status by client reference if supported.
- Wait for callbacks within a defined window.
- Match provider logs/receipts against internal jobs.
- Escalate or handle manually when SLA expires.
- Record audits for resend/close decisions.

A reconciliation job can:
1. Find `UNKNOWN` jobs past deadline.
2. Query provider status.
3. If accepted/delivered, update status.
4. If provider confirms non-existence, schedule retry with an appropriate key.
5. If still unclear, retain `UNKNOWN` and create an operational work item.

Never resend sensitive or costly notifications merely because a response was missed. Weigh duplicate consequences against missed-notification consequences.

## 39. Outbox Partitioning and Cleanup

Outbox tables grow continuously. You need:
- Deletion/archival of published events after retention.
- Preservation of unpublished and retrying events.
- Time-based partitioning for high volumes.
- Partial indexes covering only pending rows if supported by the DB.
- Batched deletes to avoid oversized transactions.
- Database-appropriate `VACUUM`/maintenance.
- Never delete rows while relays hold active leases or CDC still needs log/schema metadata.
- Compliance-aligned retention/auditing for events.

With CDC, deleting Outbox rows does not immediately free WAL/binlog segments retained by connectors; replication slot lag can retain transaction logs and grow disk usage. Monitor both table growth and log retention.

Inbox cleanup retention must be at least as long as the dedup/replay horizon. If a consumer can replay a 30-day topic, do not purge Inbox after 7 days unless another dedup mechanism guarantees safety.

## 40. Backpressure and Throughput

When producers emit events faster than relays/consumers can process them:
- Outbox backlog grows.
- Database storage grows.
- Consumer lag grows.
- Notification jobs queue up.
- Provider quotas are exceeded.

Controls needed:
- Bounded batch sizes.
- Worker concurrency matched to broker/DB/provider capacity.
- Rate limits per provider/channel.
- Queue depth and oldest-age alerts.
- Consumer backpressure.
- Retries with jitter.
- Circuit breakers for providers.
- Admission control during extreme backlogs.
- Capacity forecasts and load tests.

Increasing concurrency does not always clear backlogs; it can worsen DB lock contention or provider throttling. Measure the bottleneck before scaling.

## 41. Multi-Tenancy and Fairness

If one tenant emits massive event volumes, other tenants must not starve:
- Partitioning/queuing strategies by tenant or workload class.
- Per-tenant rate limits with bounded cardinality.
- Quotas per notification type.
- Fair scheduling in dispatchers.
- Provider limits and priority policies.
- Backlog monitoring by tenant tier where appropriate.
- Never use raw tenant IDs as metric labels if cardinality is large.

Tenant isolation must apply across Outbox, Inbox, notification payloads, and provider credentials. Never let a consumer use an ID from an event to access another tenant's data without ownership verification.

## 42. Security and Privacy

Outbox/Inbox hold durable, replayable data. Enforce:
- Storing only the minimal payload needed by consumers.
- Encrypting sensitive data at rest and in transit.
- Never storing access tokens, passwords, or full payment credentials.
- Redacting payloads in logs.
- Restricting Outbox/Inbox read permissions per service.
- Auditing replay, purge, and manual resend actions.
- Verifying provider webhook signatures.
- Protecting notification recipients and template content.
- Enforcing retention/deletion policies.
- Keeping PII out of metric labels or baggage.

If payloads need mutable details like a current email address, deciding whether to snapshot at event time or look up the profile at send time must be an explicit business rule. Snapshots reproduce historical intent; fresh lookups reflect current contact data but cause notifications to vary over time and add a runtime dependency.

## 43. Outbox Event Payloads: Snapshot or Reference?

Two options:

**Snapshot event:** carries business values needed at occurrence time, such as order number, locale, and display total. Pros: replays reproduce exact historical content; cons: larger payloads and potential PII.

**Reference event:** carries the order ID, and consumers call the Order API to fetch data. Pros: small payloads; cons: consumers depend on producer availability and live data may have changed.

Both can be combined: snapshot immutable/finalized fields and reference fields better fetched live. Decisions must weigh privacy, retention, replay, consistency, and provider latency.

Never emit ID-only events assuming the API will always be available when a consumer replays days later. Conversely, avoid snapshotting entire entity graphs when consumers need only three fields.

## 44. When to Use Transactional Messaging or Broker Transactions

Some brokers support producer transactions, idempotent producers, or consume-transform-produce transactions within broker scope. These close certain failure windows between input offsets and output records when all state stays within broker semantics.

However, the business database is usually a separate resource. When a consumer updates PostgreSQL and commits a Kafka offset, coordination or idempotency is still necessary. Broker transactions cannot pull an external email provider into an atomic transaction.

Common combinations:
- Outbox + broker producer.
- CDC + Kafka.
- Broker transactions for pure broker-to-broker consume-transform-produce.
- Inbox/unique constraints for DB effects.
- Provider idempotency for external effects.

Choose according to true transaction boundaries and verify the exact guarantees of your broker/client versions. Never extrapolate a broker's internal exactly-once feature into system-wide exactly-once guarantees.

## 45. End-to-End Example: Sending an Order Confirmation Email

**Step 1 – Place order**
- Client sends command with an idempotency key.
- Order Service writes command receipt, Order, and `OrderPlaced` Outbox row in one transaction.
- Response returns the order ID.

**Step 2 – Publish**
- Relay/CDC emits the event with a stable `event_id`.
- On publish retries, the event ID stays identical.
- Outbox marks published only per broker acknowledgement/CDC checkpoint semantics.

**Step 3 – Consume**
- Notification Service receives the event.
- In one transaction, inserts unique Inbox `(consumer, event_id)`.
- If new, creates a Notification Job with a unique intent key.
- Commits DB, then acks offset.

**Step 4 – Dispatch**
- Worker claims job via lease.
- Calls email provider with the job's stable idempotency key.
- Saves provider message ID and `ACCEPTED` state.
- On uncertain timeout, marks `UNKNOWN` and reconciles.

**Step 5 – Delivery**
- Provider callback is verified.
- Callback Inbox deduplicates by provider event ID.
- Updates `DELIVERED`/`BOUNCED` per provider semantics.
- Dashboards separate `ACCEPTED` from `DELIVERED`.

~~~text
HTTP command
   |
   v
Order DB transaction
  +-- command receipt
  +-- orders
  +-- outbox_events
   |
   v
Relay / CDC
   |
   v
Kafka: OrderPlaced(event_id=E1)
   |
   v
Notification DB transaction
  +-- inbox(E1)
  +-- notification_job(J1)
   |
   v
Dispatcher -- idempotency_key=J1 --> Email Provider
   |
   +--> accepted / unknown / retry
   |
   v
Provider callback --> callback inbox --> delivery state
~~~

## 46. Design Decisions to Record in an ADR

An ADR for the notification pipeline should answer:

- Which database is the source of truth for the Outbox?
- Is the Outbox relayed via polling or CDC?
- Where are event IDs generated and how are they kept stable?
- Which aggregates require ordering?
- Which broker acknowledgements count as publish success?
- How do relay retries, backoff, and leases work?
- What is the Consumer Inbox uniqueness scope?
- Do Inbox and business effects share a transaction?
- What is the offset/ack commit timing?
- What comprises the notification intent uniqueness key?
- Does the provider support idempotency or status lookup?
- How are `UNKNOWN` outcomes handled?
- How are DLQs, replays, and retention managed?
- Who owns runbooks, dashboards, alerts, and reconciliation?
- Which security, privacy, and retention policies apply?

Document assumptions and limitations as well. If the provider lacks idempotency, the ADR must explicitly record the residual duplicate risk.

## 47. Outbox Implementation Checklist

- [ ] Business state and Outbox row are written in the same DB transaction.
- [ ] Outbox shares the same datasource/transaction manager as business data.
- [ ] Event IDs remain stable across retries and replays.
- [ ] Event contracts specify type, version, and owner.
- [ ] Payloads are minimal and free of unnecessary secrets/PII.
- [ ] Relays have explicit claim/lease logic or CDC offset management.
- [ ] Publish acknowledgements are handled properly.
- [ ] Marked published only after confirmed publication per policy.
- [ ] Retries use backoff/jitter and error classification.
- [ ] Concurrent relays cannot drop events or race uncontrollably.
- [ ] Per-aggregate ordering is enforced where business requires.
- [ ] Outbox backlog/oldest age have dashboards and alerts.
- [ ] Retention/partitioning/cleanup policies are defined.
- [ ] CDC replication slots/WAL retention are monitored if using CDC.
- [ ] Failure windows are covered by integration tests.

## 48. Consumer Idempotency and Notification Checklist

- [ ] Inbox has a unique constraint by consumer and event ID.
- [ ] Dedup inserts are atomic database operations.
- [ ] Inbox records and business effects share a transaction where possible.
- [ ] Broker acks/offset commits occur after DB commits per policy.
- [ ] Duplicate events do not spawn extra notification jobs.
- [ ] Unique intent keys reflect channel/template/recipient semantics.
- [ ] Notification jobs have explicit state machines and leases.
- [ ] Provider retries reuse the same idempotency key.
- [ ] Uncertain provider timeouts transition to `UNKNOWN`/reconciliation.
- [ ] Webhook callbacks enforce signature verification and deduplication.
- [ ] Retries/DLQs have owners, retention, and replay procedures.
- [ ] Inbox retention covers the replay horizon.
- [ ] Event ordering/version gaps are handled where needed.
- [ ] Business effects and provider deliveries are tracked distinctly.
- [ ] Concurrent duplicates and crash windows are tested.

## 49. Common Anti-Patterns

| Anti-pattern | Consequence | Remedy |
| --- | --- | --- |
| Commit DB then publish directly | Events lost if process crashes | Transactional Outbox |
| Publish then commit DB | Consumers observe events from rolled-back transactions | Write Outbox alongside business state |
| Mark Outbox published before broker ack | Lost events | Publish, await ack, then mark |
| Generate new event ID per retry | Dedup fails to catch duplicates | Stable event ID |
| Consumer `SELECT` then `INSERT` | Race condition across replicas | Unique constraint + atomic insert |
| Ack before DB commit | Lost message on DB rollback | Commit DB then ack |
| Commit DB then lose ack | Redelivery | Inbox idempotency |
| In-memory dedup set only | Restarts/scaling lose dedup state | Durable Inbox |
| Slow provider calls inside Kafka listener | Consumer threads/partitions blocked | Persist job, dispatch separately |
| Retry provider with new key | Risk of duplicate sends | Stable provider idempotency key |
| Treat timeout as definite failure | Resends when provider already accepted | `UNKNOWN` + status lookup/reconcile |
| Use Order ID for all dedup keys | Blocks legitimate distinct notifications | Intent key per business semantics |
| Purge Inbox too early | Replays re-apply effects | Retention covering replay horizon |
| Ownerless DLQ | Events forgotten | Alerts, runbooks, replay governance |
| Reset offset to latest | Skips notifications | Controlled replay and reconciliation |
| Order by timestamp | Clock skew/parallel relays reorder events | Aggregate sequence/version |
| Claim system-wide exactly-once | Guarantees exceed reality | Document semantics per boundary |
| Log full payloads | Exposes PII and inflates log costs | Structured logs, redaction |
| Infinite retries | Poison messages block pipelines | Backoff, DLQ, repair workflow |

## 50. Frequently Asked Questions

**Does Outbox guarantee an event is sent only once?**

No. Outbox ensures business state and publication intent commit together. The relay may republish if it cannot confirm broker receipt. Consumers require idempotency so duplicates do not repeat business effects.

**Why not use `@Transactional` and send to Kafka inside the same method?**

A JPA transaction usually covers only the database. Broker publishing is a separate resource; without a properly configured and supported distributed transaction, a failure window remains between the two operations. Outbox stores publication intent inside the database transaction.

**Does Inbox need a unique constraint?**

Yes. Checking existence then inserting races across concurrent consumer threads/replicas. A database unique key provides atomic protection against concurrent processing of the same event.

**Can we mark Inbox first and process the business effect later?**

Only with an explicit state machine, leases, and recovery workflow. If Inbox commits before the effect occurs, redeliveries could be permanently skipped. Whenever possible, write Inbox and business effects in the same transaction.

**If a consumer sends emails directly, is Inbox enough?**

Not enough to guarantee the provider will not send duplicates on response timeouts. Inbox stops duplicate internal effects; provider idempotency keys or status lookups are required to curb external duplicates.

**Is a polling relay or CDC better?**

Polling is usually simpler and sufficient for low-to-medium loads. CDC excels at high throughput/low latency, at the cost of operating connectors, offsets, and transaction-log retention. Choose based on team capability and workload.

**Should Outbox rows be kept forever?**

Not necessarily. Published events can be archived/cleaned up after an appropriate retention period. Unpublished or retrying events must be preserved, and Inbox retention must cover the replay window.

**How should deduplication work if one event generates multiple notifications?**

Use a notification intent key covering all dimensions distinguishing valid effects—such as event ID, channel, template, and recipient reference. Avoid overly broad keys that treat distinct valid email and push notifications as duplicates.

**Does Kafka exactly-once replace Inbox?**

Not across all architectures. Kafka transactions coordinate offsets and output records within the broker, but do not atomically commit PostgreSQL and external provider APIs. Inbox remains valuable for database effects and replays.

**What if the provider does not support idempotency?**

You cannot guarantee exactly-once delivery across timeouts. Use client references/status lookups if available, callback reconciliation, `UNKNOWN` states, and resend policies weighing duplicate vs. lost-notification risks.

**Should messages be retried infinitely until delivered?**

No. Classify errors, use backoff/jitter, cap attempts/age, route permanent errors to DLQs or parking workflows, and assign an investigation owner. Infinite retries create poison loops.

**How do you know a notification succeeded?**

Distinguish dispatcher sent, provider accepted, provider reported delivered, and user/device actually viewed. Claim only the guarantee level provable from provider receipts and system records.

**Does every event in every service need an Outbox?**

If an event must never be lost relative to a business transaction, Outbox or an equivalent mechanism is appropriate. For best-effort telemetry events, it may not be necessary. Decide based on business impact and delivery guarantees.

---

**Core Principle:** *Write business state and Outbox intent in the same transaction; relay at-least-once with a stable event ID; record consumer Inbox and business effects atomically so duplicates do not repeat side effects; use idempotency keys on provider calls and reconcile unknown outcomes. Design for real failure windows, because "exactly once" is meaningful only when you specify which boundary is guaranteed.*