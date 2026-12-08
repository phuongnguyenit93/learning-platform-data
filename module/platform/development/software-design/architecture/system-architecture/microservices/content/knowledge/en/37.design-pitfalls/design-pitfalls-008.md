# Unbounded Retries and Duplicating Business Operations

> **Topic:** Software Design · System Architecture · Microservices  
> **Knowledge area:** Design Pitfalls  
> **Objective:** Understand why infinite or uncontrolled retries can overload systems and create duplicate transactions and side effects; design bounded retries, idempotency, deduplication, timeouts, backoff, and procedures for handling unknown outcomes.

## 1. What Are Retries and Why Do Systems Need Them?

A retry is re-attempting an operation after a prior attempt failed or failed to return a reliable outcome.

In distributed systems, transient failures can occur due to:

- Dropped network packets or connection resets.
- Target services experiencing brief overload.
- Database failovers or exhausted connection pools.
- Message broker rebalances or consumer restarts.
- DNS, TLS handshake, or service discovery glitches.
- External providers returning `429`, `503`, or timing out.
- Transactions hitting deadlocks or serialization conflicts.
- Pods restarting while a request is in flight.

Retries can improve completion rates when failures are genuinely transient. However, retrying without bounds, error classification, or side-effect protection can make the system much worse.

Example payment request:

~~~text
Order Service
     |
     | POST /payments
     v
Payment Service
     |
     | charge provider
     v
External Payment Provider
~~~

The provider charges successfully, yet the response drops on the return path. Order Service sees a timeout and resends `POST`. Without idempotency in Payment, the customer can be charged twice.

**A timeout only indicates that the caller did not receive a result within the deadline. It does not prove the server-side operation did not occur.**

## 2. The Pitfall: Unbounded Retries

An infinite retry loop looks deceptively simple:

~~~text
while request fails:
    send request again
~~~

Yet when a dependency is failing, the loop directs extra traffic straight at the weakest dependency.

Consequences:

- Request queues grow rapidly.
- Connection pools fill up with retry requests.
- CPU burns on repeated serialization, TLS, logging, and error handling.
- Downstream stays overloaded while response times climb.
- Callers time out and spawn even more retries.
- Multiple services retrying concurrently trigger a retry storm.
- A localized fault escalates into a system-wide outage.
- Operations with side effects execute multiple times.

~~~text
Normal load
    |
    v
Dependency slows down
    |
    v
Requests time out
    |
    v
Callers retry immediately
    |
    v
More load on slow dependency
    |
    v
More timeouts and retries
    |
    +------> Retry storm
~~~

Infinite retries also hold resources too long: threads, memory, sockets, database connections, and message leases. Requests no longer valuable to users continue consuming capacity.

**Retries must be bounded by attempt count, total duration, and total resources permitted.**

## 3. The Pitfall: Retrying a Non-Idempotent Operation

An idempotent operation can execute multiple times for the same intent with a final state equivalent to executing once.

Examples:

- Setting a resource's status to `INACTIVE` can be idempotent under identical conditions and semantics.
- Reading a record generally produces no business side effects.
- Incrementing a balance by 100,000 is not idempotent if each call adds again.
- Creating a new order can produce multiple orders if every request generates a new ID.
- Sending emails, issuing coupons, or creating shipments can repeat.
- Charging a card can generate multiple real financial transactions.

Example:

~~~text
Request 1: POST /orders
  -> Order ORD-1001 created
  -> Response lost

Retry:
  -> Order ORD-1002 created
  -> Response received

Result:
  One user intent, two orders
~~~

The caller only saw a timeout on the first attempt. If the endpoint lacks idempotency, retrying creates a second business transaction.

**Idempotency is a property of contracts and implementations, not something HTTP or message brokers provide automatically.**

## 4. Distinguishing Delivery Attempts, Request Attempts, and Business Operations

Keep these three concepts separate:

| Concept | Meaning | Example |
|---|---|---|
| **Delivery attempt** | One broker delivery of a message to a consumer | Broker redelivers an event after an unacked run |
| **Request attempt** | One HTTP/gRPC request sent by a caller | Client resends after timeout |
| **Business operation** | One unique business intent to be fulfilled | Customer wants to pay order `ORD-1001` |

One business operation can span multiple request attempts and delivery attempts. The system must ensure attempts sharing one intent never produce unintended duplicate side effects.

Never equate message delivery count with real payment count. Use a business operation ID or provider transaction reference to identify the business operation.

## 5. Retries Are Not the Answer to Every Error

Classify errors before retrying:

| Error category | Example | Recommended action |
|---|---|---|
| **Transient network error** | Connection reset, brief DNS failure | Bounded retry may apply |
| **Temporary overload** | `503`, `429` | Honor backoff, `Retry-After`, and budget |
| **Concurrency conflict** | Deadlock, serialization failure | Retry transaction if safely repeatable |
| **Validation error** | Missing field, invalid amount | Do not retry unchanged input |
| **Authentication error** | Expired token / wrong issuer | Refresh or fix credentials per policy; no infinite loop |
| **Authorization error** | `403` insufficient privileges | Do not retry blindly |
| **Business rejection** | Insufficient stock, payment declined | Do not retry the same request like a network glitch |
| **Resource not found** | Order does not exist | Do not retry infinitely |
| **Unknown outcome** | Timeout after sending side-effecting call | Query state before deciding |
| **Permanent configuration error** | Wrong endpoint, schema, or secret | Stop and alert the owner |

HTTP 5xx is not always safe to retry. A server might return `500` after committing its database while failing to serialize the response. Conversely, certain 4xx codes can be transient per contract when explicitly documented.

**Retryability must be defined by operation semantics and error codes**, not simply by checking whether the status code exceeds 499.

## 6. Bounded Retries: Capping Attempts

A retry policy needs:

- Maximum attempts.
- Total deadline.
- Per-attempt timeout.
- Backoff schedule.
- Jitter.
- Retryable error classification.
- Retry budget.
- Cancellation behavior.
- Final failure handling.

Example:

~~~text
Maximum attempts: 3 total (1 initial + 2 retries)
Per-attempt timeout: 1 second
Backoff base: 100 ms
Backoff cap: 500 ms
Jitter: enabled
Total operation deadline: 3 seconds
~~~

Numbers are illustrative. User-facing APIs often need short deadlines; batch jobs may tolerate more attempts and longer windows. Never apply one policy to every workload.

Clarify whether **maximum attempts** counts the initial attempt or only retries. A setting named "3 retries" typically means 4 total attempts. Name configuration fields unambiguously.

## 7. Exponential Backoff

Exponential backoff increases wait time after each failure:

~~~text
delay(n) = min(cap, base × 2^n)
~~~

Example with 100 ms base and 2-second cap:

| Retry # | Delay before jitter |
|---:|---:|
| 1 | 100 ms |
| 2 | 200 ms |
| 3 | 400 ms |
| 4 | 800 ms |
| 5 | 1,600 ms |
| 6 | 2,000 ms (cap) |

Backoff lowers call frequency while a dependency recovers. Yet if all clients retry at exact intervals of 100, 200, and 400 ms, traffic still arrives in synchronized waves.

## 8. Jitter: Preventing Synchronized Retries

Jitter adds randomness to delays so clients do not retry simultaneously.

Full jitter formula:

~~~text
delay = random(0, min(cap, base × 2^attempt))
~~~

Other variants add or multiply a random spread around the backoff curve. What matters is picking a consistent policy, capping delays, and testing it.

Example with 10,000 clients timing out simultaneously:

~~~text
Without jitter:
  10,000 retries at approximately the same instant

With jitter:
  retries spread across a bounded time window
~~~

Jitter does not replace maximum attempts or deadlines. A client allowed infinite retries will still generate heavy load.

## 9. Total Deadlines and Per-Attempt Timeouts

These two bounds serve distinct purposes:

- **Per-attempt timeout:** max time to wait for a single attempt.
- **Total deadline:** max time for the entire operation, including attempts and backoff.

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

If the caller has 500 ms remaining on its deadline, never start a new attempt configured with a 2-second timeout. Propagate deadlines down through tiers so downstream never works longer than the caller is willing to wait.

When the deadline expires:

- Stop issuing new attempts.
- Cancel work that can be cancelled safely.
- Release connections and threads.
- Record outcome as `failed` or `unknown` per semantics.
- Never assume the server-side operation rolled back.

Client-side cancellation does not automatically halt a committed server transaction or a request already delivered to an external provider.

## 10. Retry Budgets: Bounding System-Wide Retry Volume

Per-request max attempts can still unleash huge retry volumes when incoming traffic spikes.

A retry budget caps retry traffic relative to baseline traffic over a time window or via a token bucket.

Example:

~~~text
Original requests: 100,000 / minute
Retry budget: 5% of original traffic
Maximum retry attempts admitted: 5,000 / minute
~~~

This is an example policy, not a universal standard.

Apply:

- Budgets per service/dependency.
- Budgets per tenant or priority class if needed.
- Global retry quotas inside client libraries.
- Reduced or suspended retries when error rates spike.
- Priority for valuable fresh traffic over stale retries.
- Alerts when budgets deplete.

Retry budgets protect dependencies during prolonged outages. Once the budget is spent, callers fail fast or queue work durably per contract.

## 11. Avoid Retrying at Every Tier

A common mistake is every tier retrying independently:

~~~text
Mobile client: 3 attempts
    |
API Gateway: 3 attempts
    |
Order Service: 3 attempts
    |
Payment Client: 3 attempts
    |
Payment Service: 3 attempts
~~~

In the worst case, attempts multiply at every hop. Four tiers each allowing 3 attempts can trigger up to 81 leaf calls, depending on nesting.

Designate a **retry owner** per dependency boundary:

- Clients can retry if contracts are idempotent and deadlines allow.
- Gateways should generally avoid retrying side-effecting calls unless idempotency semantics are understood.
- Services can retry transient dependency blips within the request's budget.
- Message consumers maintain dedicated retry policies aligned with delivery models.
- External provider integrations must follow provider retry and rate-limit contracts.

Not every layer should retry. Design retries end-to-end under shared deadlines and budgets.

## 12. What Is an Idempotency Key?

An idempotency key is an identifier supplied by the caller or generated for a single business intent. The server uses it to recognize repeated attempts of the same operation.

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

If resent with the same key and matching payload per contract, the server returns the stored result or current operation status instead of charging again.

A key requires:

- Clear uniqueness scope: tenant, merchant, endpoint, or operation.
- Deterministic/stable generation for the same intent.
- No reuse for a distinct new operation.
- Binding to a payload fingerprint or immutable fields.
- Retention/expiry matching retry horizons and business recovery.
- Durable storage, never memory-only.
- Clear `processing`/`succeeded`/`failed`/`unknown` states in the model.
- Explicit conflict handling when the same key arrives with a different payload.

Never use the current timestamp or a fresh random UUID per retry. Each attempt would carry a distinct key and bypass deduplication.

## 13. Idempotency Stores and State Machines

An idempotency table can contain:

~~~text
idempotency_records
  scope
  idempotency_key
  request_hash
  operation_id
  status
  response_reference
  created_at
  expires_at
~~~

Enforce a unique constraint across scope and key per design:

~~~sql
CREATE UNIQUE INDEX uq_idempotency_scope_key
ON idempotency_records(scope, idempotency_key);
~~~

Illustrative state machine:

~~~text
NEW
 |
 v
PROCESSING
 |       \
 |        \--> UNKNOWN
 v
SUCCEEDED
 |
 +--> repeated request returns stored result/reference
~~~

Define terminal states and retry behavior clearly. Validation failures caught before side effects can be saved as `FAILED`. Provider timeouts often require `UNKNOWN` until reconciliation resolves them.

**Never purge idempotency records too early.** If a caller retries after a record expires, an old charge can execute a second time. Retention must span at least the retry window, provider idempotency window, and business recovery policy.

## 14. Handling the Same Key with a Different Payload

Suppose the same idempotency key arrives with a different amount:

~~~text
Attempt 1:
  key=K1001
  amount=590000 VND

Attempt 2:
  key=K1001
  amount=690000 VND
~~~

The server must neither silently return the old result nor execute a new operation. This is a contract conflict.

Return a stable error code such as `IDEMPOTENCY_KEY_REUSED_WITH_DIFFERENT_REQUEST` and log an audit record.

Base payload fingerprints on canonicalized business fields rather than raw JSON bytes, since field ordering or whitespace can differ. Define explicitly which fields are immutable.

## 15. Atomicity Between Idempotency Records and Side Effects

A subtle failure:

1. Server persists the idempotency key.
2. Server calls the payment provider.
3. Provider charges successfully.
4. Server crashes before persisting the result.
5. A retry sees the key stuck in `PROCESSING` or missing a response.
6. Calling the provider again without protection risks double-charging.

Mitigations depend on the side effect:

- Pass the provider's own idempotency key where supported.
- Persist operation intent before calling the provider.
- Save the provider reference as soon as received.
- Use a transactional outbox for internal steps.
- Support `UNKNOWN` states and reconciliation queries.
- Never auto-transition `UNKNOWN` to `FAILED` purely on timeout.
- Run recovery workers to finalize or determine status.

A local database transaction cannot make an external payment provider call atomic. Workflows must recover safely from crashes at each step.

## 16. Payments: Timeouts Do Not Mean Failed Charges

Example:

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

Payment Service cannot conclude the transaction failed. An appropriate state is `UNKNOWN`/`PENDING_RECONCILIATION`.

Workflow:

1. Preserve the operation ID and idempotency key.
2. Query the provider by reference/key if supported.
3. Check whether delayed webhooks/events arrive.
4. Reconcile internal ledgers against provider statements.
5. Retry the charge only when evidence and policy confirm it is safe.
6. Update Order via idempotent events/commands.
7. Audit and escalate exceptions when outcomes cannot be resolved.

Never spin up a new payment attempt with a new key just because the caller timed out. A retry must represent the same intent if it is the same checkout attempt.

## 17. HTTP Methods Do Not Guarantee Business Idempotency

HTTP defines semantics for certain methods:

- `GET` is designed to be safe and idempotent.
- `PUT` and `DELETE` carry idempotent HTTP semantics.
- `POST` is not idempotent by default.
- `PATCH` depends on operation and patch semantics.

Method names alone do not guarantee safe implementations. A `PUT` can send an email on every call, or a `DELETE` can repeat auxiliary side effects if code is not written idempotently.

Conversely, a `POST` endpoint can support idempotency keys, while a `GET` endpoint that mutates business state is simply bad design.

**Define idempotency by business operation and contract**, while respecting HTTP semantics so clients know when retrying is safe.

## 18. Database Transactions and Safe Retries

A transaction can fail due to deadlocks or serialization conflicts. In many DBMSs, retrying the entire transaction is valid if:

- The transaction did not commit.
- Logic can rerun safely.
- No external side effects executed inside the transaction.
- Inputs and expected versions remain valid.
- Retries are bounded.
- Unique constraints guard against duplicate operations.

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

return retryable failure
~~~

Never send emails, charge providers, or publish messages directly inside a transaction that you retry wholesale. If the transaction rolls back after an external side effect succeeded, rerunning creates duplicate external effects.

Use an outbox or persist intent to decouple database commits from external delivery.

## 19. Optimistic Concurrency and Expected Versions

Idempotency blocks repeating the same intent; optimistic concurrency protects against competing updates.

Updating an order:

~~~sql
UPDATE orders
SET status = 'CONFIRMED',
    version = version + 1
WHERE order_id = :order_id
  AND version = :expected_version;
~~~

If zero rows updated, the record changed or is no longer at the expected version. The caller must re-read current state and decide per domain rules.

Never blindly retry `UPDATE` on version conflict. You might overwrite a newer mutation or violate the state machine.

Idempotent operations and version-checked operations solve distinct problems; many workflows require both.

## 20. Message Brokers: At-Least-Once and Duplicate Delivery

Common message brokers deliver with at-least-once semantics under standard configurations. Consumers can receive redeliveries when:

- Processing completes yet ACK/offset commit fails.
- The consumer crashes between DB commit and offset commit.
- Rebalances reassign partitions/messages.
- Network timeouts prevent the broker from seeing an ACK.
- Retry/DLQ workflows route messages back onto queues.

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
Consumer sees E1 again
~~~

Consumers must implement idempotent processing or durable deduplication. Never assume messages arrive only once.

## 21. Inbox/Deduplication Pattern for Consumers

An inbox table records processed events:

~~~text
processed_messages
  consumer_name
  event_id
  processed_at

UNIQUE(consumer_name, event_id)
~~~

Consumer transaction:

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

Crucially, **the dedup record and business database update must share the same transaction** if they reside in the same database. Writing dedup first and crashing before business updates causes redeliveries to skip unapplied work.

For side effects outside the database, pair with provider idempotency or an outbox/workflow. An inbox table alone cannot make email or payment providers exactly-once.

## 22. Outbox Pattern and Publish Retries

Producers commit business state and event intent in one transaction:

~~~text
BEGIN
  UPDATE orders ...
  INSERT INTO outbox(event_id, event_type, payload)
COMMIT
~~~

A relay reads the outbox and publishes to the broker. If publishing succeeds and the relay crashes before marking delivered, the event can publish again.

Therefore:

- Events need stable `event_id` values.
- Relays need checkpointing and bounded retries per policy.
- Consumers must be idempotent.
- Outbox rows need controlled retention/cleanup.
- Monitoring must track pending age and delivery lag.
- Dead-letter/failed publishes need owners and runbooks.

Outboxes guarantee atomicity between business writes and event intent in the database. They do not guarantee exactly-once side effects across brokers and all consumers.

## 23. Exactly-Once: Avoiding Misusing the Term

A broker or stream processor can provide exactly-once semantics within supported transactions and state stores. That does not guarantee an entire business workflow runs once across:

- HTTP clients.
- Databases.
- Brokers.
- Payment providers.
- Email/SMS vendors.
- Shipping carriers.
- External APIs.

A broker transaction can commit offsets and output records atomically, yet if the consumer called an external provider before committing, the provider effect already occurred even if the broker transaction aborts.

Always state **which boundary exactly-once covers**. For external side effects, combine idempotency keys, deduplication, transactional outbox/inbox, and reconciliation.

## 24. Queue Retries, Visibility Timeouts, and Poison Messages

In work queues, messages redeliver if consumers fail to acknowledge before visibility timeouts or lease expiries.

Design for:

- Visibility/lease timeouts exceeding expected processing time, or heartbeat extensions.
- Bounded delivery counts.
- Exponential backoff and jitter via broker support or worker scheduling.
- Routing to a DLQ after max attempts or specific error conditions.
- Controlled redrive policies.
- Idempotent handlers.
- Alerts on DLQ age and depth.
- Procedures for inspecting and fixing poison messages.
- Retention aligned with business value.

A message failing due to malformed payloads will not become valid after 1,000 retries. Quarantine it, fix the producer/contract, or resolve manually.

A DLQ is not a trash bin to ignore. It needs an owner, alerts, replay policies, and auditing.

## 25. `Retry-After` and Rate Limiting

When a dependency returns `429` or `503` with `Retry-After`, clients should honor it if valid and within deadline/budget.

Watch out for:

- `Retry-After` can be seconds or an HTTP date.
- Clients must still enforce total deadlines.
- Prevent clients from all retrying at the exact same instant; mix in jitter per policy.
- Respect quotas per tenant, API key, or provider.
- Never retry if operations are non-idempotent or unknown outcomes remain unqueried.
- Apply circuit breakers/load shedding when dependencies cannot take more load.

Rate limiting protects dependencies; retries must never bypass quotas.

## 26. Circuit Breakers: Stop Calling Failing Dependencies

Common circuit breaker states:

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

- **Closed:** requests flow normally.
- **Open:** fails fast without continuing to overload the dependency.
- **Half-open:** lets limited probe requests test recovery.

Circuit breakers do not replace retry policies. They decide when to stop calling; retry policies govern how many times an operation may retry and wait behavior.

Avoid:

- Using one breaker across operations with different semantics.
- Overly sensitive thresholds causing flapping.
- Sending too many probes in half-open.
- Failing to separate local errors from dependency errors.
- Returning fake fallback data without disclosing it.
- Treating `OPEN` circuit states as business success.

Fallbacks must be domain-approved. Search may serve slightly stale cached results, whereas payment authorization cannot pretend to succeed.

## 27. Bulkheads and Load Shedding

Bulkheads cap resources any single dependency or workload may consume:

- Dedicated connection pools.
- Thread pools / concurrency limits.
- Bounded queue capacities.
- Per-dependency semaphores.
- CPU/memory quotas.
- Per-tenant concurrency caps.
- Separate worker deployments.

Load shedding rejects excess load early instead of letting every request time out and retry.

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

A fast, clear `503`/`429` is often better than holding requests for 30 seconds until timeout. Callers must still understand retryability, deadlines, and idempotency semantics.

## 28. Retry Storms and Cascading Failures

One downstream slowdown can cascade upward:

~~~text
Service A
   |
   v
Service B
   |
   v
Service C (slow)
   |
   +--> B retries
   |
   +--> A retries B
   |
   +--> Gateway retries A
            |
            v
        More traffic to C
~~~

Protections:

1. Bounded retries with backoff and jitter.
2. End-to-end deadline propagation.
3. Per-dependency retry budgets.
4. Circuit breakers and load shedding.
5. Bulkheads and concurrency limits.
6. Caches/fallbacks only when semantics allow.
7. Durable queues for suitable asynchronous workloads.
8. Never retry across multiple layers simultaneously.
9. Bounded autoscaling while monitoring saturation.
10. Runbooks with safe switches to throttle retries or shed traffic.

Autoscaling is not infinite relief. If a dependency is quota-bound or its database is saturated, scaling callers only sends more load at it.

## 29. Overly Long Timeouts Are Also a Retry Risk

If a request times out at 60 seconds after the user left at 3 seconds, the server may keep holding resources and complete the side effect. Meanwhile, the client may submit a new request.

Align timeouts with:

- User experience.
- Downstream deadlines.
- Database transaction durations.
- Queue processing semantics.
- External provider timeouts.
- End-to-end SLOs.
- Cancellation support.

Do not set timeouts so short that healthy requests retry constantly; do not set them so long that threads and connections stay tied up on dead dependencies.

**Timeouts and retries must be designed together.** Per-attempt timeouts, total deadlines, and cancellation policies must stay consistent.

## 30. Retry Guidance by Operation Type

| Operation | Retry guidance |
|---|---|
| Side-effect-free `GET` | Bounded retries within deadline |
| `PUT` state by resource/version | Retry only with clear semantics and expected version |
| `DELETE` resource | Contractually idempotent, though check responses/authorization |
| `POST` creating orders | Use idempotency key or unique business operation ID |
| Payment charge | Provider idempotency + lookup/reconciliation before retry |
| Sending email/SMS | Deduplicate by notification/job ID; provider idempotency if available |
| Reserving inventory | Reservation ID, expiry, and state machine |
| Publishing events | Stable event ID, outbox, and idempotent consumers |
| DB transaction conflict | Retry full transaction if no external side effects occurred |
| File upload | Stable object key, checksums, multipart resume, and completion idempotency |

Never infer an operation is safe purely from an HTTP method or function name. Know its side effects and contract.

## 31. Notifications: Duplicate Emails or SMS

Example:

1. Notification worker sends an email successfully.
2. Provider returns a response, yet the worker crashes before marking the job complete.
3. Queue redelivers the message.
4. Worker sends the email again.

Reduce duplicates with:

- Stable notification IDs.
- Unique constraints on logical notifications.
- Persisted statuses and provider message references.
- Provider idempotency when supported.
- Outbox/inbox patterns.
- Reconciliation/lookups if permitted by the provider.
- Clear template/version and recipient scoping.

Never guarantee email exactly-once when providers lack idempotency or lookup APIs. For unknown outcomes, pick a policy balancing duplicate risk vs. missed notice; document limitations and monitor.

## 32. Inventory Reservations: Retries Must Preserve the Same Intent

An order requests reserving 2 units. If retrying mints a new reservation ID each time, the system may reserve 4 or 6 units.

Design with:

- Stable reservation IDs tied to the order/attempt.
- Unique constraints within business scope.
- Immutable quantity and SKU per reservation ID.
- TTL/expiry and release semantics.
- State machine: `REQUESTED`, `RESERVED`, `RELEASED`, `EXPIRED`, `REJECTED`.
- Idempotent reserve and release commands.
- Reconciliation with the order lifecycle.

If the same reservation ID arrives with a different quantity, return a conflict and require the workflow to initiate an intentional new operation.

## 33. Sagas and Compensations Are Not Infinite Retries

A saga involves multiple steps and compensating actions:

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

If Payment fails, the saga releases inventory. Yet compensation itself can time out or be redelivered.

Each saga step needs:

- Stable saga ID and step ID.
- Command ID / idempotency key.
- Dedicated retry policy.
- Deadlines and timeouts.
- Persisted state to resume across crashes.
- Idempotent compensation.
- Handling for unknown outcomes.
- Escalation when compensation cannot finish.
- Reconciliation to confirm final state.

Compensation is not a system-wide physical rollback. For instance, a refund is a new transaction; it does not erase the original charge.

## 34. Do Not Retry Validation Errors or Business Rejections

An invalid-input error will not fix itself after 100 attempts.

Example:

~~~json
{
  "code": "INSUFFICIENT_INVENTORY",
  "retryable": false,
  "message": "Requested quantity is not available"
}
~~~

Or a payment declined under business rules. Clients should show appropriate feedback or prompt users for different action.

If retrying makes sense after state changes, that is **a new business decision** or an explicitly designed workflow, not blindly repeating the old request.

Error contracts can include retryability hints, though clients must not blindly trust hints across trust boundaries when server semantics are unverified.

## 35. Retries and Concurrency: Multiple Attempts Running Together

A client may retry while the first request is still running on the server, causing two attempts to execute concurrently.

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

Without idempotency or locking, both may create records or charge.

Ensure:

- Atomic idempotency key inserts backed by unique constraints.
- Resource locks or optimistic concurrency where needed.
- Operation owners/leases with fencing tokens for distributed workers.
- Returning `PROCESSING` on duplicate requests instead of re-executing.
- Bounded waiting for completion or returning `202`/status URLs if async.
- Never holding database locks across slow external network calls.
- Stale-processing recovery and reconciliation.

An in-memory mutex inside one pod offers no protection across multiple replicas or restarts.

## 36. Idempotency Records Stuck in `PROCESSING`

If a worker crashes, records can stay `PROCESSING` indefinitely.

Handle by:

- Persisting `started_at`, `lease_until`, and owner/attempt tokens.
- Running recovery workers scanning expired leases.
- Querying external side effects before re-executing.
- Using fencing/versions so stale workers cannot overwrite newer results.
- Transitioning to `UNKNOWN` when outcomes remain unverified.
- Escalating aged records.
- Never deleting stuck records just to allow re-charging.

A lease timeout means a worker may have died; it does not prove the operation never executed.

## 37. Retries in Background Jobs

Background jobs outlive synchronous requests, yet still need bounds.

Job metadata can include:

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

States:

~~~text
QUEUED
  |
  v
RUNNING
  |       \
  |        \--> RETRY_SCHEDULED
  v
SUCCEEDED
  |
  +--> FAILED / DEAD_LETTER / NEEDS_REVIEW
~~~

Distinguish retrying a job from enqueueing a new job. Schedulers must not enqueue duplicate jobs for the same business operation upon crash recovery.

Low-value jobs can expire; financial or critical jobs require durable retention and reconciliation. Policies follow domain criticality.

## 38. Retries for External APIs

External providers impose their own quotas, idempotency windows, and semantics. Make sure to:

- Read official documentation on retryable status codes.
- Honor `Retry-After` and rate limits.
- Use provider idempotency keys where supported.
- Persist provider request/reference IDs.
- Enforce total deadlines and bounded attempts.
- Never retry business declines like network glitches.
- Query operation status after timeouts when lookup APIs exist.
- Apply circuit breakers and provider-specific concurrency caps.
- Alert when `UNKNOWN` rates climb.
- Reconcile against settlement/reporting feeds where appropriate.

Never assume all providers share idempotency semantics or retention windows. Adapters should encapsulate those differences rather than forcing domain services to guess.

## 39. Sample Retry Policy Configuration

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

This is an illustrative configuration, not a standard schema for a specific framework. Timeouts, status codes, and retry budgets must be verified against real providers, workloads, and SLOs. Certain 5xx errors can occur after the provider processed the request; idempotency and lookups remain necessary.

## 40. Pseudocode for a Bounded Retry Loop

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

        sleep(delay)

    return bounded_retry_exhausted()
~~~

Adapt this pseudocode to your runtime. Avoid sleeping on request threads when retries can be scheduled asynchronously; preserve cancellation and deadlines. For side-effecting operations, reuse the exact same idempotency key for the same business intent across every attempt.

## 41. Observability: Measuring Whether Retries Help or Hurt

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

Metric names are illustrative. Keep labels bounded: service, dependency, operation, error class, environment. Never put idempotency keys, order IDs, trace IDs, or customer IDs into metric labels.

Logs and traces can carry operation IDs or correlation IDs per policy for case investigation. Never log bearer tokens, payment credentials, or raw PII.

Dashboards should show:

- Original request rate vs. retry rate.
- Retry amplification ratio.
- Attempts per successful operation.
- Retry exhaustion.
- Timeout/unknown outcomes.
- Circuit breaker states.
- Dependency latency and error rates.
- Idempotency hits and conflicts.
- Queue age, redelivery, and DLQ depth.
- Business duplicate outcomes.

Climbing retry rates are often a symptom of dependency degradation, not evidence of healthy recovery.

## 42. Retry Amplification Ratio

A simple metric:

~~~text
Retry amplification ratio
  = total retry attempts / original operations
~~~

For example, 100,000 original operations and 15,000 retry attempts:

~~~text
ratio = 15%
~~~

Define numerators and denominators carefully so one attempt across multiple tiers is not double-counted indiscriminately as multiple business retries. Track ratios per dependency and operation.

A rising retry ratio alongside rising latency and error rates signals dependency distress. A low retry ratio paired with rising duplicate payments is still a critical incident; combine technical and business metrics.

## 43. Alerting and Runbooks When Retries Spike

Alerts can trigger when:

- Retry budgets deplete.
- Retry amplification exceeds baseline.
- Circuit breakers remain open for extended periods.
- Timeout/unknown outcomes rise.
- DLQ age or depth exceeds thresholds.
- Idempotency conflicts rise.
- Provider rate-limit errors increase.
- Duplicate business operations are confirmed.
- Queue backlogs fail to catch up.
- Dependency latency breaches SLOs.

Runbook:

1. Identify the affected dependency and operation.
2. Compare original traffic against retry traffic.
3. Check recent deployments and configuration changes.
4. Check provider status, rate limits, and network health.
5. Determine whether errors are retryable or business rejections.
6. Lower retry budgets or enable fail-fast/load shedding per policy.
7. Protect critical operations and prevent unsafe new attempts.
8. Look up unknown payment/order operations.
9. Inspect DLQs and potential duplicate side effects.
10. Restore traffic gradually once dependencies stabilize.
11. Reconcile business outcomes.
12. Document the RCA and update retry/contract tests.

Never disable all retries blindly when operations rely on safe retries to complete. Differentiate by dependency and side effects.

## 44. Testing: Proving Retries Are Safe

### Functional tests

- Retryable network error eventually succeeds.
- Non-retryable validation error stops immediately.
- Max attempts are respected.
- Total deadlines are honored.
- `Retry-After` is handled per contract.
- Jitter and backoff stay within bounds.

### Idempotency tests

- Same key, same payload produces one operation.
- Same key, different payload is rejected.
- Concurrent duplicate requests do not create two records.
- Replayed responses return the same operation result/reference.
- Key expiry matches retry windows.
- Mid-processing crashes recover safely.

### Failure-injection tests

- Server commits, then response drops.
- Provider charges, then client times out.
- Consumer updates DB, then crashes before ack.
- Outbox publishes, then relay crashes.
- Database deadlock/serialization conflicts.
- Circuit breaker open/half-open transitions.
- Broker redelivery and DLQ routing.

### Load/resilience tests

- Sustained slow dependency.
- Many clients timing out simultaneously.
- Retry budget exhaustion.
- Dependency returning `429`.
- Burst traffic and thundering herds.
- Consumer backlog catch-up.
- Pod restarts while operations are `PROCESSING`.

A test that merely mocks HTTP 503 before the server does any work does not prove safety when timeouts strike after commit.

## 45. Chaos Engineering and Retry Storms

Simulate:

- 500 ms added network latency.
- Packet loss or connection resets.
- Dependencies returning `503` at a configured rate.
- Brokers disconnecting during ack.
- Database failovers.
- Providers responding slowly while still completing operations.
- Consumers crashing after commit.
- Clock skew affecting expiries and leases.

Observe:

- Do retry budgets enforce caps?
- Do circuit breakers open promptly?
- Is fresh traffic protected from stale retries?
- Do any duplicate business operations appear?
- Are unknown outcomes retained for reconciliation?
- Does recovery trigger a secondary retry storm?
- Do SLOs and saturation stay within guardrails?

Chaos tests require clear scope, safe environments, and rollbacks; never inject faults in production outside approved procedures.

## 46. Anti-Patterns to Avoid

**1. Infinite retries.** A failing dependency gets hammered continuously by callers.

**2. Immediate retries.** Clients retry in lockstep, creating thundering herds.

**3. Missing total deadlines.** Requests continue executing long after callers stop waiting.

**4. Every layer retrying independently.** Attempts multiply down the dependency chain.

**5. Retrying every HTTP 5xx.** Repeats side effects that already committed before the server errored.

**6. Minting a new idempotency key per attempt.** The server fails to recognize the requests share one intent.

**7. Using random keys or unstable timestamps.** Retries fail to deduplicate.

**8. Storing idempotency keys only in memory.** Restarts or multiple replicas lose protection.

**9. Writing dedup markers in a separate transaction before business updates.** Crashes leave work skipped yet marked done.

**10. Accepting idempotency keys without validating payloads.** Reusing keys across amounts/resources causes wrong results.

**11. Purging idempotency records prematurely.** Late retries re-execute old transactions.

**12. Treating timeouts as confirmed failures.** Charges or orders may have succeeded.

**13. Retrying payments with a fresh key after timeout.** Risks double-charging.

**14. Retrying validation or business rejections.** Burns load without fixing inputs.

**15. Retrying transactions containing external side effects.** Database rollbacks do not undo sent emails or charges.

**16. Non-idempotent consumers.** Broker redeliveries duplicate side effects.

**17. Calling external APIs before recording operation intent.** Crashes lose recovery and reconciliation trails.

**18. Unowned DLQs.** Poison messages retry forever or get forgotten.

**19. Scaling callers to fix downstream overload.** Sends even more traffic and connections downstream.

**20. Disabling all retries globally during incidents.** Breaks workflows that depend on safe retries to complete.

## 47. Retry and Idempotency Design Checklist

1. What business side effects does the operation produce?
2. Can timeouts happen after the server/provider already committed?
3. Does error taxonomy distinguish transient, permanent, and unknown outcomes?
4. Are maximum attempts and total deadlines configured?
5. Is per-attempt timeout capped by the remaining deadline?
6. Does backoff have exponential caps and jitter?
7. Are retry budgets defined per dependency/operation?
8. Do retries across tiers cause amplification?
9. Are cancellation and fail-fast behaviors implemented?
10. Does the operation use a stable idempotency key?
11. Does the key have scope, retention, and payload fingerprinting?
12. Are concurrent duplicate requests handled atomically?
13. Do idempotency records and business writes share appropriate transaction boundaries?
14. Do external providers offer idempotency/lookup APIs?
15. Do unknown outcomes have explicit states and reconciliation paths?
16. Do consumers use inbox/dedup and event IDs?
17. Do outbox publishes use stable IDs and replay safety?
18. Does the DLQ have an owner, alerts, and a redrive policy?
19. Are `Retry-After` and rate limits honored?
20. Are circuit breakers, bulkheads, and load shedding aligned?
21. Do retry metrics distinguish original operations from retry attempts?
22. Do tests simulate commit-then-timeout and crash-before-ack?
23. Have peak traffic and retry storms been tested?
24. Do runbooks provide ways to throttle retries without duplicating business effects?
25. Does business reconciliation verify actual operations rather than counting request attempts?

## 48. Conclusion

**Retries help systems recover from transient failures, yet unbounded retries without idempotency turn minor blips into outages or duplicate a single intent into multiple business transactions.**

A safe design requires:

- **Bounds:** maximum attempts, per-attempt timeouts, total deadlines, and retry budgets.
- **Pacing:** exponential backoff, jitter, `Retry-After`, circuit breakers, bulkheads, and load shedding.
- **Business protection:** idempotency keys, unique constraints, inbox/dedup, outboxes, and expected versions.
- **Handling uncertainty:** timeouts after side effects must be queried and reconciled before retrying.
- **Observability:** retry amplification, unknown outcomes, duplicate detection, DLQs, and business outcomes.
- **Verification:** fault injection covering post-commit crashes and timeouts, not just pre-processing errors.

**Self-check question:** *If the Payment Provider charges successfully yet drops the response, Order Service retries three times, and Payment Worker receives the same message twice, does your design guarantee only one business charge is recorded, resolve the final outcome, and recover from crashes without extra side effects?*

A reliable system is not the one that retries the most. It is the one that knows **when to retry, how much to retry, which identifier to reuse, when to stop, and how to prove business actions executed strictly per intent**.
