# Handling Unknown Outcomes and Reconciling Before Retrying

> **Context:** Microservices · Concurrency and Idempotency  
> **Focus:** When a call times out, loses connection, or a process crashes mid-flight, the system must verify the actual business impact before allowing a retry of an operation with side effects.

## 1. Why Is "Not Receiving a Result" Different from "Execution Failed"?

In distributed systems, the **business outcome** and **observability of that outcome** are two different things. A client can send a request successfully, and the server can write to its database or call a payment service successfully, yet the response never returns to the client. A timeout error proves only that the waiting party **did not receive a response within the deadline**, not that the operation never happened.

Example with a payment service:

1. Order Service receives a request to pay for order **ORD-1001** and calls the Payment Provider with idempotency key **pay:ORD-1001:v1**.
2. The provider creates the transaction and charges the funds successfully.
3. The connection drops before Order Service receives the transaction ID.
4. Order Service only sees a timeout. If it immediately creates a new request with a different key, the customer can be charged twice.

This also happens with order creation, reservations, sending emails, warehouse dispatch, refunds, REST API calls, message processing, and transaction commits. 502/503/504 errors, lost message-broker acknowledgments, and process crashes can all leave **the actual outcome unknown**.

**Core principle:** Do not equate **UNKNOWN** with **FAILED**. An operation whose outcome is unknown must undergo **reconciliation** against an authoritative source before any retry that could produce additional side effects.

## 2. Classifying Outcomes and Permission to Retry

| Outcome Type | Observed Evidence | Action |
|---|---|---|
| **SUCCEEDED** | Authoritative source confirms the business effect occurred | Save final result, return same result to duplicate requests, publish event after saving state |
| **FAILED_FINAL** | Authoritative source confirms terminal failure or request rejected before any side effect | End the operation; doing new business requires a new decision and new identity |
| **RETRYABLE_NO_EFFECT** | Clear guarantee the request did not execute and created no side effect | Can retry per policy, reusing the exact business identity and idempotency key |
| **PENDING** | Provider accepted and is processing | Wait for callback or poll status; do not submit a new operation |
| **UNKNOWN** | Timeout, lost ACK, crash, local and remote states out of sync, or lookup result insufficiently reliable | Record uncertainty, lock duplicate-inducing actions, schedule reconciliation |
| **NEEDS_REVIEW** | Multiple reconciliations still lack evidence, or conflicting transactions detected | Escalate to controlled operational handling; do not auto-retry |

An HTTP 200 is not enough to declare business completion if the body only says **accepted**. HTTP 202 usually confirms only receipt of work. Conversely, timeouts/5xx **do not automatically** mean failure. A 4xx status counts as **FAILED_FINAL** only if the API contract guarantees the request was rejected before side effects; some systems can still return an error after an effect has occurred.

## 3. Identifiers That Must Remain Stable

To know whether two requests share the same meaning, the system should separate ID types:

- **businessOperationId:** identifies one business intent, e.g., **payment:ORD-1001**. This is the foundation against duplicate execution across retries.
- **idempotencyKey:** key used by the receiver to return the same result or prevent repeating the same side effect. Generate a new one only for genuinely new business; never create a new key just because of a timeout.
- **requestFingerprint:** hash of parameters affecting business semantics (tenant, order, amount, currency, target...). If the same key has a different payload, reject explicitly, e.g., with 409.
- **providerRequestId/providerTransactionId:** query key or transaction ID of the external system, persisted as soon as obtained and used for reconciliation.
- **attemptId/traceId:** identifies each transmission or processing attempt, for investigation. They **can change** across retries without replacing `operationId`/`idempotencyKey`.

Uniqueness scope must be explicit, e.g., **tenant_id + operation_type + idempotency_key**. Intentional new transactions (second partial refund, new payment installment) need a new `operationId` per business rules. Technical retries must reuse the old ID.

> **Important limit:** Provider idempotency may only be retained for a limited period. After the key expires, resending the same key does not guarantee duplicate prevention. Beyond the guaranteed window, prefer lookup/reconciliation and manual intervention over automatic resending.

## 4. Recovery State Model

One way to model each business operation:

~~~text
NEW
  └─ record valid intent ─▶ PROCESSING
                               ├─ evidence of success ─▶ SUCCEEDED
                               ├─ evidence of terminal failure ─▶ FAILED_FINAL
                               ├─ provider accepted, unfinished ─▶ PENDING
                               └─ lost outcome / crash / timeout ─▶ UNKNOWN
PENDING ── callback or query ─▶ SUCCEEDED | FAILED_FINAL | UNKNOWN
UNKNOWN ── reconcile ─▶ SUCCEEDED | FAILED_FINAL | PENDING
UNKNOWN ── confirmed definitely no side effect ─▶ PROCESSING (retry same key)
UNKNOWN ── reconciliation expired / conflict ─▶ NEEDS_REVIEW
~~~

**The UNKNOWN state must be persisted durably**, not held merely in thread memory. If state fails to save after the call, a recovery job must detect **PROCESSING records with expired leases** and treat them as **suspect**, never assuming they failed. **PROCESSING** describes work in progress; **SUCCEEDED** describes a proven outcome.

Terminal states should not automatically regress just because an old message arrives late. If a callback conflicts with an already confirmed outcome, preserve the evidence and route to discrepancy handling.

## 5. Safe Workflow When Receiving an Unknown Outcome

~~~mermaid
flowchart TD
    A["Send operation with stable operationId and idempotencyKey"] --> B{"Reliable terminal response received?"}
    B -->|Yes| C["Save terminal state and result"]
    B -->|No| D["Record UNKNOWN or mark attempt overdue"]
    D --> E["Inspect local records, provider, ledger, callbacks"]
    E --> F{"What does the authoritative source conclude?"}
    F -->|Succeeded| G["Save SUCCEEDED, reuse result"]
    F -->|Terminally failed| H["Save FAILED_FINAL"]
    F -->|In progress| I["Wait and schedule next reconciliation"]
    F -->|No side effect and retry allowed| J["Retry with same operationId/key"]
    F -->|Insufficient evidence or conflict| K["Keep UNKNOWN or transition to NEEDS_REVIEW"]
    I --> E
    J --> B
~~~

**Step 1 — Preserve intent before side effects.** Save an operation record with payload fingerprint, key, operation type, tenant, and start time. Use a DB unique constraint so two concurrent requests cannot create two logical operations.

**Step 2 — Call the external system with a stable key.** Avoid keeping a DB transaction open across the network call. Competing workers must use claim/lease or compare-and-set (CAS) on the record; when a lease expires, a new worker must reconcile the prior state before calling again.

**Step 3 — On timeout/lost outcome, record uncertainty.** Save the technical error, `attemptId`, timestamp, correlation ID, and next reconciliation time. Do not create a new operation to "run again just to be sure".

**Step 4 — Gather evidence from the right sources.** Check the operation record and transaction/ledger; call lookup APIs by idempotency key, merchant reference, or provider transaction ID; process authenticated webhooks; inspect outbox/inbox, audit logs, and related resource states. Prioritize the authoritative source for the side effect in question.

**Step 5 — Decide based on evidence.** If completed, sync local state and return the result; if pending, wait; if definitely no side effect occurred and the contract permits, retry with the same key. If lookup returns **not found** while remote data syncs with lag, that is **not enough** to conclude it never ran.

**Step 6 — Conclude or escalate.** Cap reconciliation attempts and duration; log why a conclusion could not be reached, fire alerts, and escalate to controlled handling. Never use a rule like "N timeouts equals failed" without business evidence.

## 6. Data Design for Tracking Intent and Evidence

Minimal PostgreSQL table example, illustrating concepts only:

~~~sql
CREATE TABLE business_operations (
    id                  UUID PRIMARY KEY,
    tenant_id           VARCHAR(80) NOT NULL,
    operation_type      VARCHAR(40) NOT NULL,
    idempotency_key     VARCHAR(180) NOT NULL,
    request_fingerprint VARCHAR(128) NOT NULL,
    status              VARCHAR(32) NOT NULL,
    provider_request_id VARCHAR(180),
    provider_txn_id     VARCHAR(180),
    result_payload      JSONB,
    attempt_count       INTEGER NOT NULL DEFAULT 0,
    version             BIGINT NOT NULL DEFAULT 0,
    next_reconcile_at   TIMESTAMPTZ,
    last_error_code     VARCHAR(100),
    created_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, operation_type, idempotency_key)
);
CREATE INDEX idx_operation_reconcile
    ON business_operations (status, next_reconcile_at);
~~~

Field notes:

- **result_payload** stores enough result data to return to duplicate requests once finished; avoid recreating side effects just to obtain a response.
- **version** supports conditional updates and prevents stale workers from overwriting newer results.
- **next_reconcile_at**, **attempt_count**, **last_error_code** support scheduling and monitoring.
- **provider_txn_id** supports investigation and dedup; consider a unique constraint per tenant/provider if the business contract allows.
- **status** reflects the business conclusion, not merely the latest HTTP status.

CAS example so only one worker transitions from `UNKNOWN` to `PROCESSING` after **evidence already permits retrying**:

~~~sql
UPDATE business_operations
   SET status = 'PROCESSING',
       version = version + 1,
       attempt_count = attempt_count + 1,
       updated_at = now()
 WHERE id = :operation_id
   AND status = 'UNKNOWN'
   AND version = :expected_version
 RETURNING id, version, idempotency_key;
~~~

If 0 rows return, another worker already changed state; re-read current outcome. CAS **does not prove** retrying is safe: the condition "no side effect occurred or provider guarantees the same key is safe" must be verified first. In production systems, also store lease owner, lease expiry, or fencing tokens to handle dead workers and prevent concurrent execution.

## 7. Implementation Pattern in a Java/Spring Flow

Pseudocode below depicts processing order without depending on a specific provider SDK:

~~~java
PaymentResult pay(PaymentCommand command) {
    Operation op = operationStore.findOrCreate(
        command.tenantId(),
        "PAYMENT",
        command.idempotencyKey(),
        fingerprint(command)
    ); // Unique constraint and fingerprint check must be atomic.

    if (op.isFinal()) {
        return op.savedResult(); // Stable response for duplicates.
    }
    if (op.isPendingOrUnknown()) {
        return PaymentResult.accepted(op.id()); // Client tracks operation.
    }

    // Claim operation via CAS/lease; only one executor runs.
    if (!operationStore.tryClaim(op.id(), op.version())) {
        return PaymentResult.accepted(op.id());
    }

    try {
        ProviderResult response = paymentProvider.charge(
            command.amount(), command.currency(), op.idempotencyKey()
        );

        if (response.isTerminalSuccess()) {
            operationStore.completeSuccess(op.id(), response);
            return PaymentResult.success(response.transactionId());
        }
        if (response.isTerminalFailureWithEvidence()) {
            operationStore.completeFailure(op.id(), response);
            return PaymentResult.failed(response.reason());
        }

        operationStore.markUnknown(op.id(), "REMOTE_NOT_TERMINAL");
        return PaymentResult.accepted(op.id());
    } catch (TimeoutException | ConnectionException ex) {
        operationStore.markUnknown(op.id(), "RESPONSE_NOT_OBSERVED");
        return PaymentResult.accepted(op.id());
    }
}
~~~

This is **pseudocode**, not copy-paste runnable Java: exception names, repos, mappers, transactions, and responses must match the real system. The decisive rule is **network exceptions lead to UNKNOWN**, while retries go through a reconciliation worker. If the process dies before calling **markUnknown**, a watchdog detects overdue `PROCESSING`/leases and routes them to reconciliation.

A **reconciliation worker** can operate as follows:

~~~text
reconcile(operation):
  claim via lease/CAS
  load saved provider reference and idempotency key
  query authoritative transaction source
  if SUCCEEDED with evidence matching amount/currency/order:
      finalize local state via CAS
      write outbox event once in same transaction
  if FAILED_FINAL:
      persist terminal failure via CAS
  if PENDING or inconclusive result:
      schedule next reconciliation with backoff + jitter
  if confirmed no-effect per provider contract:
      allow retry with exact same key, within idempotency window
  if data conflicts or recovery threshold exceeded:
      transition to NEEDS_REVIEW, alert, preserve full evidence
~~~

**Transaction boundary:** Commit only local data and outbox inside the service's DB transaction. Calling the provider lies outside that transaction, leaving a window where crashes can happen. That is why intent records, stable keys, and reconciliation are necessary; you cannot wrap an HTTP call in **@Transactional** and pretend both systems are atomic.

## 8. End-to-End Payment Reconciliation Example

Suppose order **ORD-1001** totals **590,000 VND** with a single payment intent. Operation is created with:

~~~json
{
  "operationId": "payment:ORD-1001",
  "idempotencyKey": "pay:ORD-1001:v1",
  "amount": 590000,
  "currency": "VND",
  "status": "PROCESSING"
}
~~~

| Point | Reality at Provider | What Order Service Sees | Safe Action |
|---|---|---|---|
| T0 | No transaction yet | Saved operation `PROCESSING` | Call charge with fixed key |
| T1 | Charge succeeds, code P-7788 | Connection times out | Save `UNKNOWN`, return `operationId` |
| T2 | Transaction P-7788 exists | Reconciler looks up by key/merchant reference | Verify amount/currency/order match |
| T3 | No extra charge needed | Update `SUCCEEDED` and write `PaymentSucceeded` to outbox | Downstream consumer handles event by `eventId` |
| T4 | No new transaction | Client resends same key or `GET`s status | Return pre-saved result P-7788 |

If the provider returns **PENDING**, do not emit **PaymentSucceeded**. If the lookup API returns **NOT_FOUND** right at T2, understand the provider's consistency model and replication lag; an immediate negative lookup does not yet prove no charge occurred. When reliable lookup is absent and idempotency is unguaranteed, escalating to manual handling is usually safer than auto-retrying charges.

### Concurrent Requests Case

Clients A and B both send **pay:ORD-1001:v1**. The unique constraint allows only one operation; the other request reads the existing state. CAS/lease lets only one worker execute; others receive the same `operationId` and pending/success status. If the key matches yet amount differs, reject for fingerprint mismatch—never reuse the old amount's result.

## 9. HTTP API and Client Experience

An asynchronous API can expose:

~~~http
POST /payments
Idempotency-Key: pay:ORD-1001:v1

HTTP/1.1 202 Accepted
Location: /operations/payment:ORD-1001
Retry-After: 3
~~~

~~~http
GET /operations/payment:ORD-1001

HTTP/1.1 200 OK
Content-Type: application/json

{
  "operationId": "payment:ORD-1001",
  "status": "UNKNOWN",
  "message": "Verifying transaction outcome"
}
~~~

Clients should persist **operationId and idempotencyKey** across refreshes/restarts, using `GET` status or asynchronous notifications to track progress. If `POST` times out, query the operation first; if resending `POST` is necessary, **keep the exact same key and payload**. UI must not show "payment failed" when the service only knows `UNKNOWN`; nor show "paid" when merely accepted. `Retry-After` prevents aggressive client polling.

The system must set operation/result retention long enough to cover client retry windows, transaction settlement times, and provider idempotency windows.

## 10. Reconciling When Operations Span Multiple Side Effects

An ordering flow can involve **inventory hold → payment → event emission**. Do not return a generic "failed" and rerun the entire chain if only the final ACK was lost.

- Each step has its own identifier and state, e.g., **reservation:ORD-1001** and **payment:ORD-1001**.
- Use a **Saga** to coordinate steps with compensating actions (release reservation/refund) based on evidence of each step's state; compensation does not replace reconciliation, and compensating actions themselves must be idempotent.
- **Transactional Outbox:** When committing **SUCCEEDED**, simultaneously write an outbox event in the same local transaction. Publishers can emit duplicates due to lost ACKs, so consumers need deduplication.
- **Inbox/Dedup:** Consumers save processed **eventId**s with a unique constraint in the same transaction as local side effects; ACK messages only after commit. Lost ACKs can cause broker redeliveries, yet business effects must never run twice.
- **Compensation:** Refund only with evidence the charge actually occurred and business rules call for it; never refund "just in case" merely because a lookup returned nothing yet.

A broker's or database's **exactly-once** claim does not guarantee **exactly-once effects across HTTP providers, brokers, and independent DBs**. The practical goal is **at-least-once delivery + idempotent processing + reconciliation + durable evidence**.

## 11. Pitfalls with "NOT_FOUND", Retries, and Concurrency

### 11.1. A Negative Lookup Is Not Always Proof of No-Effect

A charge request may sit in a queue, have just committed with search-index sync lag, or trigger a delayed callback. If **query → NOT_FOUND → second charge** runs before the old operation becomes visible, a double charge still occurs.

Auto-retry only when one of these guarantees holds: (a) the provider has active idempotency for the exact same key, or (b) the provider gives an authoritative final answer that the old operation created no side effect. "Not visible" or "waited 10 seconds" is insufficient.

### 11.2. TTLs and Safe Retry Windows

If a provider forgets keys after 24 hours while a recovery job runs at hour 36, resending the same key can create a new transaction. Track **idempotency_expires_at** or business deadlines. Once guarantees expire, route to lookup/investigation rather than blind retries.

### 11.3. Lease Expires While Old Worker Keeps Running

Worker A calls the provider slowly; lease expires; Worker B takes over. DB CAS blocks overwriting local state, yet **cannot block two external HTTP calls** if both workers send different keys. Both must share the same durable key; where supported, use fencing tokens or explicit versioned claims. Worker A timing out does not prove its effect failed to occur.

### 11.4. Duplicate, Late, or Out-of-Order Webhooks

Webhooks must be authenticated, deduplicated by `eventId`, and matched against transaction/order/amount. A **PENDING** event arriving after **SUCCEEDED** must not overwrite terminal state. Conflicting states require preserving history and investigation.

## 12. Retry Policies and Reconciliation Operations

**Retries for technical errors** remain useful when classified: `GET`/status lookups can usually be retried safely within limits; side-effecting `POST`s retry only when idempotency contracts and evidence permit.

A reference schedule for a reconciler: run after **5 seconds → 15 seconds → 45 seconds → 2 minutes → 5 minutes**, with jitter, max attempt caps, and deadlines per business SLA. These are illustrative; tune to provider latency, rate limits, consistency windows, and quotas. Honor `Retry-After` on 429; 5xx from lookups merely extends waiting rather than concluding `FAILED`.

Metrics to monitor include `UNKNOWN`/`PENDING` operation counts, **max UNKNOWN age**, time to final resolution, reconciliation success rate, manual intervention rate, prevented duplicates, fingerprint conflicts, provider lookup errors, and operations stuck after restarts. Logs/traces must link `operationId`, `attemptId`, `providerRequestId`, `providerTxnId`; avoid logging card numbers or sensitive details.

Operational tooling should let operators view **timelines and evidence**, re-query providers, mark resolved with documented results, and raise alerts. A manual **"Retry" button** must also pass through idempotency/reconciliation guards rather than invoking side effects directly.

## 13. Distributed Failure Testing Scenarios

| Injected Failure Scenario | Expected Outcome |
|---|---|
| Provider charges successfully but response is cut | `UNKNOWN` → lookup confirms `SUCCEEDED`; only one charge |
| Timeout before provider receives request | Wait for no-effect proof or retry same key per provider guarantee |
| Process dies after provider success before local commit | Watchdog finds overdue `PROCESSING`; reconciles and completes |
| Two requests with same key arrive concurrently | One operation, one side effect; second gets same result/status |
| Same key with different amount | Conflict rejected; wrong result never reused |
| Provider lookup returns temporary `NOT_FOUND` then transaction appears | No duplicate charge during sync-lag window |
| Broker redelivers event due to lost ACK | Consumer processes side effect once via inbox/unique |
| `SUCCEEDED` webhook arrives before `PENDING` webhook | Status never downgraded from `SUCCEEDED` to `PENDING` |
| Worker lease expires and another worker claims job | CAS/lease protects local state; same idempotency key protects provider |
| Provider idempotency key expired | Do not auto-resend without no-effect evidence |
| Provider returns two distinct transactions for one logical operation | Conflict alert, `NEEDS_REVIEW`, full evidence preserved |

Use fault injection to sever connections right after provider processing, kill processes between commits, delay callbacks, and run parallel workers. Observe **actual side-effect counts**, **correct final states**, **post-restart recoverability**, and **never losing track of UNKNOWN**; inspecting HTTP responses alone is insufficient.

## 14. Implementation Decision Rules

1. **Clearly define "done"** for each operation and choose its authoritative source (payment ledger/provider, inventory owner, shipping provider...).
2. **Persist intent durably before external side effects**; use unique `operationId`/`idempotencyKey` and validate fingerprints.
3. **Separate technical attempts from business operations.** Timeouts change only observed state, never spawning new business operations.
4. **Protect concurrency** with DB unique constraints + CAS/leases; reuse the idempotency key at the side-effect executor.
5. **Reconcile before retrying.** Retry only with active idempotency guarantees or reliable confirmation of no side effects.
6. **Maintain durable UNKNOWN/PENDING states**, recovery jobs, evidence logs, deadlines, and manual escalation paths.
7. **Deduplicate end-to-end** using outbox/inbox, idempotent callback handling, and monotonic state transitions.
8. **Report truthfully to clients:** when unconfirmed, state that verification is underway and provide an `operationId` for tracking.

### Self-Check with One Question

**"If the operation actually succeeded yet every response was lost, will the next run of the system create an extra side effect?"**

A safe design proves via stable identifiers, durable records, concurrency constraints, and reconciliation workflows that the answer is **no**, even across process crashes, message redeliveries, or two workers running concurrently.
