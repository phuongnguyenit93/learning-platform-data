# Idempotency Keys for Operations with Side Effects

> **Topic:** Software Design Architecture → System Architecture → Microservices  
> **Knowledge Area:** Concurrency and Idempotency

## 1. Problem: Sending a Request Once, Yet Side Effects Happen Twice

In a microservices architecture, callers and receivers communicate over a network. A request may already have been processed and committed successfully by the server, yet the response is lost due to a dropped connection, client timeout, gateway rerouting, or process restart. The caller only observes **receiving no answer**; it cannot safely deduce that the request was not executed.

For example, a user clicks **Pay**:

```text
Client            API Gateway              PaymentService
  | POST /pay          |                         |
  |------------------->|------------------------>|
  |                    |                         | Create transaction
  |                    |                         | COMMIT succeeds
  |                    |<--------- response -----X  Response lost
  |<---- timeout ------|
  |
  | User clicks retry
  v
POST /pay once more
```

If `PaymentService` treats each request as a new payment intent, the user can be charged twice. Similar risks appear when:

- The user clicks **Place Order** twice because the UI is slow.
- A mobile app automatically retries when switching between Wi-Fi and cellular networks.
- An API Gateway/HTTP client retries a `POST` after a 502, 503, or timeout.
- A consumer redelivers the same message from a broker due to at-least-once delivery.
- A worker restarts after performing a side effect but before ACKing the message.
- A saga resends a command because it did not receive the previous step's result.
- A webhook provider replays the same event because it did not receive an ACK.
- A batch job is restarted after already creating part of the data.

An **idempotency key** is a mechanism that lets repeated calls for **the same business intent** receive a consistent outcome without executing unintended side effects multiple times.

Key point:

> When a caller retries because the result is unknown, the same business intent must be identified by the same key; the service owning the side effect must use that key to decide whether to process, wait, return the prior result, or report a conflict.

An idempotency key cannot replace transaction protection, unique constraints, or business design. It is part of the **request-processing and anti-duplication contract**, not merely a decorative header.

## 2. Defining Idempotency: Repeating Without Creating Extra Side Effects

In mathematics, a function `f` is idempotent when reapplying it does not change the result after the first time: `f(f(x)) = f(x)`. In APIs and distributed systems, the corresponding idea is **re-executing the same request with a stable identity does not duplicate business side effects**, within the published contract.

For example, an intent to "create an order for the cart at confirmation time":

```text
request key = order-intent-8ab2

Attempt 1: create Order ORD-91
Attempt 2: same key -> return ORD-91
Attempt 3: same key -> return ORD-91
```

This does not mean there are no additional logs, traces, or network calls. Idempotency focuses on **defined business outcomes and side effects**, such as the number of new orders created, the amount charged, or how many times a reservation increments.

### 2.1. Distinguishing Three Often-Confused Concepts

| Concept | Question | Example |
| --- | --- | --- |
| Idempotency | Does repeating an **intent** cause extra side effects? | Same key does not create a second payment |
| Deduplication | Is a previously seen message/request recognized? | `eventId` already exists in the inbox |
| Exactly-once effect | Is the business side effect applied exactly once within the defined scope? | Stock is decremented only once even if commands arrive repeatedly |

A broker may have an exactly-once delivery or processing mechanism within a given product, topic, or transaction scope. That **does not automatically guarantee** an email is sent once or a third party charges money once. Side effects outside the broker's transaction still require dedicated mechanisms.

### 2.2. Idempotent Operation vs. Idempotent Delivery

HTTP `GET` is designed as a safe method; `PUT` and `DELETE` are defined as idempotent in their intended effect under HTTP semantics, whereas `POST` is not idempotent by default. However, an implementation can still be wrong: `GET` triggering unwanted transactions, `PUT` incrementing a counter each time, `DELETE` sending unlimited cancellation emails. You must examine **actual behavior**, not just HTTP verbs.

A `POST /payments` can be made idempotent with a key. A `PUT` that inherently has idempotent semantics still needs concurrency control and may need a business key if it calls external systems.

## 3. An Idempotency Key Identifies an Intent, Not an Attempt

Fields to distinguish:

- **Business intent ID:** identifies what the user or workflow actually wants to do, such as a payment intent.
- **Idempotency key:** key shared by attempts executing the same intent to prevent duplicate side effects.
- **Request/attempt ID:** identifies an HTTP request or network attempt; usually new each time.
- **Message ID:** identifies a message published on a broker; not necessarily the same as business intent when a message is re-emitted differently.
- **Correlation ID / trace ID:** links logs and tracing; does not guarantee uniqueness or idempotency by default.
- **Resource ID:** ID of the resulting entity such as an order or payment; may be generated after receiving the intent.

Example:

```text
Business intent    = buy 2 items in cart X
Idempotency key    = 01JCK2A9EXAMPLE
HTTP attempt #1    = req-001
HTTP attempt #2    = req-002
Resulting order ID = ord-8042
```

**Same intent → same key**, even though `requestId` changes across attempts.

**New intent → new key**, even if the payload is identical. A user may intentionally place two orders with the same items and amount. If you use a hash of the entire payload as the sole key without an intent identity, two valid transactions can be wrongly merged.

### 3.1. Who Generates the Key?

It can be generated by the client, BFF, or orchestrating service, depending on the workflow:

- Client generates a sufficiently unpredictable UUID/random value **before the first send**, keeping it unchanged when retrying the same intent.
- For a server-side workflow, the orchestrating service creates a deterministic key such as `orderId + operationType + operationVersion` if each order has only one corresponding intent.
- For broker messages, the consumer can use the command's business key or event ID according to appropriate semantics.
- For third parties, the system sends the **same provider idempotency key** when retrying the same intent per the provider's contract.

The key is not a credential. Do not use the key in place of tokens, access permissions, or resource ownership checks.

### 3.2. Do Not Generate a New Key on Each Retry

Incorrect example:

```java
for (int attempt = 0; attempt < 3; attempt++) {
    String key = UUID.randomUUID().toString(); // WRONG for same intent
    paymentClient.charge(request, key);
}
```

Better example:

```java
String key = intent.idempotencyKey(); // Stable across attempts

for (int attempt = 0; attempt < maxAttempts; attempt++) {
    paymentClient.charge(request, key);
}
```

This code only illustrates the principle. Real retries require deadlines, error classification, backoff, rate limits, and outcome lookup when the result is unclear.

## 4. API Contract of an Idempotency Key

Example endpoint:

```http
POST /payments/authorizations
Authorization: Bearer <access-token>
Idempotency-Key: 01JCK2A9EXAMPLE
Content-Type: application/json
```

```json
{
  "orderId": "ord-8042",
  "amountMinor": 250000,
  "currency": "VND"
}
```

First response upon completion:

```http
HTTP/1.1 201 Created
Location: /payments/pay-1042
Content-Type: application/json
```

```json
{
  "paymentId": "pay-1042",
  "orderId": "ord-8042",
  "status": "AUTHORIZED",
  "amountMinor": 250000,
  "currency": "VND"
}
```

If the caller resends the **same key and same intent**, the server can return the stored result, e.g., the same `paymentId=pay-1042`, instead of creating another authorization.

There is no universal rule forcing every API to return the exact same HTTP response bytes or status code in all cases. The contract must define:

1. When the key does not exist yet, what does the server do?
2. When the key is currently processing, what status does the server return?
3. When the key is completed, does the server return the prior response or a representation of the current state?
4. When the same key is sent with a different payload, what error is returned?
5. Is the key scoped by tenant, account, operation, or resource?
6. How long does the key live? After expiration, are old retries still deduplicated?
7. When the server cannot determine an external provider's outcome, how does the client query status?
8. Is a key allowed to be reused for a new intent? Usually not within the protection window.

An HTTP header like `Idempotency-Key` and a clear error schema can be published. However, server-side state storage—not the mere presence of the header—is what enforces deduplication.

## 5. Three Scenarios to Handle for the Same Key

### 5.1. First Receipt of the Key

```text
Key K does not exist yet
    |
    v
Check auth, scope, validation
    |
    v
Durably record intent K
    |
    v
Execute side effect per policy
    |
    v
Save result and return response
```

For business operations entirely within a single database, the idempotency record and domain write can be handled in the same transaction. For side effects at external providers, a state machine, provider key, and reconciliation are needed; a single local DB transaction cannot guarantee a remote operation occurred exactly once.

### 5.2. Repeated Key While Request Is IN_PROGRESS

Two requests with the same key can arrive **concurrently** before the first finishes:

```text
Request A (K) ----- slow processing ------>
Request B (K) ----------- arrives while A is running
```

Request B must not start a second side effect. Options include:

- Returning `202 Accepted` or an `IN_PROGRESS` state with an operation ID.
- Returning `409 Conflict` or a "same-key request already processing" error per the API contract.
- Waiting for A's result **within a bounded deadline** and returning an equivalent result.
- Returning a URI to query status instead of holding the connection open.

Which option to choose depends on the API. Never block threads indefinitely or start a second charge to "run in parallel faster".

### 5.3. Repeated Key After COMPLETED

Once the result is stored:

```text
Request K attempt 1 -> creates pay-1042
Request K attempt 2 -> returns result linked to pay-1042
Request K attempt 3 -> returns result linked to pay-1042
```

If a new response returns current state instead of the original response, document it clearly. For example, initially payment was `PENDING`, later `AUTHORIZED`; a subsequent call with the same key may return cached `PENDING` or current `AUTHORIZED` depending on the contract. **Most importantly, do not perform a new charge.**

## 6. Same Key, Different Payload: Must Prevent Intent Confusion

A common bug:

```text
POST /payments
key=K, amountMinor=250000

POST /payments
key=K, amountMinor=900000
```

If the service simply looks up `K` and returns the success of the first request, the caller of the second request may mistakenly think 900,000 was processed. If the service executes the second request instead, it breaks idempotency.

You must store a **request fingerprint** or intent-defining attributes to detect improper reuse.

Example record:

```json
{
  "scope": "tenant-42:payment-authorization",
  "idempotencyKey": "K",
  "requestFingerprint": "sha256:example-digest",
  "state": "COMPLETED",
  "resourceId": "pay-1042"
}
```

Upon re-receipt:

- Same scope + key + fingerprint → handle as retry.
- Same scope + key but different fingerprint → report conflict/validation error per contract.
- Different key → may be a new intent, though business rules can still reject duplicate orders/payments.
- Different tenant or different resource scope → do not automatically treat as the same intent.

### 6.1. Fingerprints Should Be Based on Canonicalized Data

Hashing raw JSON bytes can treat two equivalent requests as different due to property order, whitespace, or number formatting. If using fingerprints, define canonicalization clearly:

- Which fields are the **semantic** part of the intent?
- Are `tenantId`, `accountId`, `orderId`, `amount`, `currency`, and `operation type` included?
- Are tracing headers, attempt timestamps, and retry counters excluded?
- For decimals, how are currency units and normalization defined?
- For collections, is ordering significant?
- For schema evolution, do new optional fields alter old fingerprints?

Normalized business fields can be stored instead of just a hash. Do not use a hash as proof of authorization; it only compares intent within a protected scope.

### 6.2. Same Payload Does Not Necessarily Mean Same Intent

Two different orders can have the same SKU list, quantities, amount, and shipping address. Therefore, **a fingerprint does not replace an idempotency key**. It only helps detect mismatches when the same key is reused.

## 7. Key Scope Is Part of the Contract

Not every idempotency key needs to be globally unique across the entire system. A design typically requires a composite identity:

```text
(tenant_id, operation_type, idempotency_key)
```

Or:

```text
(account_id, resource_id, operation_name, idempotency_key)
```

For instance, key `K` in tenant A must not return tenant B's payment result. Nor should a key used for `CreateOrder` accidentally lock `RefundPayment` just because it shares the same string.

Decisions to define:

- Is the key unique per tenant, merchant, user, account, or system-wide?
- Do all operations share a namespace or does each operation have its own?
- Can the same key legitimately apply to multiple child records?
- What is the maximum key length and which characters are allowed?
- Is there protection against intentionally huge keys consuming memory/storage?
- What checks apply before reading/returning old results if a client lacks permission on the resource?

An unclear scope can cause severe bugs: returning another user's response, locking the wrong transaction, or allowing key reuse across tenants. **Authorization must be checked even when returning cached results by key.**

## 8. State Model of an Idempotency Record

A durable design can use a state machine:

```text
ABSENT
  |
  v
IN_PROGRESS
  |
  +------> COMPLETED
  |
  +------> BUSINESS_REJECTED
  |
  +------> OUTCOME_UNKNOWN
               |
               +----> COMPLETED
               +----> BUSINESS_REJECTED
               '---> NEEDS_RECONCILIATION
```

States depend on the system, not a mandatory standard.

| State | Meaning | What Should a Retry With the Same Key Do? |
| --- | --- | --- |
| ABSENT | Intent not seen yet | Can begin processing after validation |
| IN_PROGRESS | A worker is currently executing | Do not run another side effect; wait/return pending |
| COMPLETED | Successful result exists | Return committed result |
| BUSINESS_REJECTED | Deterministic business rejection | Return same result type or status per contract |
| OUTCOME_UNKNOWN | Unknown whether provider processed or not | Query/reconcile, do not create a new intent |
| NEEDS_RECONCILIATION | Needs intervention/reconciliation | Keep record, alert, and expose status |

Do not treat `IN_PROGRESS` as lasting forever if a worker crashes. Leases, heartbeats, timeouts, owner/version, and a recovery process are needed. However, lease expiration **does not mean** the external side effect did not occur.

### 8.1. Retrying Business Errors vs. Infrastructure Errors

A definitively declined payment (card declined) is usually a **business outcome**, not a transient error. Decide whether to store/cache decline results under the key. If the customer changes cards or amounts, that may be a new intent or a new workflow step.

A 503 error before the request is recorded differs from a timeout after the side effect has committed. Classify state based on evidence, not status codes alone.

## 9. Ensuring Atomicity When Multiple Requests Share a Key

A check like:

```text
if (!exists(K)) {
    doSideEffect();
    save(K);
}
```

**Is unsafe under concurrency**. Two workers can both see `K` absent and both execute the side effect before either saves the record.

Timeline:

```text
Worker A: SELECT K -> not found
Worker B: SELECT K -> not found
Worker A: charge()
Worker B: charge()
Worker A: INSERT K
Worker B: INSERT K -> unique conflict
```

A unique constraint at the last step is too late to prevent **two charges**. Idempotency must protect **claiming the intent before executing the side effect**, or place the business change inside the same safe transaction.

### 9.1. Unique Constraint and Atomic Claim

Example table:

```sql
CREATE TABLE idempotency_records (
    tenant_id           VARCHAR(64) NOT NULL,
    operation_type      VARCHAR(64) NOT NULL,
    idempotency_key     VARCHAR(128) NOT NULL,
    request_fingerprint VARCHAR(128) NOT NULL,
    state               VARCHAR(32) NOT NULL,
    resource_id         VARCHAR(128),
    response_code       INTEGER,
    response_body       TEXT,
    owner_token         VARCHAR(128),
    created_at          TIMESTAMP NOT NULL,
    updated_at          TIMESTAMP NOT NULL,
    expires_at          TIMESTAMP,
    PRIMARY KEY (
        tenant_id, operation_type, idempotency_key
    )
);
```

Columns and types are illustrative, not a mandatory schema. The table may need encryption/redaction, retention, and proper sizing.

A worker attempts to insert an `IN_PROGRESS` record with the composite PK. Only one process wins the claim for `K`. Other requests with the same key must read the existing state, compare fingerprints, and respond per the contract.

### 9.2. Single Transaction for Idempotency Record and Domain Change

If the side effect updates the **same database**, it can be handled atomically:

```sql
BEGIN;

-- Claim key K via INSERT with unique constraint.
-- If K already exists, do not run the domain mutation again.
INSERT INTO idempotency_records (
    tenant_id, operation_type, idempotency_key,
    request_fingerprint, state, created_at, updated_at
) VALUES (
    'tenant-42', 'CREATE_ORDER', 'K',
    'fingerprint-v1', 'IN_PROGRESS',
    CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
);

INSERT INTO orders (
    order_id, tenant_id, status
) VALUES (
    'ord-8042', 'tenant-42', 'PENDING'
);

UPDATE idempotency_records
SET state = 'COMPLETED',
    resource_id = 'ord-8042',
    response_code = 201,
    updated_at = CURRENT_TIMESTAMP
WHERE tenant_id = 'tenant-42'
  AND operation_type = 'CREATE_ORDER'
  AND idempotency_key = 'K';

COMMIT;
```

This is a conceptual model, not SQL with complete conflict handling. If the key insert hits a unique violation, the transaction must read the prior record and **not create a second order**. If a transaction rolls back, both the key record and the order created by that transaction roll back under database constraints.

### 9.3. Locking and Optimistic Concurrency

Row-level locks, conditional updates with versions, or unique constraints can coordinate multiple workers. `SELECT` then `INSERT` is insufficient without proper atomicity/constraints. External distributed locks can be useful in some systems, but **do not replace constraints at the source of truth** when locks can expire, be lost during network partitions, or leave two holders thinking they own the lock.

## 10. Redis/Cache and the Danger of Storing Only Ephemeral State

Some designs use Redis `SET NX` to claim a key:

```text
SET idempotency:tenant-42:K "IN_PROGRESS" NX EX 600
```

This can help fast coordination, but **TTL-only claiming is insufficient to durably guarantee side-effect deduplication**:

- Redis can lose data or fail over depending on configuration.
- The lease can expire while the old worker is still executing.
- Worker B claims the key after TTL and calls the external provider again.
- Cache records can be evicted before all old retries finish.
- Redis state and the business DB cannot commit atomically together.

For sensitive operations like charging, order creation, or refunds, consider a **durable idempotency ledger in the owner's database**, business uniqueness, and provider idempotency. Redis can act as an acceleration layer, but should not be the sole proof of whether a charge happened when data can disappear.

### 10.1. Leases Require Fencing or Write-Authority Checks

If worker A holds a lease and stalls past expiration, worker B may take over processing. A wakes up and tries to write the old result. A version/fencing token can prevent stale writers from updating state after authority changes. With external providers that do not support fencing, query provider status/use provider idempotency rather than assuming a new lease prevents duplicate charges.

## 11. Failure Window When Side Effects Are in an External System

This case is harder than a local DB transaction. For example, `PaymentService` calls a third-party payment gateway:

```text
1. PaymentService writes K -> IN_PROGRESS to DB.
2. PaymentService calls provider. Provider CAPTURES successfully.
3. PaymentService crashes before saving response/result.
4. Caller retries with K.
5. DB still shows IN_PROGRESS or OUTCOME_UNKNOWN.
```

A local DB transaction **does not cover** state committed at the provider. Retrying the provider request with a new key can charge twice.

A controlled design:

1. Create a durable payment intent/resource ID before calling the provider.
2. Attach a stable **provider idempotency key** to the intent itself.
3. Persist the internal mapping `businessIntent -> providerKey -> providerReference`.
4. On the first provider call, pass the exact provider key per the third-party contract.
5. On timeout/crash, recover the intent and **query the provider** by key/reference if an API exists.
6. If the provider safely supports retrying with the same key, retry only within their documented conditions and window.
7. If uncertain of the outcome, keep `OUTCOME_UNKNOWN` and reconcile; do not declare `FAILED`.
8. Mark `COMPLETED` only with evidence satisfying business rules.
9. When business rollback is needed, use void/refund according to real state; do not treat timeout as rollback.

**A key at the API Gateway does not automatically control side effects at an external provider.** Guarantees must be placed at the operation owner and aligned with the provider's contract.

### 11.1. Why Not Keep a DB Transaction Open While Calling the Provider?

Keeping a database transaction open across a network call can last seconds or minutes, holding connections/locks and causing deadlocks or timeouts. Furthermore, rolling back the local DB after a successful provider charge does not reverse the provider charge. Usually, an intent ledger and state machine with work executed outside short transactions is preferred.

## 12. How Outbox, Inbox, and Idempotency Work Together

**Transactional outbox** lets a service record a domain change and the intent to publish an event/command in the same local transaction:

```text
Local DB transaction:
  - update order/payment state
  - insert outbox message
  - commit

Publisher:
  - read outbox
  - publish to broker
  - mark progress
```

If the publisher crashes after publishing but before marking progress, the event may be re-emitted. **Consumer inbox/dedup** can use `messageId` to avoid applying the same message twice. However, a business intent might be emitted under a **different message ID** after a retry or orchestration steps. In that case, the consumer also needs a **business idempotency key** or operation-level unique constraint.

### 12.1. Message ID and Business Key Are Different

Example:

```text
Saga sends ReserveInventory(key=ord-8042:reserve)
Message publication #1 -> msg-100
Message publication #2 -> msg-101
```

If Inventory deduplicates only by `msg-100`, `msg-101` could deduct stock again. It must recognize that both messages belong to the same **business operation**.

Conversely, if periodic events represent two distinct business actions with similar payloads, hashing the payload as a key can merge them mistakenly. Idempotency must always follow semantics.

### 12.2. Inbox in the Same Domain Transaction

A consumer can do:

```text
BEGIN
  INSERT processed_messages(consumer, message_id)
      ON CONFLICT DO NOTHING

  Only if insert succeeded:
      APPLY domain effect
  If conflict:
      skip business effect
COMMIT
ACK broker message
```

When the event arrives again, the inbox unique constraint prevents repeating the effect. If you ACK before commit, a crash can lose processing. If you commit then crash before ACK, the event is redelivered, yet the inbox blocks duplicates.

For side effects outside the database (sending email, calling providers), an inbox transaction **does not automatically guarantee** the side effect runs once. You may need an outbox from the consumer, provider keys, delivery state, and reconciliation.

## 13. Idempotency in Sagas and Compensating Actions

An order saga has commands:

```text
CreateOrder
ReserveInventory
AuthorizePayment
ConfirmOrder
```

When Payment is definitively declined, the coordinator may emit:

```text
ReleaseInventory
MarkOrderRejected
```

Each command can be sent repeatedly due to coordinator crashes or lost replies. Stable keys are needed per business operation:

| Operation | Suggested Key | What Must Be Prevented |
| --- | --- | --- |
| CreateOrder | `checkout-intent-id` | Creating two orders for the same intent |
| ReserveInventory | `orderId:reserve:v1` | Reserving stock twice |
| AuthorizePayment | `orderId:authorize:paymentIntentId` | Creating two authorizations |
| CapturePayment | `paymentIntentId:capture` | Charging money twice |
| ReleaseInventory | `reservationId:release` | Returning stock twice |
| RefundPayment | `paymentId:refundIntentId` | Refunding money twice |
| CreateShipment | `orderId:shipmentIntentId` | Creating two shipments |

These strings are illustrative. Keys must consider whether the business **allows multiple occurrences of the same operation**. For example, a payment may allow multiple valid partial refunds; using `paymentId:refund` for every refund would mistakenly merge distinct intents. Each refund intent needs its own identifier, and total refunds must still be guarded by business invariants.

### 13.1. Compensation Must Also Be Idempotent

When `ReleaseReservation` is received the first time:

```text
Reservation ACTIVE -> RELEASED
Stock available +2
```

The second time:

```text
Reservation RELEASED -> RELEASED
Stock available +0
```

A handler must not add stock on every invocation. Use a conditional update/row lock in a DB transaction so stock is modified only when the reservation state transitions successfully the first time.

### 13.2. Idempotency Does Not Replace Business Invariants

Even when each intent has its own key, two users can still concurrently reserve the last units of inventory. Inventory needs transactions/optimistic concurrency protecting available quantity. Payment needs rules preventing capturing more than authorized or refunding more than captured.

**Idempotency keys prevent repeating the same intent; concurrency control preserves correctness across different intents.**

## 14. Designing Idempotency for Webhooks

Webhooks have at-least-once characteristics from many providers: if a successful response is not received, the provider may resend the same event. Some systems also let operators trigger manual replays.

Example:

```json
{
  "eventId": "evt-1024",
  "type": "payment.captured",
  "paymentId": "pay-8042",
  "capturedAmountMinor": 250000,
  "currency": "VND"
}
```

The consumer should:

1. **Verify signature/authenticity** and check sender authorization first.
2. Read the event/message identifier per the provider's contract.
3. Use an inbox/unique constraint to record processed events.
4. Correlate the event with the authoritative payment intent.
5. Transition state conditionally; do not capture or add totals twice.
6. ACK after durable processing per policy.
7. Support replays, late events, and reconciliation when providers deliver out of order.

If the same business transition is reported under two different event IDs, event-ID deduplication alone may not suffice. The business state machine must prevent `CAPTURED -> CAPTURED` from triggering a second side effect.

### 14.1. Duplicate Event Does Not Mean New Event

For example, `PaymentCaptured` and `PaymentRefunded` both relate to the same `paymentId`, yet they are **two distinct business facts**; do not use a single idempotency key to ignore the refund event just because the payment was already processed.

Choose keys by event/operation semantics, combined with owner state and business invariants.

## 15. Response Caching: What to Store for Retries?

An idempotency store can save:

- HTTP status code and safe headers needed for reconstruction.
- Body permitted for storage under retention/security policy.
- Resource ID and final state.
- Business result code and timestamp.
- Request fingerprint, scope, and version.
- In-progress state or unknown outcome.
- Error classification (business decline vs. transient infrastructure).

There are two strategies:

**Cache original response:** retries return the exact status/body as the first attempt. Simple for contracts, but requires controlling sensitive data and recognizing that stale responses may no longer reflect current state.

**Store result reference:** retries fetch the created `resourceId` and return a representation per contract. More flexible, though status/body may change; must be clearly specified.

Do not return sensitive data from the result cache to a request that merely presents the key without authorization. If data contains PII/tokens, consider minimal storage with masking/encryption.

### 15.1. HTTP Statuses for Concurrent/Same-Key Requests

There is no single mandatory rule for all APIs:

| Case | Possible Design Choice | What Must Be Documented |
| --- | --- | --- |
| New key | `201 Created`, `200 OK`, or `202 Accepted` | Whether resource is created, completed, or merely accepted |
| Same key already COMPLETED | Return stored result or `200` with existing resource | No new side effect created |
| Same key currently IN_PROGRESS | `202`, `409`, or bounded wait | Include operation ID, retry/query policy |
| Same key, different payload | `409` or `422` per contract | Do not process different request under old key |
| Known business rejection | Same business result or documented error | Do not auto-retry creating a new intent |
| Result UNKNOWN | `202`/pending status or error with lookup guidance | Do not claim failed/unexecuted |

Consider `Retry-After` for temporary states and use Problem Details/stable error codes where appropriate. More important than the exact code is that **the consumer can safely decide its next action**.

## 16. Key Retention and the Very Late Retry Problem

An idempotency record cannot always be stored forever under very high traffic; yet deleting too early turns a late retry into a fresh intent.

Example:

```text
T0: Client sends charge key K.
T1: Provider charge succeeds.
T2: Server saves COMPLETED(K).
T3: After 24 hours, record K is deleted.
T4: An old job retries K.
```

If T4 is processed as a new request, a double charge can occur. Retention policy must consider:

- Maximum retry duration of client, gateway, broker, and workers.
- How long the provider retains its idempotency key.
- How long users may resubmit the same intent.
- Webhook/replay durations and slow jobs.
- Business/accounting retention needed for reconciliation.
- GDPR/privacy requirements, data erasure, and storage costs.

There is no single standard TTL applicable to payments, orders, email exports, and profile updates.

### 16.1. Business Uniqueness Is the Safety Net After Key Expiration

For sensitive operations, retain a stable **business identity** longer than the idempotency cache:

```text
orders.checkout_intent_id UNIQUE
payments.provider_intent_id UNIQUE
refunds.refund_intent_id UNIQUE
```

When the HTTP key expires, the system can still recognize an existing intent via retained business identifiers. However, uniqueness must accurately reflect the domain: do not forbid a customer from placing two identical orders solely because of the same cart or amount.

### 16.2. TTL Must Not Discard Ambiguous IN_PROGRESS States

A hung worker can leave a key `IN_PROGRESS` longer than expected. Do not delete the record and blindly execute a new side effect right after TTL. Determine actual state from the owner/provider and use fenced reclaim or reconciliation.

## 17. When Should Results Not Be Stored Forever?

An operation may fail validation and produce no side effect; you might not need to retain an idempotency record or only retain it briefly. However, if a business decline was processed by a provider and has a reference, storing the outcome may be necessary to avoid re-accepting the same command with a different result.

Distinguish:

1. **Rejected before key claim and before side effect:** may not need storage if the contract allows fixing the request under the same key; document clearly.
2. **Business rejection after recording intent:** may need to store the business result so retries remain consistent.
3. **Transient infrastructure failure:** may retry later, but must know whether a side effect occurred.
4. **Unknown outcome:** keep pending/reconciliation; do not re-emit under a new key.

Unconditionally caching HTTP 500 forever can prevent clients from recovering; yet never caching any error is also dangerous if the error happened **after** the side effect succeeded. Build policy on the **error's position in the lifecycle**, not just the HTTP status code.

## 18. Illustrative Java/Spring Boot Implementation

An internal order-creation service can use an idempotency table and unique constraint. Conceptual model:

```java
public record CreateOrderCommand(
    String tenantId,
    String checkoutIntentId,
    List<OrderLine> items
) {}

public record OrderResult(
    String orderId,
    String status
) {}
```

Conceptual service logic:

```java
@Service
public class OrderApplicationService {
    private final IdempotencyRepository idempotency;
    private final OrderRepository orders;

    @Transactional
    public OrderResult createOrder(
            CreateOrderCommand command,
            String key) {

        String fingerprint = fingerprint(command);

        // Claim must rely on a UNIQUE constraint in the DB.
        // On duplicate key, the current transaction must not create a new order.
        ClaimResult claim = idempotency.tryInsert(
            command.tenantId(),
            "CREATE_ORDER",
            key,
            fingerprint
        );

        if (claim == ClaimResult.DUPLICATE) {
            var previous = idempotency.find(
                command.tenantId(), "CREATE_ORDER", key);

            if (!previous.fingerprint().equals(fingerprint)) {
                throw new IdempotencyConflictException();
            }

            return previous.savedOrderResultOrPending();
        }

        Order order = Order.pending(
            command.tenantId(), command.items());

        orders.save(order);
        idempotency.complete(
            command.tenantId(),
            "CREATE_ORDER",
            key,
            order.id(),
            "PENDING"
        );

        return new OrderResult(order.id(), "PENDING");
    }
}
```

This snippet is **not meant to run verbatim**; `tryInsert`, `savedOrderResultOrPending`, `fingerprint`, and unique-conflict handling are abstractions. A real implementation must persist full state, verify transaction isolation, handle simultaneous requests, DB errors, and business validation.

**For domain writes entirely within one DB**, creating the order and writing the idempotency result in the **same transaction** narrows the window of losing the link between key and resource. However, if `orders.save()` calls an external provider, a local transaction cannot guarantee the provider side effect.

### 18.1. Race Condition at Claim Time

Two HTTP handlers attempt to insert the same key. The unique constraint guarantees at most one row per scope. The losing request must handle the duplicate after the winning transaction commits or rolls back. Do not do:

```java
if (idempotency.find(key).isEmpty()) {
    chargeProvider();   // race: both requests reach here
    idempotency.save(key);
}
```

If using SQL `INSERT ... ON CONFLICT DO NOTHING` or equivalent, check the row count and re-read state; different DB dialects and isolation levels can have different semantics. Never put a generic SQL snippet into production unverified.

## 19. Decoupling External Side Effects from Short Transactions

For calling an external provider, a safer flow can be:

```text
POST /charges (K)
      |
      v
Claim K + create PaymentIntent in DB
      |
      v
COMMIT local transaction
      |
      v
Worker calls provider with stable providerKey
      |
      +--> accepted/confirmed: save result
      |
      +--> rejected definitive: save decline
      |
      '--> timeout/unknown: save UNKNOWN, reconcile
```

Instead of holding a DB transaction open across a slow HTTP call, the service persists a durable intent and processes asynchronously or in a short synchronous step backed by reconciliation.

Some systems can process synchronously and return a direct response if the provider is fast; nevertheless, they must ensure **after a crash, the intent and result can still be recovered**, rather than relying solely on the original request's stack frame.

### 19.1. Payment Intent with a Stable ID

Example:

```json
{
  "paymentIntentId": "pi-8042",
  "idempotencyKey": "K",
  "orderId": "ord-8042",
  "amountMinor": 250000,
  "currency": "VND",
  "state": "PROCESSING",
  "providerKey": "merchant42:pi-8042"
}
```

When a worker retries, it reuses `providerKey`. When the provider succeeds but the response is lost, the system looks up by provider reference to complete the state. Do not treat a timeout as a definite failure or blindly create a second intent.

## 20. Gateway Should Not Be the Only Layer Holding Idempotency

A Gateway/BFF can forward or validate the key header, enforce length limits, attach correlation IDs, and apply rate limiting. However, the real side effect lives at the owner such as Ordering, Payment, or Inventory. If the gateway restarts, loses cache, or routes through another gateway replica, the service must still prevent duplicates.

A layered architecture:

```text
Client:
  keeps stable key per intent
      |
Gateway:
  validate header, auth, rate limit, propagate
      |
Owner service:
  durable idempotency + business invariant
      |
Provider/external service:
  own idempotency key / reference / reconciliation
```

Do not assume a gateway can prevent duplicates using a request cache alone. And do not let clients supply their own tenant scope unchecked: scope must derive from authenticated identity or owner-verified resource relationships.

## 21. Retries, Backoff, Deadlines, and Idempotency

**Idempotent** does not mean you should retry infinitely. Every retry still consumes resources, increases load, and can trigger rate limiting or cascade into system-wide outages.

Practical rules:

1. Retry only errors classified by policy as transient.
2. Use an overall deadline; stop when no useful time remains.
3. Exponential backoff with jitter and a retry budget.
4. Do not let gateway/client/worker layers perform uncoordinated nested retries.
5. For in-progress operations, prefer querying status over repeatedly issuing `POST`.
6. Keep the same idempotency key when retrying the same intent.
7. For unknown outcomes at a provider, query/reconcile before deciding on a new side effect.
8. Control concurrency: the same key in `IN_PROGRESS` must not run multiple attempts in parallel.
9. Once a business rejection is confirmed, do not blindly retry without changing the intent.
10. Observe total attempts per intent and duplicates suppressed.

For example, if three layers each perform up to three attempts, calls reaching the bottom can multiply to `3 × 3 × 3 = 27` under nested retries. Idempotency reduces duplicate effects, but **does not eliminate traffic amplification**.

## 22. Idempotency Keys vs. Optimistic Locking

An **idempotency key** prevents repeating **the same business intent**. **Optimistic concurrency/versioning** prevents multiple **different intents** from overwriting or violating invariants on the same resource.

Example of two users updating Order version 7 concurrently:

```text
Intent A: change shipping address
Intent B: cancel order
```

Because A and B use two different keys, they are not duplicates. The service must still guard state transitions and versions:

```sql
UPDATE orders
SET status = 'CANCELLED',
    version = version + 1
WHERE order_id = 'ord-8042'
  AND version = 7
  AND status IN ('PENDING', 'CONFIRMED');
```

If updated rows equal 0, do not silently treat it as success. Load the state and return a conflict/business result per contract.

A payment intent with a valid key can still be over-captured if workers execute **different intents** concurrently without the domain guarding the total amount. Idempotency and concurrency control complement each other.

## 23. Idempotency Keys Must Not Block Valid New Actions

Bugs that occur if scope is too broad:

- User intentionally places **two identical orders**, but the key is derived from a cart hash → the second order is blocked.
- A payment allows **multiple partial refunds**, yet all refunds use `paymentId:refund` → the second valid refund is dropped.
- A shipment needs multiple packages, yet the key is only `orderId:ship` → only one package is created.
- Notifications send multiple alerts at different times, yet the key is only `customerId` → subsequent alerts are lost.

The solution is **precisely defining the business intent**. For example, partial refunds have a separate `refundIntentId` per refund intent, combined with the business rule that total refunded amount does not exceed collected money.

A new intent must have a new key even when payloads look similar. Idempotency keys are not the tool for blocking every UX-perceived "duplicate" behavior.

## 24. Keys and Sensitive Data

An idempotency key should be an identifier string containing no tokens, card numbers, emails, or sensitive data. Do not construct keys like:

```text
"customer-email:card-number:amount"
```

Because keys may appear in HTTP headers, logs, tracing, Redis keyspaces, metrics, or support tooling.

Principles:

- Keys should be sufficiently unpredictable if client-generated and carry no secrets.
- Scope by authenticated identity; never return another tenant/user's result.
- Bound length/format and number of active keys.
- Avoid putting raw keys into high-cardinality metric labels.
- Protect stored result data in the ledger, encrypt when needed, and set appropriate retention.
- For an already-used key, do not allow changing the payload and silently creating a new side effect.
- Logs can record approved hashed/truncated correlation data, not raw payment details.

A key is not an authorization token. Knowing someone else's key must not grant access to the corresponding response without permission on the resource.

## 25. Migration and API Versioning

When API v1 and v2 coexist, decide whether keys are namespaced by API version or by **business operation**.

Example two endpoints:

```text
POST /v1/payments
POST /v2/payments/authorizations
```

If both actually create **one authorization intent**, scoping solely by URL version can create two transactions if a client retries onto the new endpoint with the same key. Conversely, if v2 has different semantics (e.g., authorization vs. capture), they should not share a key namespace.

Things to manage:

- Contract/operation type version in scope.
- How fingerprints are canonicalized across schema versions.
- Stable intent identity as clients upgrade API versions.
- Legacy clients and batch retries.
- Age of idempotency records relative to the migration window.
- Policy when a key processed under an old schema is called using a new schema.

Maintain contract tests using the same key across supported versions. Do not tie deduplication to internal class/field names that change on every release.

## 26. Observability: Which Metrics Prove the System Deduplicates?

A service with good idempotency does not just "haven't seen a double charge yet". It needs visibility into processing health and uncertainty windows.

| Metric Group | Suggested Signals |
| --- | --- |
| Requests | Ratio of requests with key, missing-key requests, invalid keys |
| Duplicates | Duplicate requests per intent, duplicates suppressed |
| Conflicts | Same-key different-fingerprint counts |
| State | `IN_PROGRESS` age, `COMPLETED`, `OUTCOME_UNKNOWN`, `RECONCILIATION` |
| Latency | Time to claim key, process intent, return stored result |
| Storage | Ledger growth, TTL expiries, cleanup backlog |
| External provider | Timeouts, query/reconcile attempts, duplicate provider responses |
| Broker | Redeliveries, inbox dedup, outbox publish lag |
| Business effect | Number of charges/orders/refunds/reservations created per intent |
| Safety | Cross-tenant access denied, anomalous replays |
| Reliability | Crash recovery outcomes, stuck intents, reconciliation success |

Do not attach `idempotencyKey` directly as a metric label: cardinality explodes. Use request IDs and business references in traces/logs under security policy.

### 26.1. Alerts Worth Watching

- One payment intent linked to multiple provider charges outside policy.
- `IN_PROGRESS` records exceeding maximum processing duration.
- `OUTCOME_UNKNOWN` growing continuously.
- Same key appearing with multiple fingerprints.
- Compensation/refund executed multiple times for the same refund intent.
- Idempotency ledger cleanup running earlier than the retry window.
- A service with a valid key yet side effects still repeating.

Metrics must tie to **business outcomes**, not just HTTP 200/409 counts.

## 27. Testing Concurrency, Crashes, and Retries

A happy-path test does not prove idempotency. Test every failure window:

| Scenario | What Must Be Proven |
| --- | --- |
| Two requests with same key arrive concurrently | Only one business effect; other gets pending/result |
| Three requests same key, different payloads | Second payload not executed; conflict per contract |
| Retry after timeout when DB committed | Returns same resource/result, creates nothing extra |
| Crash after claim, before domain write | Safe recovery/expiry, not stuck forever |
| Crash after domain commit, before HTTP response | Key/result durable and retry returns accurately |
| Crash after provider charge, before saving local result | Query/reconcile with provider key, no double charge |
| Redis lease expires while old worker still running | Two workers never both create the side effect |
| Event received twice with same message ID | Inbox prevents duplicate |
| Same business intent via two message IDs | Business key prevents duplicate effect |
| Compensation received twice | Stock/refund does not increment twice |
| Old event arrives after new event | State machine/versions block invalid transition |
| Retry after key TTL | Business uniqueness policy or clear contract outcome |
| Two tenants use same key string | No shared results or cross-locking |
| Client switches API version between retries | Does not create two effects for same intent |
| Client sends same key for two valid intents | Reports conflict rather than silently merging |

### 27.1. Gherkin Examples

```gherkin
Given payment intent pi-8042 has no authorization yet
When two concurrent requests with the same Idempotency-Key K are sent
Then at most one authorization is created at the provider
  And both requests correlate to the same payment intent
  And the system never returns another tenant's result
```

```gherkin
Given payment intent pi-8042 has been captured by the provider
  And the server loses connection before saving the result
When the client retries with the same key K
Then the service reconciles by provider reference or provider key
  And does not capture a second time
  And returns or exposes status consistent with the verified result
```

```gherkin
Given inventory reservation res-8042 is ACTIVE
When two ReleaseReservation messages with the same business key arrive
Then the reservation transitions ACTIVE -> RELEASED once
  And stock quantity is restored only once
```

Tests must inspect database state, provider sandbox/records, and side-effect counts, not just mock method invocation counts. For concurrency, run multiple threads/processes and genuinely induce races rather than serializing requests in a unit test.

## 28. Analyzing a Hypothetical Production Bug

A Payment system has the flow:

```text
POST /charges:
  if redis.has(K): return cached
  provider.charge(card, amount)
  redis.put(K, result, ttl=5min)
  return result
```

A network retry burst hits when:

1. Worker A sees `K` absent.
2. Worker B also sees `K` absent.
3. Both call the provider before any cached result exists.
4. The provider creates two charges.
5. Both results overwrite the same cache key.

Problems:

- `has` then `put` is not an atomic claim.
- Cache is written **after** the side effect.
- No provider idempotency key.
- No durable transaction/idempotency ledger.
- No unique business intent or reconciliation.
- 5-minute TTL may be shorter than the retry window.

A redesigned approach:

```text
Client -> PaymentService
            |
            +--> Validate auth, scope, intent
            +--> Atomic durable claim K with fingerprint
            +--> Return prior result/pending if duplicate
            +--> Persist payment intent & provider key
            +--> Call provider with same stable provider key
            +--> Persist authoritative result or UNKNOWN
            +--> Retry/reconcile when outcome uncertain
            '--> Return result/status + operation reference
```

Even this redesign requires ensuring the provider supports dedup/lookup, or having a remediation path when the provider does not. No single `SET NX` command can turn two independent systems into a globally atomic transaction.

## 29. Misconceptions That Easily Cause Duplicate Side Effects

1. **"POST always creates a new resource."** POST can be designed idempotently via business keys.
2. **"Having an Idempotency-Key header makes it safe."** Insufficient unless the server stores and checks it atomically.
3. **"Timeout means the request was not executed."** False; the server or provider may have committed.
4. **"Every retry needs a new request ID, so the key should be new too."** Request ID and idempotency key are distinct.
5. **"Payload hash is a good enough key."** Two valid intents can share identical payloads.
6. **"Same key, different payload—just process it anyway."** Must block conflict or enforce a clear contract.
7. **"Deduplicating by messageId is enough."** One intent can arrive under two message IDs.
8. **"A unique constraint placed after charging prevents double charges."** Too late once the external side effect happened.
9. **"A 5-minute Redis TTL guarantees never repeating."** Lease expiry or cache loss can rerun the request.
10. **"Broker exactly-once means payment exactly-once."** Brokers do not control external side effects.
11. **"The same key can be used for all refunds on a payment."** Can wrongly merge valid partial refunds.
12. **"Once successful, the idempotency record can be deleted immediately."** Late retries can create a second side effect.
13. **"500 errors should always be cached or always retried."** Must depend on error location and side-effect state.
14. **"Gateway dedup is enough; downstream needs no checks."** Side-effect owners must protect their own data.
15. **"All duplicates are bad behavior."** Retrying the same intent is valid; responses must be consistent.
16. **"A key can replace authorization."** No; scope and permissions must be verified independently.
17. **"A valid key replaces optimistic locking."** No; different intents can still race.
18. **"Idempotency allows infinite retries."** Retries still consume resources and cause overload.
19. **"Compensation does not need idempotency."** Duplicate refunds/releases are severe business bugs.
20. **"Only check HTTP responses, no need to check DB/provider."** Incidents often hide in silent side effects.

## 30. Process for Designing Idempotency on a New Operation

**Step 1 — Name the business intent.** For example, "authorize payment for `paymentIntent` `pi-8042`", not "17th HTTP request".

**Step 2 — List side effects.** Database records, stock changes, provider payments, emails, shipments, external APIs.

**Step 3 — Choose scope and key.** Tenant/account, operation type, business resource; does client or server generate the key? Across which retries does it remain stable?

**Step 4 — Define payload equivalence.** Which attributes form the fingerprint; how is same-key different-payload handled?

**Step 5 — Design atomic claim.** Unique constraint, transaction, and guarded state transitions at the database owner.

**Step 6 — Define states.** `IN_PROGRESS`, `COMPLETED`, `REJECTED`, `UNKNOWN`, reconciliation; how duplicate requests receive responses.

**Step 7 — If calling an external provider, use a stable provider key.** Carefully review the provider's policy, retention, and status-query capabilities.

**Step 8 — Design recovery.** Crash windows, timeouts after commit, stale leases, late retries, and concurrent workers.

**Step 9 — Define retention.** Cover client retries, broker replays, batch delays, accounting, and data security.

**Step 10 — Control retries.** Deadlines, backoff, jitter, retry budgets, and avoiding layered retry amplification.

**Step 11 — Test.** Two concurrent requests, duplicate messages, crash after side effect, same-key different-payload, key TTL, and cross-tenant safety.

**Step 12 — Observe production.** Duplicates suppressed, pending/unknown age, reconciliation, provider double effects, and manual interventions.

### 30.1. Short Pre-Release Checklist

| Question | Done Criteria |
| --- | --- |
| Does the key represent exact one business intent? | Clear definition exists |
| Do retries of same intent keep same key? | Yes |
| Does key scope prevent cross-tenant collisions/leaks? | Yes |
| Is same-key different-payload blocked? | Fingerprint/validation exists |
| Can concurrent same-key run two effects? | No, atomic claim/constraint exists |
| Is result saved with domain state when possible? | Proper transaction exists |
| Does external provider have key/lookup/reconciliation? | Clear policy exists |
| Do timeouts produce a valid `UNKNOWN` state? | Yes |
| Does compensation have separate idempotency? | Yes |
| Is retention longer than the replay window to protect? | Yes |
| Are `IN_PROGRESS`/`COMPLETED` responses contracted? | Yes |
| Do retries have deadlines/backoff/budgets? | Yes |
| Are there metrics and alerts for duplicate effects? | Yes |
| Are crash/concurrency tests present, not just happy path? | Yes |

## 31. Case Study Exercises

### Exercise A — Creating an Order When a Mobile App Loses Network

A mobile app sends `POST /orders` with key `K`. The server creates Order `ORD-91` and commits, but the mobile app does not receive the response. The app restarts and resends.

1. Where should `K` be stored in the app so it survives an app restart?
2. Which table does the server use to associate `K` with `ORD-91`?
3. If the app resends the same `K` after the cart changed, what must the server do?
4. If the app intentionally creates a second identical order, should it use a new key or `K`?
5. If `K` expires before the app retries, what other business key can prevent creating a duplicate order?

### Exercise B — Payment Provider Lacks End-to-End Exactly-Once

`PaymentService` sends a charge to the provider; the provider succeeds, but the response is lost. The local ledger is `IN_PROGRESS`.

1. Why cannot a local transaction rollback be treated as reversing the charge?
2. How should payment intent, provider key, and provider reference be structured?
3. When the provider only allows querying by reference and the reference was never received, what reconciliation measure may be needed?
4. If the provider supports neither idempotency nor lookup, can the system promise "never double charge"?
5. While the outcome is unknown, what state should the client see?

### Exercise C — Double Refund

A customer is allowed two partial refunds of 100,000 VND each on the same Payment.

1. If `paymentId:refund` is used as the key, what bug occurs?
2. If different keys are used per refund intent, yet the same intent is sent twice, how is deduplication enforced?
3. How do you protect total refunded amount from exceeding collected funds, even if two refunds run concurrently?
4. If a compensation refund times out, what state does the Saga need?
5. If the provider receives two API calls with the same provider key, what must the provider contract guarantee?

### Exercise D — Duplicate Events in Inventory

Two messages with different `messageId`s both request reserving stock for the same `orderId` and same business intent. The handler deduplicates only by message ID.

1. What consequences can arise?
2. How should the business idempotency key be constructed per reservation intent?
3. What unique constraint or conditional update ensures stock is reserved once?
4. If the key is the same but the payload quantity differs, how should it be handled?
5. When `ReleaseReservation` is redelivered, how do you ensure stock is not added a second time?

**Reasoning direction:** always start from the business intent, separate retries from valid new actions, then apply atomic claims at the owner, stable keys, authoritative state, provider support, and reconciliation. Looking solely at HTTP headers or message IDs is never enough.

## 32. Key Takeaways

- **An idempotency key identifies a business intent**, not a request attempt.
- **Same intent → same key; new intent → new key.** Identical payloads do not prove the same intent.
- **Scope, fingerprint, and business ownership** are part of the contract; block same-key different-content and cross-tenant leakage.
- **Atomic claims/unique constraints** prevent two concurrent workers from executing the same local side effect.
- **Persisting state and results durably** ensures retries after timeouts/crashes receive the exact created resource.
- **`IN_PROGRESS` and `OUTCOME_UNKNOWN` are distinct states**; a timeout does not prove a step failed to commit.
- **External providers lie outside local transactions.** Stable provider keys, query/reconciliation, and unknown-outcome policies are required.
- **Outbox/inbox, message dedup, and business idempotency** work together without replacing one another.
- **Compensation must also be idempotent**; duplicate releases/refunds can be as dangerous as duplicate creations.
- **TTLs and storage must follow retry/replay windows**, not an arbitrary duration.
- **Idempotency differs from optimistic concurrency**: one prevents repeating the same intent, the other protects invariants across multiple intents.
- **Retries must have deadlines and budgets**, never amplifying load or executing new side effects while outcomes remain unknown.

**Final message:** In distributed systems, "I did not receive a response" is completely different from "the system did not execute the request". A properly designed idempotency key turns retries into **looking up or completing the same business intent**, rather than creating unintended new side effects.
