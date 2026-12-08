# Storing Results and Handling Concurrent Duplicate Requests in Microservices

> **Context:** Software Design Architecture → System Architecture → Microservices → Concurrency and Idempotency.
>
> **Goal:** Design idempotency when two or more requests with the same intent arrive **concurrently**, across different pods or after retries; atomically claim processing rights, persist state/results, return recorded outcomes, protect business side effects, and handle timeouts, crashes, lease expirations, message redeliveries, and side effects in external services.

## 1. Scenario to Solve

A customer clicks Pay and the request reaches the Payment Service. The device or gateway receives no response and resends before the first attempt finishes:

```text
Mobile / Gateway
       |
       +---- POST payment(K) ----> Payment Pod A
       |                           | charge running
       |
       +---- POST payment(K) ----> Payment Pod B
                                   | charge also runs?
                                   v
                             External Gateway

If A and B both read "no result yet", two payments can be created.
```

A cache storing the result **after** the transaction finishes does not solve the race before the result appears. A mutex in Pod A does not protect Pod B. A Redis key whose TTL expires early does not guarantee the previous worker has stopped.

Two complementary layers of protection are needed:

1. **Atomic claim:** only one request/worker wins the right to start a given business intent, using a unique constraint, conditional insert, or reliable compare-and-set.
2. **Durable outcome:** persist the result or operation ID and state so duplicate calls know the request is processing, completed, or uncertain, rather than initiating a new side effect.

**Core point:** concurrent duplicate protection must guard **before the side effect**; persisting outcomes for replay must be tied to committing business state.

## 2. Scoped Definition of Idempotency

An operation is idempotent if repeating **the same business intent** does not produce additional business effects. Intuitively:

\[
f(f(s)) = f(s)
\]

In APIs, this must be explicitly scoped: same key, same authenticated scope, same operation type, same meaningful payload, within the supported window.

Examples:

- `CreateOrder` with the same key creates one Order.
- `CapturePayment` with the same key charges only once.
- `ReleaseReservation` with the same `reservationId` does not increment stock twice.
- `RefundCapture` with the same `refundId` does not refund twice.
- Duplicate `PaymentCaptured` event does not double-count revenue for the same consumer.

Not every HTTP response needs to be byte-identical, because timestamps or request tracing differ. However, the **business effect** must stay within the committed scope.

### 2.1. Request ID Is Not an Idempotency Key

A Request ID identifies one HTTP attempt; retries usually get a new request ID. The idempotency key must stay identical across every attempt of the same intent:

```text
Attempt 1:
    X-Request-ID: req-1001
    Idempotency-Key: charge-order-729-v1

Attempt 2:
    X-Request-ID: req-1002
    Idempotency-Key: charge-order-729-v1
```

Generating a new key per retry turns one intent into multiple independent intents.

### 2.2. Keys Must Have Explicit Scope

A unique business key should consider these components:

```text
(tenantId, authenticatedScope, operationType, idempotencyKey)
```

The same key `K` across two different tenants must never leak results. The same `K` in `CreateOrder` and `RefundOrder` should not accidentally collide if they are different operation types.

Always authenticate/authorize before reading or replaying outcomes; never treat an arbitrary `tenantId` from the request body as the sole source of truth.

## 3. Distinguishing HTTP Duplicates from Business Duplicates

Two requests can have different idempotency keys yet share the same **business intent** due to a client bug. Conversely, two valid payment intents can share the same amount and currency without being duplicates.

Choose keys appropriately, for example:

- Client-generated stable UUID for a specific checkout attempt.
- Server-issued merchant order ID or payment intent ID.
- Refund intent ID tied to a capture and a specific refund request.
- Reservation ID tied to an order/line and a specific hold session.

An idempotency key **does not replace business uniqueness**. If two refund intents `K1` and `K2` both refund the same capture, Payment must still enforce total refundable amount and authorization. If a client creates two keys for one order submission, a unique `externalOrderId` constraint can serve as an additional safeguard.

## 4. Four Basic Scenarios for Duplicate Requests

| Key State | Server Behavior |
| --- | --- |
| Not present | Atomic claim and start one operation |
| IN_PROGRESS | Do not rerun; bounded wait, `202`, or in-progress error per contract |
| COMPLETED | Replay saved outcome/same resource ID without creating a new effect |
| UNKNOWN/NEEDS_RECONCILIATION | Query owner/provider by original operation reference |

There can also be `FAILED_TERMINAL` when a business rejection is definitive and by policy should not be re-executed under that key.

### 4.1. Concurrent Duplicates

Two requests arrive in the same millisecond and both see absent data if only `SELECT` is used. **The unique index/atomic insert itself** decides which request claims it, not an application `IF` condition.

### 4.2. Duplicate While Processing

Options include:

- Wait briefly for a bounded duration, then replay if the first finishes.
- Return HTTP `202` with `operationId` and status URL.
- Return HTTP `409` with error code `OPERATION_IN_PROGRESS` and `Retry-After` if suitable for the contract.

Do not hold thousands of threads waiting indefinitely; do not return `FAILED` merely because an operation is currently running.

### 4.3. Duplicate After Completion

The replayed result can be the first attempt's HTTP status/body, a logical outcome, or the current resource state. Specify this clearly in the API contract. If a Payment was initially `AUTHORIZED` and is now `CAPTURED`, an API returning current status behaves differently from an API replaying the initial result.

## 5. Same Key with Different Payload Must Be Detected

For example, key `K` is used to charge 100,000 VND the first time; the second time `K` is used to charge 500,000 VND. Returning the first request's response to the second request violates semantics.

The server should store a **request fingerprint**:

```text
Key K + CreatePayment(order=O1, amount=100000, currency=VND)
  fingerprint = H1

Key K + CreatePayment(order=O1, amount=500000, currency=VND)
  fingerprint = H2

H1 != H2 => KEY_REUSED_WITH_DIFFERENT_PAYLOAD
Do not execute a new payment.
```

The fingerprint must cover critical fields: authenticated merchant, operation type, order ID, amount, currency, recipient, and business terms. Exclude volatile metadata like tracing IDs, but **never omit fields that affect business impact**.

### 5.1. Canonicalization

Two JSON bodies may differ only in key order. Produce a canonical encoding and apply SHA-256 or an appropriate HMAC; version it in case the algorithm changes. Money should use an exact representation (minor units/decimal contract) rather than ambiguous floating-point. Standardize handling of `null`, omitted fields, Unicode normalization, and timezones.

Do not let two server versions during a rolling deployment compute different hashes for the same intent and return false conflicts or process duplicates.

## 6. Schema for Storing State and Results

PostgreSQL example:

```sql
CREATE TABLE idempotency_operations (
    tenant_id        VARCHAR(100) NOT NULL,
    operation_type   VARCHAR(100) NOT NULL,
    idempotency_key  VARCHAR(200) NOT NULL,
    request_hash     CHAR(64) NOT NULL,
    state            VARCHAR(40) NOT NULL,
    business_id      VARCHAR(160),
    response_status  INTEGER,
    response_body    JSONB,
    lease_token      BIGINT NOT NULL DEFAULT 0,
    lease_until      TIMESTAMPTZ,
    last_error_code  VARCHAR(120),
    created_at       TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at       TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    expires_at       TIMESTAMPTZ,
    PRIMARY KEY(tenant_id, operation_type, idempotency_key),
    CONSTRAINT valid_idem_state CHECK (state IN (
        'IN_PROGRESS',
        'COMPLETED',
        'FAILED_TERMINAL',
        'UNKNOWN',
        'NEEDS_RECONCILIATION'
    ))
);

CREATE INDEX idx_idem_recovery
ON idempotency_operations(state, lease_until);
```

This schema is illustrative. Production must consider indexing, encryption, table partitioning, response size limits, retention, access control, and migrations. Storing a resource ID/logical outcome instead of raw response bodies is often preferable, especially when PII is present.

### 6.1. What Do the Fields Mean?

- `tenant + operation + key`: identifies the intent within an authorized scope.
- `request_hash`: ensures the key is not reused for a different payload.
- `state`: indicates whether the operation is running, terminal, or unknown.
- `business_id`: points to the created resource/operation.
- `response_status`/`body`: enables replay if the contract requires it.
- `lease_token`/`until`: recovery and protection against stale workers.
- `timestamps`/`expiry`: operations, monitoring, and retention.
- `last_error_code`: distinguishes business rejection from technical failure.

Do not treat the response cache as storage for passwords, bearer tokens, PANs, or unnecessary sensitive content.

## 7. Atomic Claim via Unique Constraint

Do not use this logic:

```text
SELECT key K -> not found
CREATE payment
INSERT key K
```

When requests A and B both `SELECT` before either `INSERT`s, both can execute the payment. A unique constraint at the end only blocks two result rows; **it does not reverse two external payments that already happened**.

Claim first:

```sql
INSERT INTO idempotency_operations (
    tenant_id, operation_type, idempotency_key,
    request_hash, state
)
VALUES (
    :tenant, :operation, :key,
    :hash, 'IN_PROGRESS'
)
ON CONFLICT DO NOTHING
RETURNING idempotency_key;
```

If `INSERT` returns a row, this request won the claim. Otherwise, read the existing record and do not perform a new business effect. When two transactions contend on the same unique key, the database may make one transaction wait for the other's commit/rollback outcome.

### 7.1. Steps in the Conflict Branch

1. Read the row by exact tenant/operation/key.
2. Verify auth scope.
3. Compare hash.
4. If different, return `KEY_CONFLICT`.
5. If `COMPLETED`, replay the saved outcome.
6. If `IN_PROGRESS`, perform a bounded wait or return `PENDING`.
7. If `UNKNOWN`, return the operation ID for query/reconciliation.

Never use a standalone `SELECT` in place of an atomic claim, and never hold database locks for a long time just to make request B wait on a gateway.

## 8. Local Transaction: Committing Business Effect and Outcome Together

For a short operation modifying only **one local database**, a shared transaction can be used:

```text
BEGIN

1. Claim idempotency key K (unique).
2. Only if claim succeeded: INSERT Order O-729.
3. UPDATE idempotency K:
      state = COMPLETED
      business_id = O-729
      response_status = 201
      response_body = outcome
4. COMMIT

HTTP response is sent after COMMIT.
```

If the transaction rolls back before commit, both the Order and result roll back; another request can claim it. If commit succeeds but the HTTP response is lost, retrying with the same `K` reads back the stored outcome without creating a new Order.

Illustrative SQL:

```sql
BEGIN;

INSERT INTO idempotency_operations (
    tenant_id, operation_type, idempotency_key,
    request_hash, state
)
VALUES (
    :tenant, 'CREATE_ORDER', :key,
    :hash, 'IN_PROGRESS'
)
ON CONFLICT DO NOTHING
RETURNING idempotency_key;

-- Execute the next branch only if claim succeeded.
INSERT INTO orders(order_id, customer_id, status)
VALUES (:order_id, :customer_id, 'PENDING');

UPDATE idempotency_operations
SET state = 'COMPLETED',
    business_id = :order_id,
    response_status = 201,
    response_body = :response_json,
    updated_at = NOW()
WHERE tenant_id = :tenant
  AND operation_type = 'CREATE_ORDER'
  AND idempotency_key = :key
  AND state = 'IN_PROGRESS';

COMMIT;
```

This describes the logic, not a stored procedure handling every branch. Code must check `INSERT RETURNING`, roll back/abort the conflict branch, check updated row counts, and handle exceptions. An outbox event can be added in the same transaction so `OrderCreated` is published reliably.

**Do not send an HTTP request to a Payment Gateway inside the transaction above while holding row locks.** An external call can hang for seconds and exhaust DB connections.

## 9. Long-Running Operations: Durable Claim + Outbox

When the business side effect is in an external system, another model is needed:

```text
Payment API local transaction:
  INSERT idempotency K = IN_PROGRESS
  INSERT PaymentOperation(op-729, PENDING)
  INSERT outbox command ProcessPayment(op-729)
COMMIT

Worker:
  receive ProcessPayment (may be duplicate)
  check state and execution authority
  call Payment Gateway using stable downstream key
  record outcome or UNKNOWN in local DB

API retry with same K:
  do not create second payment
  return same operation ID or saved outcome
```

Claim and outbox must be in the same local transaction, or a recovery scanner must handle the window after claim and before enqueue. Creating only an `IN_PROGRESS` row and crashing before dispatching work can leave the operation stuck forever.

Outbox prevents losing intents, though the dispatcher may publish duplicates. Workers must be idempotent. External gateways also need appropriate idempotency keys/status queries. Never assume a message broker turns all side effects into exactly-once.

## 10. Operation State Machine

```text
        Claim K
          |
          v
     IN_PROGRESS
       |    |    \
       |    |     +-- remote outcome uncertain --> UNKNOWN
       |    |                                       |
       |    v                                       v
       |  FAILED_TERMINAL                      RECONCILIATION
       |                                            |
       v                                  +---------+---------+
    COMPLETED                             |                   |
                                       COMPLETED        MANUAL_REVIEW
```

`FAILED_TERMINAL` is an evidence-backed business outcome, not any arbitrary HTTP 500. `UNKNOWN` means the request may have reached the external provider and committed, yet the local service lacks the result.

### 10.1. Do Not Persist Every 500 Error as a Terminal Result

Classify cases:

| Scenario | Handling |
| --- | --- |
| Validation rejected before side effect | Do not claim or store terminal per contract |
| Business rule confirmed rejection | Can store `FAILED_TERMINAL` |
| Local DB commit succeeded, response serialization failed | Still has `COMPLETED` and durable outcome |
| Network error before calling provider | Can retry same intent per policy |
| Timeout after sending to provider | `UNKNOWN`, query/reconcile |
| Provider returns ACCEPTED/PENDING | Store operation ID and keep tracking |
| Provider confirms success | Store `COMPLETED` and business reference |

A transient 500 is not always a final outcome. Conversely, ignoring every 500 and rerunning payment with a new key is very dangerous.

## 11. Storing Results for Replay: Three Options

### 11.1. HTTP Status and Response Body

Example storage:

```json
{
  "state": "COMPLETED",
  "responseStatus": 201,
  "responseBody": {
    "paymentId": "pay-729",
    "status": "AUTHORIZED",
    "amount": "150000",
    "currency": "VND"
  }
}
```

Duplicate requests receive the same status/body per contract. Watch which headers are replayed; never blindly persist `Set-Cookie`, tokens, trace metadata, or time-sensitive fields.

### 11.2. Business Resource ID

Store `paymentId` and fetch current payment state upon replay. Less data is stored, though the second response may be `CAPTURED` instead of the initial `AUTHORIZED`. The contract must state that this returns **current state**, not a replay of the initial snapshot.

### 11.3. Logical Outcome

Store `paymentId`, `initialDecision`, `amount`, `currency`, `schemaVersion`, and reason. Reconstruct a stable logical response from them. Suitable when avoiding raw HTTP bodies while still committing to the initial outcome.

No single option fits every use case. Decide based on API semantics, sensitive data, response size, and retention.

## 12. HTTP Statuses for Duplicate Requests

Reference contract:

| Case | Possible HTTP Status |
| --- | --- |
| First resource creation | `201 Created` |
| Retry same key, already completed | `201`/`200` with same outcome per contract |
| Processing asynchronously | `202 Accepted` and operation status URL |
| Duplicate in-progress without waiting | `409 Conflict` with code `IN_PROGRESS` |
| Same key, different payload | `409` or `422` with code `KEY_REUSED` |
| Rate limited before accepting intent | `429 Too Many Requests` |
| Remote outcome unknown | `202`/response with `UNKNOWN` status and reconciliation guidance |
| Terminal business rejection | `4xx` with appropriate business code |

Not every API must use this exact table; what matters is that clients distinguish **unfinished**, **genuinely failed**, and **same key different payload**.

Example in-progress operation:

```http
HTTP/1.1 202 Accepted
Location: /v1/operations/op-729
Retry-After: 2
Content-Type: application/json

{
  "operationId": "op-729",
  "state": "IN_PROGRESS"
}
```

The status endpoint must enforce auth and authorization, preventing anyone who knows an operation ID from reading another user's result. `Retry-After` is retry guidance, not a promise that processing finishes in two seconds.

## 13. Choosing Between Waiting or Returning Immediately

If requests typically finish in 30 ms, a duplicate request may wait up to 100 ms to get the result instead of returning `202`. However, the number of waiters must be bounded.

If a payment gateway takes 30 seconds or a refund takes hours, do not hold many HTTP connections/threads waiting on the same key. Return an operation ID and provide rate-limited polling/notifications.

Some applications use local single-flight: multiple requests in the same process share a `Future` waiting on one computation. This is a latency/resource optimization and **does not replace durable claims** across pods and restarts.

## 14. Leases, Worker Crashes, and Recovery

A worker may crash after claiming `K`. If `IN_PROGRESS` stays forever, all retries get stuck. Leases or state-based recovery are needed, but lease expiration must never be interpreted as the business operation not having occurred.

An atomic lease acquisition pattern:

```sql
UPDATE idempotency_operations
SET lease_token = lease_token + 1,
    lease_until = NOW() + INTERVAL '30 seconds',
    updated_at = NOW()
WHERE tenant_id = :tenant
  AND operation_type = :type
  AND idempotency_key = :key
  AND state = 'IN_PROGRESS'
  AND (lease_until IS NULL OR lease_until < NOW())
RETURNING lease_token;
```

The token prevents stale worker A from overwriting the local outcome after worker B takes over. However, A may already have sent the charge to the gateway; local DB fencing does not stop an external provider from receiving a delayed command. Provider-side idempotency and operation status queries are required.

### 14.1. Recovery Scanner

A background job can find aged `IN_PROGRESS` or `UNKNOWN` records, assign a new worker, check downstream status, continue with **the same original operation ID/key**, and update the outcome with a version guard.

Never delete the record and create a new intent; never retry with a new provider key. Recovery should have rate limits, backoff, and manual escalation if reconciliation fails.

## 15. Payment: Response Lost After Commit

Timeline:

```text
T1: Payment Pod A receives charge K, saves IN_PROGRESS.
T2: A calls Gateway with providerKey=P-729.
T3: Gateway charges successfully and commits.
T4: Gateway response is lost.
T5: A records UNKNOWN or crashes.
T6: Pod B receives client retry with K.
T7: B sees the same operation, DOES NOT create a new charge.
T8: Recovery queries Gateway by P-729/merchant reference.
T9: Gateway confirms charge.
T10: Payment saves COMPLETED + gateway transaction ID.
T11: Subsequent retries return the same payment result.
```

**A timeout is a communication signal, not proof that the business transaction failed.**

The downstream idempotency key must stay identical across retries and be durably persisted. If the provider supports idempotency only for a finite window, the service needs a status API, merchant reference, or reconciliation beyond that window.

### 15.1. Two Layers of Protection

- Local idempotency record prevents creating multiple Payment intents for the same key.
- Gateway idempotency/reference prevents multiple gateway attempts belonging to the same intent.

Neither replaces invariants on Order/Payment such as "an order has at most one active capture per policy" or "never refund more than captured".

## 16. Is Redis SET NX Enough?

A common pattern:

```text
SET idem:K processing NX PX 30000
```

This can temporarily curb concurrency, but **does not guarantee exactly-once on its own**:

- TTL can expire while the worker is still calling the gateway.
- Worker A is still running while worker B reclaims it.
- Redis failover/restart can lose state depending on persistence policy.
- Redis keys do not participate in a transaction with the business DB.
- Storing only a processing flag cannot replay outcomes.
- Deleting a lock without checking the owner token can delete another worker's lock.

Redis can serve as a terminal-outcome cache or supplementary rate limiter, yet a payment system still requires authoritative business state, unique constraints, provider operation references, and reconciliation.

### 16.1. Distributed Locks and Fencing

If using lease locks, require ownership tokens and fencing when the resource supports them. Once an old lease expires, the resource should reject the old token. If an external provider does not support fencing, use downstream idempotency/status queries; do not place all safety expectations on a lock.

## 17. Kafka/Message Consumers: Duplicate Delivery

A broker can redeliver the same event if the consumer commits business state and crashes before ACKing the offset:

```text
Broker -> RevenueConsumer:
  PaymentCaptured(eventId=E1, amount=150000)

Consumer:
  increment revenue 150000
  commit DB
  crash before ACK

Broker redelivers E1.
If processed again as a new event => revenue is double-counted.
```

An inbox/processed-event table:

```sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(120) NOT NULL,
    event_id VARCHAR(160) NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (consumer_name, event_id)
);
```

Consumer processes within the same local transaction if possible:

```text
BEGIN
  INSERT processed_events(consumerName, eventId)
      ON CONFLICT DO NOTHING

  Only if insert succeeded:
      UPDATE revenue_projection
  If conflict:
      skip business effect
COMMIT

ACK message after DB commit
```

The application must check `RETURNING`/affected rows; if it always executes `UPDATE projection` despite an `INSERT` conflict, the unique constraint does not protect the business effect.

### 17.1. Dedupe Per Consumer

The same `PaymentCaptured` event may need to be processed by both Reporting and Notification. Do not use a single global processed flag where Reporting processing first causes Notification to skip. Keys should include `consumerName`/`effectType` and `eventId`.

### 17.2. Duplicate vs. Out-of-Order

Two different `eventId`s belonging to the same aggregate can arrive out of order. Deduplicating event IDs does not stop an old state version from overwriting a newer one. Use aggregate version/sequence and expected-state guards; for delta events lacking versions, replay or fetch snapshots.

## 18. TTL, Retention, and Result Cleanup

Storing every raw response indefinitely increases storage and sensitive data risk. Yet deleting keys too early lets late retries create new side effects.

Consider:

- How long clients may retry or remain offline.
- Gateway idempotency retention.
- How long sagas/refunds can remain `PENDING`.
- Broker message retention and replay capability.
- Reconciliation/chargeback/dispute timeframes.
- Whether business operation uniqueness persists longer than the result cache.
- Sensitive data and compliance policies.

### 18.1. TTL Expiration Does Not Mean the Operation Never Happened

If key `K` is purged after one day yet the payment was captured, retrying `K` on day three must not silently create a new charge violating the contract. You can keep business references/unique constraints longer than the cache, retain a lightweight tombstone, or return `EXPIRED_KEY` with lookup/intentional-new-intent instructions.

### 18.2. Do Not Purge UNKNOWN Based Purely on Age

`UNKNOWN` may hold an executed payment lacking evidence. Reconcile and move it to terminal or keep an owned case—never wipe the trace and let old retries rerun.

## 19. Response Replay and Security Safety

An idempotency store can contain business history and user information. Principles:

- Authenticate and authorize before replaying outcomes.
- Scope by tenant/principal/operation type.
- Never allow user B to use user A's key to read a payment result.
- Do not store bearer tokens, passwords, PANs, or unnecessary sensitive data.
- Store logical outcomes or business IDs instead of large bodies when appropriate.
- Encrypt data and govern backups/logs/retention.
- Limit key length, payload size, and request rate to prevent abuse.
- Do not use raw keys/customer IDs as high-cardinality metric labels.
- Keep fingerprint algorithms compatible across rolling deployments.
- Define outcome access rights when a user's permissions are revoked.

**An idempotency key is not an access token.** Knowing a key does not grant permission to read the resource.

## 20. Java/Spring: Separating Responsibilities

Illustrative types:

```java
public record CreatePaymentRequest(
    String orderId,
    String amount,
    String currency
) {}

public enum ClaimDecision {
    CLAIMED, IN_PROGRESS, COMPLETED, KEY_CONFLICT, UNKNOWN
}

public record ClaimResult(
    ClaimDecision decision,
    String operationId,
    SavedOutcome outcome
) {}
```

The controller receives the request, checks auth and input. The application layer builds the canonical fingerprint, calls the atomic claim repository, and decides the response.

```java
public ApiResult submitPayment(
    AuthenticatedScope scope,
    String key,
    CreatePaymentRequest body
) {
    String fingerprint = fingerprintService.hash(
        "CREATE_PAYMENT", scope, body
    );

    ClaimResult claim = store.claimOrGet(
        scope.tenantId(),
        "CREATE_PAYMENT",
        key,
        fingerprint
    );

    return switch (claim.decision()) {
        case CLAIMED ->
            operationService.acceptAndSchedule(claim.operationId(), body);

        case IN_PROGRESS ->
            ApiResult.pending(claim.operationId());

        case COMPLETED ->
            ApiResult.replayed(claim.outcome());

        case KEY_CONFLICT ->
            ApiResult.conflict("Idempotency key reused with different payload");

        case UNKNOWN ->
            ApiResult.pendingReconciliation(claim.operationId());
    };
}
```

This is orchestration pseudocode, not production-ready code. You must ensure `acceptAndSchedule` is persisted together with the atomic claim/outbox or backed by recovery, along with exception mapping, versioning/fencing, validation, and tests. Never call an external gateway directly inside a transaction holding row locks.

## 21. Failure Windows to Handle

| Crash/Failure Point | Risk | Recovery Mechanism |
| --- | --- | --- |
| Before claim | No operation exists | Another request claims normally |
| After claim, before enqueue | Stuck `IN_PROGRESS` operation | Claim+outbox in same transaction or recovery scanner |
| After outbox commit, before publish | Command not sent | Dispatcher retry |
| After publish, before ACK | Command redelivered | Idempotent worker |
| Inside local DB transaction | Rollback/commit per DB | Atomic business write + result |
| After local commit, before HTTP response | Client unaware of success | Replay durable outcome |
| After sending external call, before provider response | `UNKNOWN` outcome | Same provider key + status query |
| After provider commit, before local result | Local record stale | Reconciliation |
| After result commit, before broker ACK | Duplicate message | Inbox/dedupe |
| Lease expires while old worker still active | Split execution | Local fencing + downstream idempotency |
| TTL expires then old retry arrives | Risk of second effect | Business unique key/tombstone/expired policy |

Key takeaway: a unique index in DB A does not stop two side effects at provider B if each attempt uses a different provider key.

## 22. Observability and Operations

Useful metrics:

| Group | Signals |
| --- | --- |
| Claim | First claims, conflicts, lock contention |
| Replay | Saved-result hits, lookup latency |
| Payload | Same key different fingerprint counts |
| State | Age and count of `IN_PROGRESS` |
| Recovery | Lease takeovers, stale worker rejections |
| Unknown | `NEEDS_RECONCILIATION` count and age |
| Provider | Status queries, idempotency conflicts |
| Messaging | Processed-event duplicates, outbox backlog, DLQ age |
| Business | Duplicate charge/refund incidents, unique orders |
| Storage | Row count, body size, expired rows, cleanup lag |
| Security | Cross-tenant replay denied, auth failures |

If multiple callers poll the same operation, use bounded polling, backoff/jitter, local single-flight, or notifications to reduce thundering herds. Never hold row locks while waiting on an HTTP gateway.

Alerts to have: `IN_PROGRESS` stuck beyond threshold; rising `UNKNOWN` payments; key fingerprint mismatches spiking after a client release; recovery scanner failing to drain backlog; business invariant violations even when the idempotency layer looks healthy.

Do not put idempotency keys, `customerId`, or `paymentId` into metric labels with unbounded cardinality. Use access-controlled traces/logs with retention.

## 23. Testing Concurrent Duplicates

### 23.1. 100 Requests with the Same Key

Send 100 concurrent requests with the same payload, auth scope, and key, distributed across multiple pods.

Expectations:

1. Only one business operation/resource is created.
2. No two payments or refunds exist.
3. Remaining requests receive `IN_PROGRESS` or the same outcome.
4. After completion, retries return the same business ID.
5. No cross-tenant or wrong-payload responses.

### 23.2. Same Key, Different Payload

Send 50 requests with amount 100,000 and 50 requests with amount 200,000 under the same key. Only one fingerprint wins the claim; the other group receives `KEY_CONFLICT`. No two charges are created, and one amount's response is never returned as the other amount's result.

### 23.3. 100 Different Keys

If they represent 100 valid intents, the system should not use a global mutex that unnecessarily serializes all requests, unless intentional concurrency/rate limits apply.

### 23.4. Two Pods Claiming Simultaneously

Force requests to Pod A and Pod B at the same time. A local map is insufficient; the unique constraint/durable store must decide one winner.

### 23.5. Local DB Crash

Kill before commit => order/outcome both roll back. Kill after commit before HTTP response => retry returns saved outcome.

### 23.6. Gateway Commit, Lost Response

Simulate a successful charge while dropping the response; client retry creates no new charge, and local `UNKNOWN` is reconciled.

### 23.7. Lease Takeover

Worker A hangs; worker B takes over; A resumes. A does not overwrite local state; external provider receives attempts under the same key.

### 23.8. Kafka Redelivery

Consumer commits projection before ACK and crashes. Redelivered message does not double-count revenue.

### 23.9. TTL and Rolling Deployments

Retry after expiration per contract; run v1 and v2 servers with the same key to verify fingerprint/canonicalization compatibility.

### 23.10. Unauthorized Replay

User B knows user A's key yet cannot read the outcome. Verify tenant isolation, key enumeration resistance, and response privacy.

## 24. Anti-Patterns to Avoid

1. **SELECT-then-INSERT without uniqueness:** both requests start the side effect.
2. **Using only ConcurrentHashMap:** fails across pods or restarts.
3. **Using only Redis lock TTL:** old worker can still run after expiry; outcome is not persisted durably.
4. **Storing only a processed boolean:** cannot replay resource/result after a lost response.
5. **Generating a new key per retry:** one intent becomes multiple transactions.
6. **Not fingerprinting the payload:** same key with a different amount is treated as success.
7. **Writing COMPLETED before business commit:** can report success when data rolled back.
8. **Holding DB transactions across network calls:** lock waits and connection pool exhaustion.
9. **Treating timeout as FAILED:** provider may have committed.
10. **Retrying external operations with a new provider key:** risk of duplicate charges/refunds.
11. **Treating expired lease as unexecuted:** old worker or provider may still be running.
12. **Storing every HTTP 500 as terminal:** masks transient errors and blocks recovery.
13. **Inbox deduping yet updating projection every time:** effect still duplicates.
14. **ACKing message before DB commit:** risk of losing events.
15. **TTL purging UNKNOWN:** loses evidence and opens the door to double effects.
16. **Skipping authorization on replay:** leaks results across users/tenants.
17. **Using key idempotency in place of business uniqueness:** different keys can still violate invariants.
18. **Not testing real concurrency:** sequential retries never expose claim-time races.

## 25. Pre-Production Checklist

1. Which business intent does `Idempotency-Key` identify?
2. Does scope include appropriate tenant, principal, operation type, and resource?
3. Which fingerprint detects same-key different-payload?
4. Does claim use a unique constraint or reliable atomic CAS?
5. Does `IN_PROGRESS` have clear wait/`202`/conflict behavior?
6. Is the stored result an HTTP response, logical outcome, or resource ID?
7. Do local business writes and outcomes commit in the same transaction?
8. Do long-running operations have durable claim + outbox/recovery?
9. Does downstream have idempotency keys and an operation status API?
10. Are timeouts after remote calls marked `UNKNOWN` instead of `FAILED`?
11. Does lease takeover include fencing and stale-worker protection?
12. Are retries/backoff bounded and preserving the same key?
13. Does TTL align with provider windows, offline retries, and reconciliation?
14. Are security/authorization enforced before result replay?
15. Does response storage apply PII minimization and retention?
16. Do Kafka consumers have inbox + atomic projection updates?
17. Have multiple pods, request bursts, crashes, and lost responses been tested?
18. Are there dashboards for `IN_PROGRESS`, `UNKNOWN`, replays, and key conflicts?
19. Do business uniqueness/invariants still protect when two keys differ?
20. Do clients understand `PENDING`, `COMPLETED`, `KEY_CONFLICT`, and `EXPIRED` statuses?

## 26. Practice Exercises

**Exercise 1 — Concurrent CreateOrder:** design the database table and transaction so 100 `POST`s with the same key create only one order. Describe the branch where A commits but the response is lost before reaching the client.

**Exercise 2 — Payment timeout:** Pod A charges `K`; gateway commits but response is lost; Pod B receives the retry. Define the state machine, provider key, and status query needed.

**Exercise 3 — Payload conflict:** same key but different amount. Design the fingerprint, error status, and logging without exposing sensitive data.

**Exercise 4 — Redis TTL:** a 10-second lock where the gateway sometimes takes 30 seconds. Diagram two workers running concurrently and propose durable protection.

**Exercise 5 — Refund concurrency:** two refund intents with two different keys both try to refund one capture. Protect total refundable amount with Payment's transaction/locking.

**Exercise 6 — Broker redelivery:** Reporting adds revenue and crashes before ACK. Design the inbox and transaction to avoid double-counting; explain why Notification is still allowed to process the same event.

**Exercise 7 — 24h TTL, 72h offline client:** propose expiration policy, unique business ID, status endpoint, and rules for late retries.

**Exercise 8 — Fault injection:** list each crash point: after claim, after outbox, after provider commit, before saved result, before HTTP response; state expected outcome and recovery mechanism.

## 27. Self-Check Questions

1. Why is a result cache alone insufficient against two requests arriving simultaneously?
2. How does an idempotency key differ from a request ID and a resource ID?
3. How does a unique index resolve the check-then-insert race?
4. How must same key with different amount be handled?
5. Why is tenant/owner scope critical when replaying outcomes?
6. How do `IN_PROGRESS`, `COMPLETED`, and `UNKNOWN` differ?
7. Why is bounded waiting safer than waiting indefinitely?
8. When should you store raw HTTP responses vs. logical outcomes?
9. Why should business writes and saved results share a local transaction?
10. Why should transactions not stay open while calling a payment gateway?
11. Does lease expiry prove an external effect has not happened?
12. Why does local DB fencing fail to protect an external provider?
13. When a provider commits and the response is lost, what must be done?
14. What does Redis `SET NX` help with and what does it lack?
15. How does in-memory single-flight differ from durable idempotency?
16. Why can Kafka redeliver an event after a consumer already committed?
17. What does per-consumer inbox deduplication achieve?
18. How can an overly short TTL cause duplicates?
19. Why must two different keys still protect business invariants?
20. Which tests prove concurrent duplicate handling across multiple pods?
21. Should every HTTP 500 be stored as a terminal outcome?
22. Why does knowing an idempotency key not grant permission to view the result?

## 28. Key Takeaways

- **Concurrent duplicate prevention starts with an atomic claim**, not an `IF` checking a cache.
- **A saved outcome is mandatory for safe retries**: clients can retrieve results even when the initial response is lost.
- **The same key requires the same scope and fingerprint**, never letting a different payload reuse old results.
- **Business state and results should be atomic in a local transaction** when possible; external side effects need durable operation references, downstream idempotency, and reconciliation.
- **`IN_PROGRESS` must have recovery**; an expired lease does not prove the old request failed to commit.
- **Timeouts differ from business failures**: keep `UNKNOWN` and query before deciding again.
- **Outbox/inbox help deliver commands and deduplicate**, not create system-wide exactly-once.
- **TTL, authorization, and data minimization** directly affect correctness and security.
- **Business invariants must still be protected** if two different keys touch the same resource.
- **Test concurrency across multiple pods, lost responses, and crashes**, not merely one sequential retry.

**Decisive question:** if two payment `POST`s with the same key hit two pods in the same millisecond, and the gateway charges yet the response is lost, can the system eventually return one payment result without issuing a second charge? To answer "yes", you must specify the atomic claim, transaction boundary, saved outcome, provider idempotency key, and recovery tests.
