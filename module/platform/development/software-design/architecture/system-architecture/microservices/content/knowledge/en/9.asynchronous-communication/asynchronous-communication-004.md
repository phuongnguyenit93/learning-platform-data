# Scope and Limits of Exactly-Once Processing Guarantees

## 1. What Does Exactly-Once Actually Guarantee?

When building asynchronous communication systems, development teams often use message brokers such as Kafka, RabbitMQ, or managed queue services to pass events between microservices. One problem arises immediately: what happens if the same message is redelivered, a consumer crashes, a producer misses an acknowledgment, or an external call times out?

The terms **at-most-once**, **at-least-once**, and **exactly-once** describe delivery and processing characteristics, yet their concrete meaning always depends on the **scope, transaction boundary, and type of effect** being guaranteed.

The most important point: **Exactly-once processing within one platform does not mean the entire business workflow across multiple platforms executes only once.** Kafka can provide transactional guarantees for flows that read from Kafka, process, and write back to Kafka. That does not automatically make PostgreSQL, an email system, or an external payment gateway participate in the same transaction.

For example, Order Service emits `OrderPaid`. Invoice Service receives the event, creates an invoice, and ACKs. If Invoice Service committed the invoice but crashed before ACKing, the broker may redeliver the message. If the logic creates an invoice unconditionally, the system could issue two invoices even though the broker behaved completely according to contract.

Another example: Payment Worker calls a payment gateway; the provider charges the card, but the response is lost. The worker times out and resends the request with a different transaction ID, creating a risk of double charging. Turning on exactly-once in the message broker cannot solve this case on its own.

Therefore, the architectural question to answer is not "does the technology have exactly-once?" but rather:

1. Exactly-once with respect to **message delivery**, **state update**, or **business side effect**?
2. Which components truly participate in **the same transaction**?
3. After a crash or timeout, can we tell what committed and what did not?
4. If code runs again, is the business effect guaranteed not to be duplicated?
5. If the outcome is uncertain, who is responsible for **reconciliation and settling the final state**?

This article clarifies guarantees in asynchronous communication, boundaries across brokers/databases/external APIs, and how to use idempotency, transactions, outbox, inbox, and reconciliation.

## 2. Three Types of Delivery Semantics

### 2.1. At-Most-Once: Up to One Delivery, May Lose Messages

The at-most-once model prioritizes limiting message redeliveries. Under failure conditions, messages can be lost.

~~~text
Broker delivers message M
Consumer ACKs M before writing DB
Consumer crashes
DB has no changes
Broker considers M processed
~~~

Consequence: the business effect never occurred, yet the system may not redeliver the message. This model can suit non-critical telemetry where fresh samples keep arriving, but poses severe risks for payments, orders, or accounting.

Do not interpret at-most-once as "every message is definitely processed once"; it may be processed **zero times**.

### 2.2. At-Least-Once: Tries Not to Lose, Accepts Duplicate Deliveries

The at-least-once model allows the broker to redeliver when no processing acknowledgment is received within the broker's contract.

~~~text
Broker delivers M
Consumer writes database and COMMITs
Consumer crashes before ACK
Broker redelivers M
Consumer runs logic again
~~~

Advantage: reduces risk of losing work after transient errors. Disadvantage: **duplicate delivery** and potential **duplicate side effects**. An `OrderConfirmed` event delivered twice must not automatically cause two payments or two invoices when business rules allow only one.

In practice, **at-least-once + idempotent consumer** is a more common and verifiable strategy than claiming end-to-end exactly-once without clear boundaries.

At-least-once is also a conditional commitment: persistence, replication, retention, TTL, maximum redeliveries, and DLQ/drop policies all affect message retention. You cannot promise infinite delivery regardless of deleted data or total infrastructure loss.

### 2.3. Exactly-Once: Single Committed Effect Within a Defined Scope

Exactly-once processing semantics generally aim for **one input producing one committed and observable result** within a defined system/transaction scope, even if code has to re-run.

This does not necessarily mean:

- The listener method is invoked only once.
- The processing thread never re-runs after a restart.
- Every external API receives a request only once.
- Payments never generate two transactions if business logic lacks deduplication.
- The entire distributed system is a single atomic transaction.

If a system runs code twice but commits the result only once via transactions and idempotency, it can satisfy an **effectively-once business effect** requirement within that data boundary.

### 2.4. Quick Comparison

| Criterion | At-Most-Once | At-Least-Once | Exactly-Once Within Supported Scope |
| --- | --- | --- | --- |
| Can lose messages on error? | Yes | Tries to avoid per broker contract | Prevents losing committed effects within transaction scope |
| Can redeliver messages? | Usually limited | Yes | Code can re-execute |
| External side effects unique automatically? | No | No | Not automatically |
| Needs business idempotency? | Depends on criticality | Usually required | Still required outside transaction boundary |
| Complexity | Lower in some flows | Retries, ACKs, dedup | Transactions, state, config, fencing |
| Suitable for | Droppable signals | Business events needing recovery | Pipelines fitting within the same transactional scope |

There is no single optimal delivery model for every use case. What must be protected are **business invariants and recoverable outcomes**.

## 3. Four Very Different Guarantee Layers

An event can traverse this chain:

~~~mermaid
flowchart LR
    P["Producer"] --> B[("Message Broker")]
    B --> C["Consumer"]
    C --> D[("Business DB")]
    C --> X["External Provider"]
~~~

Distinguish:

**Layer A — Message persisted in broker:** Producer receives an ACK from the broker per acks, replication, and persistence policies. The broker received the message, which does not prove anything the consumer did.

**Layer B — Consumer received or ACKed:** A consumer pulled the message or confirmed with the broker. Does not automatically prove the business transaction committed.

**Layer C — Business state committed:** PostgreSQL or another database recorded the change in a local transaction. That does not guarantee response events were published or external APIs ran.

**Layer D — External side effect occurred:** Email was sent, shipment created, or provider charged the card. Rolling back a local database does not undo provider effects.

Each layer can fail independently. Therefore, accurate specifications must state **what is guaranteed**, **the transaction scope**, and **conditions outside the guarantee**.

## 4. Why One Transaction Does Not Automatically Span Multiple Systems

Suppose a consumer must:

1. Read `PaymentRequested` from the broker.
2. Write a payment intent to the database.
3. Send a request to the payment provider.
4. Update payment status.
5. Emit `PaymentSucceeded`.
6. Commit consumer offset or ACK.

There is no default mechanism turning these steps into one atomic transaction. The database has SQL transactions, the broker has broker transactions, and the provider has its own ledger. An HTTP request to a provider typically does not participate in transactions managed by your application.

Resulting failure modes:

- Database committed, but message publish never ran.
- Broker persisted, but producer ACK was lost.
- Consumer committed SQL, but has not ACKed broker.
- Consumer ACKed broker, but SQL did not commit.
- Provider succeeded, but response was lost.
- Event replayed after dedup cache expired.
- Two consumers processed the same event concurrently.
- Out-of-order events overwrote newer business state.

An exactly-once guarantee in one place does not automatically cross these boundaries.

## 5. Crash Matrix: Where Can It Actually Break?

| Crash Timing | Business DB | ACK/Offset | Risk |
| --- | --- | --- | --- |
| Before receiving message | Unchanged | Unacked | Broker needs to redeliver |
| After receipt, before SQL commit | Uncommitted | Unacked | Code re-runs |
| After SQL commit, before ACK | Changed | Unacked | Message redelivered; side effects may duplicate |
| After ACK, before SQL commit | Uncommitted | Acked | Work lost |
| After publishing event, before marking published | Event may be on broker | Flag unwritten | Duplicate publish |
| After external API succeeds, before saving result | Provider executed | Local state unknown | Retry may duplicate effect |

A responsible design must document safe handling for every relevant failure point. Testing only the happy path is insufficient to prove duplicate protection.

### 5.1. SQL Commit Before ACK Is Necessary but Insufficient

If a consumer commits SQL then ACKs, a crash between the two causes broker redelivery. This reduces the risk of losing messages, yet requires idempotency so redelivery does not create a second effect.

### 5.2. ACK Before SQL Commit Is Dangerous

If ACK succeeds and the database write fails, the message is no longer redelivered under that chain's at-most-once behavior. A critical command can vanish with no recovery path.

## 6. Idempotency: Principle for Protecting Business Effects

**Idempotency** at the business level means re-executing **the same intent** causes no unwanted additional effects.

Examples:

- Setting order status to CONFIRMED can be idempotent if transitions are guarded.
- Incrementing stock quantity by one unit is not idempotent by default.
- Sending an email is not idempotent if sending twice produces two emails.
- Charging a card is not idempotent unless provider and system use deduplication keys/operations.

Idempotency does not appear automatically because a listener receives an `eventId`. It requires **durable state**, an appropriate key, and concurrency handling.

### 6.1. Choose Keys by Business Intent, Not Network Attempt

Different types of IDs:

| ID | Role |
| --- | --- |
| eventId | Identifies a specific event |
| commandId | Identifies a command to execute |
| operationId | Identifies a business task across retries |
| paymentId | Identifies a payment intent/attempt per contract |
| orderId | Identifies the order aggregate |
| traceId | Links logs/traces; not a business dedup key |
| aggregateVersion | Controls changes and ordering |

Do not generate a new UUID per retry when the goal remains the same payment intent. Do not use `traceId` instead of `operationId`, because a later retry can produce a different trace.

### 6.2. Event Dedup and Business Dedup Are Not the Same

A consumer might receive:

~~~text
E100: CreateInvoice(orderId=8421)
E101: CreateInvoice(orderId=8421)
~~~

E100 and E101 have different eventIds but the same business intent. Deduplicating by eventId blocks redeliveries of E100, yet does not block E101. If business rules dictate one official invoice per order, you also need a corresponding **UNIQUE business key**.

Conversely, do not mechanically add `UNIQUE(orderId)` if the product permits adjustment invoices or partial invoices per order. Unique constraints must reflect actual business rules.

### 6.3. Same Key, Different Payload

Suppose two requests share an idempotency key but differ in amount:

~~~text
Key: payment-order-8421
Request A: amount 250000 VND
Request B: amount 900000 VND
~~~

A provider or service must not treat both as the same valid request without checking. Compare payloads or invariant fields per contract and reject conflicts when a key is reused with different content.

### 6.4. Idempotency TTL and Replay

A dedup table retaining eventIds for only 30 minutes will not protect against a replay a week later. TTL must be chosen alongside retry windows, broker retention, backfills, reconciliation history, and long-term invariant protection.

Not every key needs infinite retention, but for critical financial workflows, a business uniqueness constraint on durable data is usually far more reliable than a short-lived cache alone.

## 7. Inbox Pattern and Atomic Updates in One Database

A common way to build an **idempotent consumer** is storing a processed-event marker in the same database transaction as business updates.

PostgreSQL example:

~~~sql
CREATE TABLE processed_messages (
    consumer_name TEXT NOT NULL,
    event_id TEXT NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);

CREATE TABLE invoices (
    invoice_id TEXT PRIMARY KEY,
    order_id TEXT NOT NULL UNIQUE,
    invoice_number TEXT NOT NULL UNIQUE,
    status TEXT NOT NULL
);
~~~

Logic flow:

~~~text
BEGIN TRANSACTION
  INSERT processed_messages(consumer_name, event_id)
  ON CONFLICT DO NOTHING

  If event already processed:
      COMMIT and ACK, create no new effect

  If event is new:
      Validate business transition
      INSERT/UPDATE invoices with UNIQUE constraints
COMMIT TRANSACTION
ACK message
~~~

Key requirements:

1. Inbox marker and business updates share **the same transaction**.
2. `UNIQUE` is enforced by the database, not merely checked in application code.
3. ACK/offset is performed only after an appropriate durable commit.
4. If a crash occurs before commit, the transaction rolls back and redelivery is safe.
5. If a crash occurs after commit before ACK, the marker prevents applying the effect a second time.

### 7.1. Beware of Race Conditions

Two consumers running `SELECT` concurrently and both seeing the event unprocessed can both execute the update. `SELECT` followed by `INSERT` without `UNIQUE` or locking is unsafe.

A `UNIQUE` constraint or atomic insert/upsert inside a transaction selects one winning execution to commit; competing consumers see a conflict or wait per database semantics. If the logic also updates aggregates concurrently, use version checks, locks, or appropriate optimistic concurrency.

### 7.2. Markers Must Have Clear Semantics

If you store a "received" marker and ACK before the business effect succeeds, work can be lost. Distinguish:

- Event received.
- Operation durably recorded.
- State committed.
- External effect unknown.
- Workflow reached terminal outcome.
- Broker ACK/offset committed.

Do not conflate states into a single `processed` flag when downstream steps remain unfinished.

## 8. Transactional Outbox: Not Losing Events Between Database and Broker

A common bug:

~~~text
Order Service:
  UPDATE order status='CONFIRMED'
  COMMIT database
  publish OrderConfirmed event
  -- crash before publish --
~~~

The order was confirmed, yet consumers never learn about it. This is the **dual-write problem** because the database update and broker publish are not in the same local transaction.

**Transactional Outbox** records business state and event publishing intent in the same SQL transaction:

~~~sql
BEGIN;

UPDATE orders
SET status = 'CONFIRMED'
WHERE order_id = '8421';

INSERT INTO outbox (
    event_id, aggregate_id, event_type, payload, created_at
)
VALUES (
    'evt-order-8421-v3',
    '8421',
    'OrderConfirmed',
    '{"orderId":"8421","version":3}',
    now()
);

COMMIT;
~~~

A worker or CDC connector reads the outbox and publishes. If publishing succeeds yet the worker crashes before marking sent, it can resend, so consumers must still be idempotent.

Outbox reduces the risk of **business commit without publishing**, yet does not promise the broker receives every event only once in all scenarios.

### 8.1. How Should an Outbox Be Operated?

A production deployment needs:

- `EventId` stable across retries.
- Claim/lease mechanism or distribution method that avoids unintended duplicate writes.
- Bounded retries/backoff and investigation workflows for persistent failures.
- Monitoring of outbox backlog, pending age, and publish failures.
- Cleanup/retention policies compatible with recovery needs.
- Aggregate versioning when ordering matters.
- Handling for schema evolution, poison messages, and sensitive data.

CDC does not eliminate replay and duplicates. Connectors can restart, re-snapshot, or lag; downstream still needs deduplication and ordering policies.

## 9. What Scope Does Kafka Exactly-Once Processing Cover?

Kafka supports mechanisms aiming for **exactly-once processing semantics** for pipelines staying within Kafka:

- **Idempotent producer** reduces duplicate appends from producer retries under supported conditions.
- **Transactional producer** allows committing or aborting a batch of Kafka writes atomically.
- **Consumer offsets in Kafka transactions** tie read progress to written Kafka outputs.
- **Producer fencing** prevents an old instance from writing under the same transactional identity during supported failovers.
- **Read-committed consumer isolation** lets compliant consumers skip records from aborted transactions in corresponding flows.

In Kafka-to-Kafka processing:

~~~mermaid
flowchart LR
    A[("Topic A")] --> P["Kafka Processor"]
    P --> B[("Topic B")]
    P --> S[("Kafka State Store")]
~~~

A processor can read input, transform, write output, and commit consumed offsets inside a Kafka transaction. After a crash, code may re-run, yet outputs observed by consumers follow configured transactional semantics.

**Decisive limitation:** PostgreSQL SQL transactions or HTTP charge calls **do not automatically become part of a Kafka transaction**. Enabling Kafka Streams exactly-once does not roll back an external API side effect when a Kafka transaction aborts.

### 9.1. Idempotent Producer Is Not Full EOS

An idempotent producer prevents certain duplicate appends caused by producer retries. It does not atomically bundle consumer offsets with outputs, nor does it protect external databases outside Kafka.

### 9.2. Consumer Isolation Matters

When reading transactional outputs, consumers must configure matching isolation, such as `read_committed` to skip aborted records. Systems often combine multiple consumers and frameworks, so verify actual settings, source topics, sink topics, and library versions.

### 9.3. How to Write a Responsible Guarantee Statement

Instead of writing "Kafka guarantees exactly-once for the whole system," write:

"Within this Kafka read-process-write pipeline, input offsets and output records are committed atomically via Kafka transactions under the specified configuration conditions. Side effects on external databases and provider APIs are handled separately through local transactions, idempotency, and reconciliation."

The second statement describes a verifiable boundary.

## 10. Offset Commit and SQL Transaction: Classic Failure Point

A Kafka consumer reading events and updating PostgreSQL has three typical patterns.

### 10.1. Commit Offset Before SQL

~~~text
read event
commit Kafka offset
write PostgreSQL
crash before SQL COMMIT
~~~

Kafka may consider the input processed while the business database recorded nothing. Without another recovery mechanism, business effects can be lost.

### 10.2. Commit SQL Before Offset

~~~text
read event
write PostgreSQL
COMMIT SQL
crash before Kafka offset commit
~~~

The message is read again on restart. If processing is not idempotent, the same event could add funds, create an invoice, or re-apply state transitions.

### 10.3. Commit SQL with Inbox, Then Commit Offset

~~~text
read event
BEGIN SQL
  INSERT inbox marker with UNIQUE(eventId, consumerName)
  apply business update if new event
COMMIT SQL
commit Kafka offset
~~~

After a crash before offset commit, replay sees the marker and skips repeating the SQL effect. **There is no automatic distributed transaction across Kafka and PostgreSQL**; instead, replay becomes safe via idempotency and local transactions.

This is the crucial distinction between **exactly-once delivery** and **effectively-once effect within a data boundary**.

## 11. External Side Effects: The Hardest Case

Effects like payments, sending emails, SMS, creating shipments, or writing to third-party SaaS generally cannot join a local transaction.

~~~text
Consumer receives PaymentRequested
Consumer calls Payment Provider
Provider succeeds
Response lost
Consumer times out
Consumer retries the same operation
~~~

If retried with a new `paymentId`, double charging is possible. If neither retried nor reconciled, the system may hang in an unknown state.

Coordinate with:

1. **Stable business operation ID** durably persisted before calling.
2. **Provider-side idempotency key** if supported.
3. **Persisted request parameters** so amount/currency never change when retrying the same key.
4. **Explicit state machine** covering `PENDING`, `SUCCEEDED`, `FAILED`, `UNKNOWN`.
5. **Status lookup API or authenticated callbacks** from the provider.
6. **Reconciliation job** for unknown operations or lost callbacks.
7. **Audits and alerts** for prolonged pending states.

If a provider supports neither idempotency nor reliable status lookups, you must **acknowledge the guarantee limit** and adjust the integration contract or apply risk-mitigation processes; broker configuration cannot replace it.

### 11.1. Why Timeout Does Not Mean Payment Failed

When a client receives no response, the provider might not have received it, might still be processing, might have succeeded, or might have declined with a lost response. No single fact can be deduced from a timeout.

A **`PENDING_CONFIRMATION`** state paired with `operationId` enables reconciliation. Never mark `FAILED` solely because of a network read timeout when a charge might already have succeeded.

### 11.2. Emails Are Not Naturally Exactly-Once Either

If an email sends successfully and the consumer crashes before saving local status, a retry can send it again. Some providers support idempotency within a window; others do not. You can reduce duplicates via unique notification keys, tracking, and delivery state, without promising a recipient will only ever see one email when external systems are outside your full control.

## 12. Complete Example: Issuing an Invoice from OrderConfirmed

Assume business rules state an order has only one official invoice.

Order Service emits:

~~~json
{
  "eventId": "evt-order-8421-confirmed-v3",
  "eventType": "OrderConfirmed",
  "aggregateId": "8421",
  "aggregateVersion": 3,
  "occurredAt": "2026-11-11T10:45:00Z",
  "payload": {
    "orderId": "8421",
    "customerId": "C17"
  }
}
~~~

Invoice Service uses its own database:

~~~sql
CREATE TABLE invoices (
    invoice_id TEXT PRIMARY KEY,
    order_id TEXT NOT NULL UNIQUE,
    invoice_number TEXT NOT NULL UNIQUE,
    status TEXT NOT NULL
);

CREATE TABLE inbox (
    consumer_name TEXT NOT NULL,
    event_id TEXT NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);
~~~

Transaction workflow:

1. Consumer receives event.
2. Inserts inbox marker keyed by `consumerName` and `eventId`.
3. If marker already exists, do not create a new invoice.
4. If event is new, validate business conditions and insert invoice.
5. `UNIQUE(orderId)` in this example guards against two distinct events both requesting invoice creation.
6. Commit local SQL transaction.
7. ACK message after commit.

### 12.1. Crash After Commit Before ACK

~~~text
Attempt 1:
  INSERT inbox E100
  INSERT invoice(order=8421)
  COMMIT
  crash before ACK

Attempt 2:
  Broker redelivers E100
  INSERT inbox E100 -> conflict
  Do not create new invoice
  ACK
~~~

The listener method may run twice; the database holds only one effect due to the transaction and unique constraint.

### 12.2. Two Distinct Events for the Same orderId

If E100 and E101 both request issuing an invoice for `orderId` 8421, the inbox sees two new events. **Business `UNIQUE(orderId)`** is the final guard preventing two invoices under our assumed rule.

If the actual domain allows multiple adjustment or partial invoices, the business key must be designed differently; never copy `UNIQUE(orderId)` blindly.

## 13. Java/Spring Boot Example of an Idempotent Consumer

Conceptual logic example, not a complete runnable project:

~~~java
@Service
public class OrderConfirmedHandler {

    private final InboxRepository inbox;
    private final InvoiceRepository invoices;

    public OrderConfirmedHandler(
            InboxRepository inbox,
            InvoiceRepository invoices) {
        this.inbox = inbox;
        this.invoices = invoices;
    }

    @Transactional
    public void handle(OrderConfirmed event) {
        boolean inserted = inbox.tryInsert(
            "invoice-consumer",
            event.eventId());

        if (!inserted) {
            // Event committed earlier: duplicate delivery.
            return;
        }

        invoices.createIfAbsentForOrder(
            event.orderId(),
            event.customerId());
    }
}
~~~

Conditions for this idea to be genuinely safe:

- Inbox and invoice are updated inside **the same transaction**.
- `tryInsert` must be atomic via `UNIQUE` or upsert; not `SELECT` then `INSERT` without locking.
- `createIfAbsentForOrder` enforces a business unique constraint or proper transaction isolation/locking.
- Consumer only ACKs/commits offsets when the transaction succeeds; understand listener framework semantics.
- Crash after `COMMIT` but before ACK yields safe redelivery and no-op.
- Crash before `COMMIT` rolls back both marker and business update.
- If logic calls external APIs, `@Transactional` **does not roll back providers**; manage operation state, idempotency, and reconciliation separately.
- Handle schema validation, out-of-order events, authorization, and secret-free logging.

**The goal is one committed effect, not preventing the listener method from ever running again.**

## 14. Ordering: Exactly-Once Does Not Protect Business Order

Even if each event produces only one effect, results can still be wrong if a consumer applies an older event after a newer one.

~~~text
OrderCreated      version 1
OrderConfirmed    version 2
OrderCancelled    version 3
~~~

If a consumer receives version 3 then version 2, it must not record `CONFIRMED` simply because version 2 is not yet in the inbox. You need:

- Aggregate version or sequence in events.
- Version checks prior to updating.
- Conditional updates or optimistic locking.
- Gap handling and replay when ordering is required.
- State machine preventing invalid transitions.

Partition keys on `aggregateId` can maintain ordering within a specific broker's partition scope, yet do not create global order or prevent reprocessing issues across multiple sources.

### 14.1. Replay Does Not Mean Re-Executing Every Side Effect

When replaying historical events to rebuild a read model, you must not accidentally resend old emails or re-charge payments.

Distinguish:

- **Projection replay:** rebuilding read state from historical events.
- **Command retry:** retrying the same operation under an idempotency contract.
- **New business command:** a genuinely new business intent.

Use controlled replay modes, event versions, stable keys, and matching dedup/retention policies.

## 15. DLQs, Poison Messages, and Ownership Responsibility

A message with an invalid schema or invariant violation can fail endlessly. Infinite retries cause consumer lag and waste resources; ACKing and skipping can lose business operations.

Use:

- Maximum attempts and backoff with jitter.
- Dead-letter queue (DLQ) or quarantine with error reasons.
- Metrics for DLQ backlog, age, retry counts, and consumer lag.
- Runbooks, accountable owners to inspect and safely replay.
- Transitioning workflows into investigation states when critical side effects exist.

**Putting a message into a DLQ does not mean the business action finished.** For `PaymentRequested`, an owner must still reconcile; for low-value telemetry, a skip policy may be acceptable. Classify by real business impact.

## 16. Combining Outbox + Inbox to Protect Both Ends

A common pattern:

~~~mermaid
flowchart LR
    O[("Order DB + Outbox")] --> Pub["Outbox Publisher"]
    Pub --> B[("Broker")]
    B --> C["Invoice Consumer"]
    C --> I[("Inbox + Invoice DB")]
~~~

**Producer:** persists business transaction and outbox record atomically; publisher emits events with possible duplicates.

**Consumer:** receives event, persists inbox marker and business effect in one transaction; ACKs after commit.

Desired outcome: never forget an event after a business commit and never duplicate business effects on redelivery, within defined data/transaction/retention bounds.

Remaining limitations:

- Broker can backlog or be temporarily unavailable.
- Outbox publisher can re-emit.
- Consumer code can run multiple times.
- Event ordering needs separate protection.
- External APIs are outside these transactions.
- Every action requires observability/recovery mechanisms and clear ownership.

This is not a "system-wide distributed transaction," but a **chain of local transactions designed to be safely retryable**.

## 17. Guarantee Levels That Can Be Stated Explicitly in API/Event Contracts

A solid technical contract should state:

**Example 1 — Read model**

"Consumer may receive `OrderChanged` multiple times. For the same `eventId`, the read model update effect is persisted at most once inside the consumer's DB transaction. Events carry `aggregateVersion` so older versions are not applied. The projection may lag behind Order Service."

**Example 2 — Invoices**

"Consumer processes at-least-once. For each specified business key, the invoice database prevents duplicate official records via unique constraints and transactions. If issuing invoices to an external provider, uniqueness additionally depends on the provider API contract."

**Example 3 — Payments**

"Payment intents have a stable `paymentId` and idempotency key reused across retries. After a provider timeout, status remains pending/unknown until lookup or reconciliation yields an outcome. The system does not infer business failure from a network timeout alone."

**Example 4 — Kafka transformation**

"Input offsets and output records are committed under Kafka transactions within the configured pipeline; guarantees do not cover side effects in external systems outside Kafka."

These statements are verifiable with tests and metrics. Unbounded "exactly-once everywhere" claims cannot be seriously verified.

## 18. Testing with Fault Injection

Do not test only the happy path; simulate crashes at points of contention between transactions and ACKs:

| Scenario | What Must Be Verified |
| --- | --- |
| Producer misses ACK though broker persisted | Retry produces no duplicate effect beyond declared bounds |
| Outbox publisher crashes after publish before mark-sent | Consumer blocks duplicates |
| Consumer crashes before DB commit | No partially committed markers/effects |
| Consumer crashes after DB commit before ACK | Redelivery creates no second DB effect |
| Two consumers receive same event concurrently | Unique/lock/transaction prevents race |
| Two events with different IDs, same business key | Business invariant still holds |
| External charge succeeds but response lost | Query/same key; no charge under a new intent |
| Out-of-order event arrives | Version/state guard prevents wrong overwrite |
| Replay after a long time | Does not re-trigger old side effects |
| Dedup key expired | Retention and uniqueness protect or flag risk |
| Message enters DLQ | Exception state and owner exist |
| Restart while workflow pending | Progress resumes from durable state |

For Java/Spring Boot applications, write **integration tests** using real databases or production-like environments, since mock repositories typically cannot reproduce race conditions around `UNIQUE`, isolation, or commit ordering.

### 18.1. Example Test: Crash After Commit

~~~text
Given:
  Event E100 = OrderConfirmed(orderId=8421)
  No invoice exists yet for order 8421

When:
  Consumer processes E100 and COMMITs SQL
  Simulate crash before broker ACK
  Broker redelivers E100

Then:
  Invoice count for order 8421 = 1
  Inbox marker for E100 exists
  Consumer safely ACKs redelivery
  No unintended side effects occur
~~~

Extend tests to cover concurrency and distinct `eventId`s sharing the same business intent.

## 19. Observing and Monitoring Guarantees

Useful operational metrics:

| Metrics | Purpose |
| --- | --- |
| Message redelivery rate | Detect elevated broker or consumer retries |
| Inbox duplicate hit rate | Count of duplicate events blocked |
| Business key conflicts | Detect duplicate business intents across different events |
| Outbox backlog and oldest age | Unpublished events |
| Consumer lag and DLQ backlog | Unfinished messages |
| Retry attempts and retry budget | Load caused by retries |
| Transaction abort / producer fencing | Broker transaction issues if used |
| Reconciliation pending count/age | External tasks with unknown outcomes |
| Duplicate invoice/payment incidents | Actual business discrepancies |
| Out-of-order / version conflict | Events arriving out of sequence |
| Time-to-terminal outcome | Workflow completion latency after acceptance |

A system showing many dedup hits yet **zero duplicate effects** may be protecting itself well against retry storms. Still, investigate root causes of rising redeliveries to avoid wasted resources.

For payments, message broker stats alone are insufficient. Track **transaction outcomes, refunds, chargebacks, reconciliation, and overdue pending operations** against the authoritative source of truth.

## 20. Common Misconceptions

**Misconception 1: "The broker promises exactly-once so no idempotency is needed."**  
False when state or side effects sit outside the transaction boundary.

**Misconception 2: "ACK means the business operation is complete."**  
ACK only reflects confirmation under the broker/consumer contract.

**Misconception 3: "Committing offsets early is fast and safe."**  
Risks losing business effects if crashing before DB commit.

**Misconception 4: "Having an inbox removes the need for business UNIQUE constraints."**  
An inbox deduplicates identical `eventId`s; distinct events can still share the same business intent.

**Misconception 5: "Having business UNIQUE guarantees every transition is valid."**  
Ordering, versioning, and state machines are still needed separately.

**Misconception 6: "Kafka transactions can roll back REST payments."**  
External providers do not participate in Kafka transactions.

**Misconception 7: "Transactional Outbox only ever emits events once."**  
The publisher can resend when ACKs are lost or crashes happen right after publishing.

**Misconception 8: "`@Transactional` protects external APIs."**  
Local SQL transactions do not roll back non-participating external side effects.

**Misconception 9: "A timeout proves the provider never executed."**  
Execution may have succeeded while the response was lost. Use lookup/reconciliation.

**Misconception 10: "One-hour dedup cache TTL works for all cases."**  
Replays days later exceed that TTL. Choose retention to match lifecycle needs.

**Misconception 11: "Exactly-once automatically orders events."**  
Ordering and transition consistency are separate concerns.

**Misconception 12: "Sending to DLQ means resolved."**  
Critical workflows still need final-state ownership or exception handling.

## 21. Pragmatic Design Process

1. Identify the **business effect** to protect: state change, invoice creation, card charge, email send.
2. Identify the **source of truth** and owner: which database, service, provider.
3. Draw the **transaction boundaries**: broker, local DB, external APIs, cache.
4. Pick suitable delivery semantics—not by buzzword.
5. Design **`eventId` + `operationId` + business key** with clear scope.
6. Use inbox and local transactions for idempotent consumer handling.
7. Use outbox when business commits and event emissions must stay coupled.
8. Design provider idempotency and reconciliation for external side effects.
9. Design ordering, aggregate versions, replay, and state transitions.
10. Handle poison messages, DLQs, timeouts, retries, and pending states.
11. Verify with crash/fault-injection tests at every boundary.
12. Write an ADR stating **what is guaranteed and what is not guaranteed**.

Not every use case needs every pattern. Non-critical metrics may tolerate losing a few messages, while payments and invoicing demand strict protection. Complexity should match failure severity.

## 22. ADR Template for Invoice-Creation Event Handling

~~~markdown
# ADR: Preventing Duplicate Invoices on Redelivery

Status: Accepted (example)

## Context
- Order emits OrderConfirmed via broker.
- Broker can redeliver events after failures.
- Each order has only one official invoice per business rules.
- Invoices are stored in a dedicated PostgreSQL database.

## Options
A. ACK before SQL commit.
B. SQL commit then ACK, no idempotency.
C. SQL transaction containing inbox + invoice,
   UNIQUE on business key, ACK after COMMIT.

## Decision
Choose C. Producer uses transactional outbox.

## Guarantees
- Same eventId never creates a second DB effect.
- Distinct events sharing the same business key are blocked by unique guard.
- Crashes before/after SQL commit have safe retry paths.

## Limitations
- No atomic transaction across broker and Invoice DB.
- External providers are not automatically protected.
- Ordering and replay are handled separately.

## Verification
- Integration tests for crashes before/after COMMIT and before ACK.
- Concurrent consumer tests.
- Replay and business key conflict tests.
- Metrics for DLQ, outbox age, dedup hits.
~~~

An ADR should state what is **not** guaranteed so operations teams do not hold mistaken expectations.

## 23. Case-Study Exercises

### Exercise A — Invoice-Creating Consumer

The broker redelivers `OrderConfirmed` multiple times. Invoices are stored in PostgreSQL. Design the inbox table, business unique constraint, transaction boundary, and ACK timing. Explain why distinct `eventId`s with the same `orderId` still require protection.

### Exercise B — Payment Timeout

Payment Consumer calls a provider; the provider charges successfully, yet the response is lost. After restart, the consumer receives the message again. Specify how `operationId` must be preserved, which states are persisted, how lookup/reconciliation works, and what happens if the provider does not support idempotency.

### Exercise C — Kafka Streams

An application reads `OrderEvents`, aggregates revenue, and writes `RevenueAggregates`, both Kafka topics. Explain the scope of Kafka EOS. Then add a PostgreSQL sink and explain why guarantees must be designed at the external database boundary.

### Exercise D — Historical Replay

The team replays 90 days of `OrderConfirmed` to rebuild reports. The old consumer also sent emails. Propose an architecture to replay projections without re-sending old emails; distinguish events, commands, and external effects.

### Exercise E — Race Condition

Two consumers both `SELECT` and see an unprocessed event, then both update data. Explain why checking before inserting is unsafe and how `UNIQUE`/upsert/transactions solve it.

## 24. Self-Check Questions

1. How does at-most-once differ from at-least-once?
2. Why does exactly-once processing not necessarily mean code runs only once?
3. What does a broker ACK to a producer confirm?
4. Does a consumer ACK mean the database committed?
5. If SQL commits before ACK and the consumer crashes, what happens?
6. Which data must share the same transaction as the inbox marker?
7. Why does an event dedup key differ from a business idempotency key?
8. Which parts of a read-process-write pipeline do Kafka transactions protect?
9. Why are external databases/APIs not automatically inside a Kafka transaction?
10. What dual-write problem does Transactional Outbox solve?
11. Why can an outbox publisher still emit duplicate events?
12. After a payment provider timeout, why must you not immediately record `FAILED`?
13. How should dedup retention relate to replay?
14. Does an exactly-once effect prevent out-of-order events?
15. Does a message entering a DLQ mean the workflow ended?
16. What must be tested for crashes after business COMMIT before broker ACK?
17. Which metrics reveal duplicate business effects rather than just duplicate messages?
18. Which boundaries must a credible guarantee statement explicitly name?

## 25. Design Checklist

- [ ] Clearly defined exactly-once with respect to **what**.
- [ ] Documented transaction scopes of broker, DB, and external APIs.
- [ ] Never ACK/commit offsets early before appropriate durable state.
- [ ] Distinct `eventId`, `operationId`, and business key where needed.
- [ ] Idempotent consumer using `UNIQUE`/transactions or equivalent mechanism.
- [ ] Handled concurrency and race conditions.
- [ ] Producer has a strategy to avoid losing events after business commits.
- [ ] External APIs have provider idempotency, status lookup, or reconciliation.
- [ ] State machine, versions, and rules for late/out-of-order events exist.
- [ ] Retention/replay policies and dedup TTLs align.
- [ ] DLQ, alerts, and owners exist for unresolved outcomes.
- [ ] Fault-injection and integration tests cover commit boundaries.
- [ ] Never promise end-to-end exactly-once when guarantees exist only inside the broker.

## 26. Conclusion

**Exactly-once is a scoped guarantee, not magic that erases every duplicate, retry, and crash from a distributed system.** A single committed effect can be achieved within one platform's transactions, yet across brokers, databases, and external APIs, each boundary requires its own protection mechanism.

The pragmatic goal is designing so that **messages can be redelivered and code can re-run, while business invariants remain true**. Achieve that by combining idempotency, data constraints, local transactions, transactional outbox/inbox, ordering guards, provider idempotency, and reconciliation—while explicitly documenting the conditions and limits of every guarantee.

A good system does not claim retries will never be needed; it proves that **retries create no wrong extra effects**, unknown outcomes can be verified, and critical workflows have owners accountable for completion.