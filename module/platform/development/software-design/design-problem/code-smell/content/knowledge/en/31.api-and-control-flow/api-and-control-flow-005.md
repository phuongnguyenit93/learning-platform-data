# Detecting Duplicated, Swallowed, or Context-Lost Exception Handling

A system has three entry points for payment requests: a checkout API, a batch worker, and a webhook. All three contain nearly identical `try/catch` blocks: log an error, turn every failure into `"Unable to process payment"`, and return a generic outcome. Another flow catches database errors and does nothing; the caller assumes the operation succeeded. When the payment provider times out, the logs say only `"Payment failed"`, with no order ID, operation, or underlying error. As a request crosses multiple layers, the same error gets logged in the adapter, service, and controller as three disconnected records.

This is a sign of **duplicated, swallowed, or context-lost exception handling**. Error handling is scattered across callers: some places swallow exceptions, some catch and throw new errors that strip the original cause, and some log repeatedly at every layer. As a result, the system becomes hard to diagnose, hard to retry safely, and may report success even when data was never updated.

The lesson **"Detecting Duplicated, Swallowed, or Context-Lost Exception Handling"** belongs to the **API and Control Flow** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. The module helps identify code smells such as *Long Method*, *Large Class*, *Duplicate Code*, *Feature Envy*, and *Shotgun Surgery* to uncover risks in responsibility and maintainability; learners verify with context, tests, and metrics before choosing an appropriate refactoring.

**After this lesson**, learners will be able to spot duplicated `catch` blocks, swallowed errors, or lost causes; distinguish expected business outcomes from operational failures; choose the right boundary to translate errors; preserve original causes and safe context; avoid duplicate logging; and test failure behavior, retries, cleanup, and side effects.

## 1. Exceptions are part of the contract

An exception signals that an operation cannot proceed under the current contract. When designing error handling, answer:

- **What kind of error is it?** Business rejection, invalid data, integration error, persistence failure, or programming defect?
- **Who can handle it?** Does the caller have enough information to recover, retry, ask the user to fix input, or only propagate the error?
- **Should context be added?** Can the current layer add the operation, resource, or correlation ID that lower layers do not know?
- **Is the root cause preserved?** Can the current error be traced back to the provider, database, or external system?
- **Who logs it?** Is there one boundary responsible for logging full details, or does every layer log the same error?
- **How far did state change?** Are rollback, compensation, retry, or reconciliation required?

A `catch` block is useful only when it **handles the error, translates it into an appropriate contract, adds valuable context, or performs necessary cleanup**. If it does none of these, let the error propagate to a boundary capable of handling it.

## 2. Four smell forms to recognize

| Form | Symptom | Consequence |
| --- | --- | --- |
| **Duplicate exception handling** | Multiple controllers/services repeat identical catch, mapping, and logging logic. | Handling diverges over time; fixing one place misses another. |
| **Swallowed exception** | Catching and ignoring, returning success, or returning an uncontracted default value. | Errors are hidden; data is wrong while callers believe it succeeded. |
| **Lost exception context** | Throwing a new error with only a message, dropping cause, stack, or operation details. | Hard to find root causes and reconstruct incidents. |
| **Repeated logging / log-and-rethrow** | Every layer logs and rethrows the same error. | One incident produces noisy logs, duplicate alerts, and obscures the true handler. |

These forms often appear together. Three controllers may copy a `catch` block; each swallows provider errors and returns a generic response; meanwhile the adapter logs the raw error without an order ID. One bug ends up both duplicated and stripped of context.

### Not every catch block is a smell

Catching is necessary when the current layer performs a concrete responsibility:

- Translating SDK errors into the adapter's contract error types.
- Retrying an operation confirmed to be transient and idempotent.
- Releasing resources.
- Executing compensation or moving a workflow into a recovery state.
- Converting expected errors into business results that callers must handle.
- Logging at a boundary that has full context and decides the response.

The problem lies in **catch blocks without a clear responsibility**, not the sheer number of catch blocks.

## 3. Distinguishing business outcomes from operational failures

One reason `catch` blocks get duplicated is using exceptions for every situation:

| Situation | Usually appropriate representation | Example |
| --- | --- | --- |
| User omits a required field | Validation result | Missing shipping address. |
| Order does not exist | Business result | `not_found`. |
| Already-shipped order cannot be cancelled | Business result | `invalid_state`. |
| Payment rejected by the bank | Intentional business/integration outcome | `declined`. |
| Payment provider timeout | Operational exception | Unknown whether provider processed the transaction. |
| Database disconnected | Operational exception | Unable to read or write state. |
| Bug dereferencing `undefined` | Unexpected programming error | Must be observed and handled at a boundary. |

A payment decline can be an expected workflow outcome; it does not have to be an exception. Timeouts differ: the caller does not know whether the provider processed the transaction, so it must keep an indeterminate state and use idempotency/reconciliation.

**Do not use `catch` to collapse every situation into a single `"failed"` string.** Callers need to know whether it is a business decision, a retryable failure, or an incident requiring intervention.

## 4. Running case: processing order payments

Suppose an application has three entry points:

1. A checkout API initiating payment for a new order.
2. A worker retrying payment attempts in a retryable state.
3. A webhook receiving notifications from the payment provider.

Assumed rules:

- Each payment attempt has an order ID, attempt ID, and idempotency key.
- The provider may return **charged**, **declined**, or an operational error such as a timeout.
- A timeout does not prove the transaction failed; the status may be unknown.
- The payment adapter owns SDK communication and maps SDK errors to the application's integration contract.
- The application use case owns business state and coordination order.
- The HTTP or worker boundary is responsible for mapping unhandled errors, logging once, and returning an appropriate response/ack.
- Webhook signature verification and replay protection are assumed to run before invoking the use case.

This is a pedagogical example of error-handling boundaries, not a complete production payment architecture. Real systems require transaction semantics, durable idempotency, reconciliation, and provider settlement checks.

## 5. Before refactoring: duplicated catch blocks

### 5.1. Checkout controller

~~~ts
async function checkoutController(orderId: string) {
  try {
    return await paymentService.charge(orderId);
  } catch (error) {
    console.error("Payment failed", error);
    throw new Error("Unable to process payment");
  }
}
~~~

### 5.2. Retry worker

~~~ts
async function retryPaymentJob(orderId: string) {
  try {
    return await paymentService.charge(orderId);
  } catch (error) {
    console.error("Payment failed", error);
    throw new Error("Unable to process payment");
  }
}
~~~

### 5.3. Webhook handler

~~~ts
async function paymentWebhookHandler(orderId: string) {
  try {
    return await paymentService.reconcile(orderId);
  } catch (error) {
    console.error("Payment failed", error);
    throw new Error("Unable to process payment");
  }
}
~~~

The three `catch` blocks look consistent, yet in practice they:

- Lump declines, timeouts, invalid states, and programming bugs into the same message.
- Discard the original error type and associated stack trace.
- Fail to distinguish an API needing 4xx/5xx from a worker needing retry or dead-lettering.
- Omit attempt ID, operation, or correlation ID.
- Can log the same error multiple times if the service and adapter also log.
- Cannot decide safe retries from the message `"Unable to process payment"` alone.

A shared helper might reduce duplication, yet if it still collapses every error into one type, it merely centralizes **the wrong contract**.

## 6. Swallowed exceptions: failures turned into fake success

The following examples are both suspect:

~~~ts
async function saveOrder(order: Order): Promise<void> {
  try {
    await repository.save(order);
  } catch {
    // Ignore so the request does not fail.
  }
}
~~~

Or:

~~~ts
async function loadCustomer(id: string): Promise<Customer> {
  try {
    return await repository.findCustomer(id);
  } catch {
    return { id, name: "Unknown" };
  }
}
~~~

The first example returns as if saving succeeded even though the DB did not persist. The second replaces a database error with a fake customer; downstream code may send emails, grant permissions, or calculate pricing from non-existent data.

### When a fallback can make sense

Fallbacks are not automatically wrong. They are valid when explicitly defined in the contract and do not violate critical invariants, for instance:

- Using stale cache on a read-only dashboard when cache outage tolerance is agreed upon.
- Using default values for non-required preferences.
- Showing backup content when a recommendation service is unavailable.

In those cases, document that data may be stale, which use cases permit fallback, and emit appropriate telemetry. Never use fallbacks for core data such as account balances, payment status, or access permissions if doing so could drive wrong decisions.

### Verification rule

After every `catch`, ask: **what proof does the caller receive that the operation actually completed?** If a method returns success without confirmation from the system owning the data, there is a risk of a swallowed exception.

## 7. Lost context when throwing a new error

A common pattern:

~~~ts
try {
  await paymentProvider.charge(request);
} catch (error) {
  throw new Error("Payment failed");
}
~~~

The new error keeps only a generic message. The root cause, provider error code, stack trace, and error type may be lost. When an incident happens, logs say only payment failed, revealing nothing about whether it was a timeout, expired credentials, rejected request, or malformed provider response.

### Keep the original error when there is nothing to add

If the current layer cannot handle the error or add useful context, let it propagate or rethrow the exact error:

~~~ts
try {
  await performOperation();
} catch (error) {
  // If not handling and not adding context,
  // there is no need to catch just to rethrow.
  throw error;
}
~~~

In many cases, the best option is **not writing a `catch` block at all**.

### Wrapping errors while preserving `cause`

When translating SDK errors into the application's contract, keep the original error via `cause`:

~~~ts
class PaymentGatewayError extends Error {
  constructor(message: string, options?: ErrorOptions) {
    super(message, options);
    this.name = "PaymentGatewayError";
  }
}

type ChargeRequest = Readonly<{
  orderId: string;
  amountVnd: number;
  idempotencyKey: string;
}>;

type ProviderReceipt = Readonly<{ reference: string }>;

interface RawPaymentProvider {
  charge(request: ChargeRequest): Promise<ProviderReceipt>;
}

async function chargeWithProvider(
  provider: RawPaymentProvider,
  request: ChargeRequest
): Promise<ProviderReceipt> {
  try {
    return await provider.charge(request);
  } catch (cause) {
    throw new PaymentGatewayError(
      "Payment provider request failed",
      { cause }
    );
  }
}
~~~

`ErrorOptions` and `cause` are available in modern runtimes and type definitions. If a project targets an older environment, use a compatible error class that assigns a `cause` property explicitly. Do not stringify `cause` if you can preserve the original error object.

**Wrapping an error is useful when crossing an abstraction boundary or adding information.** Renaming without preserving `cause` loses context.

## 8. Adding context without leaking sensitive data

Low-level errors usually lack business operation awareness. Adapters know the provider; application services know the order and attempt; HTTP boundaries know the request ID. When translating errors, attach only the context the current layer actually owns.

### Valuable context

- Operation: `charge`, `refund`, `reconcile`.
- Resource identifiers: order ID, payment attempt ID.
- Correlation/request ID.
- Provider name or adapter name.
- Version/attempt number.
- Type of step being executed.
- Classified error code.

### Context to avoid logging indiscriminately

- Full card numbers, CVV, access tokens, secret keys.
- Full request/response bodies containing personal information.
- `Authorization` headers or cookies.
- Addresses, emails, or phone numbers unless required for investigation.
- Raw provider exception messages that may embed sensitive data.

### Error types carrying context

~~~ts
class PaymentOperationError extends Error {
  constructor(
    message: string,
    readonly orderId: string,
    readonly attemptId: string,
    options?: ErrorOptions
  ) {
    super(message, options);
    this.name = "PaymentOperationError";
  }
}
~~~

Adapters can wrap provider errors and attach operation/attempt IDs if they hold them. Application boundaries can record request IDs and actor context. There is no need to dump the entire request object into the error.

**Context must suffice for tracing without turning exceptions into secret leaks.**

## 9. Classifying errors at the right boundary

An error can travel through several layers. Each layer should handle only the part within its responsibility.

| Boundary | What it can do | What it should not do |
| --- | --- | --- |
| Provider adapter | Classify SDK errors, keep `cause`, translate to port error types. | Decide the order's business status. |
| Domain behavior/policy | Return expected outcomes or guard invariants. | Call HTTP/SDKs or swallow persistence errors. |
| Application use case | Coordinate, retry/compensate per contract, choose business outcome. | Collapse every error into one generic message. |
| HTTP boundary | Map results/errors to statuses/problem responses, log unhandled errors once. | Duplicate domain rules in controllers. |
| Worker boundary | Classify retryable/permanent, ack/retry/dead-letter per policy. | Ack success when the job has not completed. |
| Observability boundary | Log structured context, traces, and correlation. | Re-log the same error at every layer. |

### Example: SDK errors to error contract

~~~ts
class PaymentUnavailableError extends Error {
  constructor(message: string, options?: ErrorOptions) {
    super(message, options);
    this.name = "PaymentUnavailableError";
  }
}

type ChargeResult =
  | { kind: "charged"; providerReference: string }
  | { kind: "declined"; reasonCode: string };

interface PaymentPort {
  charge(
    orderId: string,
    amountVnd: number,
    idempotencyKey: string
  ): Promise<ChargeResult>;
}

type ProviderChargeResponse =
  | { status: "charged"; reference: string }
  | { status: "declined"; reasonCode: string };

interface PaymentProviderClient {
  charge(request: ChargeRequest): Promise<ProviderChargeResponse>;
}

class ProviderTimeoutError extends Error {}
class ProviderConnectionError extends Error {}

function isTimeoutError(error: unknown): boolean {
  return error instanceof ProviderTimeoutError;
}

function isConnectionError(error: unknown): boolean {
  return error instanceof ProviderConnectionError;
}

async function charge(
  provider: PaymentProviderClient,
  request: ChargeRequest
): Promise<ChargeResult> {
  try {
    const response = await provider.charge(request);

    if (response.status === "declined") {
      return {
        kind: "declined",
        reasonCode: response.reasonCode,
      };
    }

    return {
      kind: "charged",
      providerReference: response.reference,
    };
  } catch (cause) {
    if (isTimeoutError(cause) || isConnectionError(cause)) {
      throw new PaymentUnavailableError(
        "Payment provider is temporarily unavailable",
        { cause }
      );
    }

    throw new PaymentGatewayError(
      "Payment provider request failed",
      { cause }
    );
  }
}
~~~

In this example, decline is an expected integration outcome; timeout/connection are operational failures. `isTimeoutError`, `isConnectionError`, and `provider` are assumed adapter dependencies to be implemented per real SDK. Do not classify every exception as unavailable; configuration errors or programming bugs are not transient merely because they originate inside an adapter.

## 10. Using one error boundary to map and log once

Controllers can pass commands to use cases and convert results to HTTP responses. Unhandled errors flow to a unified boundary:

~~~ts
type HttpResponse = Readonly<{
  status: number;
  body: Readonly<Record<string, unknown>>;
}>;

function mapPaymentError(error: unknown): HttpResponse {
  if (error instanceof PaymentUnavailableError) {
    return {
      status: 503,
      body: {
        code: "PAYMENT_UNAVAILABLE",
        message: "Dịch vụ thanh toán tạm thời không khả dụng",
      },
    };
  }

  if (error instanceof PaymentGatewayError) {
    return {
      status: 502,
      body: {
        code: "PAYMENT_PROVIDER_ERROR",
        message: "Không thể xử lý yêu cầu thanh toán",
      },
    };
  }

  return {
    status: 500,
    body: {
      code: "INTERNAL_ERROR",
      message: "Đã xảy ra lỗi hệ thống",
    },
  };
}
~~~

An HTTP framework can use global middleware/filters instead of calling this function in every controller. The goal is **one place responsible for mapping unhandled errors**, not forcing every controller to duplicate the same `switch`.

### Logging at the boundary with full context

~~~ts
async function handleCheckoutRequest(
  command: ConfirmOrderCommand,
  requestId: string
): Promise<HttpResponse> {
  try {
    const result = await confirmOrderUseCase.execute(command);

    if (result.kind === "declined") {
      return {
        status: 402,
        body: { code: "PAYMENT_DECLINED" },
      };
    }

    return {
      status: 200,
      body: { orderId: result.orderId, status: "confirmed" },
    };
  } catch (error) {
    logger.error({
      error,
      requestId,
      orderId: command.orderId,
      operation: "checkout",
    }, "Checkout request failed");

    return mapPaymentError(error);
  }
}
~~~

This is a simplified example; commands, use cases, loggers, and result types are defined in the application layer. The boundary logs once with request context and maps the error. Do not re-log the same error in child controllers, use cases, and adapters unless there is a distinct recovery action.

### Log-and-rethrow can create noise

~~~ts
async function repositoryCall() {
  try {
    return await database.query();
  } catch (error) {
    logger.error({ error }, "Database failed");
    throw error;
  }
}

async function applicationCall() {
  try {
    return await repositoryCall();
  } catch (error) {
    logger.error({ error }, "Application failed");
    throw error;
  }
}
~~~

When both log the same exception without adding recovery action or needed details, one error creates multiple log entries. Pick the boundary responsible for logging; lower layers can emit separate telemetry for **distinct events** (e.g., a retry attempt) without repeating the same stack trace as a new error.

## 11. Do not catch too broadly if errors cannot be distinguished

Catching everything and handling it identically:

~~~ts
try {
  await charge();
} catch {
  await retry();
}
~~~

This is dangerous because the error could be a transient timeout, a declined payment, an invalid request, bad credentials, a programming bug, or a database write that committed before the response was lost.

Only some error kinds are retryable. Retrying declined payments generates useless traffic; retrying config errors accomplishes nothing; retrying after a timeout without idempotency can double-charge customers.

### Classifying before retrying

~~~ts
type RetryDecision =
  | { kind: "retry"; delayMs: number }
  | { kind: "do_not_retry"; reason: string }
  | { kind: "reconcile"; reason: string };

function decidePaymentRecovery(error: unknown): RetryDecision {
  if (error instanceof PaymentUnavailableError) {
    return {
      kind: "reconcile",
      reason: "Provider outcome may be unknown",
    };
  }

  if (error instanceof PaymentGatewayError) {
    return {
      kind: "do_not_retry",
      reason: "Provider error needs investigation",
    };
  }

  return {
    kind: "do_not_retry",
    reason: "Unclassified error requires investigation",
  };
}
~~~

This is an illustrative policy. In real systems, timeouts may require **reconciling transaction status before re-sending**, rather than blindly retrying right away. Retry rules must account for provider contracts, idempotency keys, retry budgets, backoff, jitter, and deadlines.

## 12. Async errors: do not let Promises fall out of control flow

A `catch` block cannot intercept a rejection if the Promise is neither awaited nor returned within the `try` scope:

~~~ts
async function unsafeHandler() {
  try {
    paymentService.charge("ORD-01");
    return { accepted: true };
  } catch (error) {
    // Will not catch rejections occurring later
    // because the Promise was neither awaited nor returned.
    return { accepted: false };
  }
}
~~~

Fix it by keeping the Promise inside control flow:

~~~ts
async function safeHandler() {
  await paymentService.charge("ORD-01");
  return { accepted: true };
}
~~~

If the handler does not handle the error, remove `try/catch` altogether and return the Promise. What matters is that the caller or framework has a boundary handling rejections.

### `Promise.all` and `Promise.allSettled`

- `Promise.all` rejects as soon as the first rejected promise is observed; remaining tasks are not automatically cancelled.
- `Promise.allSettled` returns the individual outcome of each task; suitable when collecting both independent successes and failures.
- Do not use `allSettled` to mask errors that must fail the use case.
- If a secondary task must not break the main workflow, express the policy explicitly: retry, outbox, best-effort, or pending state.

~~~ts
const outcomes = await Promise.allSettled([
  sendEmail(),
  updateSearchIndex(),
]);

for (const outcome of outcomes) {
  if (outcome.status === "rejected") {
    // Record the failed secondary task per workflow contract.
  }
}
~~~

Do not ignore rejections in that loop just because `allSettled` was used; every failure still needs explicit handling.

## 13. Cleanup and `finally` must not mask the original error

`finally` is appropriate for releasing resources like locks, streams, or connections. However, cleanup itself can fail:

~~~ts
let primaryError: unknown;

try {
  await performWork();
} catch (error) {
  primaryError = error;
  throw error;
} finally {
  await releaseResource();
}
~~~

If `releaseResource()` throws, it can mask the exception from `performWork()`. When cleanup can fail, decide priorities explicitly and preserve both errors. You can use `AggregateError` or record the cleanup failure separately per the resource's contract.

~~~ts
async function performWithCleanup(): Promise<void> {
  let primaryError: unknown;

  try {
    await performWork();
  } catch (error) {
    primaryError = error;
  }

  try {
    await releaseResource();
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
}
~~~

This example illustrates preserving both errors, not the only pattern. For transactions, locks, or streams, use suitable resource management APIs and define whether cleanup can be retried.

## 14. After refactoring: adapters translate errors, use cases own workflows

### 14.1. Application error contract

~~~ts
// ChargeResult and PaymentPort were defined in section 9.
~~~

Those types belong to the application/integration contract. The domain does not need to know the concrete provider SDK; the adapter converts SDK exceptions into types understood by the application boundary.

### 14.2. Adapter translates only errors at its boundary

~~~ts
class ProviderPaymentAdapter implements PaymentPort {
  constructor(private readonly provider: PaymentProviderClient) {}

  async charge(
    orderId: string,
    amountVnd: number,
    idempotencyKey: string
  ): Promise<ChargeResult> {
    try {
      const response = await this.provider.charge({
        orderId,
        amountVnd,
        idempotencyKey,
      });

      if (response.status === "declined") {
        return {
          kind: "declined",
          reasonCode: response.reasonCode,
        };
      }

      return {
        kind: "charged",
        providerReference: response.reference,
      };
    } catch (cause) {
      if (isTimeoutError(cause) || isConnectionError(cause)) {
        throw new PaymentUnavailableError(
          "Payment provider is temporarily unavailable",
          { cause }
        );
      }

      throw new PaymentGatewayError(
        "Payment provider operation failed",
        { cause }
      );
    }
  }
}
~~~

The adapter does not log-and-rethrow on every call. It translates SDK errors into a stable contract and preserves `cause`. When the SDK signals an expected condition like decline, the adapter returns a typed result instead of throwing a generic exception.

### 14.3. Use case does not re-catch errors it cannot handle

~~~ts
type ConfirmOrderCommand = Readonly<{
  orderId: string;
  amountVnd: number;
  idempotencyKey: string;
}>;

type ConfirmOrderResult =
  | { kind: "confirmed"; orderId: string; providerReference: string }
  | { kind: "declined"; orderId: string; reasonCode: string };

interface OrderPaymentRepository {
  markPaid(orderId: string, providerReference: string): Promise<void>;
  markPaymentDeclined(orderId: string, reasonCode: string): Promise<void>;
}

async function confirmOrder(
  command: ConfirmOrderCommand,
  payments: PaymentPort,
  orders: OrderPaymentRepository
): Promise<ConfirmOrderResult> {
  const charge = await payments.charge(
    command.orderId,
    command.amountVnd,
    command.idempotencyKey
  );

  if (charge.kind === "declined") {
    await orders.markPaymentDeclined(
      command.orderId,
      charge.reasonCode
    );
    return {
      kind: "declined",
      orderId: command.orderId,
      reasonCode: charge.reasonCode,
    };
  }

  await orders.markPaid(
    command.orderId,
    charge.providerReference
  );

  return {
    kind: "confirmed",
    orderId: command.orderId,
    providerReference: charge.providerReference,
  };
}
~~~

The use case handles the business outcome of a decline. Infrastructure failures from `PaymentPort` propagate to the boundary. There is no `catch` turning every error into `"Payment failed"`.

**Important limitation:** if the provider charged successfully yet `markPaid` fails, the caller cannot simply send a new charge. Idempotency keys and reconciliation must guarantee that the same attempt never creates duplicate transactions. This is a workflow/consistency problem that cannot be solved merely by writing cleaner `catch` blocks.

## 15. Error boundaries for HTTP and workers can differ

The same `PaymentUnavailableError` may require different reactions at two boundaries:

| Boundary | Potentially appropriate reaction |
| --- | --- |
| HTTP request | Return `503` with a stable error code, request ID, and retry hint if permitted by contract. |
| Worker | Do not ack success; apply retry policy, backoff, or dead-letter when retry budget is exhausted. |
| Webhook | Return acknowledgement per provider contract; if not durably processed, do not pretend completion. |
| Scheduled reconciliation | Mark the reconciliation attempt failed and schedule according to operational policy. |

Do not build a shared catch helper that forces every boundary to return HTTP 500 or retry identically. You can share **error taxonomy and context**, while the reaction belongs to the boundary owning the lifecycle.

### One error mapper does not replace boundary-specific policy

The HTTP mapper turns error types into responses. The worker classifier decides retries. Both can share `PaymentUnavailableError` without sharing the same action. If a helper accumulates booleans like `handleError(error, true, false, "worker")`, that is a sign the API is becoming ambiguous again.

## 16. Testing: cause, mapping, propagation, and no swallowing

### 16.1. Testing preserved cause

~~~ts
import { expect, it } from "vitest";

it("payment adapter error preserves original cause", async () => {
  const original = new ProviderTimeoutError("socket timed out");
  const adapter = new ProviderPaymentAdapter({
    async charge() {
      throw original;
    },
  });

  await expect(adapter.charge(
    "ORD-01",
    100_000,
    "attempt-01"
  )).rejects.toMatchObject({
    name: "PaymentUnavailableError",
    cause: original,
  });
});
~~~

This is an illustrative test; real adapter constructors may receive the provider client via dependency injection. What must be guarded is that error wrappers do not erase `cause`.

### 16.2. Testing errors are not converted into fake success

~~~ts
it("repository failure propagates instead of returning success", async () => {
  const failure = new Error("database unavailable");
  const repository = {
    async markPaid() {
      throw failure;
    },
    async markPaymentDeclined() {},
  };

  const payments: PaymentPort = {
    async charge() {
      return {
        kind: "charged",
        providerReference: "PAY-01",
      };
    },
  };

  await expect(confirmOrder({
    orderId: "ORD-02",
    amountVnd: 200_000,
    idempotencyKey: "attempt-02",
  }, payments, repository)).rejects.toBe(failure);
});
~~~

The test proves the use case does not swallow persistence errors. It also exposes the scenario where the provider charged yet persisting status failed; integration workflows must provide reconciliation/idempotency.

### 16.3. Testing decline as an outcome, not an infrastructure failure

~~~ts
it("payment decline returns a typed business result", async () => {
  const marked: string[] = [];
  const result = await confirmOrder({
    orderId: "ORD-03",
    amountVnd: 150_000,
    idempotencyKey: "attempt-03",
  }, {
    async charge() {
      return { kind: "declined", reasonCode: "insufficient_funds" };
    },
  }, {
    async markPaid() {},
    async markPaymentDeclined(orderId, reasonCode) {
      marked.push(orderId + ":" + reasonCode);
    },
  });

  expect(result).toEqual({
    kind: "declined",
    orderId: "ORD-03",
    reasonCode: "insufficient_funds",
  });
  expect(marked).toEqual(["ORD-03:insufficient_funds"]);
});
~~~

This test prevents using a generic exception for a defined outcome. Depending on the contract, decline might not persist order status immediately—for example, choosing to persist a payment attempt record for auditing.

### 16.4. Testing boundary mapping

Verify `PaymentUnavailableError` maps to `503`, unclassified errors map to `500`, and business result declines map per the published API contract. Do not let individual controllers duplicate mapping switches.

### 16.5. Testing single logging

Use a logger spy at the boundary and verify that an unhandled error emits a single entry with request ID/order ID/operation. If an adapter only translates errors, it should not log the same stack trace again. Do not assert logs against full dynamic provider messages; assert stable structured fields.

## 17. Searching for signs in the codebase and commit history

Starting search points:

~~~bash
# Catch blocks and places ignoring errors.
rg -n 'catch\s*\(' path/to/src
rg -n 'catch\s*\{\s*\}' path/to/src

# Throwing new errors that may drop cause.
rg -n 'throw new Error|throw Error' path/to/src

# Log-and-rethrow, or logging across multiple boundaries.
rg -n 'logger\.(error|warn)|console\.(error|warn)' path/to/src

# Promise rejections that may be dropped.
rg -n '\.catch\(|void .*async|Promise\.all' path/to/src
~~~

Patterns are only a starting point. Regex does not understand full control flow; empty catches may have comments or valid fallbacks, and `throw new Error` may be used properly when passing `cause`.

### Investigating co-change

~~~bash
git log --oneline --stat -- path/to/payment
git log -G'catch|Payment failed|throw new Error' -p -- path/to/payment
git show --name-only --format=fuller <commit-id>
~~~

Check whether one error type is being patched across multiple controllers/workers, whether bug fixes frequently add `catch` blocks across callers, and whether follow-up commits exist just to preserve lost error codes or causes. Co-change is a signal; read the diff rationale to distinguish duplication from legitimate contract changes.

### Evidence to record

| Evidence | Question |
| --- | --- |
| Similar catch blocks | Do they share the same responsibility, or does each boundary have a distinct lifecycle? |
| Empty/no-op catch | Is there a defined fallback, or are errors being swallowed? |
| `throw new Error(message)` | Are `cause` and the original error type preserved? |
| Repeated logs | Is the same exception logged multiple times? |
| Call sites | Do callers need to know provider/DB details? |
| Retry paths | Are transient classification, idempotency, and retry budgets defined? |
| Bug history | Have incidents occurred due to lost context or fake success? |

## 18. Common design mistakes during refactoring

**Creating a global `ErrorHandler` with every branch.** A class knowing HTTP, queues, payments, DB, email, and retries can turn into a God Service. Share error taxonomy or per-boundary mappers instead of centralizing every action.

**Catching every error at every layer.** More catches do not mean safer code. If you do not recover, add context, or clean up, let the error propagate.

**Logging then throwing a new error without `cause`.** This generates a log entry while destroying evidence. When crossing abstractions, preserve `cause` and necessary metadata.

**Logging the same error in adapter, use case, and controller.** One incident creates multiple alerts and obscures the source. Pick the final logging boundary; lower layers emit telemetry only for distinct events when justified.

**Returning success when catching an error.** Use fallbacks only when permitted by contract and callers know data may be missing or stale.

**Retrying every exception.** Declines, validation, configuration, and programming errors do not become transient. Timeouts may require reconciliation before retrying.

**Branching on error messages for classification.** Matching `"timeout"` or `"failed"` strings breaks easily when an SDK changes wording. Use error classes/codes or contracted classifiers.

**Wrapping errors through too many layers.** Every layer renaming the error without adding details produces useless wrapper chains. Wrap only when crossing boundaries or adding real context.

**Putting sensitive data in `cause`/logs.** Error objects can carry raw requests/responses. Apply redaction and structured logging.

**Swallowing cleanup errors.** `finally` can mask the primary error; preserve both primary and cleanup failures per contract.

**Turning expected outcomes into exceptions.** Payment declines or invalid order states can be typed results; throwing exceptions for every branch obscures flow.

**Using one error mapper for every lifecycle.** HTTP needs responses; workers need retry/ack; webhooks need provider acknowledgements. Share taxonomy, not forced identical reactions.

## 19. Incremental refactoring workflow

1. **Inventory catch sites** by operation and boundary: controller, worker, webhook, adapter, repository.
2. **Group by responsibility**: translate, recover, clean up, map response, log, or ignore.
3. **Flag catches with no action**: delete if merely swallowing; if an intentional fallback, document the contract.
4. **Find errors losing `cause`**: do new wrappers preserve original error, stack, and code?
5. **Define a small error taxonomy**: business results, integration errors, persistence errors, and unexpected errors.
6. **Translate SDK errors at adapters**: preserve `cause`, attach adapter-owned context, keep SDK types out of application code.
7. **Keep policy in domain/application**: return expected outcomes as result types where appropriate.
8. **Move mapping/logging to boundaries**: HTTP mappers and worker classifiers can differ.
9. **Audit async flows**: every Promise is awaited/returned or handled explicitly.
10. **Audit retry/cleanup**: idempotency, compensation, deadlines, resource release, and dual failures.
11. **Write tests for cause, mapping, propagation, fallback, and side effects**.
12. **Review diffs and history**: are duplicate catches gone without introducing a new `ErrorHandler`/God Service?

## 20. Exercise: handling invoice-sending errors

A system has two paths for sending invoices:
- An API requesting an invoice resend.
- A worker sending pending invoices.

Current code:

~~~ts
async function resendInvoice(invoiceId: string): Promise<void> {
  try {
    await emailProvider.send(invoiceId);
  } catch (error) {
    logger.error("Cannot send invoice", error);
    throw new Error("Invoice failed");
  }
}

async function invoiceWorker(invoiceId: string): Promise<void> {
  try {
    await emailProvider.send(invoiceId);
  } catch {
    // Do not want the worker to crash.
  }
}
~~~

Assumptions:
- The email provider can time out or reject requests due to an invalid address.
- The worker must retry transient errors up to a limit; permanent errors transition to a state requiring intervention.
- The API must not report success if the email has not been accepted by the provider.
- Do not log email addresses or tokens.

### Questions

1. Which `catch` blocks are duplicated? Do the two boundaries share the same error-handling policy?
2. Why might the worker's empty `catch` cause the job to be acked as successful?
3. Does the `"Invoice failed"` wrapper preserve `cause`?
4. How should timeouts and invalid addresses be classified?
5. Who owns translating provider errors into the application's contract?
6. How should the API and worker react differently to the same transient error?
7. What test proves the worker does not ack a job before processing completes?
8. How can you log once with invoice ID and request/job ID without exposing the email?

### Solution hints

Create error types with `cause` in the adapter:

~~~ts
class EmailProviderUnavailableError extends Error {
  constructor(message: string, options?: ErrorOptions) {
    super(message, options);
    this.name = "EmailProviderUnavailableError";
  }
}

class InvalidRecipientError extends Error {
  constructor(message: string, options?: ErrorOptions) {
    super(message, options);
    this.name = "InvalidRecipientError";
  }
}
~~~

The adapter classifies errors per provider contract. Invalid address can be a permanent outcome; timeout is transient but may require checking provider status if the API does not guarantee idempotency. The adapter does not swallow errors or log the same exception on every call.

The worker uses a classifier:

~~~ts
type JobFailureAction =
  | { kind: "retry"; delayMs: number }
  | { kind: "dead_letter"; reason: string };

function classifyInvoiceFailure(error: unknown): JobFailureAction {
  if (error instanceof EmailProviderUnavailableError) {
    return { kind: "retry", delayMs: 30_000 };
  }

  if (error instanceof InvalidRecipientError) {
    return { kind: "dead_letter", reason: "invalid_recipient" };
  }

  return { kind: "dead_letter", reason: "unclassified_failure" };
}
~~~

This is only a policy example. A real worker must check retry count, deadline, idempotency, lease, and job state before acking/retrying. The API boundary can return `503` for transient errors and an appropriate error code for invalid recipients; the worker does not return HTTP responses, updating the job lifecycle instead.

## 21. Checklist: are exceptions handled with proper context?

1. **Does each `catch` have a concrete reason?** Can this layer recover, translate, clean up, or map outcomes?
2. **Are there empty catches or success returns after errors?** Is the fallback permitted by contract?
3. **Are errors converted into generic messages?** Are original `cause`, stack, and error codes preserved?
4. **Do SDK errors leak past the application boundary?** Does the adapter translate them into a stable error contract?
5. **Are expected business outcomes thrown as exceptions?** Would a typed result be clearer?
6. **Is the same error logged multiple times?** Which boundary owns final logging?
7. **Do logs carry operation/resource/correlation context?** Do they avoid PII, tokens, and secrets?
8. **Do retries distinguish transient/permanent/unknown?** Are idempotency, backoff, budget, and reconciliation covered?
9. **Are async Promises awaited/returned or explicitly handled?** Could rejections be dropped?
10. **Can cleanup mask the primary error?** Are both primary and cleanup failures preserved?
11. **Do HTTP, workers, and webhooks have distinct boundary policies?** Is every lifecycle forced through one catch helper?
12. **Do tests verify cause, mapping, propagation, and side effects?** Are error paths tested alongside happy paths?
13. **Does bug history show missed errors or lost context?** Have patches edited identical catches in multiple places?
14. **Did refactoring create a new `ErrorHandler`/God Service?** Is the error taxonomy small, owned, and placed at the right boundaries?
15. **Do callers know whether the result truly completed?** Accepted does not mean delivered; timeout does not guarantee failure.

**Conclusion:** Good exception handling is not about catching as many errors as possible. Let each boundary do its own job: adapters translate infrastructure errors and preserve `cause`; domain/application represents business outcomes; use cases coordinate recovery per contract; HTTP/worker boundaries map, retry, or log according to their own lifecycle. Eliminate duplicated catches that do the same thing, do not swallow errors, and do not throw wrappers that strip context. Verify with tests for cause, propagation, retries, cleanup, and side effects. The goal is **errors that are traceable, handled in the right place, and never falsely reported as success**.
