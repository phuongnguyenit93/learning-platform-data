# Handling Undetermined Outcomes After Network Failures

## Lesson Objectives

In Microservices systems, a synchronous HTTP or gRPC call can end in a timeout or connection reset even when the receiver already completed the business operation. For instance, Ordering calls Inventory to reserve stock; Inventory writes the reservation to its database and prepares to reply, yet the connection drops. Ordering only sees a timeout; it **does not know whether the stock was reserved**.

This is the **unknown outcome / ambiguous result** problem. If the client retries as a brand-new request, the system risks creating duplicate orders, reserving stock twice, sending duplicate emails, or double-charging. If the client treats the timeout as failure and cancels downstream steps, state conflicts with the side effect that already occurred. If it waits forever, connections and threads remain pinned.

After this lesson, you will be able to:

- Distinguish transport failures, confirmed business rejections, and undetermined outcomes.
- Explain why timeouts, connection resets, and 500/502/503/504 do not prove rollback.
- Design stable operation identities, idempotency keys, status lookup endpoints, and state machines.
- Choose safe retries, reconciliation, compensation, and manual review appropriately.
- Guard concurrent retries, handle process crashes, and integrate with external PSPs.
- Apply these principles in Java/Spring Boot and test fault scenarios.

## 1. A Timeout Can Mask Success

~~~text
Ordering client                        Inventory service
       |                                        |
       | -- POST /reservations --------------> |
       |                                        | Validate request
       |                                        | Reserve stock
       |                                        | COMMIT
       | <--------- response lost ---- X       |
       |                                        |
       | ... Request timeout ...                |
       |                                        |
       ? Does the reservation exist yet?        |
~~~

The client only observes **receiving no reliable response within the deadline**. Several possibilities exist:

1. The request never left the client.
2. The request left the client but never reached the server.
3. The server received the request but has not started business execution.
4. The server was mid-processing when the connection dropped.
5. The server committed data but failed before constructing the response.
6. The server sent the response, yet a proxy or network dropped it.
7. The server called a downstream service that may have succeeded while its response was lost.

The exact same `SocketTimeoutException` can arise in many of these cases. Clients cannot deduce commit status from having finished writing request bytes or from wait duration.

~~~text
t0: Client sends request
t1: Gateway receives and forwards
t2: Server receives request
t3: Server validates and processes
t4: Side effect COMMIT
t5: Server sends response
t6: Client receives response

Network loss at t3, t4, t5, or t6 yields different business states.
~~~

**Principle:** Failing to receive confirmation of success differs from receiving confirmation of failure. Cancelling an HTTP request does not roll back committed transactions, sent emails, or in-flight PSP transactions.

## 2. Distinguishing Transport Failures from Business Failures

| What the Caller Sees | Valid Conclusion | Action |
| --- | --- | --- |
| 200/201 success per API contract | Business operation met its published commitment | Store resource/operation ID |
| Authoritative rejection, e.g., `OUT_OF_STOCK` | Deterministic business rejection | Handle business reason |
| HTTP 202 / `PENDING` | Server accepted; completion not yet certain | Poll progress |
| Timeout / connection reset | Outcome is `UNKNOWN` | Query status or idempotent retry |
| Gateway 502/503/504 | Downstream may have committed | Do not automatically treat as `FAILED` |
| HTTP 500 | Depends on actual failure point | Check contract and source of truth |
| GET status 404 on lagging replica | Insufficient proof operation never happened | Query authoritative source |

An HTTP 500 can occur after a database transaction committed yet before the response serialized. A PSP timeout can occur right after the PSP authorized funds. Therefore, technical exceptions are not business results.

In code, separate at least three outcome groups:
- **`SUCCEEDED`/`REJECTED`:** authoritative business conclusions.
- **`PENDING`:** confirmed in-progress processing.
- **`UNKNOWN`:** uncertain whether side effects occurred.

## 3. Why Do Microservices Make Ambiguous Outcomes Hard to Handle?

~~~text
Mobile app → API Gateway → Ordering → Payments → External PSP
                                  |
                                  +----> Inventory
~~~

Ordering enforces a 2-second timeout calling Payments; Payments waits up to 5 seconds on the PSP. Ordering hits its deadline and marks the order failed, while the PSP continues and authorizes the charge. Ordering's local transaction cannot roll back Payments' or the PSP's transaction.

Primary risks:
- Duplicate create: two Orders for one checkout.
- Double reservation: stock deducted twice.
- Double charge: the same amount charged under two references.
- Lost confirmation: UI shows failure while resources were actually created.
- Inconsistent workflows: services hold contradictory states.
- Retry storms: multiple layers retry simultaneously, amplifying load.
- Stuck operations: `PENDING`/`UNKNOWN` records with no recovery owner.

Solutions must specify **who owns the source of truth**, stable identity for one intent, and recovery mechanisms after synchronous requests stop waiting.

## 4. `UNKNOWN` Is a Valid Business State

Reference state machine:

~~~text
NEW -> SUBMITTED -----> SUCCEEDED
            |--------> REJECTED
            |--------> PENDING
            |--------> UNKNOWN
                          |
                          v
                     RECONCILING
                       /   |   \
                      v    v    v
                 SUCCEEDED REJECTED NEEDS_MANUAL_REVIEW
~~~

Meanings:
- `NEW`: business intent has an identity, not yet sent.
- `SUBMITTED`: send attempted, no final outcome yet.
- `PENDING`: authoritative source reports active processing.
- `SUCCEEDED`: confirmed business evidence of success.
- `REJECTED`: confirmed business rejection.
- `UNKNOWN`: outcome visibility lost.
- `RECONCILING`: actively checking the source of truth.
- `NEEDS_MANUAL_REVIEW`: beyond automated resolution.

Deadline expiration does not equal failure. While `UNKNOWN`, show "verifying" to users and let a background worker resolve it. State transitions must enforce version checks so a delayed `PENDING` callback never overwrites `SUCCEEDED`.

## 5. Stable Identity: One Intent, Multiple Attempts

Identifiers have distinct responsibilities:

| ID | Role |
| --- | --- |
| `traceId`/`requestId` | Tracks each individual network transmission |
| `idempotencyKey` | Identifies one business intent across all retries |
| `operationId` | Queries status and recovers an ongoing process |
| `resourceId` | Identifies the created Order/Payment/Reservation |

Example:

~~~http
POST /payments/authorizations
Idempotency-Key: checkout-471-authorize-v1
Content-Type: application/json

{"orderId":"order-471","amountMinor":159900,"currency":"VND"}
~~~

On timeout, the client reuses **the exact same key and intent** on retry. Never mint a new key merely because the new attempt has a fresh `requestId`.

Keys are typically scoped by `tenantId + operationType + idempotencyKey`. Identical keys across two tenants represent separate intents. Keys never replace authentication or authorization.

### 5.1. Never Reuse One Key for Different Payloads

If key `K` was sent first for `amount=100` and later reused for `amount=200`, the server must reject with a conflict error rather than returning the `amount=100` result as if `amount=200` succeeded.

Store a fingerprint computed over normalized business fields: tenant, operation type, `orderId`, `amount`, `currency`, `recipient`. Avoid hashing raw JSON bytes if whitespace or key order changes without altering semantics.

### 5.2. Key Retention Duration

If the server purges idempotency records after 24 hours while clients can retry after three days, duplicate side effects risk occurring. Match retention TTL to business lifecycles and provider windows. For financial operations, enforce durable unique business constraints alongside response cache TTLs.

## 6. Idempotency: Retries Must Not Duplicate Side Effects

For identical keys and payloads, the server must:
1. Claim the key atomically.
2. Assign one executor to perform the side effect.
3. Persist state and outcome.
4. Return the stored result or `PENDING` for duplicate requests.
5. Reject matching keys paired with different payloads.
6. Withstand concurrent retries and process restarts.
7. Propagate stable identity downstream or reconcile if downstream also creates side effects.

**Wrong:**

~~~java
for (int attempt = 0; attempt < 3; attempt++) {
    String key = UUID.randomUUID().toString();
    paymentClient.authorize(key, request);
}
~~~

Three attempts with three keys can become three separate payment intents. **Correct identity handling** generates one key before the first send and preserves it across all attempts:

~~~java
String stableKey = command.operationId();
// Retries and status inquiries both use stableKey.
~~~

Still, a stable key is only necessary, not sufficient; combine it with timeout budgets, backoff, conflict handling, and server contracts.

### 6.1. Databases Prevent Race Conditions

~~~sql
CREATE TABLE api_operations (
    tenant_id VARCHAR(80) NOT NULL,
    operation_type VARCHAR(80) NOT NULL,
    idempotency_key VARCHAR(160) NOT NULL,
    request_hash VARCHAR(128) NOT NULL,
    status VARCHAR(32) NOT NULL,
    resource_id VARCHAR(160),
    result_json TEXT,
    created_at TIMESTAMP NOT NULL,
    updated_at TIMESTAMP NOT NULL,
    PRIMARY KEY (tenant_id, operation_type, idempotency_key)
);
~~~

Within one database, claim the key, create the resource, and save the operation result inside a local transaction. If the key already exists, verify the fingerprint and return the recorded state. Unique constraints or atomic inserts are mandatory when two requests hit different pods concurrently.

Never check existence first and insert afterward without concurrency protection, as two threads can both observe the key missing. Per-JVM local caches also fail across multiple instances.

### 6.2. Crashes Mid-Execution

If the server persists `CLAIMED` and crashes before triggering the side effect, a recovery worker can resume. If it crashes after calling the PSP yet before recording the local result, the worker **must not assume nothing was sent**. It must query the provider using the stable reference before retrying.

Leases or owner tokens reduce concurrent worker contention, while still requiring safe handling if an old worker continues running past lease expiry.

## 7. Status Lookup Endpoints

An API can return an operation resource:

~~~http
POST /orders
Idempotency-Key: order-create-471

{"cartId":"cart-471"}
~~~

Response:

~~~http
HTTP/1.1 202 Accepted
Location: /operations/op-471
Retry-After: 2

{"operationId":"op-471","status":"PENDING"}
~~~

Client queries:

~~~http
GET /operations/op-471
~~~

Result:

~~~json
{"operationId":"op-471","status":"SUCCEEDED","resourceId":"order-471"}
~~~

However, if the `202` response itself was lost, the client may not know `op-471`. Solve this with one of three strategies:
- Client supplies a stable `operationId` or business resource ID upfront.
- Server supports querying status by idempotency key.
- Retrying with the same idempotency key returns the existing `operationId` and status.

A lookup endpoint relying solely on a server-generated ID returned in a potentially lost reply leaves a gap.

### 7.1. Meaning of `404`

A `GET` status query returning `404` might reflect read-replica lag, expired TTL cleanup, or unindexed provider records. Never infer "the side effect never happened" unless the contract explicitly guarantees it. Status queries require an authoritative data source, authorization, and defined retention.

### 7.2. HTTP Statuses Do Not Replace Business Statuses

- 200/201: succeeded per contract.
- 202: accepted for processing, may not be finished yet.
- 409: key or resource state conflict; include explicit error codes.
- 422: can express semantic validation errors per API design.
- 429: throttling; does not prove prior attempts never ran.
- 500/502/503/504: technical errors, can produce `UNKNOWN`.
- 404: meaningful only per endpoint contract and read-source guarantees.

## 8. Client Algorithm When Responses Are Lost

~~~text
Create durable business intent + stable key
                       |
                       v
                 Send request
                 /    |    \
                v     v     v
           Success  Rejected  Timeout / Unknown
                |     |       |
                v     v       v
               Done  Done  Mark UNKNOWN
                               |
                               v
                        Query status
                        /    |     \
                       v     v      v
                    Final Pending  Unavailable
                       |     |         |
                       v     v         v
                      Done Backoff  Reconcile /
                                   same-key retry
~~~

Rules:
- Persist identity and recovery parameters before the first send for critical workflows.
- Never change keys when retrying the same intent.
- Prefer querying status before retrying side effects unless the API explicitly guarantees idempotent replay.
- Separate business rejections from technical timeouts.
- Enforce retry budgets, overall deadlines, backoff, and jitter.
- Never convert `UNKNOWN` to `FAILED` merely because wait time expired.
- When automated verification fails, schedule reconciliation and manual review.

A reference policy might use a 500 ms connect timeout, 2-second request timeout, two retries with backoff, and an 8-second total budget. These values are illustrative; tune them to SLOs, workloads, and provider contracts.

### 8.1. Retry Storms

Gateway retrying 3 times, Ordering retrying 3 times, and Payments retrying 3 times multiplies load hitting the PSP. Designate which layer owns retries, propagate deadlines, cap attempts, and monitor retry rates. Circuit breakers shed load, yet never resolve the outcome of earlier ambiguous calls.

### 8.2. HTTP Methods Alone Are Insufficient

`GET` is usually safe to retry if genuinely read-only. `PUT`/`DELETE` have idempotent resource-state semantics when implemented properly; `POST` generally needs an idempotency key; `PATCH` depends on the patch operation. Even a `PUT` can send duplicate emails if secondary side effects lack protection. Inspect all business effects, not just the HTTP method name.

## 9. Java/Spring Boot Example: Classifying `UNKNOWN`

Application contract:

~~~java
public record AuthorizePaymentCommand(
    String orderId,
    long amountMinor,
    String currency,
    String operationId
) {}

public enum PaymentOutcome {
    AUTHORIZED, REJECTED, PENDING, UNKNOWN
}

public record PaymentResult(
    PaymentOutcome outcome,
    String paymentId,
    String reasonCode
) {}

public interface PaymentPort {
    PaymentResult authorize(AuthorizePaymentCommand cmd);
    PaymentResult findByOperationId(String operationId);
}
~~~

Coordinating use case:

~~~java
public final class StartPaymentUseCase {
    private final PaymentPort payments;
    private final PaymentOperationStore operations;

    public StartPaymentUseCase(
        PaymentPort payments,
        PaymentOperationStore operations) {
        this.payments = payments;
        this.operations = operations;
    }

    public PaymentResult start(AuthorizePaymentCommand command) {
        operations.recordIntentIfAbsent(command);
        try {
            PaymentResult result = payments.authorize(command);
            operations.recordResult(command.operationId(), result);
            return result;
        } catch (PaymentTransportException ex) {
            operations.markUnknown(command.operationId());
            return new PaymentResult(
                PaymentOutcome.UNKNOWN, null, "UNCONFIRMED");
        }
    }
}
~~~

This illustrates structure. The store must implement uniqueness, request fingerprinting, transactions, and concurrent state transitions; production systems also need reconciliation workers, retry budgets, and recovery if persisting `UNKNOWN` fails. Never catch business exceptions broadly and turn them into `UNKNOWN`.

Outbound HTTP adapter:

~~~java
public final class PaymentHttpAdapter implements PaymentPort {
    private final RestClient client;

    public PaymentHttpAdapter(RestClient client) {
        this.client = client;
    }

    @Override
    public PaymentResult authorize(AuthorizePaymentCommand cmd) {
        return client.post()
            .uri("/authorizations")
            .header("Idempotency-Key", cmd.operationId())
            .body(new PaymentRequest(
                cmd.orderId(), cmd.amountMinor(), cmd.currency()))
            .retrieve()
            .body(PaymentResult.class);
    }

    @Override
    public PaymentResult findByOperationId(String id) {
        return client.get()
            .uri("/authorizations/by-operation/{id}", id)
            .retrieve()
            .body(PaymentResult.class);
    }
}
~~~

This assumes Payments exposes matching DTOs. Production code requires timeouts, authentication, HTTP error mapping, transport DTOs, and explicit classification of which errors mean undetermined outcomes.

## 10. PSPs and External Side Effects

~~~text
Payments DB             Payments service              PSP
    |                          |                        |
    | Save PENDING             |                        |
    |                          | -- authorize key=K --> |
    |                          |                        | AUTHORIZED
    |                          | <-- response lost -- X  |
    |                          |                        |
    |                          v                        |
    |                        UNKNOWN                    |
~~~

No local DB transaction spans an external PSP. Payments must:
1. Persist durable intent and a stable merchant reference.
2. Send the same provider idempotency key if the PSP supports it.
3. Query status via the provider's lookup API/reference.
4. Verify signed webhooks and protect against replay attacks.
5. Deduplicate webhooks and guard state transitions.
6. If still unresolved, mark `RECONCILING` and schedule re-checks.
7. Escalate to audit/manual review upon expiration.

~~~text
UNKNOWN
   |
   v
Query PSP by stable reference
   |
   +-- AUTHORIZED -> Record success
   +-- REJECTED   -> Record business failure
   +-- PENDING    -> Query later
   +-- NOT FOUND / UNAVAILABLE
                       |
                       v
               Check provider semantics
                       |
                       v
               Retry inquiry with backoff
                       |
                       v
               Manual review if unresolved
~~~

`NOT FOUND` at a provider may simply reflect indexing lag. Providers may also expire idempotency caches after a window, so short-lived key caches never replace unique business identities and reconciliation.

## 11. Retry, Reconciliation, and Compensation

**Retry:** re-sending the same intent with a stable key. Safe only with an idempotent contract and retry budget.

**Reconciliation:** querying the authoritative source to learn the real effect of an earlier request. Usually the first step when outcomes are `UNKNOWN`.

**Compensation:** a new business action offsetting an earlier one: releasing a reservation, voiding an authorization, or refunding a capture. Compensation is not distributed SQL rollback; it too can time out and needs its own key and idempotency.

Examples:
- Authorize times out → query the PSP.
- PSP confirms `AUTHORIZED` yet the order must cancel → void per policy.
- PSP already `CAPTURED` → issue a refund via an operation with its own identity.
- Inventory reserved yet order placement was `REJECTED` → release stock.
- Release times out → query reservation status before resending.

Never invoke compensation unconditionally after a timeout while the original side effect's outcome remains unverified.

## 12. What Roles Do Sagas and Outboxes Play?

A checkout spans multiple steps: `Order(PENDING)`, `ReserveInventory`, `AuthorizePayment`, `ConfirmOrder`. If `ReserveInventory` times out, the coordinator holds `WAITING_INVENTORY_RECONCILIATION` rather than silently assuming Inventory failed. In choreography, consumers and domain owners must likewise resolve `UNKNOWN` via authoritative data.

Transactional outboxes prevent committing locally without publishing events:

~~~text
BEGIN
  Save Order(PENDING)
  Save OutboxEvent(OrderPlaced, eventId)
COMMIT

Relay -> Broker -> Consumers
~~~

Outboxes can deliver duplicate events, so consumers need idempotency/inboxes. An outbox does not verify whether a PSP executed a charge. Sagas require clear owners, state machines, deadlines, and handling for stuck workflows.

## 13. Domain-by-Domain Examples

**Order creation:** `POST /orders` times out while `order-471` already committed in DB. Retrying with the same checkout key returns `order-471` or its status rather than creating `order-472`.

**Stock reservation:** Inventory decremented available stock for `order-471` before dropping the reply. Use a reservation identity such as `orderId + sku + purpose`, a unique constraint, and `GET` reservation lookup. Retries never deduct stock twice; releases never restore stock twice.

**Payment:** PSP authorized successfully before dropping the reply. Use a stable merchant reference, `UNKNOWN`/`RECONCILING` state, PSP status queries, and authenticated webhooks. Never create a new payment.

**Email:** The provider may have sent the email while the reply was lost. Use provider `messageId`/idempotency if supported; otherwise accept and manage duplicate risk. Never promise exactly-once delivery when the provider cannot guarantee it.

**Read-only GET:** Safer to retry, yet still bound attempts and account for replica lag. A `GET` status returning `404` from a replica does not prove nonexistence.

**Refunds:** Refund request times out while the PSP may have refunded. Retrying with a fresh reference risks refunding twice. Preserve the original refund ID and reconcile.

## 14. Observability, Security, and Operations

Persist key operational fields per operation:
- `operationId`, idempotency key, tenant/merchant scope.
- Request fingerprint, `resourceId`, and downstream reference.
- `traceId`/`correlationId` per attempt.
- Status, attempt count, last error.
- `createdAt`, `deadlineAt`, `nextReconcileAt`.
- Version/sequence for safe concurrent transitions.

Never log tokens, payment card details, or unnecessary PII. Status endpoints must authenticate and enforce tenant authorization; possessing a key does not grant access.

Critical metrics:
- Count of `UNKNOWN` operations and time spent in that state.
- Timeout rates by endpoint and downstream.
- Operations requiring manual review.
- Reconciliation success/rejection rates.
- Blocked duplicate side effects; invariant violation counts.
- Retry attempts, p95/p99 latency, and queue/connection saturation.

Know who is on call when an operation exceeds its deadline and where the authoritative record lives for every transaction.

## 15. Fault-Scenario Testing

1. Request never reaches server: retries with the same key create at most one resource.
2. Response lost after `COMMIT`: client times out, yet retry returns the existing resource.
3. Two concurrent requests with the same key hit two pods: exactly one side effect.
4. Same key, different payload: returns conflict.
5. Crash after `CLAIMED` before side effect: worker recovers cleanly.
6. Crash after PSP executes before local result saves: queries provider, creates no second payment.
7. Late, duplicate, or out-of-order webhooks: state transitions remain idempotent.
8. Status endpoint returns `503` or lags behind primary: never concludes failure.
9. Idempotency cache TTL expires: unique business constraint still blocks duplicates.
10. Compensation times out: never releases or refunds twice.
11. Multi-layer retries: attempts stay bounded with no retry storm.
12. Deadline exceeded: fires alerts and routes to manual review.

Verify against business invariants: one checkout creates one order; one reservation deducts stock once; one payment intent captures once; final states never contradict each other.

## 16. Common Misconceptions

- "Timeout means failure": false, it only means no response arrived before the deadline.
- "HTTP 500 proves rollback": false, commit may already have completed.
- "Retry POST until 200": dangerous without a stable key.
- "Generate a fresh idempotency key on each retry": wrong for the same intent.
- "A Redis key cache is sufficient": unreliable alone due to TTLs, eviction, failover, and races.
- "`GET` status 404 proves nothing ran": unreliable due to replica lag or retention limits.
- "On timeout, compensate immediately": dangerous while original outcome is unknown.
- "Broker exactly-once guarantees HTTP PSP exactly-once": wrong scope.
- "Client closing connection rolls back server": not guaranteed.

## 17. Checklist for Side-Effecting API Design

- [ ] Have commit points and success semantics been identified?
- [ ] Do clients preserve a stable key across all retries?
- [ ] Are request fingerprints and tenant/operation scoping enforced?
- [ ] Does the server enforce atomic claims or unique business constraints?
- [ ] Do concurrent retries produce at most one side effect?
- [ ] Is there a status endpoint/lookup by key when responses are lost?
- [ ] Do status queries read from an authoritative source with clear retention?
- [ ] Are timeouts/5xx prevented from immediately collapsing into business `REJECTED`?
- [ ] Are total deadlines, retry budgets, backoff, and jitter configured?
- [ ] Do external providers support references and reconciliation?
- [ ] Are webhooks authenticated, deduplicated, and safe when arriving late?
- [ ] Do `UNKNOWN` workflows have owners, timers, and manual review?
- [ ] Do compensations have dedicated operation IDs and idempotency?
- [ ] Are audit logs, metrics, traces, and fault-injection tests in place?

## 18. Case Exercises

**Exercise 1:** `POST /orders` times out, yet `order-471` was created. How can the client retry without creating `order-472`? Hint: stable checkout key, unique constraints, returning stored results, or status queries.

**Exercise 2:** Inventory reserve succeeds before dropping the reply. Retrying deducts stock a second time. What is the root cause and fix? Hint: missing idempotent reservation business key and atomic state handling.

**Exercise 3:** PSP returned `AUTHORIZED` before dropping the reply; a webhook arrives one minute later. How should backend/UI behave? Hint: `UNKNOWN`/`RECONCILING`, query by existing reference, never create a new intent.

**Exercise 4:** Two requests share the same key with `amount=100` and `amount=200`. How must the system react? Hint: request fingerprint conflict.

**Exercise 5:** `GET` status from a replica returns `404` while primary holds `PENDING`. Can we conclude payment never occurred? Hint: no; query the authoritative source.

**Exercise 6:** A refund times out and the coordinator considers issuing a refund under a new reference. What is the risk? Hint: double refund; reconcile the original refund first.

## 19. Conclusion

In synchronous Microservices communication, **a lost response is not proof of business failure**. Side effects may have already committed while the caller observes only a timeout, connection reset, or gateway error.

Reliable systems require **stable operation identities**, **idempotency keys with atomic claims**, **durable operation state**, **authoritative status lookups**, **bounded retries**, **reconciliation**, and **controlled compensation**. `UNKNOWN` is a first-class state to track until resolved—not an error to blindly rewrite as `FAILED`.

Whenever the outcome of a side-effecting operation is uncertain, preserve the original identity and verify before creating any new operation.
