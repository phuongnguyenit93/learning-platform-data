# Unbounded Retries and Duplicated Business Operations

> **Topic:** Software Design · System Architecture · Microservices  
> **Knowledge Area:** Design Pitfalls  
> **Objective:** Identify risks from unbounded or uncontrolled retries; understand why a single request can trigger multiple side effects; design bounded retries, deadlines, backoff, idempotency, deduplication, and reconciliation so systems recover without duplicating business operations.

## 1. What Is a Retry?

A retry is re-sending an operation after a prior attempt failed or the caller received no response within its wait timeout.

In distributed systems, transient failures are normal:

- Network connections reset or packets drop.
- Target services deploy, restart, or fail over.
- Databases exhaust connections temporarily or hit deadlocks.
- Message brokers rebalance or pause consumers.
- External providers return `429`, `502`, `503`, or time out.
- DNS, TLS handshakes, or service discovery suffer brief glitches.
- A request queues longer than its deadline.
- Callers receive responses too late after already closing the connection.

Retries help operations succeed when errors are genuinely recoverable. However, retries are safe only when the system knows **which errors are retryable, what side effects the operation causes, how much deadline remains, and how far the prior attempt progressed**.

A payment example:

~~~text
Order Service
     |
     | POST /payments
     v
Payment Service
     |
     | create charge
     v
External Payment Provider
~~~

The provider may process the charge successfully while the response drops on the network. Order Service sees a timeout and resends the request. If Payment Service or the provider fails to recognize both requests as the same intent, the customer gets charged twice.

**A timeout proves only that the caller did not receive an answer on time. It never proves the server did not commit or an external side effect did not happen.**

## 2. Two Distinct Mistakes to Separate

**Unbounded retries** mean retrying without clear limits on attempts, elapsed time, resources, or stop conditions.

**Non-idempotent retries** mean re-sending an operation with side effects without the system recognizing the attempts belong to the same business operation.

Both pitfalls can appear separately or together:

- Infinitely retrying a `GET` causes a retry storm that knocks out a dependency without duplicating data.
- Retrying a non-idempotent `POST` charge just three times can create three separate charges.
- Retrying a message consumer after DB commit before ack can replay side effects.
- Retrying an unknown-outcome operation with a new key can spawn a second operation.

Solutions must address both **system load** and **business correctness**. Bounded retries curb load; idempotency/deduplication stop one intent from creating multiple outcomes.

## 3. Distinguishing Request Attempts From Business Operations

A user expresses one intent, yet the system may execute multiple attempts:

| Concept | Meaning | Example |
|---|---|---|
| **Business operation** | Single logical business intent | Paying for order `ORD-1001` |
| **Request attempt** | One transmission from a caller | Client resends `POST` after timeout |
| **Message delivery** | One broker delivery of a message | Consumer receives an event a second time |
| **Execution attempt** | One worker run of logic | Worker restarts and reruns a job |
| **Provider transaction** | Transaction recorded by an external system | Charge reference issued by payment provider |

One business operation can span multiple request attempts, message deliveries, and execution attempts. The system needs a stable identifier linking executions to the same intent.

Never count successful HTTP requests as completed business transactions when operations can retry. Separate operation IDs, attempt IDs, and provider transaction IDs in data models, logs, and metrics.

## 4. How Infinite Retries Trigger a Retry Storm

A simple loop:

~~~text
while request fails:
    send request again
~~~

can escalate a minor blip into a full outage:

~~~text
Normal traffic
     |
     v
Dependency slows down
     |
     v
Requests exceed timeout
     |
     v
Callers retry immediately
     |
     v
Dependency receives more traffic
     |
     v
Queue, CPU and connections saturate
     |
     v
More timeouts and retries
     |
     +------> Retry storm
~~~

When a dependency is already overloaded, retrying sends extra load that prevents recovery. Callers hold threads and connections longer, queues grow, memory fills, and fresh requests time out too.

Retry storms cascade across tiers:

- API Gateway retries service A.
- Service A retries service B.
- Service B retries the database or provider.
- Workers also retry the same dependency.
- Autoscalers add replicas and open even more connections.
- Fresh retries keep hammering the weakened dependency.

**Unbounded retries act as a failure amplifier.** One slow dependency pulls the entire system into a self-inflicted overload loop.

## 5. Retry Amplification: One Failure Multiplies Calls

Suppose a request crosses three hops, and each hop allows up to three total attempts. Nested retries can multiply downstream calls up to 27 times for a single business operation depending on structure and timing.

~~~text
Gateway attempts: 3
  Service A attempts: 3 per gateway attempt
    Service B attempts: 3 per A attempt

Worst-case downstream attempts:
  3 × 3 × 3 = 27
~~~

Not every architecture multiplies purely multiplicatively, yet this demonstrates the risk when each layer enforces independent retry policies without an end-to-end budget.

Track separately:

- Original operations.
- Request attempts.
- Retry attempts per layer.
- Message deliveries.
- External provider calls.
- Successful business operations.

An "HTTP requests" counter alone cannot tell you how many business intents actually completed.

## 6. Not Every Error Should Be Retried

Before retrying, classify errors by semantics:

| Error Type | Example | Typical Appropriate Action |
|---|---|---|
| **Transient network** | Connection reset, temporary DNS error | Bounded retry if operation is safe |
| **Temporary overload** | `429`, `503` | Backoff, `Retry-After`, and retry budget |
| **Dependency timeout** | No response within deadline | Determine outcome; side effect may have occurred |
| **Deadlock/serialization conflict** | Uncommitted transaction aborted | Retry entire transaction safely |
| **Validation failure** | Missing or malformed amount | Never retry identical input |
| **Authentication failure** | Invalid issuer/expired token | Refresh or fix credentials per policy |
| **Authorization failure** | Insufficient permissions | Never retry blindly |
| **Business rejection** | Out of stock, payment declined | Await new business state or new user action |
| **Permanent configuration** | Wrong endpoint, secret, or schema | Stop and alert owner |
| **Unknown outcome** | Timeout after sending side effect | Query/reconcile before retrying |

Never retry all HTTP 5xx responses under one blanket rule. A server may commit to its DB and fail while serializing the response. Conversely, a provider's 4xx code may carry custom semantics documented in its contract.

**Retryability must follow error codes and operation contracts**, not raw status codes alone.

## 7. Bounded Retries: Limiting Attempts

A retry policy must define:

- Maximum attempts.
- Per-attempt timeout.
- Total operation deadline.
- Backoff schedule.
- Jitter.
- Retryable error classes.
- Retry budget.
- Cancellation behavior.
- Final failure handling.
- Unknown-outcome handling.

Illustrative example:

~~~text
Maximum attempts: 3 total
Per-attempt timeout: 1 second
Backoff base: 100 ms
Backoff cap: 500 ms
Jitter: enabled
Total deadline: 3 seconds
~~~

Specify explicitly whether "maximum attempts" counts the initial request or only retries. "3 retries" usually means 1 initial attempt plus 3 retries, totaling 4 attempts.

Tune limits to the workload. Synchronous user APIs need tight deadlines; background batch jobs can retry longer via durable queues with observable states.

Never apply one global retry policy to every operation merely for configuration convenience.

## 8. Per-Attempt Timeouts and Total Deadlines

**Per-attempt timeout** caps how long a single call waits.

**Total deadline** caps the entire operation, including all attempts, backoffs, and overhead.

Example:

~~~text
Total deadline: 3 seconds

Attempt 1: 700 ms
Backoff:   100 ms
Attempt 2: 700 ms
Backoff:   200 ms
Attempt 3: 700 ms
-------------------
Total:    2,400 ms
~~~

If the caller has only 300 ms remaining before its deadline, never start a new attempt configured with a 2-second timeout.

Propagate deadlines across services so downstream hops see remaining time. Each hop sets a timeout no larger than remaining deadline minus any buffer needed for response/cleanup.

When the deadline expires:

- Start no further attempts.
- Cancel safely cancellable work.
- Release connections and threads.
- Return a status matching operation semantics.
- If side effects may have occurred, record `UNKNOWN` instead of asserting `FAILED`.

Client cancellation does not automatically roll back committed DB transactions or abort requests already sent to external providers.

## 9. Exponential Backoff

Exponential backoff increases wait intervals between attempts:

~~~text
delay(n) = min(cap, base × 2^n)
~~~

Example with 100 ms base and 2 s cap:

| Retry # | Delay Before Jitter |
|---:|---:|
| 1 | 100 ms |
| 2 | 200 ms |
| 3 | 400 ms |
| 4 | 800 ms |
| 5 | 1,600 ms |
| 6 | 2,000 ms (cap) |

Backoff lowers call frequency while dependencies recover. However, if thousands of clients wait the exact 100, 200, and 400 ms intervals, requests still arrive in synchronized waves.

Backoff must always be capped. An operation must never wait indefinitely or exceed its own deadline.

## 10. Jitter: Spreading Retry Timing

Jitter adds randomness to wait times so clients do not retry simultaneously.

Full jitter formula:

~~~text
delay = random(0, min(cap, base × 2^attempt))
~~~

Example with 10,000 clients timing out together:

~~~text
Without jitter:
  many retries arrive at nearly the same instant

With jitter:
  retries spread across a bounded time window
~~~

Several jitter variants exist. Pick one consistent, bounded, testable strategy. Jitter does not replace attempt caps or retry budgets; it only desynchronizes retry timing.

## 11. Retry Budgets: Bounding Aggregate Retry Load

Even if each request retries only twice, high traffic still produces millions of retries.

A retry budget caps aggregate retry volume over a time window or quota.

Example:

~~~text
Original operations: 100,000 / minute
Retry budget: 5%
Maximum retry attempts admitted: 5,000 / minute
~~~

Numbers are illustrative. Budgets can be scoped:

- Per service.
- Per dependency.
- Per operation class.
- Per tenant/priority if required.
- Over a rolling time window.
- Using token buckets or equivalent quotas.

Once budget is exhausted, fail fast, shed load, or route eligible tasks to durable queues. Never keep retrying endlessly merely because individual requests still have attempts left.

## 12. Avoiding Retries at Every Layer

Dangerous configuration:

~~~text
Mobile client: 3 attempts
    |
API Gateway: 3 attempts
    |
Order Service: 3 attempts
    |
Payment client: 3 attempts
    |
Payment Provider
~~~

Each layer is unaware of retries executed by other layers. Total provider calls multiply rapidly.

Assign retry ownership explicitly by boundary:

- Clients retry only when contracts permit and idempotency holds.
- Gateways never auto-retry side-effecting calls without understanding semantics.
- Services may retry transient dependency faults within deadlines and budgets.
- Workers apply queue-appropriate retry policies.
- External provider adapters honor provider rate limits and idempotency semantics.

Not every layer needs retries. End-to-end policies prevent uncontrolled nested retries.

## 13. What Is Idempotency?

An idempotent operation can execute multiple times for the same intent while producing the same business outcome as executing once.

Examples:

- Setting a resource status to `INACTIVE` can be idempotent under identical preconditions.
- Pure data reads without side effects are generally safe to retry.
- Adding 100,000 to a balance on every call is non-idempotent.
- Creating a new order with a fresh ID on every call is non-idempotent.
- Charging payments, sending emails, or creating shipments can duplicate side effects.

Example:

~~~text
Attempt 1:
  POST /orders
  -> creates ORD-1001
  -> response lost

Attempt 2:
  POST /orders
  -> creates ORD-1002
  -> response received

One user intent, two orders
~~~

Idempotency must be designed into business contracts and implementations. HTTP methods, message brokers, and database transactions do not automatically confer end-to-end idempotency across workflows.

## 14. Idempotency Keys

An idempotency key is a stable identifier representing a single business intent. The caller passes the exact same key on every attempt of that operation.

Example:

~~~http
POST /payments
Idempotency-Key: checkout-ORD-1001-attempt-1
Content-Type: application/json

{
  "orderId": "ORD-1001",
  "amountMinor": 590000,
  "currency": "VND"
}
~~~

When the same key and valid payload arrive again, the server returns the persisted operation result or `PROCESSING` instead of charging a second time.

A key must:

- Have a clear scope: tenant, merchant, endpoint, or operation.
- Be generated once per business intent.
- Stay identical across retries.
- Never be reused for a new operation.
- Have retention covering retry windows and business policy.
- Be persisted durably, not just in memory.
- Be bound to a payload fingerprint or immutable fields.
- Handle concurrent arrivals sharing the same key.

Never generate a fresh UUID on every retry. If the key changes, the server cannot tell the requests share one intent.

## 15. Same Key With Different Payload Must Be Rejected

Example:

~~~text
Attempt 1:
  key=K1001
  amount=590000 VND

Attempt 2:
  key=K1001
  amount=690000 VND
~~~

The server must neither silently return the old result nor execute a new charge. This is a contract conflict.

Return a stable error code such as `IDEMPOTENCY_KEY_REUSED_WITH_DIFFERENT_REQUEST` and audit per policy.

Compute payload fingerprints over canonicalized business fields rather than raw JSON bytes, since field ordering or whitespace can vary without altering meaning. Contracts must define which fields are immutable for the operation.

## 16. Persisting Idempotency Records Durably

Table structure:

~~~text
idempotency_records
  scope
  idempotency_key
  request_hash
  operation_id
  status
  response_reference
  created_at
  updated_at
  expires_at
~~~

Enforce a unique constraint:

~~~sql
CREATE UNIQUE INDEX uq_idempotency_scope_key
ON idempotency_records(scope, idempotency_key);
~~~

The unique constraint prevents two concurrent requests from creating two operations within the same scope.

Simple state model:

~~~text
NEW
 |
 v
PROCESSING
 |        \
 |         +----> UNKNOWN
 v
SUCCEEDED / FAILED
~~~

Define terminal states and retry behavior explicitly. Pre-side-effect validation failures can become `FAILED`; timeouts after submitting a charge require `UNKNOWN` until the provider is queried.

Never purge idempotency records too early. If a caller retries after expiration, an old charge could re-execute. Retention must span client retry horizons, provider idempotency windows, and business recovery policies.

## 17. Atomicity Between Idempotency and Side Effects

A dangerous crash window:

1. Server persists idempotency key.
2. Server calls provider.
3. Provider charges successfully.
4. Server crashes before saving provider outcome.
5. Caller retries.
6. Server sees `PROCESSING` without knowing whether the charge succeeded.

Calling the provider again without the same provider idempotency key or a status check risks double-charging.

Combine defenses:

- Persist operation intent before calling the provider.
- Pass a provider idempotency key where supported.
- Persist provider references once obtained.
- Support `UNKNOWN` state.
- Query status via provider APIs/webhooks/statements.
- Use outbox for internal events.
- Run reconciliation workers.
- Never convert `UNKNOWN` to `FAILED` solely due to a timeout.

Local database transactions cannot provide atomicity across external providers. Workflows must explicitly recover across every crash window.

## 18. Payment: Timeouts Do Not Prove Charge Failure

~~~text
Order Service
   |
   | Charge 590000 VND, key K1001
   v
Payment Service
   |
   | Provider processes charge
   v
Provider: SUCCESS
   |
   | Response lost
   X
Payment Service sees timeout
~~~

Safe procedure:

1. Preserve the operation ID and idempotency key.
2. Query the provider by reference/key if APIs support it.
3. Check for delayed webhooks or events.
4. Cross-check the Payment ledger and provider statements.
5. Retry charging only when policy and evidence prove it is safe.
6. Update Order via idempotent commands/events.
7. Audit final states and exceptions.

Never create a new payment attempt with a new key just because the caller timed out. While representing the same checkout intent, attempts must remain linked to one operation identity.

## 19. Order Creation: Preventing Duplicate Submissions

Users may double-click Place Order, or browsers may resend requests over flaky networks.

Defense layers:

- Client creates a stable submission ID per checkout attempt.
- API accepts idempotency key and tenant/user scope.
- Database enforces unique constraints on business operation IDs.
- Server persists the created resource ID or outcome.
- Duplicate requests return the existing order.
- Same key with differing payloads is rejected.
- UI shows `PROCESSING` if final confirmation is pending.

Never rely solely on disabling a frontend button. Users open multiple tabs, submit across web and mobile, or encounter network-layer retries.

Business uniqueness constraints are the final backstop for critical invariants.

## 20. Inventory Reservation: Retries Must Preserve One Intent

An order needs 2 units reserved. If each retry mints a new reservation ID, the system might reserve 4 or 6 units.

Required controls:

- Stable reservation ID tied to the order/attempt.
- Unique constraint within business scope.
- SKU, warehouse, and quantity immutable for a given reservation ID.
- TTL/expiry and release semantics.
- State machine: `REQUESTED`, `RESERVED`, `RELEASED`, `EXPIRED`, `REJECTED`.
- Idempotent reserve/release commands.
- Reconciliation with order lifecycle.

If the same reservation ID arrives with a different quantity, return a conflict and require an explicit new operation. Never increment `reserved` again when re-receiving the same command.

## 21. Database Transaction Retries

Databases can raise deadlocks or serialization conflicts. Retrying an entire transaction is appropriate only when:

- The transaction definitely did not commit.
- Logic is safe to re-execute.
- Zero external side effects occur inside the transaction.
- Inputs and expected versions remain valid.
- Attempts are bounded.
- Unique constraints protect against duplicates.

Pseudocode:

~~~text
for attempt in 1..MAX_ATTEMPTS:
    begin transaction
    try:
        validate current state
        apply domain changes
        commit
        return success
    catch retryable transaction conflict:
        rollback
        wait bounded backoff
        continue
    catch permanent error:
        rollback
        return failure

return bounded retry failure
~~~

Never send emails, charge providers, or publish broker messages directly inside a transaction and then retry the transaction. Rolling back a database cannot undo external side effects.

Use a transactional outbox to write event intent in the transaction, publishing only after commit.

## 22. Optimistic Concurrency and Expected Versions

Idempotency prevents repeating one intent. Optimistic concurrency guards against competing updates.

Example:

~~~sql
UPDATE orders
SET status = 'CONFIRMED',
    version = version + 1
WHERE order_id = :order_id
  AND version = :expected_version;
~~~

If updated rows = 0, the record changed or is no longer at the expected version. Reload current state and decide per domain rules.

Never blindly retry an `UPDATE` on version conflict; that risks overwriting newer changes or breaking state transitions.

A workflow often requires both idempotency keys and expected versions.

## 23. HTTP Methods Alone Do Not Guarantee Business Idempotency

Standard HTTP semantics:

- `GET` is designed to be safe and idempotent.
- `PUT` and `DELETE` carry idempotent semantics per HTTP contracts.
- `POST` is not idempotent by default.
- `PATCH` depends on patch semantics.

Yet HTTP verbs do not guarantee implementation correctness. A `PUT` can send an email on every call, or a `DELETE` can repeat secondary side effects if poorly coded.

`POST` can support idempotency keys cleanly. A `GET` that mutates business state is simply broken design.

**Define idempotency by business operation**, and publish explicit retry guarantees in API contracts so clients know when retries are safe.

## 24. Message Brokers: At-Least-Once and Duplicate Delivery

Under standard configs, brokers redeliver messages when:

- A consumer finishes processing without acking/committing offsets.
- A consumer crashes after DB write before offset commit.
- Network timeouts prevent broker receipt of the ack.
- Consumer groups rebalance.
- Visibility timeouts/leases expire.
- Retry policies requeue messages.

~~~text
Broker delivers Event E1
        |
        v
Consumer updates database
        |
        X crash before ack/offset commit
        |
        v
Broker redelivers E1
        |
        v
Consumer receives E1 again
~~~

Consumers must implement idempotent processing or durable deduplication. Never assume messages arrive strictly once.

## 25. Inbox Pattern for Consumer Deduplication

An inbox table records processed events:

~~~text
processed_messages
  consumer_name
  event_id
  processed_at

UNIQUE(consumer_name, event_id)
~~~

Processing transaction:

~~~text
BEGIN
  INSERT processed_messages(consumer_name, event_id)
  ON CONFLICT DO NOTHING

  if insert did not happen:
      COMMIT
      return already_processed

  apply projection/business update
COMMIT

ack/commit broker offset
~~~

Crucially, the dedup record and business DB update must share one transaction if they reside in the same database.

Recording dedup first and crashing before a separate business transaction causes redeliveries to be skipped forever even though the business work never ran.

For external side effects, combine with provider idempotency or outbound outbox/workflows. An inbox table alone cannot prevent external email or payment calls from duplicating.

## 26. Outbox Pattern for Publish Retries

Producers commit business state and event intent in one transaction:

~~~text
BEGIN
  UPDATE orders ...
  INSERT INTO outbox(event_id, event_type, payload)
COMMIT
~~~

Relays read the outbox and publish to the broker. If publishing succeeds and the relay crashes before marking published, the event republishes.

Requirements:

- Stable event IDs.
- Relay checkpoints and retry policies.
- Idempotent consumers.
- Controlled outbox retention/cleanup.
- Pending age and delivery lag metrics.
- Owners and runbooks for publish failures.
- Safe replays.

Outbox ensures atomicity between business writes and event intent in the DB. It does not guarantee end-to-end exactly-once side effects across brokers and all consumers.

## 27. Exactly-Once: Specify the Boundary

A broker or stream processor may support exactly-once within specific transaction and state-store scopes. That does not make an entire workflow execute once across:

- HTTP clients.
- Databases.
- Brokers.
- Payment providers.
- Email/SMS vendors.
- Shipping carriers.
- External APIs.

A broker transaction can commit offsets and output records atomically. Yet if a consumer calls an external provider before committing, the external side effect happens even if the broker rolls back.

Always state **which boundary has exactly-once semantics**. For external side effects, rely on idempotency keys, deduplication, outbox/inbox, and reconciliation.

## 28. Queue Retries, Visibility Timeouts, and Poison Messages

In work queues, messages redeliver when consumers fail to ack before visibility timeouts or leases expire.

Design requirements:

- Visibility/lease timeouts longer than reasonable processing times, or heartbeat extensions.
- Bounded delivery counts.
- Exponential backoff and jitter where supported.
- Dead-letter queues after attempt or age caps.
- Controlled redrive policies.
- Idempotent handlers.
- Alerts on DLQ depth and age.
- Retention aligned with business value.
- Owners to resolve poison messages.

A message with a malformed payload will not become valid after 1,000 retries. Quarantine it, fix the producer/contract, or handle manually.

DLQs are not trash bins to forget. Assign owners, alerts, replay policies, and audits.

## 29. `Retry-After` and Rate Limiting

When dependencies return `429` or `503` with `Retry-After`, clients should honor it if valid and within deadline/budget.

Considerations:

- `Retry-After` may be seconds or an HTTP date.
- Clients must still enforce total deadlines.
- Combine with jitter so clients do not wake up in unison.
- Respect quotas per tenant/API key/provider.
- Never retry non-idempotent operations with unknown outcomes.
- Pair with circuit breakers and load shedding when dependencies cannot take more load.

Rate limits protect dependencies. Retries must never be used to bypass quotas.

## 30. Circuit Breakers: Stopping Calls to Failing Dependencies

Circuit breakers commonly have three states:

~~~text
CLOSED
  |
  | failure threshold reached
  v
OPEN
  |
  | cool-down expires
  v
HALF_OPEN
  |
  +--> success threshold reached --> CLOSED
  |
  +--> failure -------------------> OPEN
~~~

- **Closed:** requests pass through.
- **Open:** fail fast; stop sending load to the dependency.
- **Half-open:** allow limited probes to test recovery.

Circuit breakers do not replace retry policies. Retries govern how many times an operation retries; breakers govern when to stop calling an unhealthy dependency altogether.

Fallbacks must remain domain-valid. Search can serve bounded stale caches, whereas Payment Authorization cannot pretend to succeed.

## 31. Bulkheads and Load Shedding

Bulkheads cap resources a dependency or workload may consume:

- Dedicated connection pools.
- Thread pool/concurrency limits.
- Bounded queue capacities.
- Per-dependency semaphores.
- CPU/memory quotas.
- Per-tenant concurrency caps.
- Separate worker deployments.

Load shedding rejects excess demand early:

~~~text
Incoming traffic
      |
      v
Admission / concurrency limit
      |
      +--> within capacity --> process
      |
      +--> over capacity ----> fast reject / queue per policy
~~~

A fast, explicit `503`/`429` beats holding a request for 30 seconds only to time out. Callers need clear retryability, deadline, and idempotency semantics.

## 32. Sagas: Per-Step Retries and Controlled Compensation

A multi-step business saga:

~~~text
Create Order
    |
    v
Reserve Inventory
    |
    v
Authorize Payment
    |
    v
Confirm Order
~~~

If Payment fails, the saga releases the reservation. Yet compensation itself can time out or be redelivered.

Each saga step requires:

- Stable Saga ID and step ID.
- Command ID/idempotency key.
- Step-specific retry policy.
- Deadlines and timeouts.
- Persisted state to resume post-crash.
- Idempotent compensation.
- Unknown-outcome handling.
- Escalation if compensation cannot finish.
- Reconciliation confirming final state.

Compensation is not a global physical rollback. A refund is a brand-new transaction, not erasing the original charge.

## 33. Concurrent Attempts

A client may time out while the first request is still executing on the server, and immediately send a second attempt.

~~~text
Attempt A starts
  |
  +--> slow database transaction

Client timeout
  |
  +--> Attempt B starts
          |
          +--> same business operation
~~~

Without idempotency or concurrency control, both attempts can create records or charges.

Required protections:

- Atomic idempotency-key insert backed by unique constraints.
- Resource locks or optimistic concurrency where needed.
- Operation owners/leases with fencing tokens for distributed workers.
- Return `PROCESSING` on duplicate requests.
- Wait within bounded limits or return `202`/status URL for async flows.
- Never hold DB locks across slow external network calls.
- Stale-processing recovery and reconciliation.

In-memory mutexes in a single pod offer zero protection across multiple replicas or restarts.

## 34. Idempotency Records Stuck in `PROCESSING`

A worker may crash, leaving a record stuck in `PROCESSING` forever.

Recovery design:

- Store `started_at`, `lease_until`, and owner/attempt token.
- Recovery workers scan expired leases.
- Query external side effects before re-executing.
- Use fencing/versions so zombie workers cannot overwrite newer outcomes.
- Transition to `UNKNOWN` when outcome remains unclear.
- Escalate overly aged records.
- Never delete stuck records and allow re-charging blindly.

A lease timeout shows only that the worker may have died; it never proves the operation did not happen.

## 35. Background Jobs Also Require Bounded Retries

Job metadata:

~~~text
job_id
business_operation_id
attempt_count
max_attempts
next_attempt_at
deadline_at
last_error_code
status
created_at
updated_at
~~~

State machine:

~~~text
QUEUED
  |
  v
RUNNING
  |       \
  |        +--> RETRY_SCHEDULED
  v
SUCCEEDED
  |
  +--> FAILED / DEAD_LETTER / NEEDS_REVIEW
~~~

Distinguish retrying an existing job from enqueuing a new job. Schedulers must not enqueue duplicate jobs for the same business operation after crash recovery.

Time-sensitive jobs can expire when no longer valuable; financial operations need durable retention and reconciliation. Align policies with domain rules.

## 36. External APIs Have Distinct Retry Semantics

External providers enforce custom quotas, idempotency windows, and status semantics.

Practices:

- Read official contracts on retryable errors.
- Honor `Retry-After` and rate limits.
- Use provider idempotency keys where available.
- Persist provider request/reference IDs.
- Enforce total deadlines and bounded attempts.
- Never retry business declines as network errors.
- Query status after timeouts when lookup APIs exist.
- Enforce circuit breakers and provider-specific concurrency limits.
- Alert on rising unknown outcomes.
- Reconcile against settlement/statement reports where appropriate.

Never assume all providers share identical key semantics or retention windows. Adapters should encapsulate provider differences so domain services never guess.

## 37. Sample Retry Policy Configuration

~~~yaml
dependency: payment-provider
operation: create-charge
retry:
  maxAttempts: 3
  perAttemptTimeout: 2s
  totalDeadline: 8s
  backoff:
    type: exponential
    baseDelay: 200ms
    maxDelay: 2s
    jitter: full
  retryable:
    networkErrors: true
    statusCodes: [429, 502, 503, 504]
  nonRetryable:
    statusCodes: [400, 401, 403, 422]
  retryBudget:
    ratio: 0.05
    window: 1m
idempotency:
  required: true
  keyScope: merchant-and-operation
  sameKeyDifferentPayload: reject
unknownOutcome:
  action: query-provider-before-retry
~~~

Illustrative config, not a framework-specific schema. Validate timeouts, status codes, and retry budgets against providers, workloads, and SLOs. Some 5xx errors happen after the provider processed the request; idempotency and lookups remain essential.

## 38. Pseudocode for a Bounded Retry Loop

~~~text
function execute(operation, deadline, idempotencyKey):
    attempt = 0

    while attempt < MAX_ATTEMPTS:
        if deadline.expired():
            return timeout_or_unknown(operation)

        attempt += 1
        remaining = deadline.remaining()
        timeout = min(PER_ATTEMPT_TIMEOUT, remaining)

        result = call_dependency(
            operation,
            timeout,
            idempotencyKey
        )

        if result.success:
            return result

        if result.outcome_unknown:
            return reconcile_before_retry(operation, idempotencyKey)

        if not is_retryable(result.error):
            return result

        if not retry_budget.allow():
            return retry_budget_exhausted()

        if attempt == MAX_ATTEMPTS:
            break

        delay = exponential_backoff_with_jitter(attempt)

        if delay >= deadline.remaining():
            break

        wait_or_schedule(delay)

    return bounded_retry_exhausted()
~~~

Adapt pseudocode to your runtime. Avoid sleeping on request threads when async scheduling is possible. Preserve cancellations and deadlines. For side-effecting operations, reuse the exact same idempotency key across all attempts of one business intent.

## 39. Observability: Measuring Whether Retries Help or Hurt

Useful metrics:

~~~text
client_requests_total
client_retry_attempts_total
client_retry_exhausted_total
client_retry_budget_exhausted_total
dependency_timeouts_total
dependency_circuit_open_total
idempotency_replays_total
idempotency_conflicts_total
unknown_operation_outcomes_total
duplicate_messages_detected_total
dead_letter_messages_total
operation_duration_seconds
~~~

Illustrative metric names. Keep labels bounded: service, dependency, operation, error class, and environment. Never use idempotency keys, order IDs, trace IDs, or customer IDs as metric labels.

Logs/traces can carry operation IDs or correlation IDs per policy for debugging specific cases. Never log bearer tokens, payment credentials, or raw PII.

Dashboards should display:

- Original operation rates vs. retry rates.
- Retry amplification ratio.
- Attempts per successful operation.
- Retry exhaustion and budget exhaustion.
- Timeouts/unknown outcomes.
- Circuit breaker states.
- Dependency latency and error rates.
- Idempotency hits and conflicts.
- Queue age, redeliveries, and DLQ depth.
- Confirmed duplicate business outcomes.

A rising retry rate signals dependency degradation, not healthy recovery.

## 40. Retry Amplification Ratio

Simple metric:

~~~text
Retry amplification ratio
  = total retry attempts / original operations
~~~

Example with 100,000 original operations and 15,000 retry attempts:

~~~text
ratio = 15%
~~~

Define numerator and denominator cleanly so a single attempt is not double-counted ambiguously across layers.

Track ratios by dependency and operation. A rising retry ratio paired with rising latency/errors flags dependency trouble. Even a low retry ratio alongside rising duplicate payments is a severe incident; combine technical and business metrics.

## 41. Runbook When Retries Spike Abnormally

1. Identify affected dependencies and operations.
2. Compare original traffic against retry traffic.
3. Check recent deployments and config changes.
4. Check provider status, rate limits, and network health.
5. Classify errors as retryable vs. business rejections.
6. Tighten retry budgets or enable fail-fast/load shedding per policy.
7. Protect critical operations and prevent unsafe new attempts.
8. Look up payment/order operations with unknown outcomes.
9. Inspect DLQs and duplicate side effects.
10. Ramp traffic back gradually once the dependency stabilizes.
11. Reconcile business outcomes.
12. Document root causes and expand retry/contract tests.

Never disable all retries globally during an incident if safe retries are needed for workflows to finish. Tune by dependency and side-effect profile.

## 42. Testing: Proving Retries Are Safe

### Functional Tests

- Retryable network error eventually succeeds.
- Non-retryable validation error stops immediately.
- Maximum attempts respected.
- Total deadline respected.
- `Retry-After` honored per contract.
- Backoff/jitter stay within bounds.
- Retry budget caps excess load.

### Idempotency Tests

- Same key, same payload executes one operation.
- Same key, different payload rejected.
- Concurrent duplicate requests create at most one record.
- Replays return identical operation result/reference.
- Key retention covers the retry window.
- Mid-processing crashes recover safely.

### Failure-Injection Tests

- Server commits, then drops the response.
- Provider charges successfully, then caller times out.
- Consumer updates DB, then crashes before ack.
- Outbox publishes successfully, then relay crashes.
- Database deadlocks/serialization conflicts.
- Circuit breaker open/half-open transitions.
- Broker redeliveries and DLQs.
- Worker crashes while record is `PROCESSING`.

### Load/Resilience Tests

- Prolonged slow dependency.
- Many clients timing out simultaneously.
- Exhausted retry budgets.
- Dependency returning `429`.
- Traffic bursts and thundering herds.
- Consumer backlog catch-up.
- Pod restarts mid-operation.

A test simulating HTTP `503` before server processing does not prove safety when timeouts happen after commit.

## 43. Chaos Engineering and Retry Storms

Simulations to run:

- +500 ms network latency.
- Packet loss or connection resets.
- Probabilistic `503` responses.
- Broker disconnects mid-ack.
- Database failovers.
- Slow provider that still completes operations.
- Consumer crashes post-commit.
- Clock skew affecting expiries/leases.

Observe:

- Does the retry budget cap load?
- Do circuit breakers trip promptly?
- Are new requests protected from old retries?
- Do duplicate business operations appear?
- Are unknown outcomes preserved for reconciliation?
- Does recovery trigger a secondary retry storm?
- Do SLOs and resource saturation stay inside guardrails?

Chaos tests need strict scope, environments, and rollback plans. Never run production fault injection outside approved governance.

## 44. Anti-Patterns to Avoid

**1. Infinite retries.** Failing dependencies get hammered continuously by callers.

**2. Immediate retries.** Synchronized callers create thundering herds.

**3. No total deadline.** Work keeps running long after callers gave up.

**4. Uncoordinated per-layer max retries.** Attempts multiply down the dependency chain.

**5. Retrying all HTTP 5xx.** Side effects may have committed before the error returned.

**6. Minting a new idempotency key per attempt.** Servers cannot recognize shared intent.

**7. Using random keys or unstable timestamps.** Retries fail to deduplicate.

**8. Storing idempotency keys only in memory.** Restarts or multiple replicas wipe protection.

**9. Committing dedup records and business updates in separate transactions.** Crashes skip business logic permanently.

**10. Reusing keys without checking payloads.** Risks executing wrong amounts or resources.

**11. Expiring idempotency records too early.** Late retries duplicate transactions.

**12. Treating timeouts as guaranteed failures.** Charges or orders may have succeeded.

**13. Retrying payments with a new key post-timeout.** Risks double-charging.

**14. Retrying validation or business rejections.** Adds load without fixing inputs.

**15. Retrying transactions containing external side effects.** DB rollbacks cannot undo emails or charges.

**16. Non-idempotent consumers.** Broker redeliveries repeat side effects.

**17. Not recording operation intent before external calls.** Crashes lose recovery and reconciliation context.

**18. Ownerless DLQs.** Poison messages loop forever or vanish uninvestigated.

**19. Scaling callers to fix downstream overload.** Sends even more traffic and connections downstream.

**20. Disabling all retries globally during incidents.** Prevents safe workflows from completing.

## 45. Retry and Idempotency Design Checklist

1. What business side effects does the operation cause?
2. Can timeouts happen after the server/provider commits?
3. Does error taxonomy distinguish transient, permanent, and unknown outcomes?
4. Are maximum attempts and total deadlines defined?
5. Are per-attempt timeouts capped by remaining deadline?
6. Does backoff include an exponential cap and jitter?
7. Are retry budgets configured per dependency/operation?
8. Could multi-layer retries amplify load?
9. Are cancellation and fail-fast behaviors defined?
10. Does the operation carry a stable idempotency key?
11. Does the key have scope, retention, and a payload fingerprint?
12. Are concurrent duplicate requests handled atomically?
13. Do idempotency records and business writes share valid transaction boundaries?
14. Do external providers offer idempotency/lookup APIs?
15. Do unknown outcomes have explicit states and reconciliation paths?
16. Do consumers use inbox/dedup and stable event IDs?
17. Does outbox publishing preserve stable IDs and replay safety?
18. Do DLQs have owners, alerts, and redrive policies?
19. Are `Retry-After` and rate limits honored?
20. Are circuit breakers, bulkheads, and load shedding tuned?
21. Do retry metrics separate original operations from attempts?
22. Do tests simulate commit-then-timeout and crash-before-ack?
23. Have peak traffic and retry storms been tested?
24. Do runbooks explain how to throttle retries without duplicating business effects?
25. Does business reconciliation count true operations rather than raw request attempts?

## 46. Conclusion

**Retries help systems recover from transient faults, yet unbounded retries without idempotency turn minor glitches into outages or turn one user action into multiple business transactions.**

A safe design combines:

- **Bounds:** maximum attempts, per-attempt timeouts, total deadlines, and retry budgets.
- **Pacing:** exponential backoff, jitter, `Retry-After`, circuit breakers, bulkheads, and load shedding.
- **Business protection:** idempotency keys, unique constraints, inbox/dedup, outbox, and expected versions.
- **Handling unknowns:** post-side-effect timeouts must be queried/reconciled before retrying.
- **Observability:** retry amplification, unknown outcomes, duplicate detections, DLQs, and business outcomes.
- **Verification:** fault injection covering post-commit crashes/timeouts, not just pre-processing rejections.

**Self-check question:** *If the Payment Provider charges successfully yet drops the response, Order Service retries three times, and the Payment Worker receives the same message twice, does your design guarantee exactly one recorded business charge, resolve the final outcome, and recover from crashes without extra side effects?*

A reliable system is not the one that retries the most. It is the one that knows **when to retry, how much to retry, which identifier to reuse, when to stop, and how to prove business effects executed strictly as intended**.