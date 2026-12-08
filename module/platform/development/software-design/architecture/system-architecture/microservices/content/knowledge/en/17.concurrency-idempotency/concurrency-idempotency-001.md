# Distinguishing Idempotency, Deduplication, and Exactly-Once Processing

> **Topic:** Software Design Architecture System Architecture Microservices  
> **Knowledge Branch:** Concurrency and Idempotency  
> **Goal:** Design systems capable of withstanding retries, redeliveries, timeouts, crashes, and concurrent processing without duplicating business effects; distinguish idempotency, deduplication, at-most-once, at-least-once, and exactly-once according to their actual commitment scope.

## 1. Why Are These Three Concepts Easily Confused?

A customer clicks the pay button. The mobile app sends a request, the payment provider performs the capture, but the response is lost due to a timeout. The mobile app retries. In parallel, the `PaymentCaptured` message is delivered twice by the broker to the consumer that creates the shipment order. A worker processes successfully but crashes before acknowledging the message. These phenomena are not rare in distributed systems.

Without the right mechanisms, the system can:

- Charge the customer twice because each retry turns into a new capture command.
- Create two shipments because the same event is redelivered.
- Send three confirmation emails because there are multiple consumer attempts.
- Write a payment record twice to the sub-ledger.
- Create a new order when the user clicks the submit button again.
- Update inventory quantity incorrectly when two workers execute concurrently.
- Return a "failed" result to the client even though the actual operation succeeded.
- Drop a task because the consumer acknowledged the message too early.

The three concepts are typically used to solve different parts of the problem:

1. **Idempotency:** repeating the same logical operation does not change the final result again beyond the first time, within a defined scope.
2. **Deduplication:** recognizing multiple occurrences of the same request, command, event, or message in order to skip or merge duplicates.
3. **Exactly-once:** committing that an action or an effect is executed exactly once **within a specific scope and set of assumptions**; one cannot infer from a broker feature's name that the entire system has exactly one business effect.

Key takeaway: **a message can be delivered multiple times while the business effect still occurs only once**, if the consumer has the appropriate mechanism. Conversely, **delivering a message only once** does not guarantee business completion, because the worker can crash before writing data.

### Learning Outcomes

After this lesson, learners can:

- Describe idempotency from mathematical, API, command, and side-effect perspectives.
- Distinguish deduplication via `eventId`, `requestId`, and business keys from an idempotent handler.
- Explain at-most-once, at-least-once, and exactly-once across delivery, processing, and side effects.
- Design REST APIs with `Idempotency-Key`, request fingerprints, in-flight state, and stored results.
- Write deduplicating consumers using unique constraints/inbox, atomic transactions, and proper ack timing.
- Handle races between two identical requests, timeouts, successful commits with lost responses, and retries after data has changed.
- Understand the limits of transactional brokers, producer deduplication, external side effects, and distributed transactions.
- Choose TTLs, key namespaces, consistency levels, observability, and failure-injection tests for each business type.

## 2. Starting with the Question: "Once" Means Once of What?

There is no single concept of "once". In a request spanning multiple layers:

~~~text
User
  |
  | HTTP request — may be resent
  v
API Gateway / BFF
  |
  | command — may be retried
  v
Ordering
  |
  | local database transaction — commit or rollback
  |
  +--> outbox event — relay may republish
           |
           v
      Message Broker
           |
           | delivery attempt — may be redelivered
           v
      Payments Consumer
           |
           | external HTTP call — response may be lost
           v
      Payment Provider
           |
           | capture money — business effect
           v
      Ledger / Settlement
~~~

You must explicitly name the target you want to protect:

- **An API request:** do two submissions of the same order-creation intent create two orders?
- **A command:** is a `ReserveInventory` request executed more than once?
- **An event:** is the same `PaymentCaptured` applied twice by a consumer?
- **A DB transaction:** is a row/ledger entry written twice?
- **An external effect:** is money charged twice, an email sent twice, or a shipment created twice?
- **A response result:** does a client retry receive the same logical result?
- **A workflow:** a saga may have multiple attempts, but how should it lead to one valid final outcome?

When someone says "we support exactly-once", you must ask further: **exactly-once at which layer, by which key, within what time window, across what failures, and backed by what storage?**

### Glossary Table

| Term | Focus | Not Guaranteed Automatically |
| --- | --- | --- |
| Idempotent operation | Repeating the operation does not multiply the effect as defined | Messages are not delivered in duplicate |
| Deduplication | Identifying and filtering duplicates by identity | All different actions are idempotent |
| At-most-once delivery | A message is not redelivered under transport commitments | The message is definitely processed |
| At-least-once delivery | May redeliver to increase the probability of successful processing | Business effect occurs only once |
| Exactly-once processing | An effect is committed exactly once within a defined scope | All external side effects are also once |
| Atomic transaction | Multiple changes commit/rollback together within one transaction boundary | Atomicity across all DBs, brokers, and providers |
| Idempotency key | Identifies one logical intent/request across attempts | Key is always unique if scope/TTL is wrong |
| Event ID | Identifies a specific event across redeliveries | Two different events having the same business outcome |
| Business uniqueness | Business invariant such as one payment intent not creating two captures | No duplicate requests/replies over the network |

## 3. What Is Idempotency?

In simple mathematical terms, a transformation `f` is idempotent when applying it twice to the same object yields the same result as applying it once:

~~~text
f(f(state, operation), operation) = f(state, operation)
~~~

For example, setting a status to `CANCELLED`, if the transition is properly designed and emits no additional side effects when already `CANCELLED`, can be idempotent. For example, incrementing download count by 1 on each processing is not idempotent.

### 3.1. Idempotent vs. Non-Idempotent Examples

| Operation | Property | Notes |
| --- | --- | --- |
| Set profile language = vi | Can be idempotent | Reapplying the same request does not change the final value |
| Add 100 reward points | Usually not idempotent | Repeating adds 200 points if unprotected |
| Create order with stable request ID | Can be made idempotent | Same key must return the same logical order |
| Create order without request identity | Usually not | Retry may create two orders |
| SendWelcomeEmail | Not naturally idempotent | Resending creates additional emails |
| Set reservation status RELEASED | Can be idempotent | Only if no unintended side effects are generated |
| Transfer 500,000 VND | Not naturally idempotent | Must be bound to a unique transfer intent |
| Acknowledge notification read | Can be idempotent | But secondary audit/counters may make the handler non-idempotent |

An operation that looks as simple as setting a status can still be **non-idempotent across the entire handler** if each invocation creates a new event, sends a new email, updates `updatedAt`, and charges a new fee. Idempotency must be defined at the **business effect** level, not merely by comparing a single data column.

### 3.2. Final-State Idempotency vs. Externally Observable Idempotency

Two levels must be distinguished:

- **State idempotency:** stored state after multiple processings matches a single processing.
- **Effect idempotency:** external consequences — charges, emails, waybills, entitlement grants, ledger entries — are also not multiplied.

For example, two requests both setting status `PAID` might keep the DB state identical, but if each request sends a "Payment received" email and emits a new shipment-creation command, the handler is **not idempotent in the business sense**.

### 3.3. API Idempotency Is Stronger Than "PUT Is Idempotent"

HTTP defines certain methods with idempotent semantics, such as `PUT` and `DELETE` regarding the intent of applying the same request. However, a server can still implement them incorrectly, and an idempotent method does not prevent all secondary side effects. Conversely, a `POST` that creates a payment can be designed to be idempotent using a dedicated request key.

You should not rely on the method name to decide whether retrying is safe:

- `GET` must have no significant business side effects, though a request may increment metrics.
- `PUT` creating/updating final state can be idempotent if the contract is right.
- Repeated `DELETE` may return 204 then 404 while the resource remains absent; distinguish response code from final state.
- `POST` is generally not assumed idempotent unless the server has a corresponding mechanism.

### 3.4. Idempotency by the Same Intent

If a client creates two independent money transfers with the same amount and account, those may be **two valid transactions**. The system must not drop the second command just because the payload looks like the first. Idempotency applies to **the same business intent**, not every "similar-looking" request.

For example, a customer intentionally buys two identical tickets in two separate booking sessions: two independent purchase intents must be processed. If you simply use a payload hash as the key, you might mistakenly merge two orders.

## 4. What Is Deduplication?

Deduplication recognizes occurrences considered to be the same logical entity and handles them according to a defined policy.

For example, message `eventId = evt-218` is sent to a consumer three times. The consumer can store processed `eventId`s to skip the second and third times.

~~~text
eventId=evt-218, attempt=1 --> process --> committed
eventId=evt-218, attempt=2 --> already processed --> skip
eventId=evt-218, attempt=3 --> already processed --> skip
~~~

The crucial point is **defining what constitutes the same message/command**. Deduplication cannot rely solely on payload: two different `OrderPlaced` events with the same amount, product, and customer are still two distinct events. Conversely, an event may be serialized differently across retries while still representing the same `eventId`.

### 4.1. Keys Used for Deduplication

| Key | When Used | Common Mistake |
| --- | --- | --- |
| HTTP Idempotency-Key | A client-submitted intent across retries | Reusing the key for a new operation |
| requestId / commandId | A logical command in the application | Generating a new ID on every retry |
| eventId | An emitted event | Consumer skips all events with the same `aggregateId` |
| paymentIntentId | Same payment intent | Confusing with payment attempt ID |
| providerTransactionId | An actual transaction at the provider | Not available before the first creation |
| shipmentRequestId | Same intent to create a shipment | Creating a new one after an ambiguous timeout |
| workflowId + stepId | A specific step in a saga | Using `workflowId` for all different steps |
| consumerName + eventId | Per-consumer independent deduplication | Another consumer gets blocked by mistake |
| aggregateId + version | Deduplicating/updating projection by version | Skipping independent events on the same aggregate |

Choose the key by **ownership boundary** and **unit of side effect**. A stable `eventId` across redeliveries is not necessarily sufficient for deduplication when **two different events** both ask to create a side effect that should only be allowed once.

### 4.2. Time-Window Dedup vs. Durable Dedup

Some brokers provide duplicate filtering within a time window based on message ID or producer sequence. This is useful, but:

- It may not protect retries occurring after that window.
- It may not protect when the client generates a new key.
- It may apply only within a single topic/queue or producer session.
- It does not automatically protect the database or external side effects.
- It may not work if the publisher changes payload identity.

When the business requires strong guarantees, the consumer/domain needs to store deduplication state durably within the business retention scope, rather than relying only on a short TTL cache.

### 4.3. Dedup Does Not Solve All Concurrency

If two requests with **different IDs** both try to reserve the last seat, ID-based deduplication does not help. This is a concurrency and invariant problem: it requires transactions, unique constraints, conditional updates, compare-and-swap, or appropriate locks.

Conversely, two requests with the same ID can arrive **concurrently**. If you only check "does it exist yet?" and then write, both can see it does not exist and run the side effect. Deduplication must have an atomic decision point.

## 5. "Exactly Once" Is a Scoped Contract

In distributed systems, the phrase "processed once" has at least three interpretations:

1. **Exactly-once delivery:** the transport attempts to make the receiver see each message once.
2. **Exactly-once processing within an infrastructure:** processing inputs and outputs belonging to the same transactional scope once in the committed state.
3. **Exactly-once business effect:** effects such as transferring money, writing a ledger entry, creating an order, or granting entitlement appear once per business intent, even if the request/message has multiple attempts.

Point 3 is usually what the business needs, yet it cannot be inferred from point 1 or 2.

### 5.1. At-most-once

~~~text
Broker --> Consumer: deliver
Consumer acknowledges/offset advances early
Consumer crashes before business commit
Result: effect may be lost, broker does not redeliver
~~~

At-most-once limits duplicates, but **does not guarantee completion**. It may suit best-effort telemetry, non-critical events, or cases where the system tolerates data loss; it is not the default for payments and orders.

### 5.2. At-least-once

~~~text
Broker --> Consumer: deliver attempt 1
Consumer COMMIT business change
Consumer crashes before ack
Broker --> Consumer: deliver attempt 2
Consumer must recognize already-applied effect
~~~

At-least-once increases delivery reliability, but can cause duplicates. Combining it with idempotent business handlers and durable deduplication achieves **effect-once within a defined boundary**, provided assumptions about DB transactions, identity, and recovery are met.

### 5.3. Exactly-Once Within Stream Processing

Some stream systems support transactional producers, atomic offset/output commits, or exactly-once processing mechanisms. For example, reading records from stream A and writing to stream B within the same infrastructure transaction mechanism can prevent duplicate outputs upon restart.

However, if the consumer simultaneously:

- Sends email via SMTP.
- Calls a payment provider to capture money.
- Writes to an external database not participating in the transaction.
- Sends a shipment creation request to a carrier.

...then the broker's transaction **does not automatically extend** to these side effects. You need idempotency/external operation keys, outbox/inbox, transactions/compensation, or proper reconciliation.

### 5.4. Do Not Equate "Ack Once" with "Effect Once"

A consumer can process a message, write to the DB, and then ack. If the broker loses the ack, the message is redelivered. Another consumer may process the message concurrently if a lease expires. The system must preserve correctness **regardless of the unknown number of attempts**.

The safety metric is not `attempts == 1`; rather, **the number of permitted business effects equals one per intent**, and all extra attempts return or converge to an equivalent result.

## 6. Request Lifecycle and Failure Windows

Suppose `POST /orders` creates an order, the server saves to the DB, and then returns a response.

| Failure Point | What Has the Server Done? | What Does the Client Know? | Design Needed |
| --- | --- | --- | --- |
| Before request reaches server | No effect | Timeout/network error | Retry with same key |
| After receipt, before commit | May not have committed | Uncertain | Check status/retry with same key |
| After DB commit, before returning response | Order created | Only sees timeout | Read back result by key |
| After successful response | Order created and client sees it | Has confirmation | Retry with same key still returns same order |
| Two requests with same key arrive concurrently | Two attempts compete | Unclear which wins | Unique/atomic claim and result reuse |
| Retry with same key but changed payload | Ambiguous intent | Possible client bug | Reject mismatch explicitly |
| Retry after idempotency TTL | Key data may have expired | System forgot old intent | TTL contract + business uniqueness |
| DB commit then process crashes during broker publish | Event may be missing | Client unaware of downstream | Transactional outbox |
| Downstream committed then consumer crashes before ack | Message redelivered | Broker thinks unfinished | Inbox/idempotent effect |

These "failure windows" appear even when infrastructure is healthy most of the time. In your design, clearly draw the receive–write–emit–ack sequence and ask: **if a crash happens after each step, is there still a record proving the truth?**

## 7. Idempotency for REST APIs: End-to-End Design

An example API contract:

~~~http
POST /v1/orders
Idempotency-Key: 4d5377ec-a881-43d2-a171-4e61fa450712
Content-Type: application/json
Authorization: Bearer <token>

{
  "cartId": "cart-742",
  "shippingAddressId": "addr-51"
}
~~~

The client generates the key once **for one order-creation intent**, keeps the key during retries, and does not generate a new key on every timeout. The server binds the key to the principal/tenant, endpoint/operation, and request fingerprint according to policy.

### 7.1. Idempotency Record States

~~~text
                first request
NONE ----------------------------> PROCESSING
                                     |
                          +----------+----------+
                          |                     |
                       success               terminal error
                          |                     |
                          v                     v
                      COMPLETED               FAILED
                          |
                     same key retry
                          |
                          v
                  return stored result

PROCESSING expired / worker crash:
          RECOVER / INSPECT / RECONCILE
~~~

The `FAILED` state must be defined: is it a validation error before processing starts, a final business error, or an infrastructure error with an unknown outcome? You should not permanently cache every 500 as a fixed result. If the business operation has an ambiguous side effect, the outcome must be looked up/reconciled instead of retrying with a new key.

### 7.2. Scoped Keys, Not Just Random Strings

A safe key can be identified by the tuple:

~~~text
(tenantId, principalId, operationName, idempotencyKey)
~~~

Depending on the use case, the scope can be by merchant account, application client, or resource. Goals:

- Two different customers using the same key string do not collide.
- A key for `CreateOrder` does not accidentally block `RefundPayment`.
- A principal cannot guess a key to read someone else's response.
- Retries of the same intent are recognized even if routed to another server instance.

Authorization must be enforced when looking up records; knowing a key must not be treated as sufficient permission to view data or status.

### 7.3. Request Fingerprint

The server should protect against cases where a client reuses the same key with a different intent:

~~~text
Request A:
  key = X, amount = 500000, currency = VND

Request B:
  key = X, amount = 800000, currency = VND

Response for B: CONFLICT / IDEMPOTENCY_KEY_REUSED
~~~

The fingerprint can hash fields whose semantics affect the outcome after canonicalization. Do not mechanically hash raw JSON if whitespace/field order does not matter and causes false mismatches. Conversely, do not accidentally exclude `amount`, `currency`, `beneficiary`, or `cart version` from the fingerprint.

### 7.4. Responses for Duplicate Requests

A set of design choices:

| Case | Response |
| --- | --- |
| First request succeeds | `201 Created` + `orderId` |
| Retry after completion | `201` or `200` per contract, same `orderId` and logical result |
| Retry while original request is processing | `202 Processing` or `409 In Progress`, with status URL/retry hint |
| Same key, different fingerprint | `409 Conflict` + deterministic error |
| Actual operation created but response lost | Query record and return original result |
| Record unverifiable after crash | `PENDING_RECONCILIATION`, do not create new effect |
| Key expired | Apply documented retention/business protection policy |

There is no single mandatory HTTP status for all systems. What matters is a **consistent contract**, where the client cannot mistake in-progress for failed, and the server does not re-execute the side effect.

### 7.5. Key Retention Time Limits

The TTL of an idempotency record must match:

- The valid client retry window.
- Maximum duration a job/workflow can run.
- Possible callback/provider latency.
- Risk level of the business effect.
- Audit and data storage obligations.

A 24-hour record may suffice for simple APIs, but not for a multi-day refund workflow. Conversely, storing every request payload forever wastes storage and creates data risks. You can retain **business operation identity** and unique invariants longer than the response cache TTL.

Do not claim "once forever" if keys are purged after a deadline and there are no other business constraints.

## 8. Two Concurrent Requests with the Same Key: Check-Then-Write Is Not Enough

### 8.1. Typical Race Condition

~~~text
Request A                         Request B
---------                         ---------
SELECT key=X -> absent           SELECT key=X -> absent
Create payment                   Create payment
INSERT idempotency record        INSERT idempotency record
                                 
=> Two side effects may have occurred before the duplicate is detected
~~~

Using only a local `ConcurrentHashMap` is also insufficient when the service runs multiple instances or restarts, not to mention side effects outside the DB.

### 8.2. Unique Constraint and Atomic Claim

Create a table with a unique key scoped to the intent:

~~~sql
CREATE TABLE idempotency_records (
    tenant_id        VARCHAR(64) NOT NULL,
    operation_name   VARCHAR(80) NOT NULL,
    idempotency_key  VARCHAR(160) NOT NULL,
    request_hash     VARCHAR(128) NOT NULL,
    state            VARCHAR(24) NOT NULL,
    business_ref     VARCHAR(160),
    response_json    JSONB,
    created_at       TIMESTAMPTZ NOT NULL,
    updated_at       TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (tenant_id, operation_name, idempotency_key)
);
~~~

This is an illustrative PostgreSQL-style schema. Field names, indexes, data types, and retention must be adapted. When attempting to insert the same key, only one transaction is allowed to win the unique constraint. The other request does not execute business logic itself; it reads the existing record, validates the hash/owner, and chooses to return the result or report in-progress.

### 8.3. Beware of Stuck PROCESSING

If the server writes `PROCESSING` and crashes before completion, the record could persist indefinitely. The design needs:

- `lease`/`expiresAt` or a recoverable state.
- A recovery worker authorized to reclaim by version.
- Checkpoints for side effects already executed.
- Querying domain/provider state before retrying an ambiguous command.
- An idempotent handler so the new worker can safely resume.
- Alerting and a manual case path if the outcome cannot be verified.

Do not simply delete old `PROCESSING` records and let a new request rerun when an external side effect has an unknown outcome.

## 9. Transactional Idempotency for Create Order

A sound pattern is **writing the idempotency record, business row, and outbox** in the same DB transaction.

~~~text
BEGIN TRANSACTION
  claim stable idempotency key (unique)
  validate request fingerprint
  create order if not already created
  insert OrderCreated into outbox
  mark idempotency operation COMPLETED with orderId
COMMIT
~~~

After commit, even if the process dies before the HTTP response, retrying with the same key reads back the `orderId`. If the transaction rolls back, the claim/business row/outbox all roll back together and the request can be reprocessed according to policy.

### 9.1. Separating Input Validation from Business Execution

Before claiming, you can validate schema/auth. However, once a request proceeds to create a side effect, there must be an atomic boundary or clear recovery path.

Example:

~~~sql
BEGIN;

-- Atomic claim; only one request with the same scope + key proceeds.
INSERT INTO idempotency_records (
    tenant_id, operation_name, idempotency_key,
    request_hash, state, created_at, updated_at
)
VALUES (
    :tenantId, 'CREATE_ORDER', :idempotencyKey,
    :requestHash, 'PROCESSING', now(), now()
)
ON CONFLICT DO NOTHING;

-- If insert did not happen: read existing record and compare fingerprint.
-- Only create the order when the claim succeeded.
INSERT INTO orders(order_id, tenant_id, cart_id, status)
VALUES (:orderId, :tenantId, :cartId, 'ACCEPTED');

INSERT INTO outbox_events(event_id, aggregate_id, event_type, payload)
VALUES (:eventId, :orderId, 'OrderCreated', :eventPayload);

UPDATE idempotency_records
SET state='COMPLETED',
    business_ref=:orderId,
    updated_at=now()
WHERE tenant_id=:tenantId
  AND operation_name='CREATE_ORDER'
  AND idempotency_key=:idempotencyKey;

COMMIT;
~~~

**Note:** this is pseudo-SQL illustrating the steps, not a copy-paste runnable procedure. The application must check the result of the claim `INSERT` and **not execute the next three statements** if the claim did not succeed; transaction isolation, unique keys, permissions, and deadlock retries must also be designed. If domain logic works with another database or external provider, the whole flow cannot be wrapped into a single DB transaction like this example.

### 9.2. Business Uniqueness Independent of Idempotency Key

Even if a client generates two different keys due to a bug, the business may still need a unique invariant:

~~~sql
-- Example: one unique booking request for the same bookingIntentId.
CREATE UNIQUE INDEX uq_booking_intent
ON bookings(tenant_id, booking_intent_id);
~~~

If the use case supports multiple valid bookings from the same cart, you must not use `cartId` as an overly broad unique key. There must be an explicit booking intent concept.

## 10. Message Broker: Redelivery Is Expected Behavior

In at-least-once messaging, a message can be redelivered because:

- A worker dies while processing.
- Visibility timeout/lease expires.
- Consumer rebalance or session disconnect.
- Ack to the broker is lost.
- Producer republishes because it is unsure if the previous attempt succeeded.
- Outbox relay crashes after publishing but before checkpointing.
- Operations deliberately replay or re-drive the DLQ.
- Broker failover and recovery mechanisms.

Do not try to fix this by "forbidding the broker from redelivering" if the broker has no such contract. Consumer systems must tolerate receiving a message more than once.

### 10.1. Proper Message Identity Model

~~~json
{
  "eventId": "evt-901",
  "eventType": "PaymentCaptured",
  "schemaVersion": 2,
  "aggregateId": "pay-173",
  "aggregateVersion": 8,
  "occurredAt": "2026-11-11T09:12:00Z",
  "correlationId": "checkout-742",
  "payload": {
    "paymentId": "pay-173",
    "orderId": "ord-742",
    "amountMinor": 500000,
    "currency": "VND"
  }
}
~~~

`eventId` identifies **one event**, `aggregateId` identifies the entity, and `version` helps handle ordering where appropriate. Do not use only `orderId` as the dedup key: the same order can have `OrderPlaced`, `OrderPaid`, `OrderCancelled`, and many other valid events.

### 10.2. Consumers Must Ack After the Durability Point

~~~text
Receive event
    |
    v
Check duplicate + apply business transaction atomically
    |
    v
Commit durable state
    |
    v
Ack message / commit offset
~~~

If you ack before commit, a crash can lose the effect. If you commit before ack, a crash can cause redelivery, but the consumer can recognize the duplicate. Designs accept repeated attempts to avoid data loss.

## 11. Inbox / Processed-Message Table

A consumer can store the list of processed events under its own namespace.

~~~sql
CREATE TABLE processed_messages (
    consumer_name VARCHAR(120) NOT NULL,
    event_id      VARCHAR(160) NOT NULL,
    processed_at  TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
~~~

Within a single database transaction:

1. Attempt to insert `(consumerName, eventId)` with a unique constraint.
2. If it already exists, treat the message as already processed per policy and do not reapply the side effect.
3. If insert succeeds, execute the business change in the **same transaction**.
4. Commit, then ack the message.

### 11.1. Pseudo-SQL for Consumer Updating Order Projection

~~~sql
BEGIN;

INSERT INTO processed_messages(
    consumer_name, event_id, processed_at
)
VALUES ('order_projection', :eventId, now())
ON CONFLICT DO NOTHING;

-- The application must run the UPDATE only if the new INSERT succeeded.
UPDATE order_projection
SET payment_status = 'CAPTURED',
    payment_version = :newVersion
WHERE order_id = :orderId
  AND payment_version < :newVersion;

COMMIT;
~~~

You must check the `INSERT` row count and enforce proper transition/version checks in the application or in an atomic stored procedure. If you always run `UPDATE` despite an insert conflict, you do not have real deduplication.

### 11.2. Why Must Marker and Effect Be in the Same Transaction?

If you save the marker first, commit, and then process business logic but crash, a redelivered message will be considered "already processed" even though the effect never happened.

If you process business logic first, commit, and only then save the marker, a crash may cause redelivery to apply the effect again.

~~~text
Unsafe:
  COMMIT marker
  crash
  business effect never happened

Unsafe:
  COMMIT effect
  crash
  marker not saved, event reprocessed

Safe within same DB:
  BEGIN
    INSERT marker
    APPLY effect
  COMMIT both
~~~

If the marker and effect reside in two different databases, a local transaction does not protect the whole operation; another mechanism is required (business idempotency, outbox, workflow, reconciliation).

### 11.3. Each Consumer Has Its Own Namespace

Notifications and Search Projection both receive `PaymentCaptured` but need to perform two independent jobs. Do not use a global `processed_messages` table with `unique(eventId)` if that causes the Search consumer to be skipped after Notifications has processed it.

The key should at least identify the **logical consumer**. If replicas belong to the same logical consumer, they share one dedup namespace. If you create a new consumer to rebuild a projection, you must define an intentional replay policy and avoid multiplying side effects.

### 11.4. Recording a Marker Does Not Mean External Success

A consumer sends an email, then saves a processed marker: crashing after sending and before saving the marker causes resending. If it saves the marker before sending: crashing loses the email. This is the **external side effect** problem; the marker and SMTP do not share a transaction.

You can use an outbox of email intents with a unique key per business operation, paired with a notification delivery service that has provider idempotency or delivery status/reconciliation. If the email provider supports neither idempotency nor outcome lookup, it may be impossible to guarantee sending exactly one email under all failures. You must choose a business-acceptable policy for duplicates vs. missing emails and document the limitation.

## 12. Transactional Outbox Prevents Lost Events, Not Duplicates

A producer saves business state and publishes an event directly:

~~~text
1. COMMIT OrderCreated
2. PUBLISH OrderCreated
~~~

If a crash happens between the two steps, the Order exists but the event is never emitted. If it publishes before commit, consumers may receive an event for an Order that does not actually exist.

**Transactional outbox** writes the business change and outbox record in the same transaction:

~~~text
BEGIN
  INSERT order
  INSERT outbox event with stable eventId
COMMIT

Relay:
  read outbox
  publish event
  checkpoint/mark published
~~~

The relay may publish duplicates if the connection drops before writing the checkpoint. That is why outbox is typically paired with inbox/idempotent consumers.

### 12.1. One Stable eventId Across Retries

The relay must not generate a new `eventId` on every attempt to publish the same outbox entry. If the ID changes, consumer deduplication by `eventId` treats them as two different events. Keep event identity and payload semantics stable; `attemptId` can vary for observability.

### 12.2. CDC and Outbox

Some systems use change data capture (CDC) to emit outbox records. CDC can provide progress and ordering along the transaction log, but consumers still need to handle duplicates, restarts, snapshots, retention, and schemas. "Having CDC" is not system-wide exactly-once magic.

### 12.3. Ambiguous Publish Acknowledgement

If the broker has stored the event but the producer times out before receiving the ack, the producer cannot be sure whether the publish succeeded. It can retry with a stable event/message ID. Some brokers support producer deduplication within a limited scope; consumers must still guard against duplicates if failures exceed those assumptions.

## 13. At-Least-Once + Idempotent Effect: A Pragmatic Proof

Goal: a consumer writes an entitlement-granting effect from `PaymentCaptured` exactly once.

Assumptions:

1. `eventId` is stable across redeliveries.
2. The consumer uses a single DB transaction for the marker and entitlement update.
3. Unique constraint on `(consumerName, eventId)` and/or unique business entitlement intent.
4. The consumer acks after commit.
5. The infrastructure keeps redelivering until acked within defined retention/retry limits.
6. There are no out-of-transaction side effects without separate idempotency.

When the message is received the first time, the transaction commits marker + entitlement. If the worker crashes before commit, both marker and effect roll back; redelivery can process it. If it crashes after commit and before ack, redelivery sees the marker exists and skips; the effect is not duplicated.

**Thus, the number of committed effects is at most one** per unique key. To say "exactly one", the message must also not be lost permanently, and the consumer must be able to recover and eventually process successfully. At-least-once does not guarantee liveness on its own if messages go to an unhandled DLQ, data is permanently invalid, or operations are canceled by policy.

### 13.1. One Effect Is Not One Attempt

~~~text
attempt 1: message received -> transaction committed -> crash before ack
attempt 2: redelivered -> duplicate detected -> ack

delivery attempts = 2
business effect commits = 1
~~~

This is usually the practical goal, rather than trying to force `attempts = 1`.

### 13.2. Retention Windows Affect the Proof

If processed markers expire after 7 days but events are replayed after 30 days, the consumer may reapply the effect. For longer guarantees, retain identity/invariants longer, reprocess onto an isolated read model, or rely on durable unique business constraints.

## 14. Do Not Use Deduplication to Mask Ordering Bugs

Two different events for the same aggregate:

~~~text
OrderPaid      version=5, eventId=e5
OrderCancelled version=6, eventId=e6
~~~

The consumer receives `e6` before `e5`. Deduplication by `eventId` **does not handle out-of-order delivery**, because both events are new. If the consumer updates state directly in arrival order, a late `e5` can move the Order from `CANCELLED` back to `PAID`.

Solutions depending on the use case:

- Partition key by `aggregateId` if the broker supports per-partition ordering.
- Aggregate version and conditional updates that accept only newer versions.
- State machine rejecting invalid transitions.
- Buffering or handling missing sequences when all events are needed in order.
- Rebuilding projections from the log in a deterministic order.
- Across different sources, use clear causal semantics rather than blindly relying on timestamps.

**Business ordering and duplicate filtering are two separate problems**, even though they are often combined in a consumer.

### 14.1. Version Does Not Replace eventId

An `aggregateVersion` allows rejecting stale updates; however, if multiple valid events can share a version within one transaction depending on the model, separate ordering/identification must be defined. Do not assume every architecture has a single global version.

### 14.2. Event Time vs. Processing Time

An event occurred at 10:00 but is processed at 10:05; replaying it a month later does not make the event new. Use the appropriate timestamp/sequence for business logic while keeping attempt time for debugging. Do not use clocks from multiple services as an absolute order without a consistent protocol.

## 15. How Do Concurrency, Optimistic Locking, and Idempotency Differ?

**Idempotency** addresses **repeating the same operation**. **Concurrency control** addresses **multiple operations potentially modifying the same state simultaneously**. They overlap but do not replace each other.

### 15.1. Example: Competing for the Last Seat

There is one seat with `available=1`. Two `ReserveSeat` requests A and B have **different idempotency keys**.

~~~text
A reads available=1
B reads available=1
A decrements to 0
B decrements to 0
Both claim success -> overselling
~~~

You can use a conditional update:

~~~sql
UPDATE seats
SET available = available - 1,
    version = version + 1
WHERE seat_id = :seatId
  AND available > 0;
~~~

Only the request that actually updates one row under proper transaction isolation/locking is considered successful. When selling a unique seat by `seatId`, a unique constraint on an active seat reservation/booking can express the invariant even more clearly.

### 15.2. Optimistic Locking

~~~sql
UPDATE inventory
SET quantity = :newQuantity,
    version = version + 1
WHERE sku = :sku
  AND version = :expectedVersion;
~~~

If zero rows are affected, there was a concurrent change. The caller must re-read and decide: retry a safe calculation, return a conflict, or transition the workflow. Do not blindly retry infinitely.

### 15.3. Two Requests Same Key vs. Different Keys

| Case | Primary Tool |
| --- | --- |
| Same user retries an identical POST | Idempotency key + durable result |
| Same event redelivered multiple times | Inbox/dedup marker + idempotent handler |
| Two users compete for one seat | Unique constraint/conditional update/lock |
| Two workers process same job due to lease expiry | Fencing/claim version + idempotency |
| Two different commands modify an order concurrently | Aggregate version + state machine |
| Payment provider callback arrives twice | Stable event/transaction reference + idempotent transition |
| A valid new command after an old command | Business version/intent, do not mistakenly dedup |

### 15.4. Locks Do Not Automatically Create Idempotency

A mutex prevents two requests from running **concurrently**, but once the lock is released, a retry can still execute the side effect again if there is no persisted result or business invariant. Conversely, an idempotency key prevents repeating the same intent, but does not resolve contention between different intents.

## 16. Worker Leases, Fencing, and When "One Job, One Worker" Stops Holding

A queue has a 30-second visibility timeout. Worker A receives a job and takes 40 seconds. After 30 seconds, the lease expires; Worker B also receives the job. For 10 seconds, two workers may be working on it simultaneously.

~~~text
time 0:  Worker A claims job (lease version 10)
time 30: A stalled, lease expires
time 31: Worker B claims job (lease version 11)
time 35: B commits result
time 40: A wakes and tries to commit stale result
~~~

If you only check `job status = RUNNING`, A can overwrite B's result. Use a **fencing token/lease generation** at the storage bearing the side effect:

~~~sql
UPDATE jobs
SET result_ref=:result,
    status='SUCCEEDED'
WHERE job_id=:jobId
  AND lease_generation=:myGeneration
  AND status='RUNNING';
~~~

A with generation 10 cannot commit after B holds generation 11. However, if A has already called an external provider, a DB fencing token **does not automatically prevent external side effects**. External operations still require stable idempotency keys and status reconciliation.

### 16.1. Heartbeats and Lease Renewal

A worker can renew its lease for long jobs, but must avoid two workers both believing they still hold authority. Store version/owner and preconditions on renewal. When a worker loses authority, it should stop cancellable steps; do not assume cancellation will recall an external HTTP request already sent.

### 16.2. Work Queues and Consumer Groups

Competing consumers generally try to assign a job to one worker at a time, but never promise zero overlap or retries. Idempotency is the ultimate correctness mechanism at the point where business effects are written.

## 17. External Side Effects: The Hardest Boundary

### 17.1. Why Can't Everything Be Atomic?

In an internal DB, inserting a marker and updating business state can share a transaction. Between the application's database and a payment gateway, however, you usually cannot merge two commits into one true ACID transaction.

~~~text
Local DB transaction                  External Provider
--------------------                  -----------------
write operation intent
commit local DB
                                     capture money
receive response
write outcome to DB
~~~

If the provider captures successfully and the response is lost, the local DB may remain `PENDING`. Retrying with a new request ID risks creating a new capture. Neither broker nor DB transactions know the provider's effect for sure.

### 17.2. Proper Approach: Stable External Identifiers

If the provider supports an idempotency key, use a fixed key for the same payment intent and preserve it across retries.

~~~text
paymentIntentId = pi-742
providerRequestId = capture-pi-742-v1

attempt 1: POST capture, key=capture-pi-742-v1 --> timeout
attempt 2: GET status by key/reference --> captured
result: record captured; no second capture
~~~

If the provider has a lookup API and a clear contract, look up status before resending the operation. If the provider supports neither idempotency nor reliable outcome lookup, you must acknowledge that **it is impossible to guarantee an exactly-once external effect across all failure modes** using caller code alone. You may have to accept duplicates and build reconciliation/refunds/manual handling.

### 17.3. Distinguishing Authorization, Capture, and Settlement

A payment may be `AUTHORIZED`, then `CAPTURED`, then `SETTLED`. Each step is a separate business action, and partial captures/refunds may exist. Do not use a single key for all actions of a payment if the provider/contract allows multiple valid operations.

For example:

- `captureIntentId`: a specific money capture.
- `refundIntentId`: a specific refund.
- `providerTransactionId`: a side effect already created by the provider.
- `ledgerEntryId`: an internal accounting entry.
- `attemptId`: an HTTP attempt.

Deduplicating solely by `paymentId` can mistakenly drop a valid partial refund. Choose identity according to the effect permitted once.

### 17.4. Email, SMS, and Notifications

A notification can be created once per intent, but delivery to a mailbox is a provider side effect. If sending an email succeeds and the response is lost, resending may produce a duplicate email. You can use a provider message ID/idempotency if supported, store delivery status, and design content to tolerate duplicates. If guaranteeing exactly one email is impossible under the provider, SLO documentation must reflect this limit.

### 17.5. Shipments and Entitlements

- Create shipment: use a merchant shipment request ID, query the provider before retrying after timeout.
- Grant entitlement: `unique(userId, productId, grantIntentId)` per rules and check permissions before creating.
- Refund: stable `refundIntentId`, `UNKNOWN` state must be looked up before recreating.
- Issue invoice: unique document intent, invoice/document numbers per legal and audit rules.

Idempotency is not a substitute for domain validation.

## 18. Recognizing and Handling Unknown Outcomes

An `UNKNOWN` state does not mean `FAILED`.

~~~text
SENT
  |
  +-- provider confirms success --> SUCCEEDED
  |
  +-- provider confirms rejected --> REJECTED
  |
  +-- timeout/no response -------> UNKNOWN
                                     |
                                     v
                              reconcile/lookup
                                     |
                       +-------------+-------------+
                       |                           |
                   confirmed                   still unknown
                       |                           |
                       v                           v
                    finalize                wait/escalate
~~~

When `UNKNOWN`, the system can:

1. Check the idempotency record and current business operation.
2. Query the provider by stable reference.
3. Read webhook inbox, outbox, audit logs, and ledger.
4. Wait an appropriate indexing/settlement interval when the provider cannot look up immediately.
5. Keep the in-progress state and avoid creating a new operation if there is duplicate risk.
6. Open a reconciliation case with an owner/deadline if automation lacks sufficient evidence.

Never return "FAILED, please pay again" just because of an HTTP timeout, when the money may actually have been charged.

## 19. Sagas, Compensation, and Idempotency of Compensation Steps

A saga has steps:

~~~text
ReserveInventory --> CapturePayment --> CreateShipment
          |                 |                 |
     ReleaseInventory   RefundPayment    CancelShipment
~~~

If `CreateShipment` fails, the saga can run `RefundPayment` and `ReleaseInventory`. However, compensation commands themselves can also be retried/redelivered.

### 19.1. Each Compensation Step Needs Its Own Identity

A compensation command should have:

- `sagaId`/`workflowId`.
- `stepId` and compensation intent.
- Stable idempotency key for the same compensation action.
- Expected business state/version.
- Reason and reference to the original operation.
- Status `PENDING`, `SUCCEEDED`, `REJECTED`, `UNKNOWN`.
- Verification evidence if the effect is external to the service.

Do not share the same key between `CapturePayment` and `RefundPayment`: they are two distinct actions. Do not generate a new refund key every time compensation times out.

### 19.2. Compensation Is Not ACID Rollback

`RefundPayment` is a new transaction, not an erasure of the original capture. `ReleaseInventory` may no longer be valid if goods have already shipped. `CancelShipment` can fail after goods are in transit. Exactly-once per command does not make every compensation step succeed.

### 19.3. Idempotency in Long-Running Workflows

If a saga runs for days, event/command identities must be retained long enough. If a workflow engine retries an activity, the activity must tolerate repeated identical inputs/intents. Do not deduce from "the engine runs one workflow instance" that external APIs are called only once.

## 20. Java/Spring: Designing Idempotent Command Handlers

The examples below illustrate structure and invariants, not a complete copy-paste production project. Real usage requires replacing repositories, transaction handling, validation, security, and error types to match your system.

### 20.1. Controller Receiving the Key at the Boundary

~~~java
@RestController
@RequestMapping("/v1/orders")
public class CreateOrderController {
    private final CreateOrderApplicationService service;

    @PostMapping
    public ResponseEntity<OrderResponse> create(
            @RequestHeader("Idempotency-Key") String key,
            @Valid @RequestBody CreateOrderRequest request,
            Authentication authentication) {

        String tenantId = getAuthorizedTenant(authentication);
        CreateOrderResult result =
            service.create(tenantId, key, request);

        return ResponseEntity
            .status(result.isNew() ? 201 : 200)
            .body(result.toResponse());
    }
}
~~~

In practice, you must bound key length/format, validate tenant resource ownership, prevent cross-principal replay, and map errors clearly. Never trust a client-supplied `tenantId` unless authenticated.

### 20.2. Application Service with Transactional Claim

~~~java
@Service
public class CreateOrderApplicationService {
    private final IdempotencyRepository idempotency;
    private final OrderRepository orders;
    private final OutboxRepository outbox;

    @Transactional
    public CreateOrderResult create(
            String tenantId,
            String key,
            CreateOrderRequest request) {

        String hash = canonicalRequestHash(request);

        ClaimResult claim =
            idempotency.tryClaim(tenantId, "CREATE_ORDER", key, hash);

        if (claim.isExisting()) {
            claim.verifySameFingerprint(hash);
            return claim.toStoredOrInProgressResult();
        }

        Order order = Order.create(
            tenantId, request.cartId(), request.shippingAddressId());
        orders.save(order);

        outbox.save(OrderCreated.from(order));

        idempotency.markCompleted(
            tenantId, "CREATE_ORDER", key, order.id());

        return CreateOrderResult.newOrder(order.id());
    }
}
~~~

`tryClaim` must actually use an atomic DB constraint, not an unlocked check-then-insert. If a duplicate request arrives while the transaction has not yet committed, you must define block/wait/conflict behavior per DB isolation. If the service calls an external provider, this example does not guarantee effects outside the DB; split out workflow/outbox and provider idempotency instead.

### 20.3. Consumer with Inbox in the Same Transaction

~~~java
@Service
public class PaymentCapturedHandler {
    private final ProcessedMessageRepository inbox;
    private final OrderRepository orders;
    private final OutboxRepository outbox;

    @Transactional
    public void handle(PaymentCaptured event) {
        boolean claimed = inbox.tryInsert(
            "ordering.payment_projection", event.eventId());

        if (!claimed) {
            return; // Already processed; broker can ack after commit.
        }

        Order order = orders.getForUpdate(event.orderId());
        order.applyPaymentCaptured(
            event.paymentId(), event.amount(), event.version());

        orders.save(order);
        outbox.save(OrderPaymentUpdated.from(order, event));
    }
}
~~~

The consumer framework must ack **only after the transaction succeeds**. If `handle()` throws, both the marker and domain update roll back, and the message can be redelivered. `applyPaymentCaptured` should still validate business transitions, payment identity, and amount; the inbox only deduplicates the same `eventId`, and does not protect against duplicate business effects from different events.

### 20.4. Preventing Duplicate Updates with SQL Conditional Update

~~~sql
UPDATE orders
SET payment_state='CAPTURED',
    payment_version=:incomingVersion
WHERE order_id=:orderId
  AND payment_version < :incomingVersion
  AND payment_state IN ('PENDING', 'AUTHORIZED');
~~~

This is an example of version-based projection handling. Depending on the state machine, late events may need to be recorded for audit and reconciliation instead of being discarded silently. If a payment allows partial captures, a simple `payment_state` column may not be enough.

### 20.5. Do Not Confuse Spring @Transactional with External Exactly-Once

`@Transactional` manages transactions for the configured resource. It does not automatically make an HTTP call to a provider, a Kafka publish, and a database commit into one atomic transaction. You must identify which transaction managers/participants are actually coordinated and their failover limits.

## 21. Choosing Where to Apply Idempotency

A multi-layered request may require multiple points of protection:

| Layer | Identity | Protection |
| --- | --- | --- |
| Client | Idempotency-Key per business intent | Retries do not turn into new tasks |
| API/BFF | Principal + operation + key + fingerprint | Same request does not run handler twice |
| Domain command | Business operation ID / unique constraint | Two different keys do not break invariants |
| Database | Transaction, unique index, CAS/version | Atomic state and concurrency |
| Outbox relay | Stable event ID | Publish retries do not turn logical event into new event |
| Broker | Message ID/producer sequence where supported | Reduce transport duplicates within supported scope |
| Consumer inbox | Consumer namespace + eventId | Redelivery does not reapply the same event |
| External provider | Provider idempotency key/reference | Retry does not create new external side effect |
| Reconciliation | Business operation + provider evidence | Recover `UNKNOWN` outcomes |
| Operational repair | Case/action ID + approval + version | Operator retry does not fix twice |

Not every use case needs all ten layers. Choose based on risk, but never place all trust in one layer that cannot observe side effects in another layer.

### 21.1. Two Keys That Look Similar but Have Different Scopes

- **Request idempotency key** ensures the same logical request is recognized.
- **Event dedup key** ensures the same event is processed once per consumer.
- **Business unique key** enforces invariants such as one entitlement grant per purchase.
- **External provider request key** ensures the same external operation is not duplicated.

These keys can be linked via `correlationId`, but do not use one key for all concepts if their lifecycles and semantics differ.

## 22. Error Handling: Do Not Blindly Cache Errors

### 22.1. Errors Before Execution

Validation failure `400` or unauthorized `403` occurs before side effects; policy may choose not to store them as idempotent terminal results, or to store them briefly per contract. Importantly, the client must know whether fixing the request requires a new key.

### 22.2. Business Rejection

A valid command rejected due to out-of-stock can be a terminal outcome of the intent. If retried with the same key, return an equivalent logical rejection; do not automatically flip to accepted just because stock increased, unless the contract defines that the intent can be re-evaluated.

### 22.3. Infrastructure Failure Before Commit

If you are certain the transaction rolled back and no external effect occurred, retries with the same key can be allowed within a retry budget.

### 22.4. Unknown Outcome

When a side effect may have occurred, do not attach a final `FAILED` status without evidence. Store `PENDING`/`UNKNOWN` and query status or reconcile.

### 22.5. Status Codes for Duplicate Requests

- `200`/`201` with the same resource/result for completed.
- `202` + status URL for accepted but not yet completed.
- `409` for conflicting payload or duplicate in progress per contract.
- `429` for rate limit exceeded, with `Retry-After` when appropriate.
- `503` for temporarily unavailable with a clear retry policy.

No status code defines idempotency on its own. The contract must state **when the client keeps the old key, when it creates a new key, and where to read status**.

## 23. Key Expiration, Cleanup, and Historical Replay

### 23.1. Trade-Off Between Storage and Guarantees

Keeping idempotency records, processed events, and outbox rows forever puts pressure on storage/indexes. Purging too early opens the door to duplicates after retries or replays. You can tier them:

- Response cache for short-term API retries.
- Business intent table retained across the transaction lifecycle.
- Processed event markers retained per retention/replay policy.
- Ledger/entitlement uniqueness kept per business obligations.
- Event log stored per retention/compaction and rebuild needs.
- Audit records per security/compliance regulations.

### 23.2. Key Expired While Business Record Still Exists

If the API record TTL expires, the business resource may still be located via client intent ID or merchant reference. Without unique/business lookup, retries after TTL may create new effects. The contract must clearly state this limit.

### 23.3. Replaying Consumers Months Later

If replaying to rebuild a search index, create a dedicated consumer group/namespace and write to the new index. Do not let a replay concurrently execute `RefundPayment`/`SendEmail`. Projections can be rebuilt from an event log with sufficient history, but business side effects need different handling.

### 23.4. When Retention Is Insufficient

Do not claim "we can replay from the beginning" if old logs were deleted or compacted. You need snapshots/backfills from the source of truth and a reconciliation process for gaps.

## 24. Observability: Knowing Where Duplicates Occur and Whether They Cause Duplicate Effects

Key metrics:

- API idempotency claim success, duplicate hit, conflict fingerprint.
- In-flight key age, stuck `PROCESSING` count, recovery outcome.
- Inbox dedup hit rate per consumer.
- Number of delivery attempts per event, ack failures, redelivery rate.
- Outbox backlog age, repeated publish count.
- Provider unknown-outcome rate, status lookup/reconciliation rate.
- Business duplicate-effect incidents: duplicate charge/shipment/entitlement.
- Unique constraint conflict rate; concurrency retry rate.
- Lease expiry/fencing rejection rate.
- DLQ age, re-drive attempts, replay side-effect prevention.
- Rate of requests that succeeded while the client timed out.
- Time from unknown outcome to verified status.

**A high dedup hit rate is not necessarily an incident:** an at-least-once broker legitimately produces duplicates during crashes/rebalances. However, spikes can indicate consumer timeouts, ack problems, or publisher retry storms. Evaluate alongside error, latency, and throughput metrics.

### 24.1. Logs and Tracing

~~~text
trace checkout-742
  requestId = req-12
  idempotencyKeyHash = ...
  businessIntent = pi-742
  commandId = cmd-515
  eventId = evt-901
  consumer = ordering.payment_projection
  processingAttempt = 2
  outcome = ALREADY_APPLIED
~~~

Do not log raw access tokens, secrets, or sensitive full payloads. Keys may contain client-generated identifying info, so consider hashing/masking. In metrics, do not use `requestId`/`eventId` as labels if it causes excessive cardinality.

### 24.2. Dashboards Should Distinguish

- Transport duplicates: broker redeliveries.
- Domain duplicates prevented: unique/business constraints blocked them.
- Real duplicate effects: actual side effects duplicated.
- Unknown outcomes awaiting reconciliation.
- Stuck processing and retry backlog.
- End-to-end operation SLOs rather than just broker uptime.

A system with 1,000 dedup hits and 0 duplicate charges may be working properly. A system with 0 dedup hits and 3 double charges is severely broken.

## 25. Crash Analysis Table by Commit/Ack Order

| Sequence | Crash Occurs | Unprotected Consequence | Handling |
| --- | --- | --- | --- |
| Ack -> DB commit | After ack, before commit | Effect lost | Ack after commit |
| DB commit -> ack | After commit, before ack | Message redelivered | Idempotent transaction/inbox |
| Marker commit -> effect commit | In between | Effect skipped because marker exists | Marker and effect in same transaction |
| Effect commit -> marker commit | In between | Duplicate effect after retry | Marker and effect in same transaction |
| DB commit -> broker publish | In between | Event not emitted | Transactional outbox |
| Broker publish -> DB mark sent | In between | Event published twice | Stable `eventId` + consumer dedup |
| External charge -> local record | Response lost | Outcome `UNKNOWN`, risk of double charge | Provider key + lookup + reconciliation |
| Operator action -> HTTP response | After effect, before response | Operator clicks again | Action idempotency + status query |
| Job claim -> long work | Lease expires | Two workers concurrently | Fencing/version + effect idempotency |
| Stream output commit -> separate offset commit | In between | Reprocessing and duplicate output | Atomic stream transaction within supported scope |

This table helps pinpoint where **atomicity** is needed and where **duplicate tolerance** is needed. It cannot be fixed simply by increasing timeouts.

## 26. Anti-Patterns and Fixes

| Anti-pattern | Why It Is Wrong | Replace With |
| --- | --- | --- |
| Retry POST with a new key on timeout | Turns same intent into a new operation | Keep stable idempotency key |
| Dedup purely by payload hash | Mistakenly merges two valid intents | Business intent ID/key |
| Check existence then insert outside transaction | Both requests pass check | Unique constraint/atomic claim |
| Save processed marker before business effect | Crash loses the effect | Same DB transaction |
| Ack message before commit | Loses effect without redelivery | Commit then ack |
| Trust broker exactly-once for external API | Does not cover effects outside broker | Provider key/lookup/reconciliation |
| Use new `requestId` for every retry | Dedup fails to recognize same request | Stable ID across attempts |
| One global processed-event table for all consumers | Independent consumers block each other | Namespace by logical consumer |
| Use only `aggregateId` to dedup all events | Drops valid subsequent events | `eventId` + version/business rule |
| Use only local lock | Does not protect across replicas/restarts | Durable unique/transaction/lease |
| Use only mutex without storing outcome | Retry after lock still causes new effect | Idempotency record/business invariant |
| Treat timeout = final failure | Creates new command when effect already occurred | `UNKNOWN` + lookup |
| Cache all 500 errors forever | Transient error blocks operation | Error taxonomy + recovery policy |
| Delete expired `PROCESSING` key and recreate | May multiply external effects | Recovery state + evidence |
| Use same key for capture and refund | Two independent actions merged | Action-specific stable intents |
| Replay production events into live side-effect consumers | Resends emails, re-charges, re-ships | Isolated replay/projection |
| Keep inbox markers shorter than replay horizon | Duplicates after expiration | Retention aligned with business invariant |
| Think Kafka transaction = system-wide ACID | False exactly-once claim | Explicitly state transaction scope |
| Idempotency while ignoring ordering | Old event overwrites new event | Version/state machine |
| Use idempotency instead of optimistic locking | Different keys still race on same resource | CAS/unique/business validation |
| Do not log/trace duplicates | Hard to investigate redelivery | Correlation/eventId/attemptId and metrics |

## 27. Exercise 1: Order Creation API Timeout

**Context:** A user places an order. The app sends `POST /orders` with `Idempotency-Key` `K1`. The order is created and the outbox event is committed, but the HTTP response is lost. The app retries with the same `K1`; at the same time, the user opens the app on another device and clicks "Buy now" with key `K2` but the same `cartId`.

**Questions:**

1. What must the retry result for `K1` be?
2. If `K1` is currently `PROCESSING`, what should the API return?
3. If `K1` is resent with a different `shippingAddressId`, how is it handled?
4. Is `K2` with the same `cartId` always a duplicate? Why or why not?
5. What business intent must be defined to prevent creating two unintended orders?
6. How do you write order, idempotency result, and outbox atomically?
7. If the relay emits `OrderCreated` twice, how does the consumer handle it?
8. If `K1` expires after a few hours, what policy prevents recreating the old order?
9. Name the metrics and trace fields that reveal which creation won.
10. Write a failure-injection test crashing after commit before response.

**One approach:** Retrying `K1` must return the same `orderId`. For `K2`, determine whether the two actions are the same purchase intent or two valid intents; do not blindly deduplicate by `cartId`. A unique business intent can supplement the API key. Order/outbox/idempotency record commit in the same transaction; the consumer has an inbox and business invariants. If `K1` is in progress, the API returns a clear status without creating a second order.

## 28. Exercise 2: Payment Provider Timeout After Capture

**Context:** Payments calls the provider to capture 500,000 VND with `requestId` `P1`. The provider collects the money, but the response times out. The worker retries using `P2` and the provider creates a second capture. Then callbacks for both captures arrive via the broker, with one callback delivered three times.

**Tasks:**

1. Identify the two different layers of duplicates.
2. Distinguish whether `P1`/`P2` are `attemptId`, `operationId`, or provider idempotency key.
3. Design `paymentIntentId`, `captureIntentId`, and `merchantReference`.
4. If the provider supports an idempotency key, what is the retry rule?
5. If the provider does not support idempotency but has a lookup API, what should be done?
6. If the provider has no reliable lookup and the outcome is `UNKNOWN`, what policy is needed?
7. Which field should the consumer deduplicate by when receiving the same callback three times?
8. Since two real captures occurred, does callback deduplication resolve the double charge?
9. How should provider settlement and ledger be reconciled?
10. Which situations require a refund/adjustment and approval?

**One approach:** Deduplicating the same callback only eliminates redelivery; it cannot erase two real capture effects. You must prevent creating `P2` as a new external intent while `P1`'s outcome is unknown. Once a double charge has occurred, verify and adjust per business/legal rules. Manual steps require evidence/audit; do not merely alter payment status to look "correct".

## 29. Exercise 3: Consumer Crash and Competing Retries

**Context:** A consumer grants a certificate after `CourseCompleted`. Event `E1` is delivered to Worker A; A writes the entitlement successfully but crashes before ack. The broker delivers `E1` to B; at the same time event `E2` for the same user/course arrives from a different business step.

**Questions:**

1. In what order must the inbox marker and entitlement be committed?
2. How must `E1` redelivery be handled?
3. Is `E2` always a duplicate?
4. If a user can earn a certificate multiple times per course edition, what is the business key?
5. If A and B process concurrently due to lease expiration, how does fencing help?
6. If PDF generation in object storage succeeds but the DB commit fails, what idempotency is needed?
7. If the system replays `E1` to rebuild a projection, how do you avoid re-granting a real certificate?
8. If the processed marker expires before replay, what is the consequence?
9. At which points should crashes be tested?
10. How do you measure the business duplicate-effect rate instead of just redelivery count?

**Hints:** Use `(consumerName, eventId)` to prevent `E1` redelivery, combined with a unique entitlement intent to enforce business rules for `E2`. PDF certificates need deterministic object keys or generation IDs, durable job state, and reconciliation if storage/DB are not atomic. Projection replays must be isolated from external side effects.

## 30. Exercise 4: Two Different Transactions Competing for a Resource

**Context:** A hotel room has one booking slot left. Two guests send two `CreateBooking` requests with different keys and different identities, both reading status `AVAILABLE` simultaneously.

**Tasks:**

1. Why does request idempotency not prevent double booking?
2. On which resource do you need a unique/conditional update or lock?
3. If one guest sends a retry with the same key after a timeout, how do you know which booking was created?
4. If a booking holder times out and the lease expires, what fencing is needed?
5. If the hotel provider confirmation loses its response, may you call create booking with a new reference?
6. If the system returns `409 CONFLICT` to the second guest, is this an idempotency-key conflict?
7. Design a state machine for `PENDING`, `CONFIRMED`, `EXPIRED`, and `UNKNOWN`.
8. Define SLOs based on verified bookings and oversell rate.

**Hints:** Concurrency control protects scarcity; idempotency protects retries of the same intent. Both problems must be addressed simultaneously; do not substitute one mechanism for the other.

## 31. Sample ADR: Idempotency for Payments and Consumers

~~~markdown
# ADR: Stable Idempotency for Payment Capture and Order Projection

## Context
Mobile retries after timeouts. Payments calls an external provider;
the provider has asynchronous callbacks and the broker supports at-least-once.
Order Projection consumes PaymentCaptured and may experience redeliveries.

## Decision
- Each payment intent has a stable capture intent ID.
- The provider idempotency key is reused across all retries of the same capture.
- In UNKNOWN outcome, query provider/status before creating a new action.
- Payments maintains a state machine and business unique constraints.
- Domain data + outbox commit in the same local transaction.
- EventId is stable for the same outbox event across publish retries.
- Order Projection stores (consumerName, eventId) with the effect in a DB transaction.
- Ack broker after DB commit; duplicate delivery is treated as normal.
- Aggregate version and state machine protect ordering.
- Projection replays run in an isolated namespace without sending external effects.
- Reconciliation cases have owners for unknown/duplicate external captures.

## Non-Commitments
- Do not claim exactly-once HTTP attempts.
- Do not claim broker transactions protect provider capture.
- Do not promise all external side effects are exactly-once when the provider
  does not support idempotency/lookup.

## Options Considered
A. Do not retry requests and accept lost operations.
B. Broker dedup as the sole protection mechanism.
C. API idempotency + domain uniqueness + outbox/inbox + provider key.
D. Distributed transactions across broker/DB/provider.

## Consequences
- Additional key/marker tables, retention, and recovery jobs.
- Cost of provider lookups and UNKNOWN handling.
- Need separate metrics for duplicate attempts and duplicate effects.
- Must test crashes after commit before response/ack.

## Validation
- Retrying with the same key returns the same payment result.
- Same key with different fingerprint is rejected.
- Duplicate events do not create two Order projection effects.
- Two real captures from the provider are detected, not masked.
- Consumer crashes/redeliveries and operator re-drives are all safe.

## Review Triggers
- Provider changes its idempotency/lookup contract.
- Business supports new partial captures/refunds.
- Replay horizon or retention changes.
~~~

## 32. Production Implementation Checklist

**Business Definition**

- [ ] Know whether "once" refers to request, message, DB commit, or side effect.
- [ ] Identify business intent for every task with duplicate risk.
- [ ] Distinguish retry of the same intent from a valid new operation.
- [ ] Have domain/DB invariants for the case of different keys.
- [ ] Explicitly state the limits of any exactly-once claim by transaction scope.

**API and Idempotency**

- [ ] Have `Idempotency-Key` or a stable ID across retries for protected commands.
- [ ] Keys are scoped by principal/tenant/operation and owner-authenticated.
- [ ] Have fingerprint checks for same key with different request semantics.
- [ ] Key claim is atomic, with no check-then-insert race.
- [ ] Committed results can be retrieved after a response timeout.
- [ ] Have `PROCESSING`/`UNKNOWN` states and a recovery policy.
- [ ] Have TTL/retention sufficient for the retry horizon and business lifecycle.
- [ ] Have a clear contract for 200/201/202/409/503 and terminal errors.

**Messaging and Transactions**

- [ ] Producer has a stable `eventId` and outbox mechanism when needed.
- [ ] Consumer stores dedup markers under a logical consumer namespace.
- [ ] Marker and DB effect commit atomically in one transaction.
- [ ] Ack/offset commits after the durable business state point.
- [ ] Tolerates redelivery, rebalance, publish retry, and DLQ re-drive.
- [ ] Has a way to handle out-of-order events via versions/state machines.
- [ ] Inbox retention matches replay horizon and business uniqueness.
- [ ] Replays do not trigger unintended real external side effects.

**Concurrent Operations**

- [ ] Two concurrent requests with the same key do not create double effects.
- [ ] Two different intents competing for a resource use proper constraints/locks/CAS.
- [ ] Worker leases have owner/version/fencing when needed.
- [ ] Do not rely solely on in-memory mutexes for multi-replica services.
- [ ] Retries do not revive old states or overwrite newer versions.

**External Providers**

- [ ] External operations have a stable reference/idempotency key.
- [ ] Timeouts are not treated as `FAILED` when the outcome may have succeeded.
- [ ] Have lookup/reconciliation for `UNKNOWN` states.
- [ ] Have a way to detect real duplicate external effects.
- [ ] Have manual escalation if verification cannot be done safely.
- [ ] Have audits and approvals for money/entitlement/goods adjustments.

**Operations and Testing**

- [ ] Metrics distinguish duplicate messages from duplicate business effects.
- [ ] Tracing links operation ID, event ID, attempt ID, and correlation ID.
- [ ] Test crashes before/after commit, before/after publish, before/after ack.
- [ ] Test same-key race, mismatch fingerprint, key expiry, and replay.
- [ ] Test provider success + lost response, late callbacks, and double charges.
- [ ] Have runbooks for stuck `PROCESSING`, dedup conflicts, and `UNKNOWN` outcomes.
- [ ] Dashboards/SLOs prioritize correct business effects, not just transport success.

## 33. Summary

**Idempotency** is a property of an operation and the effects it produces when repeated. **Deduplication** is the mechanism for recognizing duplicates so the same identity is not processed again. **Exactly-once** is a commitment that an effect is committed exactly once **within a defined scope**, not an automatic guarantee across all components just because a broker offers a special delivery mode.

In practice, reliable systems typically **accept that messages/requests can repeat**, and protect effects across multiple boundaries:

- Clients and APIs use a stable idempotency key for the same business intent.
- Databases use unique constraints, transactions, and state machines to enforce invariants.
- Producers use outboxes and stable event IDs to tolerate publish retries.
- Consumers use inbox/dedup markers together with business effects in one transaction, then ack.
- Worker concurrency uses versions/fencing if leases can overlap.
- External APIs use provider idempotency keys, status lookups, and reconciliation; without these capabilities, limits on exactly-once must be documented.
- Long-running processes and ambiguous errors have recovery paths, alerts, and manual handling with owners.

**Core lesson:** do not try to prove a request "arrives only once". Design so a request can arrive multiple times, yet each **valid business intent** creates only **permitted effects**, and outcomes can always be identified, verified, and recovered.
