# Managing Timeouts, Retries, and Idempotency Across Network Boundaries

## Lesson Objectives

When a component calls a service over a network, it does not control the full processing time and does not always know whether the request was executed. A server may have committed data while the response was lost; the client sees a timeout and cannot distinguish an operation that never ran from one that succeeded.

With uncontrolled retries, a single request can create multiple transactions, send duplicate notifications, or write duplicate records. If timeouts are too short, the system generates unnecessary retries; if timeouts are too long, resources are held and failures cascade. Therefore, timeouts, retries, and idempotency must be designed together at network boundaries.

In Loose Coupling design, network contracts must specify deadlines, repeatability, uncertain outcomes, and reconciliation paths. After this lesson, you will be able to:

- Explain why a timeout does not prove a server-side operation failed.
- Configure phase-level timeouts and overall deadlines.
- Classify retryable errors versus errors that should not be retried.
- Use backoff, jitter, retry budgets, and `Retry-After` to avoid amplifying load.
- Design stable idempotency keys for a single business intent.
- Handle duplicate requests, concurrent requests, and unknown outcomes.
- Distinguish at-most-once, at-least-once, and effectively-once business effects.
- Test timeouts, retries, duplicates, partial failures, and reconciliation capability.

## 1. Network Boundaries Create Uncertain Outcomes

Within a single process, a function call typically returns a value or throws an exception directly. Over a network, caller and server can lose contact at any stage:

1. The client has not sent the request yet.
2. The request left the client but has not reached the server.
3. The server received the request but has not finished processing.
4. The server executed the side effect but has not sent the response.
5. The response was sent but lost on the return path.
6. The client received the response but timed out before the application processed it.

A client-side timeout only indicates that the client did not receive a result in time. It does not prove what the server actually did.

### 1.1. Lost Response After Successful Commit

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Payment Service
    participant DB as Payment Database
    C->>S: POST /payments
    S->>DB: Create payment
    DB-->>S: Commit success
    S--xC: Response lost / timeout
    Note over C: Client does not know payment was created
    C->>S: Retry POST /payments
    S->>DB: Create another payment?
```

If the client resends the request as a new operation, the server may create a second transaction. This is why retrying an operation with side effects requires idempotency or a mechanism to determine the outcome of the prior attempt.

### 1.2. Timeouts Are Not Rollbacks

A client-side timeout does not automatically abort transactions or reverse side effects on the server. Even if the client closes the socket, the server may continue processing if it has not received a cancellation signal or the operation cannot safely stop.

Distinguish between:

- **Failed to send:** evidence exists that the request never left the client or was never accepted; resending may be safe depending on the protocol.
- **Sent, no response received:** outcome is uncertain; requires an idempotency key or status lookup.
- **Explicit error received from server:** the server responded with an error, yet you must clarify whether it occurred before or after side effects.
- **Success acknowledgment received:** guarantees only the completion level published by the contract, such as durable persistence or queue acceptance.

Do not lump all of these cases into one generic `NETWORK_ERROR` if callers need different retry decisions.

## 2. Designing Phase-Specific Timeouts

Timeouts bound wait durations or how long an operation is allowed to run. A network request typically has multiple phases with distinct characteristics:

| Timeout Type | Bounds | Example Risk If Missing |
|---|---|---|
| DNS timeout | Hostname resolution time | Requests hang waiting on DNS resolution |
| Connect timeout | TCP/TLS connection establishment time | Connection pool occupied by failing connections |
| TLS/handshake timeout | Security handshake completion time | Connections hang during setup |
| Write timeout | Request body transmission time | Client blocks when sending large payloads or over slow links |
| Read/response timeout | Wait time for response or next chunk | Requests hold resources too long |
| Overall deadline | Total time for the entire use case | Multiple steps and retries add up past caller's limit |

Exact names and configurability depend on the HTTP client, RPC framework, or driver. Understand which timeouts merely stop waiting, which request cancellation, and which are propagated to the server.

### 2.1. Using an Overall Deadline

Suppose a checkout API has a 2-second time budget. It calls inventory, payment, and order persistence services. If each dependency sets its own 2-second timeout, total time can far exceed the request's limit.

Instead, create a shared deadline and pass remaining time down to each step:

```typescript
type Deadline = Readonly<{ expiresAtMonotonicMs: number }>;

function remainingMs(deadline: Deadline, nowMs: number): number {
  return Math.max(0, deadline.expiresAtMonotonicMs - nowMs);
}

async function checkout(command: CheckoutCommand): Promise<CheckoutResult> {
  const deadline: Deadline = {
    expiresAtMonotonicMs: monotonicNow() + 2_000,
  };

  const inventoryBudget = Math.min(500, remainingMs(deadline, monotonicNow()));
  const reservation = await inventory.reserve(command.items, {
    timeoutMs: inventoryBudget,
  });

  const paymentBudget = Math.min(1_000, remainingMs(deadline, monotonicNow()));
  const payment = await payments.authorize(command.payment, {
    timeoutMs: paymentBudget,
  });

  return orders.confirm(command.orderId, reservation, payment, {
    timeoutMs: remainingMs(deadline, monotonicNow()),
  });
}
```

This is pseudocode illustrating budget allocation. `monotonicNow()` represents the runtime's monotonic clock; never compute deadlines using wall-clock time that can jump backward or forward while a request runs. Each dependency still needs its own cap, yet must never exceed the overall deadline.

### 2.2. Propagate Deadlines Instead of Adding Fresh Timeouts at Every Layer

If each layer receives a 2-second timeout and creates a fresh 2-second timeout for the next dependency, a five-layer chain can stretch to nearly 10 seconds. Propagating deadlines across layers preserves the shared budget.

Contracts can pass:

- an absolute deadline under agreed clock semantics;
- or remaining time computed at each hop.

Across machines, do not compare one machine's monotonic timestamp with another's. Usually propagate deadlines via protocol headers or pass remaining budgets while subtracting processing time at each hop, accounting for clock skew.

### 2.3. Choose Timeouts Based on Latency Distributions

Timeouts should reflect actual latency and SLOs, not arbitrary numbers. Examine:

- percentile latency distributions such as p50, p95, p99;
- normal processing time and queueing time;
- cost of timing out too early versus too late;
- how many retries can fit within the deadline;
- how long the caller or user is willing to wait.

Timeouts set near p50 trigger excessive false timeouts under normal load. Too-long timeouts hold connections, threads, request contexts, and memory longer than necessary. Monitor and tune with operational data.

## 3. When Should You Retry?

Retrying means resending an operation after an error considered transient or after an uncertain outcome. Retries can improve completion rates during brief network blips, yet can also amplify incidents.

### 3.1. Classify Outcomes Before Retrying

| Outcome | Example | Typical Handling |
|---|---|---|
| Authentication/authorization error | Expired token, missing permission | Do not retry identical request; refresh credentials or return error |
| Validation/business error | Invalid amount, order already rejected | Do not auto-retry if inputs/conditions remain unchanged |
| Transient error | Connection reset, service unavailable | May retry with bounds if operation is safe |
| Rate limit | HTTP 429 or throttling signal | Honor `Retry-After` and retry budget |
| Gateway/transient server error | 502, 503, some 504s | May retry depending on semantics and idempotency |
| Timeout after sending request | Unknown whether server executed it | Retry safely only with idempotency or reconciliation capability |
| Conflict/version mismatch | Optimistic concurrency conflict | Re-read state and make business decision; do not retry blindly |
| Programming/configuration error | Null reference, missing config | Retrying rarely helps; fix root cause |

Do not decide solely by HTTP status code. For instance, a `500` can occur before or after side effects; a `409` can be a business conflict or an idempotency key reused with a mismatched payload. API contracts must classify errors clearly.

### 3.2. Conditions for Retrying an Operation with Side Effects

Before retrying, satisfy at least one of these conditions:

1. Evidence confirms the request was never executed.
2. The operation is inherently idempotent by contract.
3. The request carries an idempotency key and the server guarantees key-based deduplication.
4. The caller can query status/operation ID to determine the outcome before deciding.

Without one of these conditions, retries can create duplicate side effects. For unsafe operations, return an unknown status or trigger reconciliation instead of resending blindly.

## 4. Backoff, Jitter, and Retry Budgets

Immediate retries can cause many clients to hit an overloaded service simultaneously. If all clients retry on the same schedule, they can trigger synchronized load spikes (thundering herd).

### 4.1. Exponential Backoff

A common formula for wait duration before the `n`-th retry:

\[
d_n = \min(d_{max}, d_{base} \times 2^n)
\]

Where `d_base` is the initial wait time and `d_max` is the upper cap. Exponential backoff increases the wait interval after each failure.

### 4.2. Adding Jitter

Jitter randomizes retry delays so clients do not retry simultaneously:

\[
d_n = U(0, \min(d_{max}, d_{base} \times 2^n))
\]

`U(0, x)` is a random value between 0 and `x` (full jitter). Some systems use equal jitter or decorrelated jitter; what matters is choosing a bounded, testable policy.

Example:

```typescript
function retryDelayMs(
  attempt: number,
  baseMs: number,
  maxMs: number,
  random: () => number,
): number {
  const ceiling = Math.min(maxMs, baseMs * 2 ** attempt);
  return Math.floor(random() * ceiling);
}
```

Injecting the random function lets tests control outcomes. In production, use the runtime's appropriate random generator.

### 4.3. Honor `Retry-After`

If the server returns `Retry-After`, clients should obey that value within their deadline and policy. The header may express seconds or an HTTP-date depending on the protocol. Do not retry sooner merely because local backoff is shorter.

If `Retry-After` exceeds the overall deadline, the caller should stop and return an appropriate result rather than holding the request indefinitely.

### 4.4. Retry Budgets

Cap the retry count or the ratio of retries to total requests. For example, a client might allow at most two retries within a deadline, or cap retry rate over a sliding window.

Retry budgets prevent transient failures from turning into amplified load. When the budget is exhausted, the system must return an error, enqueue work, or switch to a defined fallback.

### 4.5. Avoid Retrying at Every Layer

If an API gateway retries 3 times, service A retries 3 times, and service B retries 3 times, a leaf operation can be called up to 27 times in the worst case. Pick one authoritative layer responsible for retries per operation, or partition responsibility clearly within a shared budget.

Never let multiple libraries retry independently without awareness of each other's policies. Document max end-to-end attempts and per-hop attempts.

## 5. Idempotency: Repeating Without Repeating Side Effects

An idempotent operation produces the same business effect when executed once or multiple times with the same inputs/operation identifier. This definition refers to observable effects, not necessarily identical responses every time.

For instance, setting an account status to `SUSPENDED` can be idempotent if calling it repeatedly preserves the same state. An operation to "deduct 100,000 VND" is not idempotent if every call deducts more money.

### 5.1. Idempotency Keys

An idempotency key is a stable identifier for a single business intent. The client generates the key once for that operation and reuses it across retries of the same intent.

```http
POST /payments
Idempotency-Key: pay-intent-8c1f
Content-Type: application/json

{
  "orderId": "ORD-2048",
  "amount": 1250000,
  "currency": "VND"
}
```

If the client times out and resends the same request, the server uses the key to recognize that the request has already been processed or is in progress. Never generate a new key on each retry; doing so turns each retry into a new intent.

### 5.2. Key Scoping

Keys need explicit scope, commonly combining:

- tenant or account;
- operation/endpoint;
- client-supplied key;
- retention duration and expiration rules.

Do not treat keys as authentication credentials. Knowing a key does not automatically grant permission to read results or mutate resources. Servers must still authenticate and authorize independently.

### 5.3. Binding Payloads to Keys

Servers should store a fingerprint/hash of the canonicalized payload alongside the key. If the same key is reused with a different payload, return a conflict error rather than mistakenly returning the old result or executing a new side effect.

For example:

```text
Key: pay-intent-8c1f
Fingerprint: hash(orderId=ORD-2048, amount=1250000, currency=VND)
Result: paymentId=PAY-771, status=AUTHORIZED
```

A repeated request with the same key and same fingerprint can receive the stored result. Same key with a different amount must be rejected per contract.

## 6. Storing Idempotency Atomically

Simply caching the key before performing side effects is insufficient. Two concurrent requests could both check "not yet present", then both execute the operation.

### 6.1. Avoiding Race Conditions Between Concurrent Duplicates

An implementation pattern when side effects live in the same database:

1. Define a unique constraint on the key scope.
2. Within a transaction, insert or lock the idempotency record.
3. Verify the fingerprint.
4. If already completed, return the stored result.
5. If first request, apply business changes and store the response in the same transaction.
6. Commit both business changes and the idempotency outcome.

Pseudocode:

```typescript
async function executeTransfer(
  command: TransferCommand,
  key: string,
): Promise<TransferResult> {
  const fingerprint = hash(canonicalize(command));

  return database.transaction(async (tx) => {
    const { record, created } = await tx.idempotency.claimOrGetForUpdate({
      scope: `transfer:${command.accountId}`,
      key,
      fingerprint,
      state: "PROCESSING",
    });

    if (record.fingerprint !== fingerprint) {
      throw new IdempotencyKeyConflict();
    }

    if (record.state === "COMPLETED") {
      return record.response as TransferResult;
    }

    if (!created) {
      throw new IdempotencyOperationInProgress(record.operationId);
    }

    const result = await tx.transfers.apply(command);
    await tx.idempotency.complete(record.id, result);
    return result;
  });
}
```

This is pseudocode; `claimOrGetForUpdate` must be implemented via unique constraints/locking or equivalent database primitives and return `created=true` only for the request that wins execution rights. Duplicate requests seeing `COMPLETED` replay the result; if a long workflow has already committed `PROCESSING`, duplicates receive operation-in-progress to wait or poll rather than repeating the side effect. Applying the transfer and saving the response must share the same transaction. Never assume a separate `SELECT` followed by `INSERT` is safe under concurrent requests.

### 6.2. The `PROCESSING` State

For long-running operations, servers may need to represent a `PROCESSING` state. Duplicate requests arriving while execution is underway can:

- wait for the first request's result;
- receive `202 Accepted` with an operation ID for polling;
- receive a retryable error advising when to retry;
- receive current status if permitted by the contract.

Crucially, never launch a second side effect. The processing state requires a lease/timeout or recovery mechanism if a worker dies mid-flight; otherwise, the key can remain stuck indefinitely.

### 6.3. Storing Results for Replay

So retries receive consistent outcomes, servers usually store the completed response or a reference to the outcome. Contracts should specify:

- whether the original status code and body are replayed;
- which headers are replayed;
- which fields may vary over time;
- whether clients can poll operations by key or operation ID;
- how long outcomes are retained.

You do not always need to store the entire response if it can be safely reconstructed from the operation record. However, retries must be guaranteed never to trigger new side effects.

## 7. Idempotency Across Multiple Services

A local database transaction cannot automatically span side effects at an external provider. For example, a payment service records an operation in its database and then calls a payment gateway. If the provider charges the card yet the response is lost, the local database cannot know the outcome for sure.

### 7.1. Propagating Idempotency Keys Downstream

If a provider supports idempotency keys, forward the same key or a stable derived key for the same payment intent. This allows the provider to deduplicate repeated requests at its boundary.

```typescript
await paymentProvider.charge({
  amount: command.amount,
  currency: command.currency,
  customerId: command.customerId,
  idempotencyKey: command.idempotencyKey,
});
```

Not all providers use identical semantics or retention windows. Verify key scoping, retention duration, mismatched-payload behavior, and status-lookup APIs.

### 7.2. Durable Operation Records and Reconciliation

For external side effects, a workflow can:

1. Persist an operation record with status `PENDING` and the idempotency key.
2. Send the request to the provider using a stable key.
3. Persist the provider result and transition status to `SUCCEEDED` or `FAILED`.
4. If a timeout leaves the outcome unclear, mark it `UNKNOWN`/`RECONCILIATION_REQUIRED`.
5. Query the provider by operation/reference/key before resending an operation that could create a duplicate charge.

An `UNKNOWN` state carries meaning: the system lacks sufficient evidence to confirm success or failure. Never force it to `FAILED` merely because the client timed out.

### 7.3. Outbox and Inbox

Transactional outbox saves business changes and messages to publish within the same database transaction. A background publisher sends outbox records to the broker; if resent, stable message IDs allow consumers to recognize them.

An inbox/deduplication table at the consumer records processed messages. When the consumer updates local data, writing the inbox record and local side effects should share the same transaction.

```mermaid
flowchart TD
    A[Business transaction] --> B[(Business data)]
    A --> C[(Outbox record)]
    C --> D[Outbox publisher]
    D --> E[(Message broker)]
    E --> F[Consumer]
    F --> G[Inbox / dedup record]
    F --> H[(Consumer data)]
```

Outbox/inbox shrinks the window for message loss and duplicate processing within controlled boundaries. They do not create absolute end-to-end exactly-once guarantees across external systems; consumers and providers still need appropriate idempotency.

## 8. At-Most-Once, At-Least-Once, and Effectively-Once

Distributed systems often choose among or combine delivery guarantees:

| Guarantee | Meaning | Trade-off |
|---|---|---|
| At-most-once | A message/operation is attempted at most once | Operations can be lost if failures happen before completion |
| At-least-once | System keeps delivering/attempting until acknowledged per policy | Duplicates can occur; consumers must be idempotent |
| Effectively-once effect | May deliver/attempt multiple times, yet business side effects apply only once within protected scope | Requires deduplication/idempotency, state persistence, and proper transaction boundaries |

"Exactly once" is frequently overused. A broker can guarantee exactly-once processing within its own transaction or log scope, yet side effects to external databases, email providers, or payment gateways still require dedicated mechanisms. State the exact guarantee scope instead of promising end-to-end exactly-once.

### 8.1. Retries Alone Do Not Create Safe At-Least-Once

Retries increase the likelihood an operation executes, yet without deduplication they can trigger multiple side effects. At-least-once delivery typically pairs with idempotent consumers or inbox records.

### 8.2. At-Most-Once Risks Losing Operations

If a client never retries after a timeout, the operation may never have reached the server. For non-critical telemetry or notifications, occasional loss may be acceptable. For payments, orders, or permission changes, explicit state tracking and reconciliation are required.

## 9. HTTP Methods and Idempotent Semantics

HTTP defines several methods with idempotent semantics:

- `GET` is designed for reading and producing no business side effects.
- `PUT` generally replaces resource state at a URI; sending the same representation repeatedly should yield the same effect.
- `DELETE` has idempotent final-effect semantics: deleting an already deleted resource leaves it non-existent, even if responses differ.
- `POST` is not idempotent by default; servers may create resources or execute new actions on each call.

Do not infer behavior from the method name alone. A poorly implemented `GET` endpoint can still mutate data. A `POST` can become idempotent by contract when using idempotency keys and persisted results.

### 9.1. Responses Do Not Have to Be Identical

Idempotency concerns the effect of the operation, not requiring every call to return the exact same status code. For instance, the first `DELETE` may return `204`, and a repeat call `404`, while final resource state remains deleted. With idempotency-key APIs, servers often replay the original response for a consistent experience.

### 9.2. Conditional Requests and Optimistic Concurrency

For resource updates, `ETag`/`If-Match` or version checks prevent overwriting newer state. When versions mismatch, the client must re-read and decide updates based on new state; never blindly retry the same stale payload.

Idempotency and optimistic concurrency solve two different problems:

- Idempotency prevents one intent from creating side effects multiple times.
- Versioning/preconditions prevent a stale update from overwriting newer state.

## 10. Timeouts, Cancellation, and Retries Must Coordinate

A timeout can end caller waiting without halting server work. Cancellation can send a stop signal, yet cannot reverse already committed side effects.

A policy must answer:

- Once the deadline expires, may a new retry begin?
- If the caller cancels, are pending retries and subsequent requests canceled?
- If the initial request had an uncertain outcome, does a retry reuse the key or query status first?
- If the server receives cancellation after committing, how are response/operation states represented?
- Does background work continue if the client disconnects?

Caller example with deadline and cancellation:

```typescript
async function callWithDeadline<T>(
  operation: (signal: AbortSignal) => Promise<T>,
  timeoutMs: number,
): Promise<T> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);

  try {
    return await operation(controller.signal);
  } finally {
    clearTimeout(timer);
  }
}
```

This is a client-side illustrative example. `AbortSignal` is only effective to the extent the dependency supports cancellation; if the server already processed the request, aborting does not roll back side effects. The system still needs idempotency or reconciliation to handle uncertain outcomes.

## 11. Bounded Retry Example

A retry policy can combine deadlines, max attempts, error classification, and backoff:

```typescript
type RetryPolicy = Readonly<{
  maxAttempts: number;
  baseDelayMs: number;
  maxDelayMs: number;
}>;

async function retry<T>(
  operation: (attempt: number) => Promise<T>,
  policy: RetryPolicy,
  shouldRetry: (error: unknown) => boolean,
  remainingBudgetMs: () => number,
  sleep: (ms: number) => Promise<void>,
  random: () => number,
): Promise<T> {
  for (let attempt = 1; ; attempt++) {
    try {
      return await operation(attempt);
    } catch (error) {
      if (attempt >= policy.maxAttempts || !shouldRetry(error)) throw error;

      const ceiling = Math.min(
        policy.maxDelayMs,
        policy.baseDelayMs * 2 ** (attempt - 1),
      );
      const delay = Math.floor(random() * ceiling);

      if (delay >= remainingBudgetMs()) throw error;
      await sleep(delay);
    }
  }
}
```

This is abbreviated pseudocode. A production implementation also needs to:

- pass the cancellation signal into `operation` and `sleep`;
- honor `Retry-After`;
- compute per-attempt timeouts;
- ensure operations are safe to retry;
- distinguish timeouts with uncertain outcomes from errors guaranteed not to have executed;
- record attempts, delays, and causes;
- avoid exceeding the deadline during sleep or when starting a new attempt.

A retry helper cannot decide idempotency on behalf of the business contract. Callers must supply stable keys or invoke the helper only on safe-to-repeat operations.

## 12. Circuit Breakers, Bulkheads, and Rate Limiting

Retries are not the only tool for handling network errors. When a dependency suffers prolonged failure, continuous retries worsen the situation.

### 12.1. Circuit Breakers

Circuit breakers monitor failures and temporarily halt sending requests when a dependency appears unhealthy. Common states:

- **Closed:** requests flow normally; errors are tracked.
- **Open:** requests are rejected or redirected during a cooldown period.
- **Half-open:** permits a few probe requests to check if the dependency has recovered.

Circuit breakers prevent requests from tying up resources and relieve pressure on struggling dependencies. They do not replace timeouts, retries, or idempotency.

### 12.2. Bulkheads

Bulkheads isolate resource pools per dependency or workload. For example, a payment provider is capped at a fixed number of connections/tasks so one slow dependency cannot exhaust resources across the entire application.

### 12.3. Rate Limiting

Rate limiting throttles request velocity. When a server returns throttling signals, clients should respect `Retry-After`, slow down, and avoid triggering retry storms.

These mechanisms complement retries:

| Mechanism | Goal |
|---|---|
| Timeout/deadline | Bound wait duration and use-case budget |
| Retry/backoff | Controlled recovery from transient failures |
| Idempotency | Prevent duplicate side effects when identical intent is resent |
| Circuit breaker | Stop calling a dependency experiencing sustained failure |
| Bulkhead | Limit how much resource one dependency can consume |
| Rate limiting | Regulate request rate to prevent overload |

## 13. Observing Timeouts, Retries, and Idempotency

Without proper telemetry, retries can mask incidents or generate hidden load nobody notices.

Log/record:

- operation name and dependency/provider;
- appropriately masked/hashed operation ID or idempotency key;
- attempt count and error category;
- timeout phase and remaining deadline budget;
- backoff delay and `Retry-After`;
- idempotency record state: new, processing, completed, conflict, unknown;
- reconciliation results;
- total latency and per-attempt latency.

Never log secret keys, tokens, payment payloads, or unnecessary personal data. When lookup by key is needed, use secure logging practices and access controls.

Useful metrics:

- timeout rate by dependency and phase;
- retries per operation;
- retry exhaustion rate;
- idempotency replay and key conflict counts;
- count of operations in unknown/reconciliation-required states;
- circuit breaker open duration;
- queue depth and age of queued work.

Avoid using idempotency keys, order IDs, or request IDs as high-cardinality metric labels. Use logs/traces for individual identifiers and metrics for aggregates.

## 14. Testing Safe Repeatability Across Network Boundaries

Testing only the happy path is insufficient. Simulate scenarios where requests and responses can be lost independently.

| Scenario | What to Verify |
|---|---|
| Request never reaches server | Client times out/retries per policy; zero side effects |
| Server succeeds, response is lost | Retry with same key returns stored result; no second side effect |
| Server fails before side effect | Retries occur only for transient errors while budget remains |
| Server fails after side effect | Client can reconcile or replay outcome via key |
| Two requests with same key arrive concurrently | Only one side effect commits; other waits/replays/returns status per contract |
| Same key, different payload | Server rejects with conflict error |
| Retry exceeds deadline | No new attempt begins once budget is exhausted |
| `Retry-After` exceeds deadline | Client stops per deadline and returns clear outcome |
| Duplicate after record expiration | Behavior matches published retention and business risk |
| Provider returns uncertain outcome | Operation enters reconciliation state; never blindly double-charges |

### 14.1. Testing Lost Responses After Commit

A vital test should simulate:

1. Server receives request with key K.
2. Server persists the side effect and saves the idempotency outcome.
3. Test drops the response before the client receives it.
4. Client resends the request with the same key K and same payload.
5. Server returns the stored outcome.
6. Test asserts only one side effect exists.

This scenario proves idempotency works at the real boundary, not merely that keys are saved.

### 14.2. Concurrency Testing

Send multiple concurrent requests with the same key. Verify unique constraints/locking guarantee only one request wins execution ownership. Ensure other requests never observe half-finished state or create a second side effect.

### 14.3. Fault Injection

Simulate:

- elevated network latency;
- connection resets before and after sending the body;
- dropped responses;
- server returning 429/503;
- worker crashing after commit but before acknowledgment;
- database deadlocks or transaction rollbacks;
- provider processed the charge yet status lookup is temporarily unavailable.

Tests should use fake clocks, deterministic randomness, and controllable transports instead of relying on arbitrary sleeps.

## 15. Process for Designing Timeouts, Retries, and Idempotency

### Step 1: Identify Side Effects and Criticality

Clarify whether the operation is read-only, mutates internal state, or triggers external side effects. Assess consequences if the operation is duplicated or lost.

### Step 2: Define the Outcome Contract

Specify when the operation counts as complete, which errors can occur, and when outcomes remain unknown.

### Step 3: Set an Overall Deadline

Choose budgets from SLOs and propagate remaining time across hops. Set appropriate timeouts for connect, write, read, and individual attempts.

### Step 4: Classify Retries

Retry only errors considered transient. Explicitly distinguish errors proving the request did not execute from errors that may occur after side effects.

### Step 5: Design Idempotency

Pick stable keys tied to business intent, unique scoping, payload fingerprints, processing/completed states, and retention windows.

### Step 6: Protect Concurrent Execution

Use unique constraints, transactions, locks, or compare-and-set so duplicate requests cannot run side effects simultaneously. Handle in-progress states and recovery when workers crash.

### Step 7: Choose Backoff and Retry Budgets

Cap attempts, use exponential backoff with jitter, honor `Retry-After`, and stay within deadlines. Avoid independent retries across multiple layers.

### Step 8: Design Reconciliation for Uncertain Outcomes

For external providers, use operation records, downstream idempotency keys, status lookups, or reconciliation workflows. Never flip `UNKNOWN` to `FAILED` simply because of a timeout.

### Step 9: Control Load and Resources

Apply circuit breakers, bulkheads, rate limits, and concurrency limits where needed. Ensure timeouts/cancellations release resources wherever possible.

### Step 10: Test and Observe

Test response loss, duplicates, concurrency, timeouts, retry exhaustion, and partial failures. Monitor retry rates, timeouts, unknown operations, and idempotency conflicts in production.

## 16. Common Mistakes

- **Retrying immediately after every timeout:** the server may have executed the side effect; repeated requests can create duplicate transactions.
- **Generating a new idempotency key per retry:** the server treats every attempt as a distinct intent and cannot deduplicate.
- **Storing keys in a non-atomic cache:** two concurrent requests can pass the existence check together and both execute the side effect.
- **Failing to bind keys to payloads:** reusing a key with a different payload can return the wrong cached result or corrupt data.
- **Setting per-layer timeouts without a shared deadline:** total elapsed time exceeds the caller's budget.
- **Retrying at multiple layers:** actual call volume grows exponentially and overloads dependencies.
- **Omitting jitter:** clients retry simultaneously in lockstep waves.
- **Retrying business or validation errors:** wastes resources and generates pointless load.
- **Assuming cancellation reverses operations:** committed side effects do not vanish when clients abort.
- **Promising end-to-end exactly-once:** brokers, databases, and external providers have separate transaction boundaries.
- **Expiring idempotency records too early:** late retries can re-execute side effects.
- **Treating timeouts as definite failures:** overlooks unknown states and skips reconciliation.
- **Neglecting to test response loss after commit:** testing only pre-execution duplicates misses the riskiest failure mode.

## 17. Self-Assessment Checklist

- [ ] Does the contract distinguish pre-send timeouts from timeouts where the request may have executed?
- [ ] Are separate connect/write/read timeouts and an overall deadline configured?
- [ ] Is the deadline propagated across hops without resetting fresh budgets?
- [ ] Are timeouts chosen from SLOs and latency distributions?
- [ ] Do retries apply only to appropriate errors and safe-to-repeat operations?
- [ ] Are attempt caps, exponential backoff, jitter, and retry budgets enforced?
- [ ] Is `Retry-After` honored and multi-layer retry amplification avoided?
- [ ] Are idempotency keys stable for a single business intent?
- [ ] Do keys have clear scope, payload fingerprints, and appropriate retention?
- [ ] Is saving keys, side effects, and outcomes atomic at database boundaries?
- [ ] Are concurrent duplicate requests handled safely?
- [ ] Do external side effects use downstream idempotency or reconciliation?
- [ ] Does the system represent `UNKNOWN` for uncertain outcomes?
- [ ] Do cancellation, circuit breakers, bulkheads, and rate limiting have clear semantics?
- [ ] Do tests cover post-commit response loss, duplicates, concurrency, timeouts, and retry exhaustion?

Across network boundaries, a timeout only tells the caller that a result did not arrive in time; it never proves a side effect did not happen. Propagate overall deadlines, retry selectively with bounds, and use stable idempotency keys so a single intent never produces duplicate business effects. For uncertain outcomes, persist operation state and reconcile before triggering new side effects. This design lets services retry safely while keeping collaboration contracts predictable and secure.
