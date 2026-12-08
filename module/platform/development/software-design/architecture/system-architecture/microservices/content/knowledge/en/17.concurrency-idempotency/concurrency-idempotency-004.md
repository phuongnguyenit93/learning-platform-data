# Key Retention Windows and Behavior When Reusing Keys with Different Content

> **Principle:** An idempotency key helps the system recognize repeated submissions of **the same business intent**, especially when clients time out, lose responses, or automatically retry. A safe design must clearly define **in what scope the key is valid, until when it is retained, which requests count as equivalent, and how to handle the same key sent with different content**. You should never silently execute the second request or return an old success for a different payload. At the same time, **an expired key does not mean the prior business effect has vanished**.

This lesson belongs to the **Concurrency and Idempotency** area of microservices architecture. It focuses on idempotency for write commands (ordering, payments, inventory holds, refunds, job creation), TTL/retention policies, request fingerprinting, race-condition prevention, and predictable API behavior.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish idempotent commands, idempotency keys, request fingerprints, business operation IDs, and retries.
2. Explain why a timeout or lost HTTP response does not prove a request was not processed.
3. Design key scope by tenant, principal, API operation, and business intent.
4. Choose retention windows/TTLs based on **retry duration and request reappearance likelihood**, rather than arbitrarily.
5. Separate the retention duration of **deduplication decisions** from reservation holds, processing leases, and business data retention.
6. Define behavior for same key + same payload, same key + different payload, or same key while the first request is still processing.
7. Design atomic claims, durable result storage, cleanup, crash handling, cross-replica races, and fingerprint versioning.
8. Implement patterns in Java/Spring Boot and relational databases, and evaluate Redis as a cache/supporting layer.
9. Test concurrency, TTL boundaries, request mismatches, rollbacks, retry storms, and external provider operations.
10. Design honest status-reporting APIs/UX and protect against duplicate business effects.

## 2. Opening Scenario: Client Timeout After Server Processing

A customer clicks **Pay**. The app sends a command:

~~~http
POST /payments
Idempotency-Key: pay-cart-77-attempt-1
Content-Type: application/json

{
  "orderId": "O-77",
  "amountMinorUnits": 390000,
  "currency": "VND"
}
~~~

The Payment Service may have recorded the transaction successfully, yet the response is lost:

~~~text
Mobile client                   Payment Service              Payment DB
      |                               |                          |
      |---- POST /payments ---------->|                          |
      |                               |----- transaction ------->|
      |                               |<----- COMMITTED ---------|
      |                               |                          |
      |        X response lost        |                          |
      |                               |                          |
      |---- retry same request ------>|                          |
      |                               |                          |
      |<--- same operation result ----|                          |
~~~

If the server treats the retry as a new payment, the customer can be charged twice. If the server only checks "same body" without a key/atomic uniqueness, two simultaneous requests can still slip through.

**What must be guaranteed:** Within the committed window, the same idempotency key in the same scope and with the same intent must refer to **the same operation**. Retries must not produce additional identical business effects.

### 2.1. Three Scenarios That Must Be Separated

| Scenario | Example | Behavior That Should Be Defined |
| --- | --- | --- |
| Same key, same valid intent/payload | Client retries after timeout | Return stored result or processing status; do not execute command a second time |
| Same key, semantically different content | Same key but amount changes from 390000 to 490000 | Reject mismatch/conflict; **do not** process new payload under old key |
| Different key, identical content | Customer sends two payment commands with different keys | Idempotency key alone cannot tell whether these are two intents or duplicates; need appropriate business invariants/IDs |

Do not equate "unique key" with "only one transaction per order" unless a corresponding **business uniqueness constraint** exists. An Order may legitimately have multiple payment attempts per contract, or allow only one capture. The rule belongs to the Payment domain.

## 3. What Exactly Is Idempotency?

An operation is **idempotent** when repeated calls with the same intent do not add extra business effects beyond the first success, per the defined contract.

Examples:
- A `PUT` updating a resource to the same state can be idempotent at the resource-state level, depending on secondary side effects.
- A normal `POST /orders` may create two orders if called twice.
- A `POST /orders` with an idempotency key and server-side deduplication ensures **one order-creation intent** is effectively processed once within a scope/window.
- A duplicate webhook event must not double-count revenue or send notifications twice outside policy.

### 3.1. An Idempotency Key Is Not an Operation ID

An **idempotency key** is usually generated by the caller to prove two requests are retries of the same intent. An **operation ID** is managed by the server to query the status of accepted work. Key → `operationId` can be mapped.

Example:

~~~json
{
  "operationId": "OP-1001",
  "paymentId": "PAY-1001",
  "status": "PROCESSING"
}
~~~

The client can retry using the idempotency key or poll using `operationId`. Never force clients to hold HTTP connections open just to learn the outcome of a long-running job.

### 3.2. A Key Does Not Prove Identical Content

Two requests can share a key due to bugs, copy/paste, object reuse, retries after a user edits a form, or attacks. Therefore, the server usually needs a **request fingerprint** attached to the idempotency record.

### 3.3. A Key Alone Does Not Prevent Duplicates Without Atomic Enforcement

Incorrect code pattern:

~~~java
if (!repository.existsByKey(key)) {
    createPayment();        // Two requests can both pass the check
    repository.save(key);
}
~~~

This is a check-then-act race. You must rely on atomic mechanisms like unique constraints, `INSERT ... ON CONFLICT`, Redis `SET NX` with proper durability conditions, or owner-controlled transactions/locks. For external side effects, separate design is needed because database transactions do not span HTTP providers.

## 4. Defining Key Scope

Keys should not be treated as global identifiers without explicit intent and design. A common rule is:

~~~text
Dedup identity =
  (tenantId, operationType, idempotencyKey)
~~~

Some systems also include:
- Authenticated principal/accountId.
- MerchantId, payment account, or region.
- HTTP method + API contract route version.
- Business operation category, e.g., `CREATE_ORDER` vs. `REFUND_PAYMENT`.

**Scope must stay stable across retries.** If a client uses a refreshed token for the same user/tenant, scoping by raw access token turns the same intent into a new key. Scoping by IP or short-lived session breaks under NAT or reconnects.

### 4.1. Tenant-Isolated Scope Example

~~~text
Tenant A / POST /payments / key=abc -> Payment A-001
Tenant B / POST /payments / key=abc -> Payment B-001
~~~

Two tenants are permitted to coincidentally use the same key string if policy scopes identity by tenant. Within one tenant and `operationType`, however, the key must be unique within the retention window.

### 4.2. Scoping by operationType

Do not let `CreateOrder`'s idempotency key `"abc"` accidentally collide with `CancelOrder` if the contract specifies independent keys per command type. Conversely, do not arbitrarily change `operationType` between retries of **the same intent**, allowing duplicates through.

### 4.3. Business ID as a Complementary Safety Layer

For Payments, in addition to the idempotency key, a unique constraint on a business intent ID may also be needed, such as:
- `(merchantId, paymentIntentId)` is unique.
- A capture operation tied to `authorizationId` and capture sequence per policy.
- A refund tied to a stable `refundRequestId`.

If the idempotency record expires and the client resends an old command, business uniqueness can still prevent dangerous duplicates. **Dedup cache TTL must never be the sole line of defense for money or scarce resources.**

## 5. What to Do When Reusing a Key with a Different Payload?

A practical contract should state clearly:

> Within the same idempotency scope and retention window, a key binds to a single request fingerprint. If the same key is sent again with a different fingerprint, the server rejects it and creates no new operation.

Example first call:

~~~http
POST /payments
Idempotency-Key: K-123

{"orderId":"O-77","amountMinorUnits":390000,"currency":"VND"}
~~~

Second call:

~~~http
POST /payments
Idempotency-Key: K-123

{"orderId":"O-77","amountMinorUnits":490000,"currency":"VND"}
~~~

**Result:** Reject because the key already belongs to another request. Do not process the 490000 payment under `K-123`; nor return the 390000 payment result as though it fulfilled the new payload.

### 5.1. HTTP Status Codes to Use

Depending on the contract, you can use:
- **409 Conflict** when the key currently belongs to another operation/request, or when an operation is in progress and concurrent calls are disallowed.
- **422 Unprocessable Content** in some APIs when the key was used with mismatched parameters; publish consistent semantics.
- **400 Bad Request** for missing/malformed keys per validation.
- **202 Accepted** when the same key/payload is processing and the API provides operation status.
- **200 OK / 201 Created** or the stored response when the same key/payload has completed.

There is no single mandatory HTTP status for every idempotent API. What matters is **clear definition, stability, distinguishability, testing, and preventing the second command from producing side effects**.

Illustrative mismatch response:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://example.invalid/problems/idempotency-key-reused",
  "title": "Idempotency key already belongs to another request",
  "status": 409,
  "code": "IDEMPOTENCY_KEY_REUSED",
  "detail": "Use a new key only for a genuinely new operation."
}
~~~

Do not return the full body/PII of the old request to explain to another client. You can provide an authorized `operationId`/`statusUrl`, without leaking data across tenants/principals.

### 5.2. Detect Mismatches Before Running Side Effects

Order matters:
1. Authenticate/authorize the request per policy.
2. Determine scope and compute fingerprint using canonicalized rules.
3. Atomically look up/claim the idempotency record.
4. If same key with different fingerprint: **reject before executing the command**.
5. If same key and matching fingerprint: return prior result or progress.
6. If key has never been seen: create a new operation per contract.

Checking for mismatch after calling the payment provider renders deduplication useless.

### 5.3. User Edits Form Content After a Network Error

Suppose a customer clicks Pay for 390000, experiences a timeout, then edits the cart to 490000 and clicks again. This is a **new intent**, not a retry of the previous request.

The client needs to:
- Keep `K-123` for retrying the 390000 transaction itself.
- Be able to query the old Payment's status via operation ID.
- Generate a new key `K-124` for a 490000 payment intent if business rules permit.
- Not silently ignore the 390000 transaction whose outcome is still unknown.

This requires sound UX; the system must not let users accidentally be charged twice because they "edited the form and tried again".

## 6. What Is a Request Fingerprint?

A fingerprint is a deterministic representation of **the parameters meaningful to an operation**. It lets the server verify whether a key is retried with the same content or reused for a different command.

A common approach:

~~~text
canonicalPayload = canonicalize(relevant fields)
fingerprint = SHA-256(
  method + "\n" +
  operationType + "\n" +
  apiContractVersion + "\n" +
  canonicalPayload
)
~~~

Delimiters, serialization, and algorithms must be unambiguous. In practice, use length-prefixed framing or standardized serialization rather than uncontrolled string concatenation. Tenant/principal scope must be tied to key lookup; never arbitrarily change scope or canonicalization rules across retries.

### 6.1. Byte-Identical Payload vs. Semantic Equivalence

Two JSON objects with different field ordering:

~~~json
{"orderId":"O-77","quantity":2}
~~~

~~~json
{"quantity":2,"orderId":"O-77"}
~~~

Data-wise in JSON, they can represent the same command. If the fingerprint hashes raw request bytes, the server treats them as different and rejects despite identical meaning.

You can canonicalize JSON before hashing:
- Normalize key ordering.
- Normalize numeric types per contract; do not arbitrarily treat `1` and `1.0` as equal if semantics differ.
- Normalize strings/Unicode only under clear rules.
- Distinguish omitted fields, `null`, and empty strings according to domain behavior.
- Include headers carrying business semantics in the fingerprint if needed (currency, pricing version, locale if affecting results).
- Exclude volatile retry headers that carry no business meaning (`traceId`, `user-agent`, technical request timestamps).

There is no single default "canonical JSON" algorithm guaranteed right for every domain. What matters is **defining equivalence per the business contract**.

### 6.2. Which Fields Must Be Included in the Fingerprint?

For `CapturePayment`:
- `paymentIntentId`/`authorizationId`.
- `amount` and `currency` in agreed units.
- Merchant/tenant scope.
- Target account or destination when affecting business outcome.
- Command type and critical conditions.

Never omit `amount` or `currency`; reusing a key with a different amount must be caught.

For `CreateOrder`:
- `productId`/`SKU`, `quantity`, and shipping details if they decide the outcome.
- Accepted `quoteId` or price commitment.
- Customer/merchant scope and contract version.
- Display-only metadata need not be included if it does not affect intent, provided the rule is clear.

### 6.3. Fingerprint Version Must Be Kept Stable

When v2 code changes canonicalization, retries of a v1 request could compute a different fingerprint for the same business request. Idempotency records should store **fingerprint version**, and the server should recompute/compare using the rules active at claim time.

Example:

~~~json
{
  "fingerprintAlgorithm": "semantic-json-v1-sha256",
  "fingerprint": "hex-digest",
  "operationType": "CAPTURE_PAYMENT"
}
~~~

Never change fingerprint logic simultaneously with a rolling deployment without verifying how both versions handle requests together. During a rolling window, v1/v2 must exhibit compatible matching behavior.

### 6.4. A Hash Is Not Proof of Authorization

SHA-256 only identifies data; it does not authenticate callers. Never use fingerprints to grant access to someone else's operations.

If payloads contain PII or guessable amounts, storing raw bodies or public hashes can pose internal risks depending on your threat model. You can store an HMAC with a server-managed key to avoid exposing patterns of low-entropy payloads, while still protecting secrets, key rotation, and metadata. Never log sensitive data.

## 7. What Is Key Retention (TTL/Retention)?

**Idempotency retention window** is the duration during which the system commits to remembering used keys and returning proper retry behavior.

An example policy:

~~~text
Idempotency scope: (merchantId, operationType, key)
Retention: at least 72 hours after operation reaches a terminal state
Same key + same fingerprint: replay stored result/status
Same key + different fingerprint: reject
While PROCESSING: never treat as a fresh operation
After retention: behavior explicitly documented
Business uniqueness: may persist longer than idempotency record
~~~

**72 hours is an illustrative number, not a universal rule.** One product may choose 24 hours, several days, or longer, based on retry durations, external systems, workloads, and the cost of duplicate processing.

### 7.1. Why Not Pick 5 Minutes by Gut Feel?

Retries do not come only from frontends within seconds. A command can reappear due to:
- Mobile going offline and reconnecting hours later.
- Automatic gateway/client SDK retries.
- Message queue redeliveries after service restarts.
- Operational DLQ replays days later.
- Batch jobs or partner webhooks resending after timeouts.
- Partner systems having longer retry policies than your backend.
- Users reopening the app and clients flushing pending operations.
- Regional/zone failover shifting traffic across replicas.
- Deployment rollbacks restoring older client/server versions with different retry logic.

If the server's TTL expires after 5 minutes while clients retry up to 2 days later, the same key can be treated as new and trigger duplicate side effects.

### 7.2. What Should the Retention Window Cover?

A checklist table:

| Source of Repeated Requests | Retry/Replay Window to Investigate |
| --- | --- |
| Browser/client SDK | Deadlines, backoff, resume after network drop |
| Mobile offline queue | Maximum duration pending commands can be held |
| API gateway/proxy | Retry and timeout policies |
| Broker/consumer | Message retention, redelivery, replay, and DLQ |
| Background jobs | Retry schedules, manual reruns, batch cadence |
| External providers | Idempotency policies, webhook retries, pending states |
| Disaster recovery | RPO/RTO, snapshot restores, and transaction history |
| Business operations | Completion deadlines, refund windows, or reconciliation |
| Old client versions | Overlap window of differing retry contracts |

Do not blindly pick the largest arbitrary number regardless of cost; measure workloads and contracts. However, if double-charge risk is high, **business uniqueness** must outlive response cache deletion.

### 7.3. When Does TTL Start Counting?

Two common modeling choices:

**From first receipt of the key:** `expiresAt = firstSeenAt + retention`. Simple, but dangerous if an operation runs longer than TTL; the key could expire while the first request is still `PROCESSING`.

**From when the operation reaches a terminal state:** `expiresAt = completedAt + retention`. Usually clearer for long operations, because records stay protected throughout `PROCESSING`. Requires rules for operations that never reach terminal state, preventing stuck records from lingering forever without recovery.

A strong policy separates **processing lease timeout** from **idempotency retention**. When a worker lease expires, the system does not delete the operation's identity; it only permits controlled recovery/reclaim.

## 8. Distinguishing Four Types of "Expiration"

These durations are not the same:

| Concept | What Does It Mean? | When It Expires |
| --- | --- | --- |
| **Request deadline** | Maximum time caller waits for a response | Caller stops waiting; server may have committed |
| **Processing lease** | Which worker temporarily owns processing | Recovery can take over; operation does not become new |
| **Business reservation TTL** | Until when a seat/stock is held | Owner must apply `EXPIRED`/`CANCELLED`/`CONFIRMED` policy |
| **Idempotency retention** | How long server remembers key bound to request/operation | After deletion, duplicate prevention weakens without business uniqueness |

Example:

~~~text
00:00   Payment command accepted
00:02   HTTP deadline expires
00:05   Worker lease expires; recovery begins
00:07   Payment reaches CAPTURED
24:07   Idempotency response retention may expire (illustrative)
Days+   Payment ledger/business intent record still exists
~~~

Do not use a 5-minute processing lease as the key deletion TTL. A second worker reclaiming the lease must still see the `operationId`, steps already taken, and how to query provider status.

### 8.1. Hold Expiration Does Not Mean Key Retention Expires

An inventory hold expiring after 10 minutes does not mean the `ReserveStock` command key should be forgotten after 10 minutes. If a client retries the old `ReserveStock` after the hold expired, policy must be clear: return the `EXPIRED` state of that same reservation or reject the retry—never silently create a new hold.

### 8.2. Should Failed Operations Keep Their Key?

Usually yes, at least for **committed terminal outcomes** that may be retried. Define which errors are terminal vs. transient:

- Validation failure before claim: may omit saving key depending on contract.
- Business rejection such as `OUT_OF_STOCK`: may persist rejection under key during retention for stable retries.
- Downstream timeout/unknown: must not persist terminal `FAILED` while outcome is unknown.
- Server 500 before any side effect: policy can allow retrying the same operation.
- Server 500 after side effect: must keep/look up the operation to prevent duplicates.

No blanket rule like "never cache non-2xx" or "cache all 500s" fits every system. Base the policy on **the commit point** and actual business state.

## 9. Same Key + Same Request: How to Respond?

When key, scope, and fingerprint match, the system must not create a new operation. Responses can differ by state:

| Record State | Safe Retry Behavior |
| --- | --- |
| CLAIMED/PROCESSING | Return `202` with `operationId`/`statusUrl`, or `409`/`425` per contract if waiting is required; **do not** run a new parallel operation |
| COMPLETED_SUCCESS | Return saved result (status/body/location) or equivalent authoritative resource per policy |
| COMPLETED_REJECTED | Return saved rejection or unchanged business state |
| UNKNOWN/RECONCILING | Return status requiring verification; do not blindly re-execute side effect |
| COMPENSATING | Return compensating status and lookup ID |
| EXPIRED_RECORD | Behavior depends on post-retention contract; never promise eternal dedup |

### 9.1. Must Replayed Responses Be Byte-for-Byte Identical?

Some APIs choose to **store and replay the exact status code/body/headers** of the first request during retention. Others return the **current state of the operation** or a resource URL for the client to query. Both are valid if documented clearly and side effects are never repeated.

If a response contains dynamic fields like current timestamps or short-lived signed download URLs, storing the raw response for days can break. You can store the immutable operation result + state and construct a contract-compliant response. Never flip the meaning of "succeeded" across retries.

### 9.2. Does Replaying Require Authorization Checks?

Yes. A client retrying with the same key does not imply permission to read another tenant's data. Authentication/authorization must occur before exposing outcomes; avoid global key lookups that let one client guess another user's response.

### 9.3. "Same Body" Differs from "Same Business Intent"

Two identical bodies where a user intentionally buys the same item twice are **two valid intents**, using two different keys. Conversely, the same key with a `requestBody` differing only in meaningless metadata can be treated as equivalent if the fingerprint contract defines it so.

## 10. What Happens After the Key Expires?

This is the easiest part to overlook. Cleanup removing a record can make the server forget a key was ever used. If the same key arrives again:

~~~text
T0: key K-123 -> payment PAY-123 captured
T1: idempotency record expires and is deleted
T2: client retries K-123 due offline queue
T3: key lookup says NOT_FOUND
~~~

If T3 blindly calls the provider with a new `paymentId`, double charging becomes a risk. There are three policy directions depending on the domain:

**Option A — Finite commitment window:** After TTL, the API documents that keys may be treated as new. Suitable for low-risk operations with controlled clients; **unsafe** for high-risk side effects lacking business uniqueness.

**Option B — Long-term business identity:** The idempotency response cache can expire, yet `orderId`/`paymentIntentId` with unique constraints still exist. Late retries map to the current operation or get rejected by business rules.

**Option C — Extended tombstone/digest:** Delete large response bodies while retaining a compact record (scope, key digest, fingerprint, `operationId`, terminal status) long enough to detect reuse. Tombstone duration must also be risk-based, not assumed eternal.

### 10.1. Do Not Promise "Retries Are Always Safe Forever" When Retaining Only 24 Hours

API docs should state minimum retention/support windows and post-expiration behavior. Clients must know when to `GET` status by `operationId` rather than re-`POST`ing. If the backend wants long-term double-charge protection, it needs business-domain invariants, not just cache TTL.

### 10.2. Do Not Reuse Old Keys for New Intents

Even after a key expires, encourage clients to **generate a new key per new operation**. Reusing an old key because "24 hours passed" causes confusion with late retries and complicates logs/reconciliation.

### 10.3. Be Careful When Changing TTLs

Shortening TTL from 7 days to 1 day can cause older clients retrying after day 1 to suffer duplicates. Lengthening TTL also changes storage cost and key-reuse behavior. This is a **contract change** requiring compatibility review and safe rollout, not merely editing a constant.

## 11. What Should Durable Idempotency State Contain?

Illustrative schema:

~~~text
IdempotencyRecord
  tenant_id
  operation_type
  idempotency_key_digest
  request_fingerprint
  fingerprint_algorithm
  operation_id
  status = PROCESSING | COMPLETED | REJECTED | RECONCILING
  response_status
  response_location
  response_body_or_result_ref
  first_seen_at
  last_attempt_at
  completed_at
  expires_at
  owner_token
  lease_until
  version
~~~

Not every field is mandatory. Pick according to contract and recovery model; omit response bodies/PII if only a resource ID is needed.

### 11.1. Unique Constraints Are Critical

A relational database can use:

~~~sql
CREATE TABLE idempotency_records (
    tenant_id           VARCHAR(100) NOT NULL,
    operation_type      VARCHAR(80) NOT NULL,
    key_digest          CHAR(64) NOT NULL,
    fingerprint         CHAR(64) NOT NULL,
    fingerprint_version VARCHAR(40) NOT NULL,
    operation_id        UUID NOT NULL,
    status              VARCHAR(30) NOT NULL,
    first_seen_at       TIMESTAMPTZ NOT NULL,
    completed_at        TIMESTAMPTZ NULL,
    expires_at          TIMESTAMPTZ NULL,
    result_ref          VARCHAR(255) NULL,
    lease_until         TIMESTAMPTZ NULL,
    owner_token         UUID NULL,
    version             BIGINT NOT NULL DEFAULT 0,
    PRIMARY KEY (tenant_id, operation_type, key_digest),
    UNIQUE (operation_id)
);
~~~

This is a PostgreSQL example, not a complete production migration. Once keys are deleted on expiration, the unique constraint no longer stops old keys from being reclaimed; business uniqueness/tombstones are required when needed.

### 11.2. Separating Raw Keys from Key Digests

You do not necessarily need to store raw keys in the DB/logs. Storing a scoped digest/HMAC reduces key exposure. However, manage algorithm/secret rotation carefully; if the key digest changes during a rolling deployment without retaining old lookups, retries can miss existing records.

**A key is a deduplication identifier, not an authentication secret.** Even if clients generate unpredictable random strings, authn/authz is still required.

### 11.3. Result Reference vs. Response Body

Instead of storing large JSON responses, store `(operationId, resourceId, status)` and query the authoritative source. If the contract requires replaying the exact first response, save status/body/safe selected headers. Never store tokens, card details, or short-lived signed URLs in multi-day records.

## 12. Atomic Claim: Two Concurrent Requests with the Same Key

Suppose two replicas receive the same key nearly simultaneously:

~~~text
Client A ---- key=K-123 ---> API replica 1
Client B ---- key=K-123 ---> API replica 2
                                  |
                     Shared idempotency store
                                  |
                     Exactly one atomic claim
~~~

You cannot rely on `synchronized` within one JVM, because systems run multiple processes/pods. A shared synchronization point with proper atomicity is required.

A PostgreSQL pattern:

~~~sql
INSERT INTO idempotency_records (
  tenant_id, operation_type, key_digest,
  fingerprint, fingerprint_version,
  operation_id, status, first_seen_at
) VALUES (
  :tenantId, :operationType, :keyDigest,
  :fingerprint, :fingerprintVersion,
  :operationId, 'PROCESSING', CURRENT_TIMESTAMP
)
ON CONFLICT (tenant_id, operation_type, key_digest)
DO NOTHING;
~~~

The application checks affected rows:
- If `1`: this request claimed the key and owns starting the operation.
- If `0`: the key already exists; read the record and compare fingerprint/status.
- If fingerprint differs: reject before side effects.
- If fingerprint matches and `PROCESSING`: return status or perform a bounded wait.
- If fingerprint matches and `COMPLETED`: return stored/queried result.

Never execute side effects after `INSERT` fails merely because it has the "same payload".

### 12.1. Should Claim and Business Operation Share a Transaction?

For a purely internal `CreateOrder` command, you can write the idempotency record, Order, and outbox in **the same transaction**:

~~~text
BEGIN
  atomic claim key
  create order with business uniqueness
  insert outbox OrderPlaced
  finalize idempotency result reference
COMMIT
~~~

On rollback, both key claim and Order roll back together; clients can safely retry. However, this pattern applies **only when all operations belong to the same database/transaction manager**.

If you want to return `PROCESSING` before long work executes, commit a durable operation record first and run a separate worker, without holding a database transaction open across an external HTTP call.

### 12.2. External Side Effects Must Have Recovery

If you insert a `PROCESSING` record in the DB and then call a payment provider:
- The provider may capture before the response is lost.
- The process may crash before updating the record to `COMPLETED`.
- A recovery worker must query the provider using the **stable payment operation ID**, rather than capturing a second time under a new ID.

A stuck `PROCESSING` record needs a recovery workflow, never automatic deletion because a lease expired.

## 13. Distinguishing Locks/Leases from Retention

**Locks/leases** limit who is currently executing an operation, but do not replace idempotency records storing outcomes.

For example, worker W1 gets a lease until 10:05 and crashes at 10:03. W2 can reclaim after 10:05 if rules allow, yet must handle:
- Did W1 already send the command to the provider?
- Did a side effect commit without the internal DB knowing?
- Can W1 wake up and process late?
- Can W2 continue without creating a new operation?

A fencing token/version can prevent an old worker from overwriting state after a new worker takes the lease. However, fencing tokens work only where the receiver checks them; external payment providers may not support them. Stable provider idempotency keys and reconciliation remain necessary.

### 13.1. Avoiding Lease-Based ABA

If you clean up the record immediately upon lease expiration, W1/W2 and another retry can all see key `K-123` as "never existed", causing multiple operations. Lease expiry should only transfer processing ownership, never erase the key's identity.

## 14. Using Redis vs. a Relational Database for Key Storage?

| Characteristic | Durable Relational Database | Redis / Cache |
| --- | --- | --- |
| Unique claim | Unique constraint/transaction | `SET NX`/Lua depending on model |
| Durability | Depends on DB/replication config | Depends on persistence, failover, eviction policy |
| Transaction with business row | Can share transaction in same DB | Cannot be atomic with PostgreSQL via Redis alone |
| TTL cleanup | Jobs/partitions/retention policy | Convenient automatic TTL |
| Query/reconciliation | Easy by `operationId` and state | Requires storing proper references/data |
| Very high load | Needs sizing/indexes/partitioning | Can be fast, but failure semantics must be assessed |
| Key loss/eviction | Controlled by deletion policy | Risky if eviction/failover drops dedup records |

Redis is useful as an optimization layer or atomic coordinator when configured appropriately, but **should not be the sole guarantee against double-charging** if keys can be lost via eviction, restores, or failovers without durable business uniqueness.

### 14.1. Redis SET NX Pattern Alone Is Insufficient for Payments

~~~text
SET idempotency:{tenant}:{key} PROCESSING NX EX 86400
~~~

It lets one request claim the key for 24 hours, yet:
- Client timeouts after side effects.
- Process crashes leaving the record stuck as `PROCESSING`.
- TTL expires while the operation is still running.
- Redis eviction/failover loses keys.
- Results are not persisted atomically with the payment transaction.
- Same key + different payload goes unchecked if the value lacks a fingerprint.

Thus `SET NX` alone does not solve the full problem.

### 14.2. Database TTL Cleanup Is Not Free

A table with millions of idempotency records may need an index on `expires_at`, batched background cleanup, or time-based partitioning. Avoid massive single-transaction `DELETE`s that spike locks/IO and hurt the command path.

For long retention, consider retaining compact tombstones instead of response bodies and minimizing sensitive data, aligned with data retention/erasure policies.

## 15. Java/Spring Boot: Request and Response Models

Example API creating a payment intent/operation:

~~~java
package example.payment.api;

import java.util.UUID;

public record CapturePaymentRequest(
        UUID paymentIntentId,
        long amountMinorUnits,
        String currency
) {}

public record PaymentOperationView(
        UUID operationId,
        UUID paymentId,
        String status,
        String statusUrl
) {}
~~~

For monetary operations, `amountMinorUnits` and `currency` require a clear contract. Avoid `double` for money due to floating-point errors; `long` minor units or explicit-scale decimals are more appropriate.

### 15.1. Response Classification

- New request accepted durably: `202 PROCESSING` + `operationId`/`statusUrl` if unfinished.
- New request already completed by response time: `201`/`200` per API semantics.
- Retry with same key/fingerprint while `PROCESSING`: `202` and same `operationId`.
- Retry with same key/fingerprint already terminal: stored response/result or current resource per contract.
- Retry with same key but different fingerprint: `409` or `422` per contract, stable error code.
- Missing/invalid key: validation error if the API requires a key.

### 15.2. How Should Keys Be Generated?

Clients should generate high-entropy, low-collision values, such as a random UUID dedicated to one business attempt. Do not use second-precision timestamps, `userId`, or `"payment"` as default keys; real requests will collide.

Also keep **the same key** across retries, even across app restarts; persist it in local pending-operation state as supported by the client. Do not generate a new key on every HTTP library retry.

## 16. Java: Fingerprinting with Canonicalized Data

Illustrative example computing a fingerprint from meaningful fields. Avoid hashing raw JSON since property order can vary.

~~~java
package example.payment.idempotency;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;
import java.util.UUID;

public final class CaptureFingerprint {
    private CaptureFingerprint() {}

    public static String v1(
            UUID paymentIntentId,
            long amountMinorUnits,
            String currency) {
        // Illustrative for fixed command only; inputs already validated.
        // In production, use canonical serialization, length-prefixing,
        // HMAC when threat model requires, and algorithm version control.
        String canonical = "capture-payment-v1\n"
                + paymentIntentId + "\n"
                + amountMinorUnits + "\n"
                + currency.toUpperCase(java.util.Locale.ROOT);

        try {
            byte[] digest = MessageDigest.getInstance("SHA-256")
                    .digest(canonical.getBytes(StandardCharsets.UTF_8));
            return HexFormat.of().formatHex(digest);
        } catch (NoSuchAlgorithmException ex) {
            throw new IllegalStateException("SHA-256 unavailable", ex);
        }
    }
}
~~~

This example hashes three strongly typed fields, not a general-purpose canonical JSON library. When adding important fields such as `destinationAccount` or `captureMode`, update the fingerprint contract/version and preserve compatibility with keys already claimed within the rolling window.

### 16.1. Do Not Omit Critical Fields from Fingerprints

Hashing only `paymentIntentId` without `amount`/`currency` allows the same key + different amount to be treated as the same request. This is a serious business bug.

### 16.2. Do Not Hash Unstable Technical Fields

`TraceId` or `retryAttemptCount` changes across transmissions; including them in the fingerprint rejects valid retries. Separate business identity from transport metadata.

## 17. Java/Spring Boot: Reuse Classification Service

Repository interface describing atomic claim:

~~~java
package example.payment.idempotency;

import java.util.Optional;
import java.util.UUID;

public interface IdempotencyRepository {
    // Returns true if unique INSERT succeeded.
    boolean tryClaim(
            String tenantId,
            String operationType,
            String keyDigest,
            String fingerprint,
            String fingerprintVersion,
            UUID operationId);

    Optional<IdempotencyRecord> find(
            String tenantId,
            String operationType,
            String keyDigest);
}

public record IdempotencyRecord(
        String fingerprint,
        String fingerprintVersion,
        UUID operationId,
        String status,
        String resultRef
) {}
~~~

Decision enum:

~~~java
package example.payment.idempotency;

public enum IdempotencyDecision {
    NEW_OPERATION,
    SAME_OPERATION_IN_PROGRESS,
    SAME_OPERATION_COMPLETED,
    KEY_REUSED_WITH_DIFFERENT_REQUEST
}
~~~

Conceptual service:

~~~java
package example.payment.idempotency;

import java.util.UUID;
import org.springframework.stereotype.Service;

@Service
public class IdempotencyService {
    private final IdempotencyRepository repository;

    public IdempotencyService(IdempotencyRepository repository) {
        this.repository = repository;
    }

    public IdempotencyDecision classify(
            String tenantId,
            String operationType,
            String keyDigest,
            String fingerprint,
            UUID newOperationId) {

        boolean created = repository.tryClaim(
                tenantId,
                operationType,
                keyDigest,
                fingerprint,
                "capture-v1",
                newOperationId);

        if (created) {
            return IdempotencyDecision.NEW_OPERATION;
        }

        var existing = repository.find(
                tenantId, operationType, keyDigest).orElseThrow();

        if (!existing.fingerprint().equals(fingerprint)) {
            return IdempotencyDecision.KEY_REUSED_WITH_DIFFERENT_REQUEST;
        }

        if ("COMPLETED".equals(existing.status())) {
            return IdempotencyDecision.SAME_OPERATION_COMPLETED;
        }

        return IdempotencyDecision.SAME_OPERATION_IN_PROGRESS;
    }
}
~~~

This snippet illustrates classification logic. In production, return existing `operationId`/`resultRef` as well, handle cleanup races, transactions and concurrent updates, algorithm versions, authn/authz, `RECONCILING`/`REJECTED` states, and error handling.

In particular, **do not start an external payment inside a transaction merely because `classify` returned `NEW_OPERATION`** unless a durable operation command/outbox protects the failure window between claiming and calling the provider.

### 17.1. Must Atomic Claim Share a Transaction with the Command?

For purely internal `CreateOrder`, you can claim key + insert Order + outbox in one transaction. If the transaction rolls back, the key claim rolls back too, and client retries can safely rerun.

For external HTTP Payments, you need a durable operation record, a stable provider idempotency key, and recovery/status lookup. No local Java transaction can roll back a provider's side effect.

### 17.2. When Results Already Exist

Do not merely return `IdempotencyDecision.SAME_OPERATION_COMPLETED` and ignore the content; use `operationId`/`resultRef` from the protected record to return the exact result or status URL. Never let a client swap user credentials and read a response belonging to another tenant.

## 18. Illustrative API Error Contract

A stable error enum helps clients react properly:

| Application Code | Condition | What Should the Client Do? |
| --- | --- | --- |
| IDEMPOTENCY_KEY_REQUIRED | Endpoint requires a key but none provided | Generate a new key for a new intent; do not blindly send another command |
| IDEMPOTENCY_KEY_INVALID | Key violates format/length | Fix input per contract |
| IDEMPOTENCY_KEY_REUSED | Same scope/key with different fingerprint | Do not retry same key for new payload; query old operation if outcome unknown |
| OPERATION_PROCESSING | Same key/payload still processing | `GET` `statusUrl` or controlled retry with same key |
| OPERATION_RECONCILING | Side effect unconfirmed | Wait/poll status; do not duplicate command |
| OPERATION_COMPLETED | Result saved | Display result; do not create new operation |
| IDEMPOTENCY_WINDOW_EXPIRED | Server knows operation is outside window or tombstone | Per contract; prefer querying business resource over re-`POST`ing payment |
| BUSINESS_DUPLICATE | Business intent already exists despite different key | Use existing resource ID or handle business conflict |

Not every endpoint needs every code; the goal is to distinguish the cause and guide the client's next step.

### 18.1. Response While Processing

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /payment-operations/OP-123

{
  "operationId": "OP-123",
  "status": "PROCESSING",
  "statusUrl": "/payment-operations/OP-123"
}
~~~

### 18.2. Response on Reuse Mismatch

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "status": 409,
  "code": "IDEMPOTENCY_KEY_REUSED",
  "title": "The key has already been used for another request",
  "detail": "Check the previous operation, then use a new key for a new intent."
}
~~~

Never return `200` with the old result for a different payload. That can mislead the client into thinking the new amount was processed when in fact the old amount was processed.

## 19. Key Retention Policies Must Account for PROCESSING Requests

A cleanup job checking only `expiresAt < now` without inspecting `status` can delete keys of still-running jobs.

Better approach:
- `PROCESSING` records have separate lease/timeout/reconciliation mechanisms.
- Terminal result TTL retention begins per clear rules.
- Overdue stuck records are flagged `NEEDS_RECOVERY`, not treated as `NEW`.
- Cleanup schedules verify state and business uniqueness conditions.
- If long retention is required, compact records into tombstones/immutable operation IDs.
- Deletions should have appropriate audit trails/metrics.

Example pseudocode:

~~~text
for each idempotency record:
    if status is PROCESSING and lease expired:
        schedule reconciliation/recovery
        do not delete business identity

    else if status is TERMINAL
         and expiresAt < now
         and all retention conditions satisfied:
        delete large response payload
        optionally keep durable tombstone/business uniqueness
~~~

Avoid cleanup runs deleting slow-running keys and letting retries create duplicate payments. Use timestamps only from trusted sources; clock skew across nodes can affect leases/TTLs if unaccounted for.

## 20. Retention Costs and Sizing the Right Window

### 20.1. Do Not Use "HTTP Request Duration" as Retention

A 30-second HTTP timeout does not mean retries appear only within 30 seconds. A mobile app can stay offline for days before resending. A broker can replay after an incident. Retention must match **the likelihood of an old intent reappearing**, not a single timeout.

### 20.2. Inventory All Retry Sources

Hypothetical example:

~~~text
Frontend SDK automatic retry:     2 minutes
Mobile pending queue:             48 hours
Gateway retry:                    1 minute
Worker/DLQ replay policy:          7 days
Business payment reconciliation:  30 days
External provider idempotency:    provider-specific
~~~

These are **illustrative** numbers, not defaults for any real system or API standard. If replays occur up to 7 days, deleting keys after 24 hours is insufficient. If payment reconciliation spans 30 days, business intent identities or tombstones may need to last longer even if the response cache is brief.

### 20.3. Separating Full Response Retention from Dedup Retention

An architecture can:
- Retain large response payloads for 3 days.
- Retain key/fingerprint/`operationId` tombstones for 30 days.
- Retain payment business intent/ledger records under separate data and legal policies.

These numbers are illustrative. This reduces body storage costs while preserving deduplication longer, without replacing personal-data retention and erasure regulations.

### 20.4. Storage Capacity Estimation

Suppose 500,000 operations/day, each idempotency record averaging 1 KiB (excluding indexes/replicas):

~~~text
Raw data per day ~ 500,000 KiB ~ 488 MiB
Raw data in 7 days ~ 3.34 GiB
Raw data in 30 days ~ 14.3 GiB
~~~

These are rough estimates showing how size scales with operation volume and retention. Production also incurs indexes, WAL, vacuum/compaction, replication, backups, and logs. Never shorten TTL solely because a table grows large; optimize schema/tombstones/partitioning and assess business risk instead.

## 21. Post-TTL Reuse Policy Across Business Types

### 21.1. Payment Capture

High double-charge risk. Requires stable `paymentIntentId`/`operationId`, provider idempotency where supported, unique business constraints, and reconciliation. When the key cache expires, still check whether that intent was captured before charging again. Never rely on key TTL as the sole guarantee.

### 21.2. CreateOrder

If users intentionally place two identical orders, they may be two valid transactions. Use per-intent keys kept across retries. Once keys expire, rely on order-creation intent IDs or business references to prevent late retries from creating a second order; define a clear client contract.

### 21.3. ReserveStock

A reservation may expire after a few minutes, yet command idempotency should return the old reservation's status rather than creating a new hold on retries of the old command. Re-reserving after expiration is a **new command** with a new ID.

### 21.4. Refund

Refunds can take days to settle at partners. The system needs `refundRequestId` and idempotency preventing two refund commands. Timeout retries must not create a second refund. Business ledgers/history usually have different lifecycles from response cache TTLs.

### 21.5. Background Report Generation

`POST /reports` can return `202` and a `jobId`. Same key within retention returns the old `jobId`. If a user wants to rerun the same filters on fresh data, that is a **new intent** with a new key; do not reuse an old key expecting a new job.

### 21.6. Sending Emails/Notifications

If `OrderConfirmed` is redelivered, the consumer should deduplicate by `eventId`/business notification ID rather than sending unlimited duplicate emails. However, when a user explicitly clicks "Resend confirmation email", that is a new authorized command with a new ID, not a retry of the original event.

## 22. HTTP Idempotency vs. Broker Event Deduplication

Two layers often work together:

**HTTP command idempotency:**

~~~text
Client retries POST /orders with K-123
    |
    v
Ordering idempotency record
    |
    v
One Order operation
~~~

**Event consumer idempotency:**

~~~text
OrderCreated event E-456 is delivered twice
    |
    v
Notification processed_events(E-456)
    |
    v
One notification effect per policy
~~~

The HTTP idempotency key and `eventId` can differ because they identify **different units of work**. Never arbitrarily reuse one key across every layer if lifecycles and scopes differ.

### 22.1. At-Least-Once Is Not a Bug

Brokers can redeliver events after a consumer commits yet loses the ACK. Consumers must have unique processed-event records, local transactions, or appropriate business uniqueness. Never infer "system-wide exactly-once" merely from a broker delivery feature.

### 22.2. Outbox and Deduplication

Transactional outbox records event emission intent in the same transaction as business rows. Because publishers can emit duplicates, consumers need idempotency. Outbox does not replace API idempotency on client-submitted commands.

## 23. Multi-Region and Failover: The Same Key Can Be Claimed in Two Places

Suppose an API runs active-active across two regions with asynchronous replication of idempotency records:

~~~text
Client sends K-123 to Region A -> A sees NOT_FOUND -> claim
Client retries K-123 to Region B -> B sees NOT_FOUND -> claim
Replication later reveals both operations
~~~

If both regions can create a new payment, a duplicate already happened before data converged.

Options:
- Route a business intent to a single stable writer/partition owner.
- Use a unique claim store with sufficiently strong cross-region consistency.
- Enforce unique provider/business operation IDs at the point executing side effects.
- Have reconciliation for failover or split-brain events.
- Factor RPO/RTO and replication lag into duplicate-risk analysis.

**A cache key in two independent Redis clusters does not create globally consistent idempotency.** Define guarantee boundaries and failure modes clearly.

### 23.1. Code Rollbacks Can Alter Fingerprint Logic

When rolling back from v2 to v1, if v1 does not understand the `fingerprintVersion` of records created by v2, retries can be wrongly rejected or worse, treated as new requests. Keep canonicalization, response representations, and key lookups compatible across rolling windows.

## 24. Security and Abuse Prevention

Idempotency keys can be abused to bloat record storage or probe operation details if poorly designed.

Mitigations:
- Authenticate and authorize before exposing/replaying operation results.
- Scope keys appropriately by tenant/operation.
- Limit key length and character sets, rejecting abnormal inputs.
- Rate-limit claiming new keys per account/tenant.
- Limit concurrent `PROCESSING` records and monitor stuck operations.
- Never log full raw request bodies or card details.
- Never let keys act as bearer tokens to read other people's payments.
- If storing digests/HMACs, manage secret rotation and threat models.
- Enforce retention bounds and proper data deletion procedures.
- Mismatch errors must not leak old fingerprints or raw payloads.
- Monitor high mismatch rates to catch client bugs or anomalous behavior.

### 24.1. Key Collisions and Key Predictability

Clients should use sufficiently random keys (e.g., UUID v4 or equivalent entropy). Never build keys from `"userId + currentSecond"` for operations that can happen multiple times in the same second.

### 24.2. Forgetting Keys After User Logout?

Logging out does not necessarily cancel an already-started business operation. A payment can continue after the browser logs out. The client may lose query access as auth changes, yet the server must retain records and workflows per business policy. Never delete idempotency records simply because a login session expired.

## 25. Difference Between Idempotency and Business Uniqueness

Suppose the same user sends two requests:

~~~text
Request 1:
  key=K-A
  paymentIntentId=P-100
  amount=390000

Request 2:
  key=K-B
  paymentIntentId=P-100
  amount=390000
~~~

Because the keys differ, key-based deduplication **does not automatically recognize** both requests belong to the same payment intent. The Payment domain needs a unique constraint or capture-state rule on `paymentIntentId` to prevent policy-violating duplicates.

Conversely:

~~~text
Request 1:
  key=K-A
  orderTemplate=T-1

Request 2:
  key=K-B
  orderTemplate=T-1
~~~

Two orders with identical contents can be two independent, valid purchase intents. Never deduplicate by hashing the entire body and blocking identical requests if the business allows buying the same items twice.

**An idempotency key describes retries of one intent; business uniqueness describes what is permitted to exist in the domain.**

## 26. Testing: Required Behavior Matrix

| Test Case | Setup | Expected Outcome |
| --- | --- | --- |
| First request | Key absent | Exactly one operation claimed |
| Same key, same payload | Retry after success | Same result/operation; no extra side effect |
| Same key, different amount | Retry changes amount | Reject mismatch; no new charge |
| Same key, different currency | Retry changes currency | Reject mismatch even if amount unchanged |
| Same key while PROCESSING | Concurrent retry | No second operation created; return progress per contract |
| Same key from two pods simultaneously | Race | Unique claim picks exactly one winner |
| Different key, same business intent | Two requests with different keys | Business uniqueness blocks duplicate if invariant requires |
| Same key, different tenant | Tenant-isolated scope | No leaking or cross-contamination of results |
| Same JSON fields, different order | Canonicalization | Treated as equivalent if contract specifies |
| Omitted field vs. null | Contract-dependent semantics | Fingerprint honors business conditions |
| Retry after HTTP timeout | Server committed | Return old state/result, do not re-execute |
| Worker crash after external side effect | Internal record `PROCESSING` | Reconcile with provider via stable ID |
| Lease expired | Another worker reclaims | Do not delete idempotency identity |
| Key expiration boundary | TTL right at cleanup time | No race causing duplicate while operation active |
| Retry beyond retention | Key record may be gone | Contract-compliant behavior + business uniqueness |
| Rolling deploy changes fingerprint | v1/v2 running together | Retries are not misclassified |
| DLQ replay after days | Old message re-emitted | Consumer dedup/reconciliation per retention |
| Storage failover | Redis/DB failover | Does not silently create dangerous new operations |
| Response contains expired URL | Retry next day | Contract provides valid result/status |
| Cache eviction | Record evicted early | Guarantee preserved by durable store or violation detected |

### 26.1. Real Concurrency Testing

Do not write only a sequential unit test. Send multiple parallel requests with the same scope/key to different replicas and verify:
- Only one business command commits.
- All retries with matching payloads reference the same `operationId`.
- Mismatches are always rejected before side effects.
- No races exist between lookup, claim, finalize, and cleanup.

### 26.2. Fault-Injection Testing

Simulate:
- Database commit succeeds yet HTTP response is lost.
- Provider capture succeeds followed by connection timeout.
- Process dies between claim and outbox publish.
- Consumer finishes processing yet ACK is lost.
- Clock skew between nodes.
- Active-active failover or stale snapshot restore.
- Cleanup running concurrently with client retries.

The goal is uncovering **failure windows** invisible to happy-path tests.

## 27. Production Observability and Alerting

Essential metrics:
- New key claims by operation type.
- Retry rate with same key/fingerprint.
- Key reuse mismatch rate.
- Aged `PROCESSING` record count.
- Operation completion latency p50/p95/p99.
- `RECONCILING`/`UNKNOWN`, compensation, and manual-review rates.
- Rate of requests arriving past retention window.
- Duplicate business attempts blocked by unique constraints.
- Cleanup rate, expired record count, storage footprint.
- Idempotency store failures and fallback behavior.
- Provider status mismatches / reconciliation backlog.

Never put raw idempotency keys or PII-containing payloads in metric labels, due to extreme cardinality and leak risks. Use `operationId`/`traceId` in policy-protected logs and record aggregate metrics.

### 27.1. Discrepancy Alerts Matter More Than HTTP Metrics

A system with 0 HTTP 500s can still double-charge if clients rotate keys after timeouts. Reconcile the Payment ledger/intents and side-effect counts by business IDs, not just HTTP status codes.

### 27.2. Distinguishing Mismatch Errors from Infrastructure Errors

A mismatched key can indicate a client bug or invalid contract usage. Never automatically retry `409`/`422` as if they were transient server errors; doing so only adds load without fixing the payload.

## 28. Process for Designing an Idempotent API

### Step 1 — Define the Unit of Intent

Does a key represent **one intent** to create an order, capture a payment, refund, or run a job? Can one order have multiple valid payment attempts? Which business ID is unique?

### Step 2 — Choose a Stable Scope

Use tenant/merchant, `operationType`, and authenticated business principal per policy. Ensure retries after token refreshes or app restarts still locate the exact record.

### Step 3 — Define the Request Fingerprint

Select fields affecting business outcomes. Canonicalize consistently, manage versions, and never omit critical fields. Test omitted/`null`/enum/amount/currency cases.

### Step 4 — Define the Three Reuse Cases

- Same key + same fingerprint.
- Same key + different fingerprint.
- Different key + same/related business intent.

Document response/status codes and side-effect semantics for each group.

### Step 5 — Choose Retention Based on Retry/Replay Windows

Survey offline clients, gateways, workers, DLQs, providers, rollbacks/failovers, and business lifecycles. Define terminal TTL, processing recovery, and tombstones/business uniqueness as needed.

### Step 6 — Choose Durable Storage and Atomic Claims

DB unique constraints/transactions, Redis paired with durability, or a suitable single-writer model. Guard races across replicas and cleanup.

### Step 7 — Design Crash Behavior

Crashes can happen before, during, or after side effects. Use outboxes, stable provider operation IDs, status lookups, reconciliation, and durable recovery; never delete in-progress keys when a lease expires.

### Step 8 — Define UX

API returns `operationId`/`statusUrl`, `PROCESSING`/`COMPLETED`/`UNKNOWN` states, clear mismatch messages, and discourages generating new keys while old outcomes remain uncertain.

### Step 9 — Test Technical and Business Invariants

Measure concurrency, retry windows, failovers, fingerprint migrations, unique constraints, and the "one capture per payment intent" invariant per policy.

### Step 10 — Monitor Post-Deployment

Watch mismatches, stale processing, reconciliation, cleanup, duplicate business attempts, and user feedback. Treat TTL/fingerprint changes as contract changes requiring safe rollouts.

## 29. Common Mistakes

**"24-hour TTL is the standard for every API."** No. Retention must reflect retry/replay windows and business risk; 24 hours is only one product's specific policy.

**"TTL expired means it was never processed."** False. Resources, payments, or holds can exist far longer.

**"When the lease expires, delete the key and reprocess."** False. Leases only govern worker ownership; they never erase a business operation.

**"Same key always returns the old result, even if the body changed."** False. Reject mismatches so clients never assume the new payload was executed.

**"Same body must always yield the same result."** False. Two different keys can represent two valid purchase intents.

**"Hashing raw JSON is enough."** Can fail when property order, nulls/defaults/number formatting, or business fields vary. Semantic canonicalization is needed.

**"Redis SET NX solves exactly-once."** Insufficient: crashes, expirations, evictions, provider side effects, and business uniqueness still require handling.

**"Just use synchronized in Java."** Does not protect across replicas/pods.

**"Timeout means the server didn't commit."** Incorrect. Query status by stable ID and never retry with a new operation ID while outcome is unknown.

**"Store every response in the DB forever."** Unnecessary and risks sensitive data exposure, bloat, or expired signed URLs. Store result references/tombstones instead.

**"Changing TTL/canonicalization doesn't affect clients."** False. It can be a breaking behavioral change during rolling deployments.

**"No auth check needed because there's an idempotency key."** False. A key is not an authorization token.

## 30. Case Study Exercises

### Exercise 1 — Change Amount, Keep Same Key

Client sends `K-1` for `CapturePayment` of 390000 VND. After a timeout, the client changes it to 490000 VND while keeping `K-1`. What should the server do?

**Hint:** Reject key reuse mismatch before side effects, returning a stable error code. Neither charge 490000 under `K-1` nor return `200` for the old amount as if the new amount succeeded. Client must check the old outcome before creating a new intent.

### Exercise 2 — Retry After 48 Hours

The API deletes keys after 24 hours. Mobile stays offline 48 hours and resends `POST /orders` with the old key; the initial order was already created.

**Hint:** Without the key or business uniqueness, a duplicate order can be created. Align retention with mobile retries or keep business intent IDs/tombstones, and document post-TTL contract behavior.

### Exercise 3 — Two Replicas Claim Simultaneously

An API runs 10 pods. Two requests with `K-2` arrive almost simultaneously; both call `existsByKey` and both see `false`.

**Hint:** Race condition. Use a unique constraint/atomic claim in a shared store; only the winner starts the operation.

### Exercise 4 — Same JSON with Reordered Keys

First request has JSON fields `orderId`, `quantity`. Retry has the same values with properties swapped. Raw body hash differs.

**Hint:** If the contract considers both JSON objects semantically equivalent, canonicalize field order/types with deterministic rules and store the algorithm version.

### Exercise 5 — Payment Captured Before Crash

Server writes `PROCESSING`, calls provider capture successfully, then crashes before updating `COMPLETED`. A worker restarts.

**Hint:** Query the provider by stable `paymentIntentId`/`operationId`/idempotency key, rather than capturing with a new ID. Reconcile state and finalize the idempotency record.

### Exercise 6 — 5-Minute Lease, 72-Hour Retention

A worker dies at minute 3 and its lease expires at minute 5. An engineer wants to delete the key so a new job runs.

**Hint:** Do not delete the key. Reclaim the processing lease in a controlled way, preserve operation identity, and use fencing/reconciliation to avoid double execution.

### Exercise 7 — Cache Eviction

Redis stores dedup keys, yet under memory pressure Redis evicts records early. A payment retries and gets charged a second time.

**Hint:** Never let cache eviction break business invariants. Use durable uniqueness on `paymentIntentId`, proper Redis eviction policies, and reconciliation; consider using the DB as source of truth.

### Exercise 8 — Identical Keys Across Two Tenants

Tenants A and B both send key `abc`. The API uses a system-wide `unique(key)` table, causing B to see A's conflict.

**Hint:** Scope keys by `tenant`/`operationType` per contract; never leak another tenant's outcomes. Derive identity from auth, never trusting a client-supplied `tenantId`.

### Exercise 9 — Client Generates a New Key per Retry

An HTTP client interceptor generates a new UUID on every attempt. After a timeout, the retry uses a different key.

**Hint:** Link to the same intent is lost. Generate the key once per operation, preserve it across retries/reconnects, and persist pending state appropriately.

### Exercise 10 — Business Duplicate Despite Different Keys

Client sends captures for the same `paymentIntentId` with two different random keys. The idempotency layer treats them as two new requests.

**Hint:** The Payment domain must enforce unique constraints/state machines on `paymentIntentId` to prevent double captures outside policy, rather than relying on API keys alone.

### Exercise 11 — Dropping Fingerprint Compatibility During Deploy

v1 canonicalizes JSON by field order; v2 canonicalizes differently. Rolling deployment causes retries to be rejected or treated as new.

**Hint:** Store fingerprint versions, maintain old comparison/adapter logic during retention, and run cross-version tests.

### Exercise 12 — Result Contains an Expired URL

The first request generates a report and returns a signed URL valid for 15 minutes; a retry arrives 2 hours later.

**Hint:** Do not replay an expired URL as though it still works. The contract can store `jobId`/`resultRef` and provide an authenticated endpoint to mint a fresh URL without creating a new job under the old key.

### Exercise 13 — Order Cancelled While Key Remains Active

Same key retries `PlaceOrder` after the original order was `CANCELLED`. Should a new Order be created because the old one is no longer `CONFIRMED`?

**Hint:** No. Retrying the same intent must point to the old operation and its official status, even if `CANCELLED`. A new order intent needs a new key and its own business flow.

### Exercise 14 — Cleanup Exceeds Window While Job Still Runs

A background report takes 36 hours, yet TTL counted from `firstSeenAt` is 24 hours. Client retries while the report is still running.

**Hint:** Deleting the key after 24 hours could start a second job. Retain identity while `PROCESSING` and start terminal retention only after the job finishes, or adopt an equivalent policy with clear recovery.

### Exercise 15 — Key Reuse Mismatch from the Same User

A client reuses the same key after changing the shipping address. An engineer wants to treat address as unimportant metadata and allow the change.

**Hint:** If the address affects shipping cost, tax, fulfillment, or business outcomes, it belongs in the fingerprint or a versioned intent. Never exclude fields from the fingerprint if they alter the intent.

## 31. Checklist for API Idempotency

### Contract
- [ ] Unit of a business intent and operation type defined.
- [ ] Stable idempotency scope by tenant/principal/operation.
- [ ] Key format, length limit, and sufficient entropy defined.
- [ ] Same key + same request returns result/status of the same operation.
- [ ] Same key + different request rejected before side effects.
- [ ] Different key + same business ID protected by appropriate invariants.
- [ ] HTTP codes/errors/status URLs documented in the API contract.
- [ ] Post-retention behavior documented; never promise eternal dedup if unbacked.

### Fingerprint
- [ ] Includes all fields affecting business outcomes.
- [ ] Canonicalization rules cover JSON ordering, numbers, null/omitted, Unicode, and headers.
- [ ] Random `traceId`/retry timestamps excluded from fingerprints.
- [ ] Fingerprint versioning and rolling-deploy compatibility in place.
- [ ] No raw payloads with PII/secrets logged; HMAC considered when needed.

### Retention and Recovery
- [ ] Surveyed offline clients, gateways, brokers, DLQs, providers, and manual replays.
- [ ] Separated HTTP deadlines, processing leases, business TTLs, and key retention.
- [ ] Never delete `PROCESSING` keys merely because a lease expired.
- [ ] Terminal retention begins under documented rules.
- [ ] Tombstones/business uniqueness used when duplicate risk exceeds cache TTL.
- [ ] Batched cleanup, storage monitoring, and sensitive-data retention policies exist.
- [ ] Crash recovery and external-provider reconciliation implemented.
- [ ] Rollback/failover/multi-region scenarios planned.

### Atomicity and Safety
- [ ] Key claiming is atomic across replicas.
- [ ] Record/key lookup does not race with cleanup.
- [ ] Do not rely solely on JVM `synchronized`.
- [ ] Local commands written with idempotency/outbox in a transaction where applicable.
- [ ] External side effects use stable IDs and status lookups.
- [ ] Authn/authz enforced before returning operation results or data.
- [ ] Rate limits and resource quotas protect against new-key spam.

### Operations
- [ ] Tests cover same-key/same-payload, mismatches, and concurrency.
- [ ] Tests cover timeout after commit, provider crashes, DLQ replays, and expiry boundaries.
- [ ] Metrics track mismatches, stale `PROCESSING`, duplicate business attempts, and cleanup.
- [ ] Alerts reconcile real discrepancies, not just HTTP 500s.
- [ ] UX distinguishes processing, completed, unknown, and key mismatches.

## 32. Key Takeaways

1. **An idempotency key identifies an intent, not an HTTP attempt.** Clients must preserve the same key across retries, not generate a new key per send.
2. **Scope determines uniqueness:** tenant/principal, `operationType`, and key must be defined consistently.
3. **Same key + same payload** must create no new side effects; return the result/status of the same operation.
4. **Same key + different payload** must be caught via fingerprinting and explicitly rejected before processing—never silently executed or answered with mismatched results.
5. **Fingerprints must reflect business semantics**, with canonicalization and versioning stable across deployments.
6. **Retention is a design commitment:** derive it from retry/replay windows and risk levels, not an arbitrary TTL number.
7. **HTTP timeout, processing lease, reservation TTL, and idempotency retention are four distinct durations.** Lease expiry does not erase an operation's identity.
8. **After TTL, side effects still persist.** Business uniqueness, `operationId`, or tombstones may need to outlive the response cache.
9. **Atomic claims and durable recovery matter more than a single `SET NX` command.** External side effects require idempotency/reconciliation at the owner or provider.
10. **Good design covers both client contracts and failure tests:** rollbacks, failovers, retries, crashes after commit, duplicate events, and mixed old/new versions during rolling deployments.
