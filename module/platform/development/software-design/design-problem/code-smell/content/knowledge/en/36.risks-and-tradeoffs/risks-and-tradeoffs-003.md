# Preserving Execution Order, Side Effects, and Exception Semantics

A team refactors a long order-placement flow into small functions. The old code executed sequentially: validate quote, reserve inventory, capture payment, save order, and write an event to the outbox. After splitting functions, one developer optimizes with `Promise.all()` to run inventory reservation and payment concurrently. Another wraps all errors in a single `catch` and returns `PAYMENT_FAILED`. Happy-path unit tests stay green, yet when payment times out or the database fails, the system may leave inventory un-released, charge for an unsaved order, or report the wrong failure cause.

This is an often-overlooked refactoring risk: **code structure may change, but the order of meaningful actions, side effects, and exception semantics must be preserved**. A sequence of statements that looks like independent steps may actually have dependency relationships. A `catch` block meant to make an API look consistent can erase information needed for retries, reconciliation, or accurate error reporting. A `finally` block meant only for cleanup can accidentally overwrite the original exception.

Preserving behavior does not mean keeping the exact order of every private helper. What must be preserved is the **observable order or order required to protect invariants**, the exact side effects and when they occur, and error semantics: which errors are thrown, which are mapped, which operations are retried, what cleanup must run, and what state may already have changed.

This lesson belongs to the **Risks and Trade-offs** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. The module helps identify **Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery**, detect responsibility and maintainability risks, and verify with context, tests, and metrics before selecting refactorings. This lesson focuses on **preserving execution order, side effects, and exception semantics**, especially in synchronous/asynchronous code, transactions, and multi-system integration flows.

## Learning Objectives

After this lesson, you can:

1. Distinguish internal statement order from execution order meaningful to consumers or invariants.
2. Identify dependencies among side effects using preconditions, postconditions, and happens-before.
3. Spot risks when turning sequential into parallel, eager into lazy, or sync into async.
4. Preserve transaction boundaries, commit/rollback behavior, and failure windows when splitting methods/modules.
5. Distinguish exception propagation, translation, wrapping, suppression, retry, and compensation.
6. Understand the effects of `try/catch/finally`, `throw`, `return`, `await`, cancellation, and cleanup.
7. Design characterization, contract, integration, and failure-injection tests for ordering and errors.
8. Refactor in small steps without altering committed side effects, state, or errors.

## 1. Three Aspects of Behavior to Preserve

When reading a workflow, separate three questions:

| Aspect | Question | Example |
| --- | --- | --- |
| **Execution order** | Which action must happen before/after another? | Reserve inventory before capturing payment |
| **Side effects** | How does the system mutate state or interact externally? | DB write, payment, event, email |
| **Exception semantics** | When a step fails, how are errors propagated and state handled? | PAYMENT_DECLINED, rollback, retry |

The three aspects are interconnected. Changing order can change side effects; changing error catching can alter cleanup actions; changing transaction boundaries can alter observed exceptions.

### 1.1. Example of a Dependent Sequence

An illustrative flow:

1. Verify the quote is still valid.
2. Reserve inventory for the order.
3. Capture payment via the payment provider.
4. Persist the confirmed order.
5. Append an event to the outbox in the same transaction as the order.
6. Return the result to the caller.
7. Worker publishes the event and processes notifications asynchronously.

Not every system must use this exact order. For example, one might authorize payment before reserving stock, or save a pending order before calling the provider. What must be preserved is **the order and state confirmed by the contract/domain policy for the system at hand**.

### 1.2. Ordering Can Be a Contract Even When Absent from the Response

Consumers can observe order via:

- Account balances or ledgers after transactions.
- Events received from the broker.
- Reservation existing when payment is invoked.
- Audit trails.
- Timing of email delivery.
- Record state after an intermediate step fails.

Therefore, comparing return values before and after is not enough.

## 2. Distinguishing Internal Order from Meaningful Order

A refactor is usually allowed to reorder pure, independent operations. It must not arbitrarily reorder actions with dependencies or side effects.

### 2.1. Internal Order That Can Change

~~~typescript
const normalizedName = normalizeName(input.name);
const normalizedEmail = normalizeEmail(input.email);
return { normalizedName, normalizedEmail };
~~~

If both functions are pure, neither read nor write shared state, do not throw order-dependent meaningful errors, and their results are used independently, they can be computed in another order or concurrently.

### 2.2. Order with Dependencies

~~~typescript
const reservation = await inventory.reserve(orderId, items);
const payment = await payments.capture({
  orderId,
  amountMinor,
  idempotencyKey
});
await orders.confirm(orderId, payment.reference);
~~~

Here, payment and confirm depend on the outcome of preceding steps. If reserve fails, money must not be captured. If capture fails, the system may need to release the reservation. If payment times out, the outcome may be unknown and must not be assumed declined.

### 2.3. Checklist to Decide Whether Order Matters

For two operations A and B, ask:

- Does B need output/state produced by A?
- Does A mutate a resource that B reads or uses?
- If B runs before A, could it produce invalid state or irreversible side effects?
- If A fails, is B allowed to run?
- Do consumers observe the order of events/responses/DB state?
- Is there a transaction, lock, lease, or consistency rule constraining them?
- Can the two operations safely run concurrently under the contract?

If independence has not been proven, keep the confirmed order and investigate before optimizing.

## 3. Happens-Before and Dependency Graphs

**Happens-before** describes the relationship where one action must complete or be established before another action is allowed to proceed. In asynchronous code, this relationship is not always obvious from line order alone.

Example:

~~~typescript
const reservation = await inventory.reserve(orderId, items);
const payment = await payments.capture(reservation.paymentInput);
await orders.confirm(orderId, payment.reference);
~~~

`await` creates a waiting boundary: capture only proceeds after the reserve promise resolves successfully. If `await` is omitted, the call is still initiated, but the workflow can continue before the reservation finishes.

### 3.1. Draw Dependencies Instead of Just Reading Lines

~~~mermaid
flowchart TD
  A["Validate quote"] --> B["Reserve inventory"]
  B --> C["Capture payment"]
  C --> D["Persist confirmed order"]
  D --> E["Append outbox event"]
  E --> F["Return success"]
  G["Publish outbox asynchronously"] --> H["Notify consumer"]
~~~

In this diagram, publishing the outbox can run after the request returns. However, persisting the order and the outbox record must be guaranteed within the transaction boundary if the contract requires zero lost events.

### 3.2. Partial Order: Not Every Step Must Be Sequential

Suppose after validating the order, the system needs to calculate shipping fees and check promotion eligibility. If both operations:

- Only read independent data.
- Do not hold/mutate state.
- Do not depend on each other's results.
- Have compatible error handling.

they can run concurrently. Only the final total calculation depends on both results.

~~~mermaid
flowchart TD
  V["Validate input"] --> S1["Calculate shipping"]
  V --> S2["Check promotion eligibility"]
  S1 --> T["Calculate final total"]
  S2 --> T
  T --> R["Return quote"]
~~~

The goal is to preserve the **partial order**: keep every required dependency without assuming every operation must be sequential.

## 4. Risks of Turning Sequential into Parallel

A small edit like replacing two sequential `await`s with `Promise.all()` can alter failure behavior and side effects.

### 4.1. Before: Sequential

~~~typescript
async function placeOrder(input: PlaceOrderInput): Promise<Order> {
  const quote = await quotes.findValid(input.quoteId, input.customerId);
  if (!quote) throw new InvalidQuoteError();

  const reserved = await inventory.reserve(input.orderId, quote.items);
  if (!reserved) throw new OutOfStockError();

  const payment = await payments.capture({
    orderId: input.orderId,
    amountMinor: quote.totalMinor,
    currency: quote.currency,
    idempotencyKey: input.idempotencyKey
  });

  return orders.confirm(input.orderId, payment.reference);
}
~~~

If reserve fails, payment is never called. That ordering may be part of the invariant.

### 4.2. After: Unsafe Parallel Execution

~~~typescript
async function placeOrder(input: PlaceOrderInput): Promise<Order> {
  const quote = await quotes.findValid(input.quoteId, input.customerId);
  if (!quote) throw new InvalidQuoteError();

  const [reserved, payment] = await Promise.all([
    inventory.reserve(input.orderId, quote.items),
    payments.capture({
      orderId: input.orderId,
      amountMinor: quote.totalMinor,
      currency: quote.currency,
      idempotencyKey: input.idempotencyKey
    })
  ]);

  if (!reserved) throw new OutOfStockError();
  return orders.confirm(input.orderId, payment.reference);
}
~~~

This is a dangerous change if payment is not permitted to be captured before reservation succeeds. When reserve returns false, payment may already have been captured. `Promise.all()` rejects as soon as the first rejection is observed, but the other promise **is not automatically cancelled**. A side effect can still complete after the caller receives an error.

### 4.3. When Parallel Execution Is Valid

~~~typescript
const [shipping, promotion] = await Promise.all([
  shippingQuotes.calculate(input.address, input.items),
  promotions.evaluate(input.customerId, input.couponCode)
]);

const total = calculateTotal(input.items, shipping, promotion);
~~~

Use this only when the two operations are contractually independent, produce no conflicting side effects, and have a defined failure policy. If an operation has side effects, examine idempotency/cancellation/compensation first.

### 4.4. `Promise.all` and `Promise.allSettled` Are Not Equivalent

- `Promise.all` resolves when all promises resolve; rejects when the first rejection is observed. Remaining promises continue running.
- `Promise.allSettled` waits for all promises to settle and returns fulfilled/rejected status for each.
- Neither automatically rolls back side effects or cancels in-flight operations.

Choose the API based on the failure contract, not just concise syntax.

## 5. Preserving Order in async/await

### 5.1. Omitting `await` Can Change the Contract

~~~typescript
async function issueInvoice(invoice: Invoice): Promise<void> {
  await invoiceRepository.save(invoice);
  await outbox.append({ type: "InvoiceIssued", invoiceId: invoice.id });
}
~~~

If changed to:

~~~typescript
async function issueInvoice(invoice: Invoice): Promise<void> {
  invoiceRepository.save(invoice);
  outbox.append({ type: "InvoiceIssued", invoiceId: invoice.id });
}
~~~

the function can return before either operation finishes; rejections may go unhandled by the caller; and the event could be appended before the invoice save succeeds. If ordering is part of the contract, the refactor has altered behavior even though the signature remains `Promise<void>`.

### 5.2. Returning a Promise Directly vs. Awaiting Differs Inside try/catch/finally

~~~typescript
async function run(): Promise<Result> {
  try {
    return await dependency.call();
  } catch (error) {
    return mapError(error);
  }
}
~~~

If `await` is removed:

~~~typescript
async function run(): Promise<Result> {
  try {
    return dependency.call();
  } catch (error) {
    return mapError(error);
  }
}
~~~

`catch` in the second version only catches synchronous errors thrown when invoking the dependency. It does not catch asynchronous rejections of the returned promise. This is a significant change in exception semantics.

### 5.3. Do Not Turn Async Errors into Unhandled Errors

When splitting functions, check all call sites:

- Does the caller await?
- Is the promise returned upward?
- Is there any fire-and-forget call?
- Who owns logging/retry/error mapping?
- Does the request finish before any side effect?

Fire-and-forget is only appropriate if the system has dedicated task management and failure handling, not as a way to ignore a promise.

## 6. Preserving Transaction Boundaries

Transaction boundaries decide which group of operations commits or rolls back together. Splitting a method can accidentally move an operation outside the transaction.

### 6.1. Transaction Example

~~~typescript
async function confirmOrder(orderId: string): Promise<void> {
  await database.transaction(async tx => {
    await tx.orders.markConfirmed(orderId);
    await tx.outbox.append({
      type: "OrderConfirmed",
      orderId
    });
  });
}
~~~

If the transaction commits, both order state and outbox record are saved together. If either throws before commit, the transaction adapter can roll back both according to the database contract.

### 6.2. Wrong Refactor: Moving Outbox Outside the Transaction

~~~typescript
async function confirmOrder(orderId: string): Promise<void> {
  await database.transaction(tx =>
    tx.orders.markConfirmed(orderId)
  );

  await outbox.append({
    type: "OrderConfirmed",
    orderId
  });
}
~~~

Between the two steps lies a failure window: the order has committed, yet appending to the outbox fails. Consumers may never receive the event without a reconciliation mechanism. The two versions are not equivalent even though the happy path returns the same result.

### 6.3. Transactions Do Not Cover External Providers

A DB transaction cannot automatically roll back a payment already captured at an external provider. If payment capture succeeds and the DB transaction then fails, you need a policy for:

- Reconciliation.
- Refund/void/compensation.
- Retries with an idempotency key.
- PAYMENT_UNKNOWN/PENDING_RECONCILIATION state.
- Auditing and alerting.

Do not place a payment call inside a transaction callback assuming a database rollback will refund the money.

### 6.4. Keep the Transaction Boundary During Extract Method

~~~typescript
async function confirmOrder(orderId: string): Promise<void> {
  await database.transaction(async tx => {
    await persistConfirmation(tx, orderId);
  });
}

async function persistConfirmation(
  tx: Transaction,
  orderId: string
): Promise<void> {
  await tx.orders.markConfirmed(orderId);
  await tx.outbox.append({ type: "OrderConfirmed", orderId });
}
~~~

Extracting the method still passes the transaction context into the helper, keeping both operations inside the same boundary. Do not open a new transaction in the helper if doing so changes atomicity.

## 7. Side Effects: Identify Completely Before Refactoring

A side effect is any action that mutates state or interacts externally. For each side effect, document:

| Attribute | Question |
| --- | --- |
| Trigger | What condition makes it run? |
| Ordering | Which steps must precede/follow it? |
| Count | Can it happen once or multiple times? |
| Atomicity | Is it inside a transaction? |
| Idempotency | Does re-running create duplicate outcomes? |
| Failure | When it fails, does the workflow stop or continue? |
| Compensation | What action can reverse it? |
| Visibility | When do consumers observe it? |
| Ownership | Which module is responsible for retry/reconciliation? |

### 7.1. Side Effects Are Not Only Database Writes

Frequently forgotten types:

- Sending email/SMS/push notifications.
- Publishing events or writing to outbox.
- Calling payment/refund endpoints.
- Reserving/releasing inventory.
- Writing audit/security logs.
- Invalidating caches.
- Creating files or uploading objects.
- Enqueueing jobs.
- Sending webhooks.

A seemingly pure function may call a helper that hides side effects. Read implementations and dependencies rather than relying only on method names.

### 7.2. Count and Ordering Are Separate Properties

For example, a contract may require:

- Each issued invoice produces exactly one logical event.
- The event may be published multiple times due to at-least-once delivery.
- Consumers deduplicate by eventId.
- Notifications are sent at most once per notification key.

Do not confuse "one logical event" with "one broker delivery". End-to-end exactly-once is a hard guarantee; state the actual guarantee at each boundary.

## 8. Exception Semantics: Errors Are Part of the Contract

An exception is not just a message. It can control:

- Whether the caller retries.
- Whether a transaction rolls back or commits.
- Whether a reservation is released.
- Whether a payment is reconciled.
- Which HTTP status/error code is returned.
- Whether an alert/incident is triggered.
- Whether a consumer acks or requeues a message.

### 8.1. Classify Errors by Handling Capability

| Error Category | Example | Potentially Suitable Handling |
| --- | --- | --- |
| Validation/domain rejection | Expired quote, out of stock | Return business error; do not auto-retry |
| Conflict/concurrency | Version mismatch, duplicate key with different payload | Reload/reconcile or return conflict |
| Transient infrastructure | Timeout, connection reset | Bounded retry if operation is idempotent |
| Permanent infrastructure/config | Invalid credentials, incompatible schema | Fail fast, alert, do not retry infinitely |
| Unknown outcome | Payment timeout after provider may have processed | Reconcile before retrying side effect |
| Programmer defect | Null invariant, unexpected state | Propagate, log/alert; do not map to business decline |

Not every error in a category shares the same policy. Retries must follow the semantics of the operation and provider.

### 8.2. Propagation

**Exception propagation** lets the error travel up to the caller. If an error already has an appropriate type/meaning for higher layers, propagation preserves information and lets the owner handle it.

~~~typescript
async function loadOrder(orderId: string): Promise<Order> {
  return orderRepository.findByIdOrThrow(orderId);
}
~~~

If the current layer adds no context or recovery, catching and rethrowing the same error adds no value.

### 8.3. Translation

**Exception translation** converts an error from a lower abstraction into one meaningful at a higher abstraction:

~~~typescript
async function getOrder(orderId: string): Promise<Order> {
  try {
    return await orderRepository.findByIdOrThrow(orderId);
  } catch (error) {
    if (isDatabaseUnavailable(error)) {
      throw new OrderStoreUnavailableError(
        "Order data is temporarily unavailable",
        { cause: error }
      );
    }
    throw error;
  }
}
~~~

Translation makes sense when callers require a stable abstraction. Preserve cause when the runtime/language supports it so the root cause is not lost. Do not map every database error to OrderNotFoundError.

### 8.4. Wrapping

**Wrapping** adds context while preserving the original error:

~~~typescript
try {
  await payment.capture(request);
} catch (error) {
  throw new PaymentCaptureError(
    "Capture failed for order " + orderId,
    { cause: error }
  );
}
~~~

Wrappers should preserve:

- Meaningful error type/code.
- cause/inner exception.
- Appropriate correlation ID or operation context.
- Original stack trace if supported by the platform.

Do not embed secrets, card data, or sensitive personal data into messages/logs.

### 8.5. Swallowing

**Swallowing** catches an error and ignores it or returns a fake result without clear reporting. Example:

~~~typescript
try {
  await inventory.release(orderId);
} catch {
  // ignored
}
~~~

This can hide that inventory remains locked. If release is best-effort, there must be a retry queue, logging/metrics, and an accountable owner. If release is an invariant, the error must be propagated or recorded as needing reconciliation.

## 9. try/catch/finally: Preserving the Error Flow

### 9.1. Catch and Rethrow

~~~typescript
try {
  await repository.save(entity);
} catch (error) {
  logger.error({ error }, "Save failed");
  throw error;
}
~~~

This logs and rethrows. However, check whether the logger itself can throw, whether upper layers log the same error twice, and whether sensitive data leaks. Multi-layer logging can make a single failure appear multiple times and complicate diagnosis.

### 9.2. Returning in finally Can Swallow Exceptions

~~~typescript
async function dangerous(): Promise<string> {
  try {
    throw new Error("primary failure");
  } finally {
    return "success";
  }
}
~~~

In JavaScript/TypeScript, returning or throwing from finally can replace a pending result/exception. The function above returns success and loses the original error. Do not return from finally unless strictly intentional.

### 9.3. Cleanup Can Also Fail

~~~typescript
let primaryError: unknown;
try {
  await performWork();
} catch (error) {
  primaryError = error;
  throw error;
} finally {
  await releaseLock();
}
~~~

If releaseLock rejects, the cleanup error can overwrite the performWork error being thrown. When both errors matter, you need a policy to record both, such as AggregateError, correlated logging, or the language's suppressed-exception mechanism.

Illustrative handling example:

~~~typescript
let primaryError: unknown;
try {
  await performWork();
} catch (error) {
  primaryError = error;
}

try {
  await releaseLock();
} catch (cleanupError) {
  if (primaryError !== undefined) {
    throw new AggregateError(
      [primaryError, cleanupError],
      "Work and cleanup both failed"
    );
  }
  throw cleanupError;
}

if (primaryError !== undefined) {
  throw primaryError;
}
~~~

This is an illustrative pattern. Production code must handle throwing undefined, preserve stack/context, and follow the project's error model.

### 9.4. Overly Broad Catch Loses Semantics

~~~typescript
try {
  await placeOrder(input);
} catch {
  return { kind: "PAYMENT_FAILED" };
}
~~~

The error could be INVALID_QUOTE, OUT_OF_STOCK, database unavailable, programmer defect, or payment timeout. Mapping everything to PAYMENT_FAILED causes callers to react wrongly, retry wrongly, and display misleading messages.

Catch only error categories the current layer is responsible for handling. Errors outside its responsibility should propagate.

## 10. Retries, Timeouts, and Unknown Outcomes

Retries are part of behavior, not a harmless technical loop.

### 10.1. When Is Retrying Safe?

Before retrying, ask:

- Is the operation idempotent?
- Does the provider support idempotency keys?
- Might the first request already have been processed?
- Can state be queried before resending?
- Do retries have backoff/jitter and a limit?
- Is the error transient?
- Is there a deadline/cancellation?

### 10.2. Do Not Retry Business Rejections

For instance, OUT_OF_STOCK, INVALID_QUOTE, or PAYMENT_DECLINED should generally not be retried indefinitely. The caller may need to update inputs or request user action.

### 10.3. Timeouts Do Not Prove Operation Failure

A payment provider may capture successfully while the response is lost. If the system retries with a different key, it may charge twice. When the outcome is unknown:

1. Maintain an UNKNOWN/PENDING_RECONCILIATION state.
2. Query the provider by reference/idempotency key.
3. Resend only when provider semantics permit.
4. Record audit entries and alert if reconciliation fails.

### 10.4. Bounded Retry Example

~~~typescript
async function retryTransient<T>(
  operation: () => Promise<T>,
  isTransient: (error: unknown) => boolean,
  maxAttempts: number
): Promise<T> {
  if (!Number.isInteger(maxAttempts) || maxAttempts < 1) {
    throw new RangeError("maxAttempts must be a positive integer");
  }
  let lastError: unknown;
  for (let attempt = 1; attempt <= maxAttempts; attempt++) {
    try {
      return await operation();
    } catch (error) {
      lastError = error;
      if (!isTransient(error) || attempt === maxAttempts) {
        throw error;
      }
      await delay(backoffWithJitter(attempt));
    }
  }
  throw lastError;
}
~~~

This is an illustrative structure only. Ensure the operation is safe to repeat, delays are cancellable, deadlines are respected, and maxAttempts has clear semantics. Never apply generic retries to every exception.

## 11. Compensation and Partial Failure

When a workflow has multiple side effects, earlier steps may succeed before a later step fails. A database rollback cannot undo every external action. A **compensation** is a business action taken to bring the system back to an acceptable state.

Examples:

| Step | Result | If a Subsequent Step Fails |
| --- | --- | --- |
| Reserve inventory | Succeeded | Reservation can be released |
| Capture payment | Succeeded | Can refund/void per policy |
| Save order | Succeeded | Do not delete arbitrarily; cancel/adjust instead |
| Publish event | Succeeded | Consumers may already have processed; emit compensating event if semantics require |
| Send email | Succeeded | Cannot recall a sent email |

Compensation is not a perfect technical rollback. It is a new business action, audited and itself capable of failing.

### 11.1. Sagas and Long Workflows

~~~mermaid
flowchart TD
  A["Reserve inventory"] --> B["Capture payment"]
  B --> C["Persist order"]
  C --> D["Publish order event"]
  B -->|Declined| R1["Release inventory"]
  C -->|Persist failure after capture| R2["Reconcile / refund"]
  D -->|Consumer failure| R3["Retry delivery / consumer dedupe"]
~~~

The diagram is illustrative. Every compensation must rely on actual state and idempotency. Do not issue a refund automatically if the provider outcome is undetermined.

### 11.2. Preserve Exception Semantics When Splitting Saga Steps

When extracting each step into a handler:

- Preserve error types and metadata needed by the orchestrator.
- Distinguish retryable, non-retryable, and unknown outcomes.
- Ensure compensation runs properly when preceding steps committed.
- Do not swallow compensation errors without recording a state needing reconciliation.
- Record events/state transitions so workflows can resume after restarts.

## 12. Safe Refactoring: Splitting Methods While Preserving Order and Errors

Suppose the legacy code is:

~~~typescript
async function confirmPurchase(input: PurchaseInput): Promise<Purchase> {
  const quote = await quoteService.getValid(input.quoteId);
  if (!quote) throw new InvalidQuoteError();

  const reserved = await inventory.reserve(input.orderId, quote.items);
  if (!reserved) throw new OutOfStockError();

  try {
    const payment = await paymentGateway.capture({
      orderId: input.orderId,
      amountMinor: quote.totalMinor,
      currency: quote.currency,
      idempotencyKey: input.idempotencyKey
    });

    return await orderRepository.confirm(
      input.orderId,
      payment.reference
    );
  } catch (error) {
    await inventory.release(input.orderId);
    throw error;
  }
}
~~~

This code illustrates a concrete sequence, though it assumes every error after reservation allows releasing the reservation. If payment capture succeeds and confirm() fails, simply releasing may not suffice; reconciliation/refund is needed. That is a contract question that must be settled before treating the code as canonical.

### 12.1. Structural Refactor Preserving the Same Flow

~~~typescript
async function confirmPurchase(input: PurchaseInput): Promise<Purchase> {
  const quote = await getValidQuote(input);
  await reserveInventory(input.orderId, quote);
  return captureAndConfirm(input, quote);
}

async function getValidQuote(input: PurchaseInput): Promise<Quote> {
  const quote = await quoteService.getValid(input.quoteId);
  if (!quote) throw new InvalidQuoteError();
  return quote;
}

async function reserveInventory(
  orderId: string,
  quote: Quote
): Promise<void> {
  const reserved = await inventory.reserve(orderId, quote.items);
  if (!reserved) throw new OutOfStockError();
}

async function captureAndConfirm(
  input: PurchaseInput,
  quote: Quote
): Promise<Purchase> {
  try {
    const payment = await paymentGateway.capture({
      orderId: input.orderId,
      amountMinor: quote.totalMinor,
      currency: quote.currency,
      idempotencyKey: input.idempotencyKey
    });
    return await orderRepository.confirm(
      input.orderId,
      payment.reference
    );
  } catch (error) {
    await inventory.release(input.orderId);
    throw error;
  }
}
~~~

This is an Extract Method step. The order validate → reserve → capture → confirm is preserved. However, the new code **still retains the limitation** of the old cleanup: if release throws, it can mask the primary error; if capture succeeds and confirm fails, reconciliation is needed. Structural refactoring does not automatically solve those issues.

### 12.2. Refactoring Should Not Silently "Fix" Exception Policy

If the team decides to improve cleanup/reconciliation, record it as a separate behavior/reliability change:

- Determine the payment outcome.
- If captured, create a state requiring reconciliation instead of merely releasing.
- If declined, release the reservation.
- If unknown, retain the reservation per expiry/reconciliation policy.
- Record both primary errors and cleanup/compensation errors.

Separating the two goals helps reviewers distinguish behavior-preserving refactors from approved semantic changes.

## 13. Event Ordering and Message Delivery

An event-driven system has multiple orderings:

- Order of writing events to the outbox.
- Order of publishing to the broker.
- Order of delivery to each consumer.
- Order of concurrent processing within a consumer.
- Order of committing consumer results.

Do not assume every layer preserves ordering.

### 13.1. Event Ordering per Aggregate

If OrderCreated must be processed before OrderPaid, the contract may require:

- Aggregate ID as the partition key.
- Sequence/version numbers on events.
- Consumer version checks and out-of-order handling.
- Retries/DLQs not allowing later events to overtake earlier ones when semantics forbid it.

### 13.2. Refactoring Consumer Concurrency

Changing a sequential consumer to process multiple messages concurrently can raise throughput but alter ordering. Do this only when:

- Events are independent or properly partitioned.
- Consumers are idempotent.
- State transitions use versioning/optimistic concurrency.
- Error/retry/DLQ behavior is defined.

### 13.3. Do Not Confuse Publish Order with Completion Order

Two messages can be published in order A, B yet finish processing in order B, A if consumers run concurrently. If downstream requires ordering, enforce it at the processing/partition layer rather than merely sorting before sending.

## 14. Testing Ordering, Side Effects, and Exceptions

A test that only asserts return values can miss critical behavior. Observe:

- Calls and order when order belongs to the contract.
- Whether side effects occur or do not occur.
- Side effect counts.
- State after success/failure.
- Error type/code/cause.
- Cleanup/compensation.
- Behavior under timeout/retry/concurrency.

### 14.1. Testing Side-Effect Order

~~~typescript
it("reserves inventory before capturing payment", async () => {
  const calls: string[] = [];
  inventory.reserve.mockImplementation(async () => {
    calls.push("reserve");
    return true;
  });
  paymentGateway.capture.mockImplementation(async () => {
    calls.push("capture");
    return { reference: "pay-1" };
  });
  orderRepository.confirm.mockImplementation(async () => {
    calls.push("confirm");
    return confirmedPurchase;
  });

  await confirmPurchase(validInput);

  expect(calls).toEqual(["reserve", "capture", "confirm"]);
});
~~~

Assert order only when it reflects an invariant/contract. Do not assert every internal helper call.

### 14.2. Testing No Capture When Reserve Fails

~~~typescript
it("does not capture payment when inventory cannot be reserved", async () => {
  inventory.reserve.mockResolvedValue(false);

  await expect(confirmPurchase(validInput)).rejects.toBeInstanceOf(
    OutOfStockError
  );

  expect(paymentGateway.capture).not.toHaveBeenCalled();
  expect(orderRepository.confirm).not.toHaveBeenCalled();
});
~~~

This test protects the dependency between reserve and capture.

### 14.3. Testing Exception Translation

~~~typescript
it("maps database outage without disguising it as not found", async () => {
  orderRepository.findById.mockRejectedValue(
    new DatabaseUnavailableError()
  );

  await expect(getOrder("order-1")).rejects.toMatchObject({
    code: "ORDER_STORE_UNAVAILABLE"
  });
});
~~~

This test verifies mapping to the right abstraction. If the API contract requires preserving cause, assert cause according to the runtime's error model.

### 14.4. Testing Cleanup Failure

~~~typescript
it("preserves the primary failure when cleanup also fails", async () => {
  const primary = new PaymentDeclinedError();
  const cleanup = new InventoryReleaseError();
  paymentGateway.capture.mockRejectedValue(primary);
  inventory.release.mockRejectedValue(cleanup);

  const error = await confirmPurchase(validInput).catch(
    (caught: unknown) => caught
  );
  expect(error).toBeInstanceOf(AggregateError);
  const aggregate = error as AggregateError;
  expect(aggregate.errors).toContain(primary);
  expect(aggregate.errors).toContain(cleanup);
});
~~~

This tests one specific policy: both errors are preserved. If the project contract chooses to log the cleanup error and propagate the primary error, the expected test differs. What matters is that the policy is **explicitly decided**, not accidentally determined by finally or catch.

### 14.5. Failure Injection Matrix

| Failure Point | Side Effects That May Have Occurred | What to Verify |
| --- | --- | --- |
| Quote lookup | No reserve/payment yet | No side effects |
| Reserve | Partial reservation may exist | Release/expiry/reconciliation? |
| Payment decline | Reservation exists | Released and state valid |
| Payment timeout | Provider may have captured | Unknown/reconcile, no double charge |
| DB save | Payment may have captured | Refund/compensation/reconcile |
| Outbox append | Order may have committed if outside transaction | No lost event or repair exists |
| Publish | Outbox still pending/leased | Retry and dedupe |
| Notification | Order/event exists | Retry per notification idempotency |
| Cleanup | Primary side effect failed | Preserve both primary and cleanup errors |

## 15. Characterization Tests for Legacy Flows

When a workflow is not yet understood, record its current behavior first:

- Use test doubles that record call sequences.
- Record responses/states/events/errors for each scenario.
- Create fixtures for timeouts, declines, duplicates, and partial failures.
- Mark which tests are characterization tests and which have been owner-approved as contracts.

Example sequence log:

~~~typescript
const events: string[] = [];

const inventory = {
  reserve: async () => {
    events.push("reserve:start");
    events.push("reserve:success");
    return true;
  },
  release: async () => {
    events.push("release");
  }
};

const payment = {
  capture: async () => {
    events.push("payment:capture");
    return { reference: "pay-1" };
  }
};
~~~

This log helps observe ordering in tests. However, do not lock every call sequence as a contract; mark only steps meaningful to invariants and side effects.

### 15.1. Legacy Tests May Describe Bugs

If a characterization test shows a cleanup failure masking a payment error, do not automatically turn that behavior into a contract. Document:

- Primary error.
- Cleanup error.
- Behavior the caller currently observes.
- Expected policy chosen by the owner.
- Tests before and after the decision.

When fixing semantics, create regression tests for the new policy and record it as a behavior change rather than a pure refactor.

## 16. Trade-offs When Changing Order or Error Handling

| Change | Potential Benefit | Risks to Evaluate |
| --- | --- | --- |
| Sequential → parallel | Lower latency | Races, post-error side effects, ordering |
| Sync → async | Frees request thread/event loop | Early return, unawaited errors |
| Eager → lazy | Avoids unnecessary computation | Error/side-effect timing shifts |
| Broad catch → specific catch | Preserves error semantics | May expose new errors to callers |
| Automatic retry | Improves resilience to transient faults | Duplicate side effects, retry storms |
| Smaller transactions | Shorter lock duration | Partial commits and consistency gaps |
| Direct event publish → outbox | Reduces post-commit event loss | Eventual consistency, duplicate delivery |
| Best-effort cleanup → fail workflow | Surfaces resource leaks | Can mask primary error if mishandled |
| Throw raw error → wrap domain error | Stabilizes abstraction | Loses cause/context if wrapped poorly |

Each change should have a hypothesis, contract, tests, and rollback/reconciliation plan.

## 17. Pitfalls When Refactoring Execution Order and Exceptions

### Pitfall A — Running in Parallel Just for Shorter Code

`Promise.all()` does not prove operations are independent. Check side effects, dependencies, cancellation, and failure windows.

### Pitfall B — Dropping await Because the Return Value Is Unused

If an operation has side effects, the caller still needs to know whether it completed or failed. Fire-and-forget requires its own task lifecycle, queue, and failure handling.

### Pitfall C — Catching Every Error into One Code

This can cause validation, conflict, timeout, and programmer defects to be handled identically. Map by semantics.

### Pitfall D — Rethrowing Without Preserving Cause

Creating a new error without retaining the inner exception loses the root cause. Use the runtime's cause/suppressed mechanism.

### Pitfall E — Unintended return or throw in finally

Returning/throwing inside finally can overwrite pending outcomes. Cleanup failures require an explicit policy.

### Pitfall F — Releasing Reservations After Every Error

If payment may have been captured, simply releasing can leave the system with collected funds and no reserved stock. Distinguish declined, captured, and unknown.

### Pitfall G — Assuming DB Rollback Undoes External Calls

Payments, emails, and brokers are outside the DB transaction. You need outbox, compensation, or reconciliation.

### Pitfall H — Retrying Every Exception

Retrying business rejections or non-idempotent operations can duplicate side effects. Classify errors and set bounds.

### Pitfall I — Testing Only the Happy Path

Critical bugs often live between two side effects. Use failure injection at every boundary.

### Pitfall J — Asserting Every Private Call Order

This locks down the implementation. Assert only orders meaningful to invariants or observers.

### Pitfall K — Keeping Order While Changing Count

An event is still appended after the order, yet now appended twice. Check counts/idempotency alongside order.

### Pitfall L — Moving Side Effects to the Background Without Updating the Contract

Previously the response returned only after sending the email; after refactoring the response returns immediately and the email sends later. This is an observable timing/consistency change.

### Pitfall M — Pulling Code Out of a Transaction

Extracting a helper into a new service can cause the helper to open its own transaction or commit early. Trace transaction context across boundaries.

### Pitfall N — Hiding Cleanup Failures

Swallowing lock/resource release failures without metrics/retries can leave leaks. If cleanup is best-effort, there must be observability and handling.

### Pitfall O — Claiming Exactly-Once Without Evidence

Brokers, networks, and worker retries usually produce at-least-once behavior. Use idempotency/deduplication and state the real guarantee.

## 18. Controlled Refactoring Process

1. **Pick a specific workflow**: identify entry point, callers, owner, and scope.
2. **Draw the dependency/order graph**: note which step depends on which output/state.
3. **Inventory side effects**: DB, providers, events, notifications, caches, audits, and jobs.
4. **Document the exception map**: domain errors, transient, permanent, unknown outcomes, cleanup, and compensation.
5. **Confirm the contract**: order, counts, transactions, retries, error codes, and state transitions.
6. **Write characterization tests**: success, failure at each step, and partial failure.
7. **Apply small structural refactors**: Extract Method/Move Method while preserving order and transaction context.
8. **Compare behavior**: outputs, side effects, errors/causes, state, and contractual timing.
9. **Change semantics separately if needed**: concurrency, retries, compensation, or error mapping need explicit decisions and tests.
10. **Run integration/failure tests**: verify transactions, outbox, providers, cleanup, and idempotency.
11. **Monitor post-deploy**: error rates, duplicates, pending reconciliations, leaked reservations, and event lag.
12. **Document outcomes**: what was preserved, what changed, trade-offs, and rollback paths.

### 18.1. Review Template

~~~text
Workflow:
- Entry point / owner:
- Consumer / boundary:

Execution order:
- Step A:
- Step B:
- Dependency / happens-before:
- Is ordering a contract or only an implementation detail?

Side effects:
- DB:
- External provider:
- Event / queue:
- Notification:
- Count / idempotency:

Exception semantics:
- Domain errors:
- Transient errors:
- Permanent errors:
- Unknown outcome:
- Translation/wrapping:
- Cleanup/compensation:

Transaction:
- Begin/commit boundary:
- Atomic writes:
- External side-effect gap:

Tests:
- Characterization:
- Ordering:
- Failure injection:
- Integration:
- Retry/concurrency:

Decision:
- MUST PRESERVE:
- ALLOWED TO CHANGE:
- NEEDS OWNER DECISION:
- Rollback/reconciliation:
~~~

## 19. Exercises in Analyzing Order and Exception Semantics

For each scenario, determine **dependencies, side effects that already occurred, the exception the caller receives, cleanup/compensation actions, and tests to write**.

### Scenario A — Reserve and Capture Run in Parallel

Code replaces two sequential awaits with `Promise.all()`. When reserve fails, payment has sometimes already captured.

**Hint:** If policy requires reserve before capture, restore happens-before. Test that reserve failure never calls capture; do not assert only the final outcome.

### Scenario B — Dropping await When Appending Events

The order-saving function calls `outbox.append()` without awaiting. The request returns success even though append can fail.

**Hint:** Check whether the event belongs to the transaction/outbox contract. Await inside the transaction boundary or use a designed durable background job mechanism; test failures.

### Scenario C — Catching All Errors as PAYMENT_FAILED

Invalid quote and DB unavailable are both mapped to payment failure.

**Hint:** Separate error categories. Map only errors belonging to the payment abstraction; propagate/translate other errors. Test each error code.

### Scenario D — Cleanup Masks the Primary Error

Payment declines, and then inventory release also throws. The caller receives only InventoryReleaseError.

**Hint:** Decide to preserve both primary and cleanup errors via aggregate/suppressed logging. Test both and record reservations needing reconciliation.

### Scenario E — DB Transaction Separated from Outbox

Order commits successfully, outbox append fails.

**Hint:** If the event must accompany the order, put both writes in the same transaction. Integration test that outbox failure does not let the order commit alone.

### Scenario F — Payment Timeout

The provider times out, yet it may have captured.

**Hint:** Unknown/reconciliation state; do not arbitrarily release or re-charge. Test provider querying and idempotency keys.

### Scenario G — Email Moved to Background

Previously the API returned only after email sending succeeded; after refactoring, the email is enqueued and the API returns immediately.

**Hint:** Timing and error visibility changed. Confirm product/API contract; if eventual notification is accepted, update responses/docs/monitoring.

### Scenario H — Consumer Processes Events Concurrently

OrderPaid finishes before OrderCreated even though it was published later.

**Hint:** Check partition keys, sequence/version, concurrency, and consumer state machine. Test out-of-order delivery.

### Scenario I — finally Has a Return

A function throws PaymentDeclinedError, but finally returns done.

**Hint:** Returning in finally swallows exceptions. Remove the return, define cleanup policy, and test that the original error propagates.

### Scenario J — Retrying Payment with a New Key

The initial request times out; the retry uses a new idempotency key and the provider captures twice.

**Hint:** Keep the key stable per logical operation; reconcile unknown outcomes. Test duplicate captures.

### Scenario K — Extracted Helper Opens a New Transaction

An extracted helper opens its own transaction while the caller is already inside an active transaction.

**Hint:** Nested transaction semantics may differ or commit early. Pass the transaction context or design clear boundaries; integration test rollback.

### Scenario L — Reservation Release Is Swallowed

When payment declines, release fails and catch ignores it. The order reports declined and no one tracks the held reservation.

**Hint:** If release is an invariant, persist a state needing reconciliation plus metrics/alerts. If best-effort, there must be a retry/expiry owner. Test cleanup failures.

## 20. End-of-Lesson Checklist

- [ ] Have I identified the workflow, boundaries, actors, and consumers?
- [ ] Which order is an implementation detail, and which protects invariants/contracts?
- [ ] Are dependencies/happens-before relationships clearly mapped?
- [ ] Do I have evidence that operations run in parallel are truly independent?
- [ ] Is every promise awaited/returned or managed as a background task?
- [ ] Are all side effects inventoried with explicit counts/ordering?
- [ ] Are transaction boundaries and atomic writes preserved?
- [ ] Do external calls account for failure windows, compensation, or reconciliation?
- [ ] At which layer are exceptions propagated, translated, wrapped, or swallowed?
- [ ] Are error causes/stacks/context preserved?
- [ ] Can finally mask a primary error or return unexpectedly?
- [ ] Do retries include error classification, bounds, backoff, and idempotency?
- [ ] Are timeouts/unknown outcomes ever confused with definite failures?
- [ ] Are cleanup failures recorded and handled?
- [ ] Do event ordering, duplicate delivery, and consumer concurrency have contracts?
- [ ] Do tests verify meaningful ordering, side effects, error semantics, and partial failures?
- [ ] Is structural refactoring separated from behavior changes needing separate approval?
- [ ] Are metrics/traces in place to track errors, duplicates, reconciliation, and resource leaks post-deploy?

**Key Takeaway:** When refactoring workflows, preserve **dependencies between steps, meaningful side effects, and how errors are propagated/handled**. Never turn sequential into parallel just to shorten code; never drop await; never catch all errors into one code; never let cleanup silently mask the root exception. DB transactions cannot roll back external payments or emails, and timeouts do not prove a provider did not process a request. Draw dependency graphs, document failure windows, confirm contracts with owners, and protect behavior with characterization, integration, and failure-injection tests. If you want to change retries, ordering, compensation, or error mapping, record that as a separate behavior/reliability decision with tests and a reconciliation plan.
