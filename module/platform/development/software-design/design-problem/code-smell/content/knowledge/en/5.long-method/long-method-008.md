# Verifying Execution Order, Side Effects, and Exception Handling After Extraction

> **Chapter:** Long Method  
> **Module:** `SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL` — learn to identify Long Method and related code smells, verify with context, tests, and metrics, and choose appropriate refactorings.

**Extract Method / Extract Function** is a common technique for clarifying a **Long Method**: naming meaningful steps and moving details into smaller functions. Yet a function can still return the same final result on the happy path while **changing persistence order, sending notifications too early, or swallowing exceptions** on failure paths. When that happens, refactoring has altered observable behavior even if the code looks cleaner.

This lesson focuses on **post-extraction verification**: step ordering, side effects, `try/catch/finally` scope, exception paths, async flows, and partial-failure cases. The TypeScript examples use an **illustrative** order confirmation workflow, not a complete production payment transaction pattern.

After this lesson, you will be able to:

- Define what "preserving behavior" includes beyond return values.
- Write expected event traces for both success and failure paths.
- Break down a Long Method while preserving `await` placement, error-catching scope, side effects, and call counts.
- Build characterization tests with fake dependencies to compare behavior before and after.
- Distinguish refactoring bugs from pre-existing design or business bugs so they can be fixed separately.

## 1. What Behaviors Must Refactoring Preserve?

Refactoring changes internal structure while preserving **observable behavior under the current contract**. For pure functions, starting with inputs and outputs is usually straightforward. For methods orchestrating multiple systems, you must also inspect **side-effect traces** and **error-handling rules**.

| Aspect | Verification Question | Example |
| --- | --- | --- |
| **Return value** | Do the same inputs yield the same value and type? | Amount, status, transaction ID |
| **Execution order** | Do steps execute in the same required sequence? | Must validate order before reserving stock |
| **Side effects** | Do state reads/writes, emails, events, and API calls occur as before? | Do not send confirmation email before recording paid status |
| **Execution count** | Does each operation run the exact same number of times? | Do not capture payment twice |
| **Exceptions / errors** | Which errors are thrown/returned; are any turned into default values? | Gateway errors still propagate to caller |
| **Compensation / cleanup scope** | When an error occurs, do rollback, release, logging, or cleanup run as before? | Release inventory if payment processing fails |
| **Timing and async** | Does the function wait for one operation to finish before the next? | `await markPaid()` before sending receipt |
| **Inputs and state** | Are the same snapshot read, same object mutated, and same transaction lifetime kept? | Price finalized at the right point |

Useful verification observes **the execution path** rather than checking only the final return value. For example, two implementations can both return `void`, yet one sends an email before the database write succeeds: a test checking only return values would miss the bug.

### From "Order in Code" to "Meaningful Order"

Not every line must stay in the exact same position. Moving a pure calculation that does not depend on changing state into a separate function is usually safe. However, if the calculation **reads a clock, global variable, mutable config, database, or an object currently being mutated**, calculation timing can be part of behavior. Meaningful ordering must be grounded in data dependencies and contracts, not mere visual line order.

## 2. Identifying Risky Zones Inside a Long Method

Before applying Extract Function, mark the kinds of operations inside the function:

| Operation Type | Example | Risk When Moving |
| --- | --- | --- |
| **Validation checks** | `validateOrder(order)` | Moving below I/O causes side effects on invalid orders |
| **Pure calculation** | `calculateSubtotal(lines)` | Wrong values if passed stale snapshot or formula changes |
| **External state reads** | `loadRate()`, `Date.now()` | Read timing, read count, or consistency changes |
| **State writes** | `db.update()`, `inventory.reserve()` | Commit order changes and risk of partial updates |
| **External interactions** | Capture payment, call API, send email | Duplicate or premature calls cause hard-to-reverse effects |
| **Exceptions** | `throw`, `catch`, `finally`, retry | Catching scope and errors exposed to callers change |
| **Asynchrony** | `await`, `Promise.all`, callbacks | Alters before–after relationships or runs work in parallel |

A flow diagram annotated with "read," "write," "can throw," and "must await" is usually worth more than counting lines. If multiple independent regions have clear names, the Long Method may be a good Extract Function candidate; if regions jointly maintain a critical invariant, extraction must preserve that invariant's boundary.

## 3. End-to-End Example: Confirming an Order Before Extraction

Assume the system executes these steps: validate request, reserve inventory, capture payment, mark order paid, send receipt. When capture or status persistence fails, the current code tries to **release reserved stock**; if sending the notification fails, it does not release stock. This is the **observed contract of the example**, not a claim that this payment workflow is sufficiently safe for production.

```ts
type Order = {
  id: string;
  amountCents: number;
};

type Dependencies = {
  stock: {
    reserve(orderId: string): Promise<void>;
    release(orderId: string): Promise<void>;
  };
  payment: {
    capture(
      orderId: string,
      amountCents: number
    ): Promise<{ transactionId: string }>;
  };
  orders: {
    markPaid(orderId: string, transactionId: string): Promise<void>;
  };
  notifications: {
    sendReceipt(orderId: string): Promise<void>;
  };
};

function validateOrder(order: Order): void {
  if (!order.id || !Number.isInteger(order.amountCents)
      || order.amountCents <= 0) {
    throw new Error("Invalid order");
  }
}

async function confirmOrder(
  order: Order,
  deps: Dependencies
): Promise<void> {
  validateOrder(order);
  await deps.stock.reserve(order.id);

  try {
    const payment = await deps.payment.capture(
      order.id,
      order.amountCents
    );
    await deps.orders.markPaid(order.id, payment.transactionId);
  } catch (error) {
    await deps.stock.release(order.id);
    throw error;
  }

  await deps.notifications.sendReceipt(order.id);
}
```

The snippet is compact for illustration, yet shows the exact risks of a real Long Method: **dependency chains, I/O calls, error-catching regions, and post-processing steps**. In longer versions, these segments may also interleave branches and calculations.

### Establishing a "Trace Contract" Before Editing

Define symbols:

- `V`: validate order; `R`: reserve stock; `C`: capture payment.
- `P`: mark order paid; `U`: release stock; `N`: send notification.
- "Returned error" means the Promise rejects with the corresponding exception.

| Scenario | Expected Trace | Outcome and Notes |
| --- | --- | --- |
| All succeed | `V → R → C → P → N` | Completes without error |
| Invalid order | `V` | Throws `Invalid order`, no I/O called |
| `reserve` fails | `V → R` | Reserve error reaches caller; `U` is not called because reserve is outside `try` |
| `capture` fails | `V → R → C → U` | If release succeeds, rethrows capture error; no `markPaid`, no email |
| `markPaid` fails | `V → R → C → P → U` | If release succeeds, rethrows markPaid error; no email |
| `sendReceipt` fails | `V → R → C → P → N` | Notification error reaches caller; no release because `N` is outside `try` |
| Release also fails | `V → R → C/P → U` | Release error replaces original error under the current `catch` structure |

**Point to state clearly:** if capture succeeded yet `markPaid` failed, releasing inventory **does not automatically refund the payment**. This may be a gap in the current payment workflow; a separate business/design change is needed for partial transactions, idempotency, and reconciliation. Do not silently add refund/retry inside a refactoring evaluated as "behavior-preserving."

### The `try/catch` Region Is Part of the Contract

In the example, `R` sits **before** `try`, `C` and `P` sit **inside**, and `N` sits **after**. Merely moving `N` into `try` causes a notification error to trigger `U`; moving `P` outside skips releasing stock when persistence fails. Helper names cannot substitute for understanding error-handling boundaries.

## 4. Controlled Extraction: Preserving Order and Error Scope

A suitable extraction places the capture and status-recording block into a named function while **keeping `await` and `try/catch` in the orchestrating function**:

```ts
async function captureAndMarkPaid(
  order: Order,
  deps: Dependencies
): Promise<void> {
  const payment = await deps.payment.capture(
    order.id,
    order.amountCents
  );
  await deps.orders.markPaid(order.id, payment.transactionId);
}

async function confirmOrder(
  order: Order,
  deps: Dependencies
): Promise<void> {
  validateOrder(order);
  await deps.stock.reserve(order.id);

  try {
    await captureAndMarkPaid(order, deps);
  } catch (error) {
    await deps.stock.release(order.id);
    throw error;
  }

  await deps.notifications.sendReceipt(order.id);
}
```

Compared to the original version:

1. `validateOrder` still runs before any I/O.
2. `reserve` is still awaited before starting capture.
3. `captureAndMarkPaid` executes `capture` then `markPaid` **sequentially**; the caller still **awaits** its Promise inside the same `try`.
4. Exceptions from `capture` or `markPaid` still enter the same `catch`, releasing stock and rethrowing.
5. Notification still runs only after both steps in `try` finish, outside the compensation block.

Having `captureAndMarkPaid` accurately describe both operations speeds up reading, yet **proof of behavioral equivalence** comes from order analysis and the tests in the next section.

### When Should You Extract Further?

If payment and order persistence have independent policies, you can extract deeper into collaborators with clear contracts. However, you must then also verify `transactionId` passing, commit/rollback points, retry policies, timeouts, and transaction boundaries. A sub-function containing a single pass-through line does not automatically improve design.

## 5. Subtle Refactoring Bugs Even When the "Happy Path" Passes

### 5.1. Forgetting `await`: Sending Notification Before Confirmation Finishes

```ts
try {
  captureAndMarkPaid(order, deps); // Wrong: Promise is not awaited
} catch (error) {
  await deps.stock.release(order.id);
  throw error;
}
await deps.notifications.sendReceipt(order.id);
```

`captureAndMarkPaid` is `async`: inner errors reject the Promise; the enclosing `try/catch` will not catch the rejection unless the Promise is `await`ed or returned at an appropriate boundary. Notification can run before persistence finishes. Putting `void` in front only acknowledges not waiting; it does not fix broken ordering.

### 5.2. Parallelizing Steps That Have Dependencies

```ts
// Wrong: no guarantee stock reservation finishes before capture.
await Promise.all([
  deps.stock.reserve(order.id),
  deps.payment.capture(order.id, order.amountCents)
]);
```

`Promise.all` starts both calls at the same time, and one Promise rejecting **does not automatically cancel** the other in-flight operation. If charging depends on reservation succeeding, the two steps are not independent. Switch to parallel execution only when business rules allow it and partial-failure handling is designed.

Likewise, turning a `for...of` loop with `await` into `items.map(async ...)` without awaiting all promises can let the function finish before child tasks; using `Promise.all` alters order and concurrency, affecting locks, rate limits, and side effects.

### 5.3. Accidentally Widening or Narrowing the Catch Scope

```ts
try {
  await captureAndMarkPaid(order, deps);
  await deps.notifications.sendReceipt(order.id);
} catch (error) {
  await deps.stock.release(order.id);
  throw error;
}
```

Here, a notification failure causes the system to release stock even though the order was already marked paid. That is **different behavior**, even if users do not notice on the success path. Conversely, wrapping only `capture` in `try` stops `markPaid` failures from triggering the prior release branch.

### 5.4. Swallowing Errors or Changing the Error Callers Receive

```ts
try {
  await captureAndMarkPaid(order, deps);
} catch (error) {
  await deps.stock.release(order.id);
  return; // Wrong if callers previously required an error to be raised.
}
```

Returning resolves the Promise successfully even though the order was not confirmed. Replacing `throw error` with `throw new Error("Failed")` can strip error types, codes, and data callers depend on. If intentionally normalizing errors, give it its own contract, tests, and change scope.

### 5.5. `finally` and Cleanup Errors

```ts
try {
  await doWork();
} finally {
  await cleanup();
}
```

`finally` runs whenever exiting `try`, including on `throw` or `return`; yet if `cleanup()` throws, the cleanup error can **replace** the error from `doWork()`. A `return` inside `finally` can also mask a prior error or return value. When moving cleanup between `catch` and `finally`, ask: must cleanup run on the success path too? Which error must reach the caller? Does the order of logging and resource release change?

### 5.6. Shifting Computation Timing or State Read Count

```ts
// If loadRate() reads external config, the two forms can behave differently:
const rate = await loadRate();
await deps.stock.reserve(order.id);
const amount = applyRate(order, rate);

// Extracted while accidentally swapping order:
await deps.stock.reserve(order.id);
const amount = applyRate(order, await loadRate());
```

If the rate changes between those two points, the amount can differ. Calls to `Date.now()`, random generators, ID generation, DB reads, metrics counters, or side-effecting getters cannot be moved arbitrarily either. When extracting, pass the **snapshot to preserve** into the helper and verify when that snapshot was captured previously.

### 5.7. Moving Side Effects into a Function That Looks Pure

A function named `calculateTotal` that writes to a database or emits events can tempt callers into calling it speculatively for a value, creating duplicate side effects. Distinguish `calculate...` (computation), `load...` (reading), and `reserve...`/`capture...` (state mutation). Naming by intent helps readers spot risky points, yet **renaming does not remove side effects**.

## 6. Verifying with Characterization Tests and Event Traces

**Characterization tests** record existing behavior to support refactoring, even when that behavior is not yet ideal design. Before treating it as "truth," ask the business owner if there are known bugs. If so, separate bug fixes from structural changes.

To observe execution order, create fake dependencies that record operation names instead of calling real systems:

```ts
type Step = "reserve" | "capture" | "markPaid" | "release" | "notify";

function fakeDependencies(
  events: string[],
  failAt?: Step
): Dependencies {
  const record = (step: Step): void => {
    events.push(step);
    if (step === failAt) {
      throw new Error(`${step} failed`);
    }
  };

  return {
    stock: {
      async reserve() { record("reserve"); },
      async release() { record("release"); }
    },
    payment: {
      async capture() {
        record("capture");
        return { transactionId: "TX-1" };
      }
    },
    orders: {
      async markPaid() { record("markPaid"); }
    },
    notifications: {
      async sendReceipt() { record("notify"); }
    }
  };
}
```

The tests below illustrate using **Vitest**. `Order`, `Dependencies`, `confirmOrder`, and `fakeDependencies` are defined in the preceding snippets, or imported in a real project.

```ts
import { describe, expect, it } from "vitest";

const validOrder: Order = { id: "O-1", amountCents: 1500 };

describe("confirmOrder: observable trace", () => {
  it("preserves exact order on success path", async () => {
    const events: string[] = [];
    await confirmOrder(validOrder, fakeDependencies(events));
    expect(events).toEqual(["reserve", "capture", "markPaid", "notify"]);
  });

  it("capture fails: releases then propagates error to caller", async () => {
    const events: string[] = [];
    await expect(
      confirmOrder(validOrder, fakeDependencies(events, "capture"))
    ).rejects.toThrow("capture failed");
    expect(events).toEqual(["reserve", "capture", "release"]);
  });

  it("markPaid fails: still releases, does not send notification", async () => {
    const events: string[] = [];
    await expect(
      confirmOrder(validOrder, fakeDependencies(events, "markPaid"))
    ).rejects.toThrow("markPaid failed");
    expect(events).toEqual(["reserve", "capture", "markPaid", "release"]);
  });

  it("notification fails: does not release because outside try", async () => {
    const events: string[] = [];
    await expect(
      confirmOrder(validOrder, fakeDependencies(events, "notify"))
    ).rejects.toThrow("notify failed");
    expect(events).toEqual(["reserve", "capture", "markPaid", "notify"]);
  });

  it("reserve fails: does not call capture or release", async () => {
    const events: string[] = [];
    await expect(
      confirmOrder(validOrder, fakeDependencies(events, "reserve"))
    ).rejects.toThrow("reserve failed");
    expect(events).toEqual(["reserve"]);
  });

  it("invalid order: causes no side effects", async () => {
    const events: string[] = [];
    await expect(
      confirmOrder({ id: "", amountCents: 0 }, fakeDependencies(events))
    ).rejects.toThrow("Invalid order");
    expect(events).toEqual([]);
  });
});
```

**Note on testing:** fake traces catch changes in call counts, ordering, and error propagation. They do not prove real transaction correctness, idempotency, network event ordering, or how a library handles timeouts. Where those factors must be verified, add **integration/contract tests** with appropriate error injection, transactions, message brokers, or simulated gateways.

### Branches to Add Depending on Context

| Branch | What Else to Verify | Why |
| --- | --- | --- |
| Cleanup/release fails | Which error reaches caller, inventory state after failure | Avoid masking original error unintentionally |
| Retry capture | Are call count and idempotency key preserved? | Prevent duplicate charges |
| Timeout / cancellation | Which side effects already started? Is cancel/continue allowed? | Timeout does not guarantee the external action failed |
| DB transaction | Do commit/rollback cover the same scope? | Pushing logic across transaction boundaries can alter atomicity |
| Concurrent requests | Locking, update order, race conditions | Sequential unit tests miss concurrency races |
| Mutable state | Does sub-function receive the same object or a copy? | Copying/mutating can produce different results |
| Metrics / logs / audit | How many times and when must required events appear? | These can be side effects under operational contracts |

## 7. Execution and Post-Extraction Verification Workflow

```mermaid
flowchart TD
    A["Select Long Method and comprehension goal"] --> B["Label pure / read / write / async / throw"]
    B --> C["Map ordering and try-catch-transaction boundaries"]
    C --> D["Lock traces and tests for success/failure paths"]
    D --> E["Extract named blocks, preserving await and data"]
    E --> F["Run tests; compare traces, errors, and side effects"]
    F --> G{"Observable behavior equivalent?"}
    G -- "No" --> H["Adjust boundary or revert extraction step"]
    H --> E
    G -- "Yes" --> I["Review design, real integration tests, and document risks"]
```

### Step 1 — Pick a Small Scope, State the Goal

For example: "Make the capture and order-recording flow readable in a named function while keeping error handling and notification ordering unchanged." Do not use "shrink from 150 lines to 20 lines" as the sole success criterion.

### Step 2 — Mark All Behavioral Boundaries

For each step, note operation kind, inputs/outputs, `await`, mutable objects, config-read timing, possible errors, and catch regions. If using transactions, pinpoint where transactions open/commit/rollback. Pay special attention to `return`, `throw`, `break`, `continue`, `finally`, or callbacks inside long functions.

### Step 3 — Specify Key Scenarios

Write a table of **condition → side-effect order → error/return value**. Include failures at every I/O step, not only the "happy path." Create trace tests with fakes and contract/integration tests for parts requiring real-system verification.

### Step 4 — Extract Meaningful Blocks One by One

Prefer extracting blocks with clear inputs/outputs and minimal shared state. Keep `await` statements in their before–after relationships. If multiple values must come out of a block, return a result object with specific field names rather than relying on outer mutable variables. Do not use the refactor as an excuse to alter retry rules, convert calls to `Promise.all`, or change error types.

### Step 5 — Compare Both Success and Failure Paths

Run meaningful tests after each extraction step. Compare call traces, call counts, results, error types, original errors, resource states, payloads, and event ordering. If responses differ, find which boundary shifted and fix or revert that step; never make tests "green" by changing expectations without a business reason.

### Step 6 — Check the Resulting Design

Ask: do readers grasp the main flow faster? Do extracted functions have **one responsibility** and behavior-accurate names? Are many variables being passed through new layers, or were circular dependencies introduced? Splitting a Long Method into dozens of back-and-forth functions can become even harder to maintain.

## 8. Relationship to Other Code Smells

| Smell | Connection to Post-Extraction Verification | Caution Needed |
| --- | --- | --- |
| **Long Method** | Many interleaved steps make misplacing `await`/`try` easy when extracting | Extract Function protected by traces/tests |
| **Large Class** | One class holds policies, I/O, and compensation | May split responsibilities, yet must preserve invariants and transactions |
| **Feature Envy** | Extracted function reads deeply into a collaborator's data | Consider Move Method / domain policy without changing read timing |
| **Duplicate Code** | Two places copy capture or cleanup workflows | Merge only when ordering, errors, and compensation share one contract |
| **Shotgun Surgery** | Changing error rules edits multiple pipelines | Centralize policy; do not merge semantically different flows |

A Long Method with complex side effects requires refactoring guided by **context and evidence**, not merely line-count thresholds or cyclomatic complexity scores. Those metrics help locate candidates; they do not verify preserved execution order or exception paths.

## 9. Practice Exercises

### Exercise 1 — Finding an Extraction Bug

A developer changes `await captureAndMarkPaid(order, deps)` to `captureAndMarkPaid(order, deps)`, then sees a "completes without error" test stay green. State **two possible broken behaviors** and write a test that catches them.

**Hint:** Notification can be sent before `markPaid`; rejections from the helper may bypass `catch` so stock is never released. A fake with a controllable Promise holding the capture step pending makes missing `await` reliably observable.

### Exercise 2 — Exception-Handling Scope

A maintainer moves `sendReceipt` inside `try` to "group the steps." When the mail gateway errors, the program releases stock. Is this equivalent to the original? Where should it be fixed?

**Hint:** Not equivalent. Keep notification after the `catch` block handling capture/markPaid failures, or intentionally redesign compensation policy with dedicated business tests.

### Exercise 3 — Secondary Error Masking Original Error

Capture fails with `PaymentDeclined`; inside `catch`, release also fails with `InventoryUnavailable`. In the example code, which error does the caller observe? If the product requires recording both errors, what must be watched?

**Hint:** The rejection from `release` replaces the capture error. To keep both, explicitly design error aggregation, logging/audit, and caller handling; that is a contract change, not something to slip into a refactoring step.

### Exercise 4 — When Is Parallelization Safe?

A function sequentially writes an audit log and updates a summary table after successful payment. Can both calls be placed in `Promise.all` to "optimize"?

**Hint:** Only if there is no ordering dependency, concurrent execution is permitted, and partial-failure handling is designed. Check whether the audit record is required before the update or merely non-critical; `Promise.all` does not roll back already-completed operations.

### PR Review Verification Checklist Template

```text
Long Method:           confirmOrder
Extracted block:       captureAndMarkPaid
Goal:                  Name the capture -> markPaid sequence
Preserved contract:    V -> R -> C -> P -> N (on success)
Preserved exceptions:  C/P fail -> U -> throw; N fail -> throw, no U
Await boundaries:      reserve before capture, markPaid before notify
State to preserve:     orderId, amountCents, transactionId, order status
Tests written:         success, validation, reserve/capture/markPaid/notify fail
Remaining risks:       release fail, timeout, partial capture, transaction
Verification:          Compare traces/exceptions/side effects before and after
Decision:              Accept only if contract remains equivalent
```

## Key Takeaways

When breaking down a **Long Method**, protect **return values, execution order, side effects, call counts, exception paths, and transaction boundaries**. Specifically, `await` and `try/catch/finally` scopes are not formatting details: moving them can alter failure-branch behavior. Form hypotheses from code and context, lock traces with tests, perform small refactorings, and re-verify. If an unsafe business workflow is uncovered, record it and address it with an intentional change; **good refactoring makes code easier to understand without silently altering what the system does**.
