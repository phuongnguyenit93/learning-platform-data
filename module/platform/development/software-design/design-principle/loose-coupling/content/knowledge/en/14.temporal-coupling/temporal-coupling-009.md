# Evaluating Whether Moving to Async Complicates the Contract

## Lesson Goals

Moving an operation from synchronous to asynchronous is often seen as a way to improve responsiveness, avoid blocking threads, or decouple work from the current request. However, this shift also changes the collaboration contract: callers must understand when work completes, how errors propagate, whether operations can be cancelled or expire, how ordering is guaranteed, and who owns in-flight work.

In Loose Coupling design, asynchrony can reduce dependency on a component's response time, yet it can also introduce new dependencies on execution schedules and lifecycles. This lesson helps you evaluate the full contract before making the switch.

After this lesson, you will be able to:

- Distinguish execution-mechanism changes from contract-semantics changes.
- Identify new information an asynchronous API must publish.
- Assess impacts on errors, timeouts, cancellation, ordering, concurrency, and retries.
- Distinguish awaiting completion, fire-and-forget, and queueing work.
- Determine when async reduces coupling versus merely shifting coupling into time.
- Plan migration, backward compatibility, and contract testing.

## 1. Where Do Synchronous and Asynchronous Differ?

With a synchronous operation, the call returns a result before the caller proceeds. The caller can assume that when the method returns normally, work has completed per contract.

```typescript
interface CustomerRepository {
  findById(id: string): Customer | undefined;
}

function showCustomer(repository: CustomerRepository, id: string): void {
  const customer = repository.findById(id);
  renderCustomer(customer);
}
```

With an asynchronous operation, the method returns control before the work finishes. The caller receives a handle to track the outcome, such as a `Promise`:

```typescript
interface CustomerRepository {
  findById(id: string): Promise<Customer | undefined>;
}

async function showCustomer(repository: CustomerRepository, id: string): Promise<void> {
  const customer = await repository.findById(id);
  renderCustomer(customer);
}
```

The caller must `await` or handle the `Promise` deliberately. The result is no longer immediately available at call time. This affects every intermediate layer passing results, errors, and work lifecycles.

### 1.1. Asynchronous Does Not Mean Parallel

A function returning a `Promise` is not necessarily executing in parallel on another thread. In JavaScript, `async`/`await` typically coordinates with an event loop; an I/O operation waits off the call stack and resumes via microtasks. In other runtimes, the mechanism may be thread pools, coroutines, task schedulers, or callbacks.

Distinguish among:

- **Synchronous:** the caller waits for the operation to complete inline on the calling flow.
- **Asynchronous:** the caller can continue before completion and obtain the outcome later.
- **Concurrent:** multiple tasks have overlapping execution lifetimes.
- **Parallel:** multiple tasks genuinely execute simultaneously across separate processing units.

Making an API asynchronous does not automatically make work faster, guarantee parallelism, or bound the number of concurrent tasks.

## 2. How Does the Contract Change When Switching to Async?

Consider a receipt delivery service:

```typescript
interface ReceiptSender {
  send(receipt: Receipt): void;
}
```

The caller invokes `send()` and moves on. If a new implementation sends over the network, it takes time and can fail after the caller has already moved on. Changing it to:

```typescript
interface ReceiptSender {
  send(receipt: Receipt): Promise<void>;
}
```

This is not merely a return-type change. It changes the meaning of the call and the caller's responsibilities.

| Aspect | Synchronous contract | Asynchronous contract |
|---|---|---|
| Completion | Typically completes before returning | Completes later; caller tracks Promise/task/handle |
| Result | Direct value or exception | Promise/result handle, fulfilled or rejected |
| Errors | Typically thrown during the call | May reject after the initial call returns |
| Ordering | Follows call order unless specified otherwise | Must clarify start, completion, and commit order |
| Cancellation | Often inapplicable or stops inline | Needs cancellation or deadline contract if supported |
| Lifecycle | Bound to the call stack | Work may continue after the caller returns |
| Resources | Resource hold times are visible in the call | May hold sockets, locks, transactions, or context while waiting |
| Retries | Caller usually decides upon catching errors | Must separate errors before vs. after side effects took effect |

A sound async contract answers these questions with clear semantics rather than just adding the `async` keyword.

## 3. Ripple Effects Across Callers

When one dependency shifts from sync to async, callers often must change too. If `OrderService` calls `ReceiptSender`, and a controller calls `OrderService`, asynchrony can propagate up multiple layers.

Before:

```typescript
class OrderService {
  constructor(private readonly receipts: ReceiptSender) {}

  complete(order: Order): OrderSummary {
    this.receipts.send(order.receipt());
    return order.summary();
  }
}

function completeOrder(service: OrderService, order: Order): OrderSummary {
  return service.complete(order);
}
```

After the sender returns a Promise:

```typescript
interface ReceiptSender {
  send(receipt: Receipt): Promise<void>;
}

class OrderService {
  constructor(private readonly receipts: ReceiptSender) {}

  async complete(order: Order): Promise<OrderSummary> {
    await this.receipts.send(order.receipt());
    return order.summary();
  }
}

async function completeOrder(
  service: OrderService,
  order: Order,
): Promise<OrderSummary> {
  return service.complete(order);
}
```

The change propagated from sender to service and caller. Upper layers may need to change return types, insert `await`, handle rejections, and update tests. For a public API used by many modules, this conversion can be a breaking change.

### 3.1. Async Contagion and Asynchronous Boundaries

Along a call chain, one async operation often forces functions awaiting its result to become async as well. This propagation is sometimes called *async contagion*.

Not every layer must become async. You can place a boundary at an application service, queue adapter, or background worker if business rules permit. However, that boundary must clarify who receives the outcome and who monitors failures.

For instance, a controller may return `202 Accepted` with a job ID rather than waiting for email delivery to finish. The API contract then shifts from "already sent" to "request accepted for processing". That semantic shift must be communicated explicitly.

## 4. Async Contracts Must Define Completion Meaning

A crucial question: what does a fulfilled Promise mean?

For `ReceiptSender.send()`, completion could correspond to any of several milestones:

1. The request entered an in-process buffer.
2. The message was written to a queue.
3. The provider received the request.
4. The provider accepted the email for delivery.
5. The email reached the recipient mail server.
6. The recipient actually opened the email.

If an API returns `Promise<void>`, method names and docs must clarify which milestone completion represents. Otherwise, callers may interpret `await send()` as "delivered to inbox" when the implementation only enqueued a message.

A clearer semantic result type:

```typescript
type ReceiptSubmission = Readonly<{
  messageId: string;
  acceptedAt: string;
}>;

interface ReceiptSender {
  submit(receipt: Receipt): Promise<ReceiptSubmission>;
}
```

The contract can state explicitly that fulfillment means the provider or queue accepted the request. Final delivery is tracked via a separate state if the domain requires it.

### 4.1. Distinguishing Request–Response from Enqueue

| Operation | Meaning when Promise fulfills | What should the caller do? |
|---|---|---|
| `load()` | Data has been read and returned | Use the result or handle errors |
| `save()` | Data was written at the published consistency level | Decide the next business step |
| `enqueue()` | Work was accepted into a queue per published guarantees | Track the job if final outcome is needed |
| `schedule()` | Work has been scheduled | Handle cancellation, status, and deadlines if applicable |
| `send()` | Could mean delivered, provider-accepted, or merely queued | Naming and docs must specify the completion milestone |

Never reuse the same `send()` name for different guarantees without documenting semantics.

## 5. Errors in Asynchronous Contracts

In synchronous APIs, errors surface during the call. With Promises, errors can appear as rejections occurring after the function returned the Promise.

```typescript
async function loadOrder(id: string): Promise<Order> {
  const response = await fetch(`/api/orders/${id}`);
  if (!response.ok) {
    throw new Error(`Unable to load order: ${response.status}`);
  }
  return response.json() as Promise<Order>;
}
```

Callers must await or attach handlers:

```typescript
try {
  const order = await loadOrder("ORD-2048");
  render(order);
} catch (error) {
  showLoadError(error);
}
```

If callers forget `await` or omit rejection handlers, errors become unhandled rejections or get silently dropped in fire-and-forget flows.

### 5.1. Sync and Async Errors Can Both Occur

A function declared to return a Promise can still throw synchronously before returning the Promise, such as during argument validation or resource creation. With `async function`, errors thrown in the body become Promise rejections; however, a regular function returning a Promise may throw before constructing it.

Contracts should avoid surprising callers with two separate error channels. If an API returns a Promise, prefer expressing operational errors via rejections and document input checks if validated synchronously.

### 5.2. Classifying Errors

Not every rejection should be retried:

| Error category | Examples | Common handling |
|---|---|---|
| Validation/business | Invalid order, declined payment | Return business error; do not auto-retry unchanged data |
| Transient infrastructure | Temporary disconnect, rate limit | Safe to retry with bounds if operation is safe |
| Timeout | No response before deadline | Outcome may be unknown; reconcile or use idempotency |
| Cancellation | Caller no longer wants the result | Stop work if possible and release resources |
| Programming/configuration | Missing config, invariant violation | Fail fast and fix root cause; retries rarely help |

A timeout does not necessarily mean the operation failed. The provider may have completed the action while the response was lost. For payments or writes, callers need status queries or idempotency keys to avoid duplicate execution.

## 6. Timeouts, Deadlines, and Cancellation

When work takes time, callers may not want to wait indefinitely. Async contracts should clarify whether timeouts, deadlines, or cancellation are supported.

### 6.1. Timeouts

A timeout limits how long a caller waits or how long an operation may run. Distinguish among:

- **Caller wait timeout:** the caller stops waiting after a duration.
- **Operation timeout:** the implementation actively stops or bounds the operation.
- **End-to-end deadline:** the entire use case carries a cutoff passed across dependencies.

Placing a timeout only on the caller does not guarantee downstream work stops. An HTTP request can continue running on the server after the client disconnects.

### 6.2. Cancellation

Example using `AbortSignal`:

```typescript
interface CustomerRepository {
  findById(id: string, signal?: AbortSignal): Promise<Customer | undefined>;
}

class HttpCustomerRepository implements CustomerRepository {
  async findById(
    id: string,
    signal?: AbortSignal,
  ): Promise<Customer | undefined> {
    const response = await fetch(`/api/customers/${id}`, { signal });
    if (response.status === 404) return undefined;
    if (!response.ok) throw new Error("Customer lookup failed");
    return response.json() as Promise<Customer>;
  }
}
```

The caller can abort:

```typescript
const controller = new AbortController();

const pending = repository.findById("CUS-100", controller.signal);
controller.abort();

await pending;
```

Cancellation is cooperative. Implementations must inspect the signal or forward it to cancellation-aware APIs. Not all work can stop safely once external writes or requests have begun.

### 6.3. Who Owns Cancellation?

The contract should clarify:

- which callers are allowed to cancel;
- whether one consumer cancelling affects shared work;
- what error form the Promise rejects with upon cancellation;
- whether side effects may already have taken effect before cancellation;
- where resource cleanup happens;
- whether an overall deadline propagates across the use case.

If multiple callers await a shared task, one caller cancelling must not arbitrarily abort work for all other callers. Reference counting, task ownership, or separating wait cancellation from underlying task cancellation may be required.

## 7. Completion Order and Temporal Coupling

In synchronous code, call order closely matches completion order. In async systems, two sequential calls can finish in a different order.

```typescript
const first = saveProfile();
const second = savePreferences();

await Promise.all([first, second]);
```

Both operations start before awaiting either. If `savePreferences()` depends on the saved profile, concurrent execution can fail. Await sequentially instead:

```typescript
await saveProfile();
await savePreferences();
```

### 7.1. Kinds of Ordering to Distinguish

- The order calls are initiated.
- The order tasks enter a queue.
- The order tasks begin executing.
- The order tasks complete.
- The order changes commit or become visible to readers.

An async API should never leave callers guessing these guarantees. If business order matters, express it in the contract or centralize orchestration in an owning use case.

### 7.2. `Promise.all` vs. `Promise.allSettled`

`Promise.all()` fits when tasks are independent and the caller needs all of them to succeed. The combined Promise rejects as soon as one task rejects, though other already-started tasks are not automatically cancelled.

`Promise.allSettled()` waits for all tasks to finish and returns each task's individual outcome. It helps when aggregating partial successes and failures.

Never run steps in parallel merely to shorten code. Verify first that tasks are independent in data, resources, and ordering.

## 8. Concurrency, Backpressure, and Resource Bounds

Once an operation becomes async, callers can launch many tasks without waiting for each to finish. Unbounded launches can flood requests, hold large numbers of Promises, or exhaust connection pools.

Unbounded example:

```typescript
await Promise.all(customerIds.map((id) => repository.refresh(id)));
```

If the list holds hundreds of thousands of IDs, all operations may start at once. Async APIs must be evaluated for intake capacity and concurrency limits.

### 8.1. Backpressure

Backpressure regulates producer speed when downstream consumers or resources cannot keep up. Common mechanisms include:

- capping maximum concurrent tasks;
- bounded queues with overflow policies;
- batching;
- rate limiting;
- pull/demand-driven streams;
- failing fast or returning overload status.

Contracts should tell callers how many requests can be submitted, when throttling applies, and how overload is signaled.

### 8.2. Example Concurrency Limiter

```typescript
async function mapWithLimit<T, R>(
  items: readonly T[],
  limit: number,
  work: (item: T) => Promise<R>,
): Promise<R[]> {
  const results = new Array<R>(items.length);
  let nextIndex = 0;

  async function worker(): Promise<void> {
    while (true) {
      const index = nextIndex++;
      if (index >= items.length) return;
      results[index] = await work(items[index]);
    }
  }

  const workers = Array.from(
    { length: Math.min(limit, items.length) },
    () => worker(),
  );
  await Promise.all(workers);
  return results;
}
```

This limits active workers. In real applications, also add cancellation support, error handling, fairness, and validation of `limit`; prefer established queue/task libraries rather than writing custom schedulers from scratch.

## 9. Retries, Idempotency, and Indeterminate States

Async often pairs with networks or queues where timeouts and transient failures are common. Retries improve reliability yet risk duplicate side effects.

For example, a caller submits a payment request, the provider succeeds, and the response is lost. The caller observes a timeout and retries. Without an idempotency key, the system might create two charges.

```typescript
type PaymentCommand = Readonly<{
  orderId: string;
  amount: number;
  currency: string;
  idempotencyKey: string;
}>;

interface PaymentGateway {
  authorize(command: PaymentCommand): Promise<PaymentResult>;
}
```

Idempotency keys let providers recognize retries carrying the same intent. Contracts must specify who generates keys, uniqueness scope, retention window, and behavior when the same key is reused with a different payload.

### 9.1. Bounded Retries

A retry policy must define:

- retryable error classes;
- maximum retry count;
- backoff and jitter;
- total deadline;
- idempotency or duplicate-suppression mechanisms;
- observability and final status reporting.

Do not retry validation errors or business errors that cannot resolve on their own. Never retry endlessly, as it amplifies load on an already overloaded system.

### 9.2. Partial Failure

If a use case invokes three async services and the third fails after the first two succeeded, the system can be left in a partial state. `Promise.all()` does not automatically roll back completed side effects.

Coordination contracts must define:

- which actions can roll back;
- which actions need compensation;
- which intermediate states are persisted;
- how incomplete parts are retried;
- who tracks the workflow to a terminal state.

Multi-service workflows often require sagas or workflow orchestration instead of treating the entire chain as one Promise.

## 10. Does Moving to Async Actually Reduce Coupling?

Asynchrony can decouple a caller from a callee's execution duration, yet it does not automatically reduce every form of coupling.

| Coupling type | Reduced by async? | New or remaining risk |
|---|---|---|
| Response-time coupling | Yes, if caller need not wait immediately or work is queued | Caller must track status or outcomes later |
| Concrete-implementation coupling | Not automatically | Still needs abstractions/DI and stable contracts |
| Data/schema coupling | Not automatically | Event or message schemas become a new contract |
| Ordering coupling | Can decrease for independent tasks | Can increase temporal coupling if completion order is undefined |
| Lifecycle coupling | Can decouple request from background job | Needs job ownership, cancellation, retries, and cleanup |
| Error coupling | Not automatically | Errors occur later; need explicit rejection handling and observability |
| Resource coupling | Can free caller threads | Can raise concurrency, queue depth, and backend pressure |

Evaluate with this question: does async spare consumers from knowing details, or does it force consumers to learn extra states, callbacks, queues, cancellation tokens, and retry policies?

### 10.1. Async Does Not Solve Structural Coupling

If `OrderService` calls `StripeClient` directly, changing the return type to `Promise<StripeResponse>` does not reduce source-code dependency. The service remains tied to the concrete SDK and provider response types.

A better contract is:

```typescript
interface PaymentGateway {
  authorize(command: PaymentCommand): Promise<PaymentResult>;
}
```

Abstractions address implementation coupling; async addresses timing semantics. Design these two dimensions independently.

## 11. Contract Options When Immediate Results Are Not Needed

Returning a Promise representing the entire task is not always the best choice. Choose the contract matching caller expectations.

| Contract style | What caller receives | When appropriate | Added responsibilities |
|---|---|---|---|
| `Promise<Result>` | Final outcome upon completion | Caller needs the outcome to proceed | Await, error handling, timeouts/cancellation |
| `Promise<void>` | Completion signal per published semantics | Caller only needs to know milestone completed | Clarify milestone and errors |
| Job ID/handle | Identifier for accepted work | Long-running tasks; caller should not hold requests open | Status lookup API, retries, job cancellation |
| Callback | Function invoked when results arrive | Integrating callback APIs or legacy runtimes | Callback lifetime, errors, cleanup |
| Event/message | Notification of outcome or state change | Independent consumer reactions | Schema, delivery, duplicates, ordering |
| Stream/iterator | Sequence of results over time | Chunked data or progress updates | Backpressure, closing streams, mid-stream errors |

### 11.1. Job IDs for Long-Running Work

```typescript
type JobAccepted = Readonly<{ jobId: string }>;

interface ReportJobService {
  submit(command: ReportCommand): Promise<JobAccepted>;
  status(jobId: string): Promise<ReportJobStatus>;
  cancel(jobId: string): Promise<void>;
}
```

The caller receives acknowledgment that work was accepted. It can poll status or cancel the job per contract. `submit()` does not claim the report is already finished.

This contract involves more operations than `Promise<Report>`, yet fits jobs taking minutes or needing tracking across multiple requests.

### 11.2. Fire-and-Forget

Fire-and-forget means the caller launches work and does not await the result. This is appropriate only when the caller does not need the outcome and another mechanism ensures errors are observed.

Avoid writing:

```typescript
sender.send(receipt); // Ignored Promise
```

when the Promise can reject without error tracking. An intentional wrapper should handle errors and assign responsibility:

```typescript
void sender.send(receipt).catch((error) => {
  logger.error("Receipt submission failed", { error });
});
```

For critical work, enqueue durably or use a workflow instead of merely dropping a Promise. Logging an error does not automatically provide retries or delivery guarantees.

## 12. Contract Compatibility During Migration

Changing `T` to `Promise<T>` is usually a breaking source/API change. Callers expecting `T` can no longer consume the value as before.

Before:

```typescript
interface ProductCatalog {
  findBySku(sku: string): Product | undefined;
}
```

After:

```typescript
interface ProductCatalog {
  findBySku(sku: string): Promise<Product | undefined>;
}
```

Consumers must change types, control flow, and error handling. For libraries or APIs with multiple consumers, you may need to:

- release a major version;
- keep the sync method while adding a distinctly named async method during transition;
- supply compatibility adapters;
- announce deprecation and removal timelines;
- update contract tests for producers and consumers.

Avoid keeping both APIs indefinitely if they carry differing undocumented semantics. Callers may pick the wrong method or receive results with unexpected guarantees.

### 12.1. Adapters for Gradual Migration

If a new dependency exposes only an async API while legacy consumers require a sync API, a Promise cannot generally be turned into a synchronous value without blocking the runtime or changing architecture. Place adapters at boundaries and migrate consumers incrementally to async, or maintain a separate sync implementation if the data source supports it.

Never fake a synchronous API by attaching `.then()` and returning an unassigned variable. An async result cannot be obtained synchronously on the same call stack if the operation has not finished.

## 13. Complete Evaluation Example: Report Generation

Suppose generating a report from in-memory data used to be synchronous:

```typescript
interface ReportGenerator {
  generate(command: ReportCommand): Report;
}
```

Later, reports must query a database and call a remote analytics service. Someone proposes changing it to:

```typescript
interface ReportGenerator {
  generate(command: ReportCommand): Promise<Report>;
}
```

This fits if callers need the final report to display or download immediately. Still, evaluate further:

1. **Completion milestone:** Does the Promise resolve when data is aggregated or once the file is saved and downloadable?
2. **Errors:** How are query failures, analytics failures, and storage errors represented?
3. **Timeouts:** If generation takes too long, can callers cancel the work or only stop waiting?
4. **Concurrency:** Can users request hundreds of reports simultaneously?
5. **Resources:** Where are temporary files, database cursors, and connections closed?
6. **Retries:** If saving succeeds yet the response is lost, does retrying create duplicate files?
7. **Request lifetime:** If the HTTP request ends, should report generation continue?

If reports typically finish in seconds and callers want the result inline, `Promise<Report>` may suffice. If generation takes minutes, needs progress tracking, or must outlive the request, a job handle fits better:

```typescript
interface ReportJobService {
  submit(command: ReportCommand): Promise<{ jobId: string }>;
  status(jobId: string): Promise<ReportJobStatus>;
  download(jobId: string): Promise<ReportFile | undefined>;
  cancel(jobId: string): Promise<void>;
}
```

The job contract is richer yet mirrors the lifecycle of long-running work accurately. That added complexity is justified if the system genuinely needs progress tracking, cancellation, or retrieval independent of the originating request.

## 14. Evaluation Process Before Moving to Async

### Step 1: Identify the Problem to Solve

Clarify why you are converting: slow I/O, higher throughput, avoiding open requests, background processing, or decoupling component lifetimes. Do not adopt async merely because a library supports it.

### Step 2: Identify Who Needs the Result and When

If callers need the result immediately to decide the next step, awaiting a Promise may be necessary. If callers only need submission confirmation, consider job IDs or queues. If no result is needed, specify error observability.

### Step 3: Define Completion Semantics

State the exact milestone: started, accepted, durably persisted, processed, or externally effective.

### Step 4: Define Errors and Indeterminate States

Classify business errors, infrastructure errors, timeouts, and cancellation. Specify how callers query or reconcile when uncertain whether work took effect.

### Step 5: Define Cancellation and Deadlines

Decide who owns cancellation, where work can stop, whether deadlines propagate across dependencies, and how resources are cleaned up.

### Step 6: Check Ordering and Concurrency

Identify independent vs. sequential tasks, concurrency bounds, and backpressure policies.

### Step 7: Review Retries and Idempotency

Retry only appropriate errors, with bounds and duplicate-prevention mechanisms. Specify partial-failure handling.

### Step 8: Assess API Impact Scope

Identify affected callers, interface implementations, mocks, tests, and public APIs. Plan versioning or incremental migration.

### Step 9: Test the New Contract

Verify results, errors, timeouts, cancellation, ordering, concurrency, retries, and resource release. Use fake clocks or schedulers when controlling time.

### Step 10: Measure After Migration

Monitor latency, queue depth, active task counts, timeout/retry rates, unhandled errors, and held resources. Asynchrony can boost responsiveness while increasing backend pressure if concurrency goes unchecked.

## 15. Testing Asynchronous Contracts

| Test category | What to verify | Example |
|---|---|---|
| Result unit test | Promise resolves with expected value on success | `await repository.findById()` returns expected entity |
| Error test | Rejections carry clear types and meanings | Payment declined is distinguished from timeout |
| Timeout test | Deadlines are enforced per contract | Slow request times out and releases resources |
| Cancellation test | Cancellation propagates to supporting dependencies | `AbortSignal` aborts fetch and avoids stale UI updates |
| Ordering test | Dependent operations run sequentially | Saving profile finishes before saving preferences |
| Concurrency test | Bounds and invariants hold | Active workers never exceed allowed limit |
| Retry/idempotency test | Resubmission avoids duplicate side effects | Two requests with one idempotency key create one payment |
| Resource lifecycle test | Sockets, cursors, locks, or files close | Mid-flight failures still execute cleanup |
| Contract test | Consumers and providers agree on completion milestones | `submit()` only promises job acceptance |
| Integration test | Runtime, queues, and persistence behave as designed | Jobs persist durably and remain queryable after restart |

Async tests should avoid relying on fixed sleeps. Await Promises, use fake timers/clocks, or synchronize on deterministic signals to prevent flakiness.

## 16. Common Mistakes

- **Switching to async just to avoid blocking:** without clarifying whether callers need outcomes or who tracks background work.
- **Forgetting `await`:** Promises get dropped, errors go unhandled, and flows finish before work completes.
- **Equating async with parallel:** operations may still run sequentially or serialize on a shared resource.
- **Leaving completion milestones undefined:** callers assume work finished when the system only enqueued it.
- **Timing out without cancelling work:** callers stop waiting while backends continue holding resources.
- **Retrying every error:** timeouts can happen after side effects succeeded, leading to duplicate processing.
- **Unbounded concurrency:** launching too many tasks exhausts connection pools or overloads backends.
- **Running dependent steps concurrently:** data is read before the prior write finishes.
- **Unmonitored fire-and-forget:** failures are lost with no retry or status tracking.
- **Holding transactions or locks across long waits:** increases contention and triggers cascading timeouts.
- **Assuming async automatically reduces implementation coupling:** callers may remain tied to concrete classes and provider types.
- **Ignoring API compatibility:** changing `T` to `Promise<T>` breaks existing callers and implementations.

## 17. Decision Checklist

- [ ] Is there a real I/O, latency, throughput, or work-lifecycle problem to solve?
- [ ] Does the caller need the final outcome or only acceptance confirmation?
- [ ] Does a fulfilled Promise have a clearly defined completion milestone?
- [ ] Are business errors, infrastructure errors, timeouts, and cancellation distinguished?
- [ ] Who owns cancellation and deadlines?
- [ ] Are start, completion, and commit ordering defined where needed?
- [ ] Are concurrency and backpressure appropriately bounded?
- [ ] Are retries bounded and operations idempotent or reconcilable?
- [ ] Are partial failures and resource cleanup handled?
- [ ] Are API/caller impacts of return-type changes and the migration strategy clear?
- [ ] Does async actually reduce the coupling you want to reduce rather than pushing temporal complexity onto callers?
- [ ] Do tests cover results, errors, timeouts, cancellation, ordering, concurrency, and retries?

Moving to async can free callers from waiting inline on an operation, yet it typically enriches the contract around completion, errors, cancellation, ordering, and lifecycles. Adopt async when there is a genuine need, publish clear guarantees, bound concurrency, and test temporal scenarios thoroughly. If callers still need immediate results and async merely pushes complexity across layers, the benefits may not outweigh the added contract complexity.
