# Assuming Brokers Guarantee Every Side Effect Happens Exactly Once

A message broker can provide valuable delivery and processing guarantees, yet that **does not mean every business side effect occurs only once**. This is a dangerous misconception in microservices: a team enables producer idempotence, Kafka transactions, manual ACKs, or an "exactly-once" flag, and assumes payments, invoices, emails, database updates, and external API calls can never be duplicated.

In reality, a workflow crosses multiple independent boundaries: the producer's database, the broker, the consumer's database, payment providers, email services, and downstream systems. No single broker transaction automatically spans all of those systems. A process can crash between two steps; a network timeout can happen after the receiver committed; a broker can redeliver a message; a client can retry a request whose prior outcome was unknown.

Distinguish clearly:

- **Delivery:** how many times did the broker hand the message to a consumer?
- **Processing:** how many times did the consumer execute its handler?
- **Commit:** at what point was the offset or ACK confirmed?
- **State transition:** how many times did the database record a change?
- **External side effect:** how many times were payments, emails, webhooks, or partner APIs executed?
- **Business outcome:** did the business operation produce exactly one valid result?

A reliable system typically combines **at-least-once delivery, idempotent consumers, clear transaction boundaries, unique constraints, business idempotency keys, and reconciliation**. The objective is a single business outcome even when messages are redelivered or handlers run multiple times.

## 1. Learning Objectives

After this lesson, you can:

1. Explain why broker delivery guarantees do not automatically guarantee exactly-once business effects.
2. Distinguish producer idempotence, broker transactions, consumer offsets/ACKs, database transactions, and external side effects.
3. Analyze failure windows when processes crash or network timeouts occur between steps.
4. Design idempotent consumers using inbox/processed-message tables and unique constraints.
5. Choose idempotency keys by business meaning rather than relying solely on message IDs.
6. Use a transactional outbox to avoid losing events between database commits and broker publishing.
7. Handle external providers with idempotency keys, status queries, and reconciliation.
8. Distinguish duplicate delivery from duplicate business intent.
9. Handle retries, DLQs, replays, ordering, and concurrency without producing duplicate side effects.
10. Write tests for crash-after-commit, timeout-unknown, redelivery, and concurrent duplicates.
11. Define metrics and runbooks to detect duplicates, pending states, and discrepancies.
12. Choose the appropriate guarantee level for each use case instead of promising blanket exactly-once across every tier.

## 2. Why Does This Misconception Happen?

Broker documentation frequently uses terms like idempotent producer, transactional producer, exactly-once processing, manual acknowledgement, or deduplication. Those mechanisms solve **a specific scope**. When shortened to "the broker guarantees messages are processed only once," the guarantee's scope gets stretched too far.

Typical workflow:

~~~text
Order Service
    |
    | 1. Commit order
    v
Order Database
    |
    | 2. Publish OrderPlaced
    v
Message Broker
    |
    | 3. Deliver to consumer
    v
Billing Consumer
    |
    | 4. Create invoice
    v
Billing Database
    |
    | 5. Call payment/email/provider
    v
External System
~~~

Every arrow is a separate failure boundary. The broker manages message storage and redelivery, yet cannot know whether the consumer's database committed or whether the external provider executed payment if the consumer loses connectivity at the critical moment.

A log line saying "message received" proves only that the handler started. A successful ACK proves only that the broker received the protocol signal. A database commit proves only that the transaction inside that database completed. No single event proves the entire workflow produced only one side effect.

## 3. Distinguishing Guarantee Layers

| Layer | Common mechanism | Scope of guarantee | What it does not guarantee |
|---|---|---|---|
| Producer → broker | Producer idempotence, sequence numbers, confirms | Reduces duplicates from producer retries within broker-supported bounds | Atomic commit across DB and broker |
| Broker transaction | Kafka transaction | Atomic read/process/write inside Kafka under proper configuration | Transactions with PostgreSQL or HTTP providers |
| Broker → consumer | ACK, offset commit, redelivery | Confirms message handling per protocol | Handler running only once |
| Consumer database | DB transaction, unique constraint | State change commits once per key | No duplicate external emails/payments |
| Consumer logic | Idempotency keys, inbox table | Duplicate commands/events do not repeat business transitions | External systems supporting deduplication |
| External provider | Provider idempotency key | Provider deduplicates requests per its contract | Support across all providers or infinite retention |
| End-to-end workflow | Sagas, reconciliation, business invariants | Converges system to valid outcome across steps | Automatic global atomic transaction |

### 3.1. Exactly-once must always specify its scope

When you hear "exactly once," ask:

1. Exactly once for messages appended to the broker?
2. Exactly once for output records of a Kafka transaction?
3. Exactly once for handler invocations?
4. Exactly once for rows in a single database?
5. Exactly once for requests sent to a payment provider?
6. Exactly once for the final business outcome?

If the answer fails to identify the system, transaction boundary, key, and failure model, the "exactly-once" claim is too vague to serve as an architectural requirement.

## 4. At-Most-Once, At-Least-Once, and Exactly-Once

### 4.1. At-most-once

The consumer acknowledges/commits early or in a way that avoids retries on failure. Messages can be lost if the process dies before business side effects finish.

~~~text
Receive
  |
Commit/ACK
  |
Process
  |
Crash before DB commit
  |
Message may not be delivered again
~~~

This can fit disposable telemetry, yet is rarely acceptable for critical business events.

### 4.2. At-least-once

The consumer ACKs/commits only after processing. If the process crashes after the business commit yet before the ACK/offset commit, the broker can redeliver the message.

~~~text
Receive
  |
DB transaction commits
  |
Process crashes before ACK
  |
Broker redelivers
  |
Handler runs again
~~~

This is the common, pragmatic model. It prioritizes avoiding message loss while requiring consumers to handle duplicates safely.

### 4.3. Broker-scoped exactly-once processing

Some brokers provide transactions or idempotence to limit duplicates within a specific workflow. Kafka supports idempotent producers and transactions to coordinate consumed offsets with produced records inside Kafka. This is useful for stream processing when both inputs and outputs remain inside the Kafka transaction scope.

However, if a consumer writes to PostgreSQL and then commits a Kafka offset, those two operations belong to two separate transaction managers unless a specific proven integration is used. If a consumer calls an HTTP provider, a broker transaction cannot roll back the provider-side effect.

**Never interpret Kafka's exactly-once as exactly-once for payments, emails, databases, and every downstream system.**

## 5. Failure Window: Commit Database, Then Crash Before ACK

This is the fundamental scenario:

~~~text
T0  Consumer receives event E
T1  Consumer starts DB transaction
T2  Consumer creates invoice
T3  DB COMMIT succeeds
T4  Process crashes
T5  Offset uncommitted / ACK unreceived by broker
T6  Broker redelivers E
T7  Consumer executes again
~~~

Without handler deduplication, T7 can create a second invoice.

Remember: a consumer not receiving an ACK response does not prove the broker missed the ACK; likewise, a consumer timing out on a DB call does not prove the transaction did not commit. Systems must handle uncertain outcomes using keys and state queries.

### 5.1. Inverse failure window: ACK before DB commit

~~~text
T0  Consumer receives event E
T1  ACK/offset commit succeeds
T2  Consumer starts DB transaction
T3  Process crashes before DB COMMIT
T4  Broker does not redeliver E
T5  Business effect is lost
~~~

Therefore, for database side effects, commit the DB first and ACK/commit the offset afterward. This creates a duplicate window, which is resolved via idempotency.

### 5.2. ACK timeout does not mean business failure

If a client sends an ACK and loses network connectivity before receiving the response, the consumer does not know whether the broker received it. The message may or may not be redelivered depending on actual state. Never infer state from a single timeout; rely on idempotent handling and broker observability.

## 6. Failure Window When Calling an External Provider

Suppose Billing Consumer calls a payment gateway:

~~~text
Consumer
   |
   | POST /charges
   v
Payment Provider
   |
   | Charge is committed
   v
Provider Database
   |
   | Response is lost
   v
Consumer times out
~~~

The consumer sees a timeout while the provider created the charge. If the consumer resends a fresh request with a new key, the customer can be charged twice.

This is an **unknown outcome**: the caller does not know whether the request executed. Blind retries risk duplicate side effects; ignoring it risks leaving the transaction stuck.

Mitigations:

- Use a stable idempotency key for the same payment intent.
- Persist provider references and request status.
- On timeout, query the provider by idempotency key/reference if supported by the API.
- Never generate a new key when retrying the same business operation.
- Distinguish timeout, declined, accepted/pending, and confirmed.
- Run a reconciliation job comparing internal state with the provider.
- If the provider lacks idempotency or lookup APIs, establish controlled manual/reconciliation procedures; do not claim exactly-once.

## 7. Producer Idempotence Is Not Consumer Idempotence

Producer idempotence helps the broker recognize certain retries of the same record from a producer session/sequence per broker semantics. It prevents duplicate records caused by producer retries in supported cases.

It cannot prevent:

- Two independent HTTP requests creating the same order.
- Two application instances generating two event IDs for the same business intent.
- An outbox relay republishing after a crash without consumer deduplication.
- A consumer processing the same message multiple times.
- An external API being called again after a timeout.
- Two different producers emitting the same business fact without a shared key.

Consumer idempotence is a separate responsibility. A consumer must recognize duplicate events or duplicate business operations and ensure repeated execution causes no second side effect.

## 8. Two Types of Duplicates to Distinguish

### 8.1. Duplicate delivery

The same logical message delivered multiple times:

~~~text
eventId = E-100
delivery attempt 1
delivery attempt 2
delivery attempt 3
~~~

Deduplicate by event ID.

### 8.2. Duplicate business intent

Two messages with distinct IDs representing the same business request:

~~~text
eventId = E-100, commandId = C-55, orderId = O-9
eventId = E-101, commandId = C-55, orderId = O-9
~~~

If deduplicating strictly by event ID, both messages get processed. Enforce a business idempotency key such as command ID, payment attempt ID, reservation request ID, or unique business invoice reference depending on the use case.

### 8.3. Do not reuse one key for everything

- `eventId`: identifies a logical event.
- `commandId`: identifies an intent/command.
- `paymentOperationId`: identifies a payment operation.
- `invoiceNumber` or unique order reference: identifies a business invoice.
- `notificationDeliveryKey`: identifies a notification send to deduplicate.
- `aggregateVersion`: sequence order of an entity's mutations.

One order can legitimately have multiple payments or refunds. Using `orderId` as the key for every payment effect would wrongly block valid transactions.

## 9. Designing an Idempotent Consumer with an Inbox Table

A common pattern stores processed events in the same database as business state.

~~~sql
CREATE TABLE processed_messages (
    consumer_name TEXT NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);
~~~

Consumer flow:

~~~text
BEGIN DB TRANSACTION

1. INSERT (consumer_name, event_id)
   ON CONFLICT DO NOTHING

2. If insert did not happen:
      This event was already processed.
      Do not repeat side effects.
      COMMIT

3. If insert succeeded:
      Validate business transition.
      Update invoice/order/payment state.
      Write next outbox event if needed.

COMMIT DB TRANSACTION

4. ACK / commit offset
~~~

Crucial condition: **the processed marker and business side effect must reside in the same transaction** when they share a database.

If the marker commits first and the process crashes before updating the invoice, redelivery skips the message even though no invoice was created. If the invoice updates first while the marker sits in a separate transaction, a crash can create duplicate invoices.

### 9.1. SQL with conflict handling

~~~sql
BEGIN;

INSERT INTO processed_messages (
    consumer_name, event_id
)
VALUES (
    'billing-service', :event_id
)
ON CONFLICT DO NOTHING;

-- Application checks the inserted row count.
-- Proceed with domain updates only if a new row was inserted.

INSERT INTO invoices (
    invoice_id, order_id, status
)
VALUES (
    :invoice_id, :order_id, 'CREATED'
)
ON CONFLICT (order_id) DO NOTHING;

COMMIT;
~~~

This is simplified. Never rely blindly on `ON CONFLICT DO NOTHING` and assume business correctness. Check insert/update outcomes, appropriate unique constraints, versions, and current states. If an invoice already exists with different data, handle the conflict per domain rules rather than silently ignoring it.

### 9.2. Consumer name is part of the dedup scope

The same event can legitimately be processed by two different consumers. Thus the primary key typically includes consumer name/group alongside event ID. Never use a single global dedup table that lets Billing block Analytics.

Consumer names must stay stable across deploys; renaming a consumer group arbitrarily can cause the system to treat full history as new and replay side effects. Creating a new consumer group requires an explicit replay/dedup plan.

## 10. Idempotency Keys per Business Operation

An operation is idempotent when repeating the same intent causes no additional business state change.

Payment API example:

~~~http
POST /payments/authorize
Idempotency-Key: payment-attempt-2026-7812-1
Content-Type: application/json
~~~

If the client retries the request after a timeout, the provider/application sees the same key and returns the recorded result or current operation status instead of creating a new authorization.

Keys must:

- Be created once per business operation and stored durably.
- Stay stable across retries, restarts, and broker redeliveries.
- Have clear scope: tenant, endpoint, operation type, or merchant account.
- Avoid containing raw secrets or PII directly.
- Have retention exceeding valid retry/replay horizons.
- Bind to an appropriate request fingerprint or payload hash.
- Enforce clear semantics when the same key arrives with a different payload: reject as a conflict rather than silently returning old results.

Never generate a new UUID on each retry. Changing the key defeats duplicate detection.

### 10.1. Storing idempotency outcomes

Conceptual table:

~~~sql
CREATE TABLE idempotency_records (
    scope TEXT NOT NULL,
    idempotency_key TEXT NOT NULL,
    request_hash TEXT NOT NULL,
    status TEXT NOT NULL,
    response_reference TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (scope, idempotency_key)
);
~~~

States may include `IN_PROGRESS`, `SUCCEEDED`, `FAILED_FINAL`, `UNKNOWN`, or domain-specific states. While a key is in progress, concurrent duplicate requests must wait, receive a pending status, or be rejected per contract. Never allow two workers to both execute side effects simply because both read "no record found" before inserting; unique constraints/atomic claims must resolve the race.

## 11. Concurrency: Two Consumers Receive the Same Business Intent

Even if the broker delivers a message once under normal conditions, duplicates can arrive via two paths, two topics, or two command requests.

~~~text
Worker A                 Worker B
   |                         |
   | check key absent        | check key absent
   |                         |
   | create payment          | create payment
   |                         |
   v                         v
Two side effects
~~~

Read-then-write is insufficient against races. Use atomic primitives:

- Database unique constraints.
- Insert-on-conflict / compare-and-set.
- Optimistic locking with versions.
- Row-level locks where appropriate.
- Atomic idempotency claims.
- Provider-side idempotency keys.

Do not rely on `synchronized` inside one Java process when multiple replicas have separate memory. Distributed locks can coordinate, yet still require fencing/versions/unique constraints so stale workers cannot write after lease expiry.

## 12. Transactional Outbox: Tying Event Publishing to Business Commits

Producers also have a failure window:

~~~text
UPDATE order; COMMIT
       |
       | crash
       v
PUBLISH event never happens
~~~

A transactional outbox writes business state and event intent in one transaction:

~~~text
BEGIN
  UPDATE orders ...
  INSERT INTO outbox(event_id, payload, ...)
COMMIT
       |
       v
Outbox relay / CDC
       |
       v
Broker
~~~

When the transaction commits, both business changes and outbox rows exist together. Relays can republish after errors; hence consumers must still be idempotent.

### 12.1. Outbox does not create exactly-once publishing

A relay can:

1. Publish the event successfully.
2. Crash before marking the row published.
3. Restart and publish the event again.

This is at-least-once behavior. Never try to prevent duplicates by marking rows published before sending; that risks losing events if a crash occurs between marking and sending.

The right design accepts duplicate publishing, deduplicates by `eventId` at consumers, and monitors relay backlogs.

### 12.2. CDC and polling relays

Polling relays need atomic claiming/locking so multiple instances do not misprocess rows. CDC relays require managing connector offsets, schemas, tombstones, snapshots, and recovery. Either way, monitor outbox age, pending count, publish failures, and reconciliation between outbox and broker/sink.

## 13. Kafka Transactions: Guarantees Within Kafka's Scope

Kafka transactions coordinate reading input messages, writing output records, and committing consumed offsets in one Kafka transaction. A stream processing task can:

~~~text
Read input topic
    |
Process record
    |
Produce output topic
    |
Commit output + input offsets atomically
~~~

Downstream consumers read outputs at an isolation level that hides uncommitted records. Producer idempotence/transactional IDs and consumer isolation must be configured properly for your broker/client versions.

Key points to understand:

- Transactional IDs must be stable and unique per producer instance semantics.
- Transaction timeouts and fencing affect stale producers.
- Offset commits must participate in the transaction as supported by the framework.
- External database writes do not automatically join Kafka transactions.
- HTTP provider calls do not roll back if a Kafka transaction aborts.
- Consumer side effects outside Kafka still require idempotency and reconciliation.

### 13.1. Spring Kafka and transactions

Spring Kafka can configure transactional producers/listener containers. APIs and settings vary by version. Consult documentation for your exact version and verify transaction managers, offset handling, and listener error semantics with integration tests.

Never add one transaction property and claim the entire workflow is exactly-once. State accurately: "Kafka input offsets and Kafka output records commit atomically in this flow; DB and external effects are protected via inbox/outbox/idempotency."

## 14. RabbitMQ ACKs, Confirms, and Redelivery

RabbitMQ publisher confirms and consumer acknowledgements address opposite sides:

- **Publisher confirm:** broker confirms receipt per publishing semantics and durability settings.
- **Consumer ACK:** consumer confirms message handling per protocol.
- **Redelivery:** messages redeliver if the channel/connection closes before ACK or a requeue/retry policy triggers.
- **Persistent messages/quorum queues:** increase durability per topology, yet create no shared transaction with the consumer's database.

A consumer can commit its DB and lose connectivity before ACK. The broker redelivers. Inbox/idempotency remain necessary.

Publisher confirms do not prove consumers processed the message; consumer ACKs do not prove external emails or payments happened only once.

## 15. External Side Effects: Payment Providers

Payments carry high stakes when duplicated.

### 15.1. Proper workflow

~~~text
Receive AuthorizePayment
        |
        v
Claim paymentOperationId
        |
        v
Persist status = REQUESTED
        |
        v
Call provider with same idempotency key
        |
        +-- Confirmed --> persist AUTHORIZED
        |
        +-- Declined --> persist DECLINED
        |
        +-- Timeout --> persist UNKNOWN
                           |
                           v
                 Query provider/reconcile
~~~

Never treat a timeout as a decline. The provider may have authorized while the response dropped.

### 15.2. Provider idempotency contracts

Before relying on a provider's idempotency, verify:

- Are keys scoped per merchant/account or globally?
- How long are keys retained?
- Does reusing a key with a different payload return an error or the cached response?
- What status is returned while an in-flight request is still processing?
- Is there a lookup API by key/reference?
- Are retries after timeouts safe?
- Do refunds and captures have separate keys?
- Does the sandbox accurately simulate duplicates and timeouts?

If a provider keeps keys for only 24 hours, retries or replays 3 days later will no longer be deduplicated. Applications need local operation records and reconciliation rather than relying solely on provider caches.

## 16. External Side Effects: Email, SMS, and Webhooks

Email and SMS are hard to undo. A consumer that sends an email and crashes before ACK may send it again.

Design options:

- Use provider idempotency keys or client references if supported.
- Persist delivery operations with a unique key per notification intent.
- Use an outbox for notification requests.
- Query provider status if lookup APIs exist.
- Maintain a delivery state machine: `REQUESTED`, `ACCEPTED`, `SENT`, `DELIVERED`, `FAILED`, `UNKNOWN`.
- When providers lack deduplication, decide whether rare duplicates are acceptable or require reconciliation/manual review.

Do not use `eventId` alone for distinct notifications if one event legitimately triggers multiple email types. Keys should include notification purpose/version and protected recipient references.

Outbound webhooks also require signing, retry/backoff, and stable delivery IDs. Receivers should expose idempotent endpoints since webhooks frequently retry when senders miss 2xx responses.

## 17. Database Unique Constraints as the Last Line of Defense

Application code can contain races or bugs. Database constraints guard invariants right where state commits.

Example:

~~~sql
CREATE TABLE invoices (
    invoice_id UUID PRIMARY KEY,
    order_id UUID NOT NULL UNIQUE,
    status TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
~~~

If business rules dictate one primary invoice per order, a unique constraint on `order_id` blocks two concurrent workers from inserting two invoices.

Be careful to model the exact invariant. An order might legitimately have multiple adjustment invoices or credit notes; in that case, unique constraints must reflect document type and operation reference.

### 17.1. Do not rely on check-before-insert alone

Unsafe pattern:

~~~text
SELECT invoice WHERE order_id = ?
if not found:
    INSERT invoice
~~~

Two transactions can both `SELECT`, find nothing, and both `INSERT`. Enforce unique constraints and handle conflicts. Locking or serializable isolation can fit some cases, provided throughput and deadlocks are understood.

## 18. Idempotent State Transitions

Beyond event deduplication, domain methods themselves can be idempotent:

~~~java
public PaymentResult authorize(PaymentCommand command) {
    PaymentOperation operation =
        repository.findByBusinessKey(command.operationId())
            .orElseGet(() -> repository.createPending(command));

    if (operation.isAuthorized()) {
        return PaymentResult.alreadyAuthorized(operation.reference());
    }

    if (operation.isFinalFailure()) {
        return PaymentResult.finalFailure(operation.failureCode());
    }

    return providerGateway.authorize(
        operation.amount(),
        operation.currency(),
        operation.idempotencyKey()
    );
}
~~~

This is pseudocode. In practice, find-or-create must be atomic via unique constraints or insert-on-conflict because multiple replicas run concurrently. Never hold DB transactions open across slow provider calls. Persist state before and after provider calls, and handle `UNKNOWN`.

An idempotent transition does not mean silently ignoring repeated calls. It returns the established outcome or resumes the same operation per policy without creating a new operation.

## 19. Retries Must Not Create New Business Intent

Distinguish transport retries from business retries:

- **Transport retry:** resending the same event/message because broker receipt is unconfirmed.
- **Consumer retry:** reprocessing the same event after a transient error.
- **Business retry:** creating a new operation by business decision, e.g., retrying payment after the user switches cards.
- **Manual replay:** an operator re-running messages after fixing a bug.

Each type needs distinct IDs and auditing. Transport retries preserve `eventId` and idempotency keys. Business retries can generate a new operation ID while linking to the prior operation and obeying the state machine.

Never generate a new UUID on every consumer retry; doing so breaks duplicate detection.

### 19.1. Retries with backoff

~~~text
attempt 1 -> wait 1s
attempt 2 -> wait 2s
attempt 3 -> wait 4s
attempt 4 -> wait 8s
max attempts / max elapsed reached
        |
        v
DLQ or reconciliation queue
~~~

This schedule is illustrative; add jitter, timeouts, and caps. Honor `Retry-After` on provider rate limits. Never endlessly retry permanent errors or invalid states.

## 20. DLQ Replay and Dedup Retention

A common pitfall: DLQs retain messages longer than inbox dedup tables retain markers. When an operator replays a message, the processed marker has expired by TTL, causing the consumer to repeat the side effect.

Coordinate retention windows:

- Inbox/dedup retention must cover broker retention, retry windows, DLQ retention, and replay windows.
- Account separately for external provider idempotency retention.
- Business unique constraints often outlive transient event dedup windows.
- When replaying old history, use a no-side-effects replay mode or rebuild projections in a separate namespace.
- Manual replays must record actor, reason, message IDs, range, batch size, and outcome.

Never purge processed markers purely to save disk while old messages remain replayable. Partition/archive inbox tables or maintain durable business operation ledgers.

## 21. Ordering Does Not Replace Idempotency

A partition or queue may preserve certain ordering guarantees, yet messages can still be redelivered. Ordering governs relative sequence; it does not stop duplicates.

Example:

~~~text
Order version 17: OrderPlaced
Order version 18: PaymentAuthorized
Order version 19: OrderConfirmed
~~~

Consumers should check aggregate version:

- Expected next version: process.
- Already-applied version: duplicate/stale event; do not repeat side effects.
- Version gap: hold/reconcile; do not silently skip.
- Event outside this sequence: apply its specific semantics.

If version 18 is delivered twice, ordering still looks intact, yet the handler executes twice. Inbox/idempotency remain mandatory.

## 22. Sagas: A Business Workflow Is Not a Transaction

An order can span multiple services:

~~~text
OrderCreated
   |
   v
ReserveInventory
   |
   +-- InventoryReserved
   |        |
   |        v
   |   AuthorizePayment
   |        |
   |        +-- PaymentAuthorized
   |        |       |
   |        |       v
   |        |   ConfirmOrder
   |        |
   |        +-- PaymentDeclined
   |                |
   |                v
   |          ReleaseInventory
   |
   +-- InventoryRejected
            |
            v
       CancelOrder
~~~

Each step runs a local transaction and may be retried. Saga coordinators or choreography must maintain durable workflow state and stable command IDs.

Compensation is a new business action, not a physical rollback:

- Release inventory reservation.
- Void payment authorization.
- Refund captured payment.
- Cancel shipment.
- Emit correction event.

Compensations can also fail or be redelivered, so compensations themselves must be idempotent. Sagas require timeouts, retries, reconciliation, and `UNKNOWN` states.

## 23. Outbox + Inbox: A Common Composition Pattern

A service receives an event, updates its DB, and emits a downstream event:

~~~text
Broker input
    |
    v
Consumer
    |
    v
BEGIN DB TRANSACTION
    |
    +--> INSERT inbox(event_id) if new
    |
    +--> UPDATE business state
    |
    +--> INSERT outbox(next_event)
    |
COMMIT
    |
    v
ACK input
    |
    v
Outbox relay publishes next event
~~~

This establishes a clear transaction boundary inside the service:

- Inbox stops the event from applying business logic twice.
- Business state update and inbox marker commit together.
- Outbox guarantees the next event persists alongside business state.
- Broker deliveries and relay publishes may still repeat.
- Downstream consumers apply their own inbox/idempotency.

This is not system-wide exactly-once. It is a chain of local transactions that recover and tolerate retries safely.

## 24. Spring Example: Inbox and Transactions

Entity/repository sketch:

~~~java
@Entity
@Table(
    name = "processed_messages",
    uniqueConstraints = @UniqueConstraint(
        columnNames = {"consumer_name", "event_id"}
    )
)
public class ProcessedMessage {
    @Id
    private UUID id;

    @Column(name = "consumer_name", nullable = false)
    private String consumerName;

    @Column(name = "event_id", nullable = false)
    private UUID eventId;

    protected ProcessedMessage() {}

    public ProcessedMessage(String consumerName, UUID eventId) {
        this.id = UUID.randomUUID();
        this.consumerName = consumerName;
        this.eventId = eventId;
    }
}
~~~

Handler service:

~~~java
@Service
public class BillingEventHandler {
    private final ProcessedMessageRepository inbox;
    private final InvoiceRepository invoices;
    private final OutboxRepository outbox;

    @Transactional
    public void handle(OrderPlacedEvent event) {
        if (inbox.existsByConsumerNameAndEventId(
                "billing-service", event.eventId())) {
            return;
        }

        inbox.save(new ProcessedMessage(
            "billing-service", event.eventId()
        ));

        invoices.createIfAbsent(
            event.orderId(),
            event.totalMinorUnits(),
            event.currency()
        );

        outbox.append(
            InvoiceRequestedEvent.from(event)
        );
    }
}
~~~

This is an illustrative skeleton. Separate check-then-save has a race condition if two replicas process the event simultaneously. Use an atomic insert with a unique constraint and handle conflicts properly; depending on JPA/provider, unique violations can mark the transaction for rollback. Native `INSERT ... ON CONFLICT DO NOTHING` or dedicated repository methods can avoid that. Side effects and inbox markers must share the same transaction.

### 24.1. Consumer ACK after transaction completion

In listener containers, the handler should return only after the service transaction commits; ACK/offset configuration must tie commits to listener completion. Offloading work to async methods or background threads inside the handler lets the container ACK before the future finishes. Never fire-and-forget side effects while letting the container auto-commit.

## 25. Java: Atomic Unique Claim via SQL

PostgreSQL example to claim an event:

~~~sql
INSERT INTO processed_messages (
    consumer_name,
    event_id,
    processed_at
)
VALUES (
    :consumer_name,
    :event_id,
    now()
)
ON CONFLICT (consumer_name, event_id) DO NOTHING;
~~~

The application inspects the affected row count:

- 1 row inserted: this consumer owns fresh processing within the current transaction.
- 0 rows inserted: the event is already claimed/processed per table semantics.
- DB error: transaction failed; do not ACK as processed.

If the transaction rolls back, the marker rolls back too. Once committed, subsequent duplicates see the marker.

Never store the marker in a different database from business state unless a carefully designed synchronization workflow exists; two DBs recreate a dual-write problem.

## 26. External Providers: State Machine for Uncertain Outcomes

A payment operation needs explicit states:

~~~text
NEW
 |
 v
REQUESTED
 |
 +--> AUTHORIZED
 |
 +--> DECLINED
 |
 +--> UNKNOWN
        |
        v
    RECONCILING
        |
        +--> AUTHORIZED
        +--> DECLINED
        +--> MANUAL_REVIEW
~~~

`UNKNOWN` is not failure. It means the outcome could not be determined from the received response alone. On timeout:

1. Keep the same operation ID and provider idempotency key.
2. Never spin up a new payment attempt arbitrarily.
3. Query the provider by reference/key if lookup APIs exist.
4. If the provider reports it processed, update local state.
5. If the provider confirms it never received the request, retry with the same key per contract.
6. If still undetermined, route to reconciliation/manual review.
7. Audit every decision and state change.

If the user clicks Pay again, the API should return the current operation state or guide continuation rather than creating a fresh payment operation by default.

## 27. Handling Idempotency at the API Boundary

Duplicate business intent can originate from client retries before any message broker is involved.

Example:

~~~text
Mobile client sends CreateOrder
       |
       v
Server commits order
       |
       v
Response lost
       |
       v
Client retries CreateOrder
       |
       v
Second order created unless API is idempotent
~~~

Command APIs should accept a client- or server-generated idempotency key per contract. The server persists the key and outcome in an appropriate transaction; repeating the same key and request fingerprint returns the established outcome. Same key with a different payload must be rejected.

When a command produces an outbox event, write the order row, idempotency record, and outbox row in the same transaction if they share a DB. Client retries then avoid creating duplicate orders or duplicate events.

## 28. Exactly-Once with Email: Be Realistic About Limits

Many email providers lack payment-style idempotency guarantees. If a sender dispatches an email, the provider accepts and queues it, and the response drops, the sender cannot tell whether the email was accepted.

Design options:

- Provider offers an idempotency/status API: use it per contract.
- Provider supports client message IDs: attach a stable ID, and verify whether the provider deduplicates on it or merely indexes it for search.
- Persist delivery intent and state before calling.
- Never mint a new notification on retry for the same intent.
- Accept rare duplicates if business impact is low and the provider lacks dedup.
- For legally or compliance-sensitive notices, add secondary verification or confirmation flows.

Never claim "email exactly once" unless you can prove the provider deduplicates requests. State the real guarantee accurately, e.g., "a single delivery intent is created; provider submission may retry; duplicate deliveries are minimized though not strictly eliminated under the current contract."

## 29. Replay Is Not Fresh Processing

Replays are commonly used to:

- Recover consumers after a bug.
- Rebuild read models/projections.
- Migrate data to a new schema.
- Reprocess events after fixing a mapping bug.
- Backfill analytics.

Classify replays:

1. **Projection rebuild:** populates a new read model in an isolated store; emits no external side effects.
2. **Business reprocessing:** re-executes domain logic; must uphold idempotency and business keys.
3. **Compensation replay:** emits audited correcting/compensating commands.
4. **Operational retry:** resumes a pending operation.
5. **Historical export:** reads events for analysis without altering business state.

A new consumer with a new group ID can read full history and emit duplicate invoices, payments, or emails if side effects are unprotected. Before replaying, verify side-effect mode, dedup retention, checkpoints, and scope.

### 29.1. Dry runs

A safe replay tool can:

- Read and validate events without mutating.
- Estimate records and side effects that would trigger.
- Spot already-processed events.
- Compare current state against expected transitions.
- Log a list of conflicts.
- Require approval for replays with side effects.
- Run a small batch first.
- Halt on error or duplicate thresholds.

Never assume resetting an offset is harmless.

## 30. Retention of Idempotency Records

If inbox records purge prematurely, replayed old messages repeat side effects. Base retention on:

- Broker topic retention or queue TTL.
- Retry schedule and maximum elapsed time.
- DLQ retention.
- Manual replay windows.
- Disaster recovery restore points.
- External provider idempotency retention.
- Business and legal audit requirements.

For payments and invoices, durable business ledgers or unique references must outlast transient inbox tables. You can partition/archive inbox tables, yet never drop rows while replays of those operations remain possible.

Never use one short TTL for all events. `OrderViewed` can use a short dedup window; `PaymentCaptured` requires durable invariants and ledgers.

## 31. Duplicates Can Arrive Along Many Paths

Common sources:

- Broker redelivery after crash/rebalance.
- Producer retries after confirm timeouts.
- Outbox relays republishing.
- Client HTTP retries after dropped responses.
- Schedulers running duplicate jobs.
- Two consumer groups unintentionally executing the same side effect.
- Operators replaying a DLQ.
- Both CDC and an application publisher emitting the same event.
- Disaster recovery restoring an older snapshot followed by overlapping replay.
- Partner webhooks resending callbacks.
- Misrouted commands reaching two services.
- Concurrent workers claiming the same operation.

Source diagram:

~~~text
Client retry ----\
Producer retry ---\
Outbox relay ------+--> Duplicate delivery/intent --> Consumer
Broker redelivery -/                                |
DLQ replay -------/                                 v
Partner webhook --/                          Idempotency boundary
Scheduler retry --/                                  |
                                                     v
                                              Business effect
~~~

Inventory all duplicate sources rather than just increasing `max.poll.interval.ms` or tweaking ACK modes.

## 32. Do Not Confuse Duplicate Suppression with Business Correctness

Skipping an event because a marker exists is safe only if the prior run genuinely finished properly. If the marker was written prematurely or side effects failed, deduplication silently hides missing data.

Ensure:

- Markers and state changes share one transaction.
- State transitions enforce invariants.
- Unique constraints protect business keys.
- External provider outcomes are persisted/queried.
- Reconciliation flags operations stuck pending too long.
- Duplicate metrics distinguish expected retries from anomalies.
- Manual overrides require auditing and reasons.
- Never delete markers just to "retry" without confirming whether the prior side effect already occurred.

Idempotency is part of correctness architecture, not a middleware checkbox.

## 33. Observability: Measure Both Delivery and Business Outcomes

Separate metrics by layer:

| Metric | Meaning |
|---|---|
| `broker_redelivery_total` | Broker redelivery count |
| `consumer_duplicate_event_total` | Previously seen event IDs |
| `business_duplicate_suppressed_total` | Duplicate intents blocked by business keys |
| `idempotency_conflict_total` | Same key with differing payload/request |
| `idempotency_in_progress_total` | Operations currently claimed/executing |
| `external_operation_unknown_total` | Undetermined provider outcomes |
| `external_operation_reconciled_total` | Successfully reconciled operations |
| `outbox_pending_total` | Unpublished event intents |
| `oldest_pending_operation_age` | Age of oldest pending operation |
| `dlq_messages_total` | Messages in dead-letter paths |
| `replay_operations_total` | Replayed operations |
| `business_invariant_violation_total` | Invariant violations like duplicate invoices/payments |

Never put high-cardinality message IDs or customer IDs into metric labels. Use access-controlled structured logs/traces to investigate specific operations.

### 33.1. Useful alerts

- Abnormal spike in duplicate suppression after a release.
- Rising idempotency key conflicts.
- External `UNKNOWN` outcomes exceeding age thresholds.
- Payments/invoices stuck pending too long.
- Outbox backlog failing to drain.
- Rapid DLQ growth.
- Broker lag climbing while producer APIs return success.
- Reconciliation flagging widespread record mismatches.
- Duplicate side effects confirmed by a provider or ledger.

Do not page on every single redelivery as a critical incident; at-least-once delivery naturally redelivers occasionally. Alert on rates, trends, event types, and business impact.

## 34. Test Failure Windows Instead of Only the Happy Path

A basic test sending a message and asserting receipt does not prove exactly-once business effects. Simulate crash points.

### 34.1. Test matrix

| Crash/failure point | Expected behavior |
|---|---|
| Before DB transaction | Broker redelivers; zero state change |
| Inside DB transaction | Rollback; neither marker nor business effect persists |
| After DB commit, before ACK | Redelivery; inbox blocks duplicate side effects |
| After ACK, before side effect | Prevented by design ordering |
| After provider commit, response timeout | Operation `UNKNOWN`; retry same provider key or reconcile |
| Outbox publish, then crash before mark | Duplicate publish; consumer deduplicates |
| Two workers processing concurrently | Atomic claim/unique constraint allows one transition |
| DLQ replay long afterward | Retention/dedup protects or no-side-effect mode used |
| Provider key expired | No blind retry; reconciliation/manual review |
| DB restore overlapping broker replay | Business ledgers/invariants block duplicates |

### 34.2. Concurrent duplicate test

Run two workers concurrently with the same idempotency key. Assert:

- Only one operation record is created.
- Only one business state transition occurs.
- The second worker receives the existing or in-progress result.
- Two provider calls with different keys never occur.
- Database unique constraints preserve invariants even if application checks race.

### 34.3. Timeout-unknown test

Mock the provider sequence:

1. Accept request and commit side effect.
2. Drop response or trigger client timeout.
3. Consumer retries with the same idempotency key.
4. Provider returns the same operation reference.
5. Local DB records only one payment operation.
6. Reconciliation confirms final state.

This test matters far more than mocking a provider throwing an exception before doing any work.

## 35. Example: Testing an Idempotent Consumer

A test sending the same event twice:

~~~java
@Test
void duplicateEventCreatesOnlyOneInvoice() {
    OrderPlacedEvent event = testOrderPlacedEvent();

    handler.handle(event);
    handler.handle(event);

    assertThat(invoiceRepository.countByOrderId(event.orderId()))
        .isEqualTo(1);

    assertThat(inboxRepository.countByEventId(event.eventId()))
        .isEqualTo(1);
}
~~~

This is a test skeleton. Execute against real database transactions or Testcontainers to prove unique constraints, rollbacks, and concurrency. Unit tests mocking repositories never prove race conditions are handled at the DB layer.

Crash-window tests should inject a failure after commit and before ACK in an integration test with a real/containerized broker, then verify after redelivery that invoice count stays one and the message finally ACKs/commits offsets.

## 36. Runbook: Handling Duplicate Side Effects

When duplicate payments, invoices, or emails are detected:

1. **Contain:** pause consumers or lower concurrency per playbook if duplicates are ongoing.
2. **Preserve evidence:** capture event IDs, business operation IDs, provider references, and timelines.
3. **Determine scope:** identify affected tenants, time windows, consumer versions, topics/queues, and replay batches.
4. **Check the broker:** redelivery, retries, rebalances, duplicate producer publishes, or operator replays.
5. **Check inbox/idempotency:** did markers commit alongside business state? Any key conflicts?
6. **Check external providers:** query operations/references; never auto-refund/void based solely on local timeouts.
7. **Reconcile:** compare databases, provider ledgers, invoices, and business records.
8. **Mitigate:** halt duplicate commands/replays; keep idempotency keys stable.
9. **Compensate:** refund/void/cancel/correct per domain policy and approvals.
10. **Verify:** re-check invariants post-mitigation.
11. **Fix:** add atomic claims, unique constraints, outbox/inbox, or provider keys.
12. **Replay safely:** replay only after verifying dedup and side-effect modes.
13. **Document:** record root cause, affected operations, recovery evidence, and follow-up owners.

Never alter or delete audit records to hide traces. Compensation is a new business action linked to the original operation.

## 37. Example: Resolving Duplicate Invoices

Suppose Billing Service receives `OrderPlaced` twice and creates two invoices.

Investigate:

- Same `eventId` or two distinct event IDs?
- Did consumer groups change or offsets reset?
- Did a process crash between DB commit and ACK?
- Did the inbox marker share a transaction with the invoice insert?
- Does a unique constraint exist on the order reference?
- Did two consumer groups both execute Billing side effects?
- Did an outbox relay republish after a crash?
- Did a manual replay bypass dedup?

Remediate:

- If two distinct event IDs share one invoice intent, add a unique business key.
- If markers committed in a separate transaction, merge into the business transaction.
- If multiple consumer groups create invoices, establish one owner and command routing.
- If a replay caused it, enforce replay modes and auditing.
- For issued invoices, issue credit notes/corrections per accounting workflows; never delete historical records.

## 38. Example: Resolving `UNKNOWN` Payments

A consumer sends an authorize request and times out with no response.

Do not:

~~~text
Timeout
  |
  v
Generate new payment ID
  |
  v
Retry new charge
~~~

Do:

~~~text
Timeout
  |
  v
Keep same paymentOperationId
  |
  v
Query provider by stable key/reference
  |
  +--> Found authorized -> persist AUTHORIZED
  |
  +--> Found declined -> persist DECLINED
  |
  +--> Not found with definitive provider semantics
  |        -> retry same key if allowed
  |
  +--> Cannot determine
           -> remain UNKNOWN / manual reconciliation
~~~

If the provider lacks a lookup API, examine its idempotency contract, key retention, and reconciliation procedures. Never assume a response timeout means the provider did nothing.

## 39. Retention, Privacy, and Auditing

Idempotency ledgers can store payment references, order IDs, tenant references, and business statuses. Enforce appropriate access control, retention, and data minimization.

- Never store raw card numbers, passwords, tokens, or secrets.
- Use references instead of raw PII wherever possible.
- Protect idempotency keys from exposure if they can retrieve stored outcomes.
- Restrict who can query or export ledgers.
- Never purge records before retry/replay windows close.
- Audit manual replays, overrides, refunds, and corrections.
- Apply separate retention policies to transient inbox markers and durable financial ledgers.
- Ensure backup/restore procedures do not create replay overlaps repeating side effects.

An idempotency table is not automatically a full audit log; store audit events/records under separate policies if accountability requires them.

## 40. Design Checklist by Side-Effect Type

| Side effect | Appropriate idempotency boundary | Final proof |
|---|---|---|
| Insert invoice | Unique business reference + inbox transaction | One invoice per invariant |
| Update order status | Aggregate version + conditional update | Valid state/version |
| Reserve inventory | Reservation request ID + unique reservation | One reservation per intent |
| Authorize payment | Provider idempotency key + local operation ledger | Provider operation reference |
| Send email | Notification intent key + provider support if available | Submission/delivery status |
| Outbound webhook | Stable delivery ID + receiver dedup contract | Receiver acknowledgement/status |
| Update search projection | Event ID/version + rebuildable projection | Projection version/checkpoint |
| Analytics aggregate | Batch/run ID + idempotent upsert | Reconciliation totals |
| Generate document | Business document key + unique record | One logical artifact/version |
| External partner command | Partner request key + status query/reconciliation | Partner operation reference |

Do not force the same pattern onto every side effect. Database inserts use unique constraints; payments rely on provider contracts; emails may lack absolute guarantees; projections can be rebuilt; multi-service sagas rely on compensation.

## 41. Common Mistakes

1. **Assuming brokers guarantee every side effect runs once:** brokers do not span databases and external systems.
2. **Enabling producer idempotence and skipping consumer dedup:** producer retries do not prevent consumer redeliveries.
3. **ACKing before DB commit:** crashes lose business effects.
4. **Committing DB then ACKing without idempotency:** crash windows create duplicate side effects.
5. **Writing inbox markers in a separate transaction:** markers can persist even if business updates fail.
6. **Deduplicating solely by `eventId`:** two event IDs can share the same business intent.
7. **Generating a new idempotency key on retries:** providers treat it as a fresh operation.
8. **Using `orderId` as the key for every operation:** wrongly blocks multiple valid payments or refunds.
9. **Retrying providers after timeout without querying status:** risks double-charging.
10. **Treating timeouts as final failures:** the receiver may have already committed.
11. **Treating timeouts as success:** risks missing unexecuted side effects.
12. **Using `synchronized` in one JVM:** offers zero protection across multiple replicas.
13. **Checking existence before inserting:** race conditions still create duplicates.
14. **Omitting unique constraints:** application bugs can violate invariants.
15. **Purging inbox markers too early:** DLQ replays re-trigger old side effects.
16. **Switching consumer groups and replaying everything:** repeats historical side effects.
17. **Assuming Kafka EOS spans PostgreSQL/payments:** misunderstands transaction boundaries.
18. **Assuming RabbitMQ publisher confirms guarantee consumer effects:** confirms cover only publishing.
19. **Assuming ordering eliminates duplicates:** ordering and idempotency are orthogonal concerns.
20. **Replaying DLQs without checking prior side effects:** duplicates invoices, payments, or emails.
21. **Omitting an `UNKNOWN` state:** forces workflows into success/failure without sufficient evidence.
22. **Skipping provider reconciliation:** pending/duplicate operations linger indefinitely.
23. **Not monitoring duplicate suppression:** anomalies go unnoticed.
24. **Testing only the happy path:** misses crash-after-commit and timeout-unknown windows.
25. **Claiming email exactly-once when providers lack support:** promises more than can be proven.
26. **Conflating transport retries with business retries:** generates unintended new operation IDs.
27. **Not auditing manual overrides:** loses duplicate-handling trails.
28. **Treating compensation as rollback:** refunds/corrections are new side effects needing idempotency too.

## 42. Implementation Checklist

- [ ] Clarify whether "exactly-once" refers to delivery, processing, DB state, or external business effects.
- [ ] Map transaction boundaries and failure windows for every step.
- [ ] Use an outbox when coupling business commits to event publishing.
- [ ] Use inbox/processed-message markers in consumers.
- [ ] Commit markers and business DB side effects in the same transaction.
- [ ] Enforce unique constraints protecting business invariants.
- [ ] Distinguish `eventId`, `commandId`, and business operation IDs.
- [ ] Keep idempotency keys stable across retries and restarts.
- [ ] Reject requests reusing a key with a different payload as conflicts.
- [ ] Use atomic claims to handle multi-replica concurrency.
- [ ] ACK/commit offsets only after business transactions finish.
- [ ] Use external provider idempotency/status queries where feasible.
- [ ] Route timeouts to `UNKNOWN` states with reconciliation paths.
- [ ] Bound retries with backoff, jitter, and stable keys.
- [ ] Verify side effects and dedup retention before replaying DLQs.
- [ ] Size retention to cover broker, DLQ, replay, and provider windows.
- [ ] Check aggregate versions for ordering where business requires it.
- [ ] Make saga compensations idempotent as well.
- [ ] Track metrics for duplicates, idempotency conflicts, `UNKNOWN`, and reconciliation.
- [ ] Test crash-after-commit, timeout-unknown, and concurrent duplicates.
- [ ] Maintain runbooks for containment, investigation, compensation, and replay.
- [ ] State guarantees accurately by scope without promising blanket system-wide exactly-once.

## 43. Case Study Exercise

An e-commerce system has Order Service, Billing Service, and Notification Worker. Order Service writes orders to PostgreSQL and emits `OrderPlaced`. Billing creates invoices and calls a payment provider. Notification sends confirmation emails.

During a deployment, an incident occurs:

- Billing receives `OrderPlaced`.
- The invoice commits successfully.
- The pod is killed before the Kafka offset commits.
- The message is redelivered.
- The payment provider receives two requests.
- Notification worker also resends an email after a timeout.
- Order API still returned `201` to the client.

### Questions

1. Why did producer/broker guarantees fail to prevent duplicate invoices?
2. Which failure window triggered duplicate billing?
3. Where must the inbox marker be written relative to the invoice?
4. If two different event IDs represent the same order payment intent, what should deduplicate them?
5. The payment provider committed yet the response timed out; what state should the consumer persist?
6. When retrying payment, should the idempotency key change?
7. The email provider lacks idempotency support; what guarantee can accurately be claimed?
8. If a DLQ replay occurs 7 days later, will the inbox marker still exist?
9. Which metrics/alerts detect this issue early?
10. What test reproduces crashing after invoice commit yet before offset commit?

### Analysis hints

- Broker redelivery is at-least-once behavior; consumer handlers can run multiple times.
- Inbox markers and invoice inserts must share one DB transaction; a unique constraint on the business invoice reference adds defense in depth.
- Payments need a stable operation ID and provider idempotency key; timeouts yield `UNKNOWN`, followed by query/reconciliation.
- Email submissions can retry by delivery intent, yet guarantees depend on the provider; without dedup support, never promise absolute exactly-once.
- Inbox/dedup retention must cover the DLQ replay window, or replays must run in a no-side-effects mode.
- Monitor duplicate suppression, payment `UNKNOWN` age, invoice uniqueness conflicts, DLQs, consumer lag, and reconciliation mismatches.
- Integration tests must kill the consumer after DB commit and before ACK/offset commit, then confirm redelivery creates no second side effect.

## 44. Hands-On Exercise: Building an Idempotent Consumer

Implement a handler for `PaymentAuthorized`:

1. Validate schema and producer identity.
2. Extract `eventId`, `paymentOperationId`, and aggregate version.
3. Atomically claim an inbox record by consumer name + event ID.
4. Inspect the business operation key and current state.
5. If already completed, return the existing outcome without calling the provider again.
6. If an external action is needed, pass a stable provider idempotency key.
7. Persist `REQUESTED`/`UNKNOWN`/`CONFIRMED` according to outcome.
8. Write the next event to the outbox in the same transaction as the state change.
9. Commit the database.
10. ACK/commit the offset after the transaction finishes.
11. Retry transient failures per policy; route invalid/permanent errors to quarantine/DLQ.
12. Run a reconciliation job for stale `UNKNOWN` or pending operations.

Minimum tests:

- Sending the same event twice creates only one business transition.
- Two distinct event IDs sharing one operation key do not create two payments.
- Two workers claiming the same key concurrently cannot both execute side effects.
- Crashing after DB commit and before ACK creates no duplicates.
- Provider committing followed by response timeout leads to `UNKNOWN` and query/retry with the same key.
- Reusing an idempotency key with a different payload is rejected.
- DLQ replays never bypass inbox or unique constraints.
- Inbox transaction rollbacks leave no phantom markers.
- Retention does not purge markers before the replay window closes.
- Reconciliation repairs pending states without creating duplicate operations.

## 45. Conclusion

Message brokers can provide durability, producer idempotence, transactions, ACKs/offsets, and redelivery within specific scopes. Those mechanisms are vital, yet **they do not automatically guarantee that every side effect across databases, payment providers, emails, webhooks, and other services executes only once**.

Reliable design starts by mapping transaction boundaries and failure windows. For database consumers, commit inbox markers and business state in the same transaction alongside unique constraints. For producers, use a transactional outbox so event intent commits with business changes. For external providers, keep idempotency keys stable, persist operation states, and reconcile uncertain outcomes. For multi-service workflows, use Sagas, compensation, and reconciliation.

**Design so messages can be delivered and processed repeatedly while preserving correct business outcomes.** That is a practical, testable, operable guarantee—unlike relying on blanket exactly-once promises.
