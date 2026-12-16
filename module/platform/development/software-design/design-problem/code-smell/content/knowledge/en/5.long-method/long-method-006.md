# Using Guard Clauses to Reduce Nesting When Appropriate

A long method often has multiple layers of conditions: checking whether an object exists, whether its status is valid, whether the user has permission, whether data satisfies constraints, and only then performing the main work. Each **if** layer pushes the core logic deeper inside, forcing readers to remember multiple conditions to understand why a given line runs.

A **guard clause** is a condition placed near the start of a processing scope to reject disallowed cases or cases that do not need to proceed. For functions, the common exit is an **early return**; depending on the contract, **throw**, **continue**, or **break** can be used in the appropriate scope. This technique often flattens code and brings the **main flow** closer to the left margin.

However, shallower nesting does not automatically mean more correct, easier to maintain, or fewer responsibilities. Guard clauses are a tool for suitable cases, not a mandate to replace all conditional structures. Within the **Long Method** chapter of the Code Smell module, we will use context, tests, and metrics to verify effectiveness before deciding to refactor, connecting with Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery.

## Learning Objectives

After this lesson, you will be able to:

1. Explain guard clauses and early returns, distinguishing them from peer valid branches, exceptions, and loop controls.
2. Convert a nested chain of conditions into guards while preserving **results, error precedence, and observable behavior**.
3. Handle risks involving side effects, transactions, resource cleanup, and special data values.
4. Recognize when using guard clauses is appropriate and when to keep branching, collect all errors, or separate responsibilities.
5. Verify with case matrices, boundary tests, and metrics on nesting depth, readability, and maintenance cost.

## 1. How Guard Clauses Change Control-Flow Readability

A nested conditional pattern typically places all main work inside the success branch:

~~~typescript
function normalizeEmail(email: string | null): string | null {
  if (email !== null) {
    return email.trim().toLowerCase();
  } else {
    return null;
  }
}
~~~

A guard places the missing-data case at the top:

~~~typescript
function normalizeEmail(email: string | null): string | null {
  if (email === null) {
    return null;
  }

  return email.trim().toLowerCase();
}
~~~

Both versions are equivalent over the declared input domain. In the second version, after the guard the reader knows **email is definitely not null**; the normalization step reads directly without sitting inside a conditional branch.

General pattern:

~~~text
Start
  ├── Missing required data?  → stop with appropriate result
  ├── Insufficient permission?  → stop with appropriate result
  ├── Invalid status?           → stop with appropriate result
  └── Preconditions satisfied   → execute main flow
~~~

The main value of a guard clause is **eliminating cases that should not proceed right where they are detected**, leaving the main path clear. Each guard can be viewed as a precondition that must be proven before the next step.

### How Do Guard Clauses Differ from Normal Branching?

If both branches are valid ways of handling an input, neither is necessarily a "blocked" case:

~~~typescript
function deliveryLabel(isDomestic: boolean): string {
  if (isDomestic) {
    return "Domestic delivery";
  }

  return "International delivery";
}
~~~

Here, **domestic delivery** and **international delivery** are two peer choices. The snippet is already clear; there is no need to force one case into an error or precondition.

Guard clauses are more useful when there is **one prominent main flow**, while other branches are unmet preconditions, empty cases, or inapplicable requests.

## 2. Example: Refund Evaluation with Multiple Preconditions

Suppose a system has the following refund rules:

- The payment must exist and be in **PAID** status.
- Refund evaluation time must not be before payment time and must not exceed **30 × 24 hours** after payment; the exact deadline remains valid.
- The requested amount must be a **safe integer**, greater than 0, and not exceed the remaining refundable amount.
- If multiple conditions fail simultaneously, reason codes are prioritized in the order **not found → status → time window → amount**.

These rules are set up for illustration; in a real system, compare against business policies and date/time semantics. In the example, time is represented in milliseconds and money in cents.

~~~typescript
type Payment = {
  id: string;
  status: "PAID" | "VOID";
  paidAtMs: number;
  remainingRefundableCents: number;
};

type RefundReason =
  | "NOT_FOUND"
  | "NOT_PAID"
  | "OUT_OF_WINDOW"
  | "INVALID_AMOUNT";

type RefundDecision =
  | { allowed: true }
  | { allowed: false; reason: RefundReason };

const REFUND_WINDOW_MS = 30 * 24 * 60 * 60 * 1000;
~~~

### 2.1. Before Refactor: Success Flow Deeply Nested

~~~typescript
function evaluateRefundNested(
  payment: Payment | null,
  requestedCents: number,
  nowMs: number
): RefundDecision {
  if (payment !== null) {
    if (payment.status === "PAID") {
      const elapsedMs = nowMs - payment.paidAtMs;

      if (elapsedMs >= 0 && elapsedMs <= REFUND_WINDOW_MS) {
        if (
          Number.isSafeInteger(requestedCents) &&
          requestedCents > 0 &&
          requestedCents <= payment.remainingRefundableCents
        ) {
          return { allowed: true };
        } else {
          return { allowed: false, reason: "INVALID_AMOUNT" };
        }
      } else {
        return { allowed: false, reason: "OUT_OF_WINDOW" };
      }
    } else {
      return { allowed: false, reason: "NOT_PAID" };
    }
  } else {
    return { allowed: false, reason: "NOT_FOUND" };
  }
}
~~~

This function is not necessarily wrong. Its **shape** problem is that the success path must pass four conditions and the **else** branches sit far from their matching conditions. During review, readers have to trace across multiple levels to determine the result.

This is not yet evidence requiring Extract Class or moving the method to another object. For now, we address only **nesting**.

### 2.2. After Refactor: Each Invalid Case Has Its Own Exit

~~~typescript
function evaluateRefund(
  payment: Payment | null,
  requestedCents: number,
  nowMs: number
): RefundDecision {
  if (payment === null) {
    return { allowed: false, reason: "NOT_FOUND" };
  }

  if (payment.status !== "PAID") {
    return { allowed: false, reason: "NOT_PAID" };
  }

  const elapsedMs = nowMs - payment.paidAtMs;
  if (elapsedMs < 0 || elapsedMs > REFUND_WINDOW_MS) {
    return { allowed: false, reason: "OUT_OF_WINDOW" };
  }

  if (
    !Number.isSafeInteger(requestedCents) ||
    requestedCents <= 0 ||
    requestedCents > payment.remainingRefundableCents
  ) {
    return { allowed: false, reason: "INVALID_AMOUNT" };
  }

  return { allowed: true };
}
~~~

After each blocking condition, we gain another guarantee: the payment exists; status is PAID; time window is valid; amount is valid. **The final path** does not sit inside a huge `if` block. Readers simply read top to bottom.

| Before | After | Reading Benefit |
| --- | --- | --- |
| Four layers of conditions wrapping the success path. | Guards sit at the same indentation level. | Fewer conditions to hold in memory at once. |
| Error branches scattered across multiple `else` blocks. | Each error condition sits right next to its reason code. | Easier to verify cause–effect pairs. |
| Success path hard to spot. | Success path is what remains after all guards. | Function's goal is easy to see. |
| Number of business conditions fixed. | Same number of business conditions. | Improves readability, does not necessarily reduce cyclomatic complexity. |

**Note:** the illustrative function only **evaluates conditions**. It does not call the payment gateway, mutate data, or execute a refund. In a real execution flow, the decision may need re-evaluation against fresh data with appropriate transaction and idempotency guarantees.

## 3. The Most Important Rule: Preserve Observable Behavior

Turning `if/else` into guard clauses is not just deleting **else**. Before editing, understand the return contract, check order, edge cases, and side effects.

### 3.1. Preserve Error Precedence

A payment in `VOID` status might simultaneously be past the deadline and have a negative requested amount. The original function returns **NOT_PAID** because it checks status first. Moving the amount guard to the top can make the new function return **INVALID_AMOUNT**.

Both reject the request, yet **different reason codes** can change UI messages, API contracts, or caller retry logic. If response precedence is part of the contract, changing order is a **behavior change**, no longer pure refactoring.

### 3.2. Condition Negation Must Hold for Every Valid Input

De Morgan's laws help flip expressions:

~~~text
!(A && B)  is equivalent to  !A || !B
!(A || B)  is equivalent to  !A && !B
~~~

Do not replace a full validation expression with a partial shorthand missing conditions. For example:

~~~typescript
// Check allowing execution to proceed:
Number.isSafeInteger(amount) && amount > 0 && amount <= remaining

// Corresponding negated guard:
!Number.isSafeInteger(amount) || amount <= 0 || amount > remaining
~~~

Writing only **amount <= 0 || amount > remaining** allows **NaN** to slip past the guard in JavaScript because comparisons with NaN evaluate to false. The safe-integer check in the original expression must therefore be kept.

Similarly, when booleans have side effects, watch evaluation order with **&&** and **||**. A mathematically valid logical inversion that accidentally changes function call order can alter system behavior.

### 3.3. Distinguish null, undefined, and Empty Values

~~~typescript
// Blocks only null:
if (payment === null) {
  return notFound;
}

// Blocks both null and undefined:
if (payment == null) {
  return notFound;
}
~~~

The two forms mean different things depending on the input contract. Likewise, **if (!quantity)** blocks a quantity of `0`, even though `0` might be valid in some contexts. A good guard **expresses the exact business condition**, rather than relying on type coercion for brevity.

### 3.4. Preserve the Response Mechanism

If a function returns a **RefundDecision** union, do not unilaterally convert guards into **throw new Error(...)** just because it looks shorter. Throwing exceptions differs from returning an error result: callers may handle them differently and the contract can break.

Guard clauses describe **where flows are excluded**, not a mandate to use one single error-reporting mechanism.

## 4. Situations Where Guard Clauses Usually Fit Well

| Situation | Example | Why It Usually Fits |
| --- | --- | --- |
| Required object missing. | If order not found, return NOT_FOUND. | Avoids wrapping order processing in a large `if`. |
| Insufficient permission. | If actor lacks cancel permission, return FORBIDDEN. | Stops execution before sensitive operations happen. |
| Disallowed status. | If order is not DRAFT, return CONFLICT. | Success flow applies only to valid status. |
| Input violates rule. | If amount is invalid, return INVALID_AMOUNT. | Eliminates cases that cannot be processed safely. |
| Empty list with genuinely nothing to do. | If no items, return empty list. | Avoids adding a nesting level for the whole loop. |
| Policy does not apply. | If ineligible for promotion, return unchanged. | Keeps focus on promotion logic when it applies. |

Pay attention to **"genuinely"** in the empty-list case: if the function must still write an audit entry, confirm a transaction step, or emit an event even when the list is empty, returning early before those operations will break behavior.

### 4.1. Inside Loops, Use the Right Stopping Scope

~~~typescript
for (const row of rows) {
  if (!row.approved) {
    continue; // Skip only this row.
  }

  if (row.amountCents <= 0) {
    continue;
  }

  appendApprovedRow(report, row);
}
~~~

**continue** ends the current iteration and moves to the next element. **break** exits the entire loop. **return** exits the enclosing function. Using **return** instead of **continue** can cause valid subsequent elements to go unprocessed.

For pure data pipelines, **filter** can express intent more clearly. Yet when operation order must be preserved, per-element errors reported, or multiple results accumulated, a loop with `continue` remains reasonable.

## 5. When Should You Avoid Early Stopping?

### 5.1. Multiple Valid Peer Branches

A function mapping statuses to labels can be easier to read with **switch** than with multiple guards. Example:

~~~typescript
type OrderStatus = "DRAFT" | "CONFIRMED" | "SHIPPED";

function orderStatusLabel(status: OrderStatus): string {
  switch (status) {
    case "DRAFT":
      return "Draft";
    case "CONFIRMED":
      return "Confirmed";
    case "SHIPPED":
      return "Shipped";
  }
}
~~~

The three statuses are three valid outcomes, not three errors to eliminate before a main flow. When there are many states with distinct behaviors, **switch**, state transition tables, or strategy can expose structure better than a chain of returns.

### 5.2. Needing to Collect All Errors Instead of Stopping at the First

A form requires displaying **all validation errors**, not only the first one. Replacing error accumulation with early-return guards changes the contract from **collect-all** to **fail-fast**:

~~~typescript
type ValidationIssue = { field: string; message: string };

function validateProfile(input: {
  name: string;
  email: string;
}): ValidationIssue[] {
  const issues: ValidationIssue[] = [];

  if (input.name.trim() === "") {
    issues.push({ field: "name", message: "Name is required" });
  }

  if (!input.email.includes("@")) {
    issues.push({ field: "email", message: "Invalid email" });
  }

  return issues;
}
~~~

The email check here is only a simple example, not complete email validation. The key point is that **both errors can be returned**, so early return after the first error must not be used.

### 5.3. Too Many Guards Is Still a Long Method

A function with 18 consecutive guards, each implementing an independent rule, may be flat yet still hard to understand. Check whether they share a responsibility, or whether you can extract a **policy evaluation function** or structured result. The goal is not turning every `if` into a `return`, but **clarifying responsibilities and the main flow**.

When extracting, use business names like **isEligibleForCancellation**, **validateRefundAmount**, or **evaluateShippingBenefit** instead of vague helpers like **check1** or **processStep2**.

## 6. Side Effects: Common Pitfalls with Early Return

Side effects include mutating objects, writing to a database, logging audits, making network calls, sending notifications, altering state, and closing resources. Moving a guard earlier can **skip a task that must occur**.

### 6.1. Must Audit Logging Happen Even When Rejected?

~~~typescript
function attemptCancellation(
  order: Order,
  actor: Actor,
  audit: AuditPort
): CancellationDecision {
  audit.recordAttempt(actor.id, order.id);

  if (!canCancel(actor, order)) {
    return { allowed: false, reason: "FORBIDDEN" };
  }

  return { allowed: true };
}
~~~

Undeclared types and functions in the example represent an assumed workflow contract. If the system must log **every cancellation attempt**, even rejected ones, moving the guard ahead of **audit.recordAttempt** drops audit records.

Conversely, if information must not be logged when the caller is unauthenticated, authorization checks must precede certain tasks. **Exact ordering depends on contracts and security policies**, not aesthetic rules.

### 6.2. Early Returns Must Still Clean Up Resources

In JavaScript/TypeScript, **finally** ensures cleanup when exiting **try**, including via `return` or `throw`:

~~~typescript
async function loadExport(
  storage: StoragePort,
  exportId: string
): Promise<ExportResult> {
  const handle = await storage.open(exportId);

  try {
    if (!(await handle.isReadable())) {
      return { ok: false, reason: "NOT_READABLE" };
    }

    const bytes = await handle.readAll();
    return { ok: true, bytes };
  } finally {
    await handle.close();
  }
}
~~~

**StoragePort** and **ExportResult** are illustrative types, not a standalone program. When async operations use resources, await completion while the resource remains open. Do not place **return** inside `finally`, as it can overwrite the return value or exception from `try`.

For transactions, preserve exact commit/rollback conditions, call order, and idempotency. A refactor that merely makes the left margin prettier while altering failure-branch behavior is unsafe.

### 6.3. A Guard Must Not Precede the Data It Needs

Suppose checking a fee threshold requires using stock count **after** inventory has been reserved. Moving the guard before the reservation operation reads stale data and changes the outcome. A guard may be moved earlier only when required information is already available and does not depend on side effects that have not yet run.

## 7. Distinguish Input Guards, Business Decisions, and Execution

A use case can be pictured through three roles:

1. **Input conditions and permissions:** is the request valid? authenticated and authorized?
2. **Business decisions:** do status, time window, and amount satisfy policy?
3. **Task execution:** call services, mutate state, save data, and emit events.

~~~mermaid
flowchart TD
  A["Receive request"] --> B{"Input and permissions valid?"}
  B -->|No| X["Return appropriate error"]
  B -->|Yes| C{"Business policy permits?"}
  C -->|No| Y["Return rejection decision"]
  C -->|Yes| D["Execute business action"]
  D --> E["Record result and handle errors"]
~~~

Guard clauses can appear at different layers, yet must respect **rule ownership**. A UI guard does not replace server checks; an API availability preview check does not replace re-evaluation at the moment a financial operation executes.

For a Long Method mixing only conditions and execution, **Extract Function** can turn evaluation into a pure function. If multiple flows duplicate conditions, investigate **Duplicate Code** or **Shotgun Surgery** and consider a policy with a clear owner. If the function reads extensive data from another object, check whether it is **Feature Envy** or a legitimate orchestrator. Guard clauses alone do not answer these questions.

## 8. Step-by-Step, Reviewable Refactoring Workflow

### Step 1 — Identify the Main Flow

Read the entire method and clarify the job it was built to perform. Locate branches whose sole job is **blocking** that flow. Do not assume a shorter branch is automatically the error case; sometimes a short branch is the primary use case.

### Step 2 — List Every Permitted and Rejected Case

For example, with refunds:

| Input Condition | Result to Preserve |
| --- | --- |
| Payment not found | NOT_FOUND |
| Payment VOID, even with other errors | NOT_PAID |
| PAID yet time before `paidAt` | OUT_OF_WINDOW |
| PAID, one millisecond past deadline | OUT_OF_WINDOW |
| PAID, exactly at 30 × 24 hours, valid amount | Allowed |
| PAID, within window, amount 0 or negative | INVALID_AMOUNT |
| PAID, within window, amount not a safe integer | INVALID_AMOUNT |
| PAID, within window, amount exceeds remaining refundable | INVALID_AMOUNT |
| PAID, within window, valid amount | Allowed |

This table serves as both a **verification specification** and protection against silently changing error precedence when moving guards.

### Step 3 — Verify Tests Before Editing

Write tests for success, failure, and boundaries. If external data is involved, test `null`, `undefined`, special numbers, timestamps, and units per contract. When legacy code lacks specifications, **characterization tests** can capture current behavior; if that is a bug, fix it to spec and separate the behavior change from refactoring.

### Step 4 — Convert from Outermost Condition Inward

For an `if/else` branch:

- Negate the continue-permission condition into a **blocking condition**.
- Keep the exact result or exception of the rejected branch.
- Dedent the remaining body and remove the now-redundant `else`.
- Run relevant tests, then proceed to the next level.

Do not move a guard past an operation it depends on. Change error order only when there is an explicit business reason.

### Step 5 — Inspect What Remains After Flattening

If the success path becomes short, readable, and cohesive in responsibility, you can stop. If the remaining body is still long because it mixes independent policies, also apply **Extract Function**, **Move Method**, or **Extract Class** when evidence shows misplaced responsibility boundaries.

### Step 6 — Re-Read from the Caller's Perspective

Do callers still receive the same error codes, data, and exceptions? Does any path skip audit, cleanup, or transaction recording? Are blocked cases truly prevented from continuing? If public behavior changed, document it as an intentional change and test separately.

## 9. Decision-Table Testing Example

The test style below follows Jest/Vitest; assume types and **evaluateRefund** were declared as in the previous section. This illustrates test case design, not a standalone runnable test file:

~~~typescript
const paid: Payment = {
  id: "pay-1",
  status: "PAID",
  paidAtMs: 1_000_000,
  remainingRefundableCents: 10_000
};

const atDeadline = paid.paidAtMs + REFUND_WINDOW_MS;

const cases: Array<{
  name: string;
  payment: Payment | null;
  requestedCents: number;
  nowMs: number;
  expected: RefundDecision;
}> = [
  {
    name: "payment does not exist",
    payment: null,
    requestedCents: 100,
    nowMs: atDeadline,
    expected: { allowed: false, reason: "NOT_FOUND" }
  },
  {
    name: "VOID takes precedence over amount and time-window errors",
    payment: { ...paid, status: "VOID" },
    requestedCents: -1,
    nowMs: atDeadline + 1,
    expected: { allowed: false, reason: "NOT_PAID" }
  },
  {
    name: "exact end of time window",
    payment: paid,
    requestedCents: 100,
    nowMs: atDeadline,
    expected: { allowed: true }
  },
  {
    name: "one millisecond past deadline",
    payment: paid,
    requestedCents: 100,
    nowMs: atDeadline + 1,
    expected: { allowed: false, reason: "OUT_OF_WINDOW" }
  },
  {
    name: "NaN amount is rejected",
    payment: paid,
    requestedCents: Number.NaN,
    nowMs: atDeadline,
    expected: { allowed: false, reason: "INVALID_AMOUNT" }
  }
];

for (const testCase of cases) {
  it(testCase.name, () => {
    expect(
      evaluateRefund(
        testCase.payment,
        testCase.requestedCents,
        testCase.nowMs
      )
    ).toEqual(testCase.expected);
  });
}
~~~

Tests should also cover **before `paidAt`**, amount 0, exceeding remaining amount, and non-integers. If the real function has side effects, also verify blocked branches **do not invoke disallowed operations**, while required logs, cleanup, or notifications still run.

Look for small mutations tests should catch: changing **>** to **>=**, deleting the negative elapsed-time check, or swapping guard order. This **counterexample** mindset helps tests protect business meaning rather than merely inflating test count.

## 10. Measuring Impact: Less Nesting Does Not Automatically Reduce All Complexity

| Measure | Possible Observed Effect | Limitation |
| --- | --- | --- |
| **Maximum nesting depth** | Drops significantly when unwrapping `if`s into guards. | Shallow nesting does not guarantee sound design. |
| **Condition–error distance** | Usually shorter; easier to review condition–result pairs. | Reason code might still violate spec. |
| **Cyclomatic complexity** | May stay unchanged because decision count stays the same. | Do not claim fewer test paths just because `else` was removed. |
| **Line count** | Can increase or decrease. | Not a direct measure of understandability. |
| **Time to grasp main flow** | Can drop once preconditions are clear. | Verify via reviews and real edit tasks. |
| **Spots to edit when rules change** | Guard clauses usually do not reduce this alone. | If a rule is duplicated, inspect ownership instead of only flattening. |
| **Regression bugs** | Clear per-guard tests help catch regressions. | Green tests prove only the cases tested. |

Going from nesting depth 5 to 1 usually improves readability, yet if changing a rule still forces edits in three places, maintenance friction may still lie in Duplicate Code or Shotgun Surgery. Guard clauses solve **one form of unreadability**, not every cause of Long Method.

## 11. Guard Clause Mistakes to Avoid

### 11.1. Returning Early When Audit Logging Is Still Required

If every cancellation attempt must be recorded, a guard before the audit call causes missing records. **Fix:** identify required side effects per path, keep the proper order, or scope handling so recording is guaranteed.

### 11.2. Returning Early While Still Holding Resources

If a connection, file, or transaction is open, an early return can skip closing it. **Fix:** use resource management, `try/finally`, or constructs guaranteeing proper cleanup and rollback.

### 11.3. Returning Early When All Errors Must Be Collected

Forms or validators needing a full list of errors must not stop at the first failure. **Fix:** keep accumulating results; fail fast only when the contract actually requires it.

### 11.4. Ordering Guards by Gut Feel Instead of Business Priority

Swapping order can change priority error codes or leak sensitive info. **Fix:** use decision tables, permission specs, and tests where multiple errors occur together.

### 11.5. Moving Guards Too Early

If a condition needs data produced after a processing step, moving it to the top alters meaning. **Fix:** trace data and side effects before relocating code.

### 11.6. Using Many Guards to Hide Mixed Responsibilities

A method can still contain pricing, inventory updates, payment calls, and email sending after a dozen guards. **Fix:** identify reasons to change and policy owners; consider Extract Class / Move Method when evidence exists, rather than treating flattening as the end of all refactoring.

## 12. Self-Assessment Exercises

### Scenario A — Moving Conditions to the Top of the Function

~~~typescript
function totalPrice(unitPriceCents: number, quantity: number): number | null {
  if (Number.isSafeInteger(unitPriceCents) && unitPriceCents >= 0) {
    if (Number.isSafeInteger(quantity) && quantity > 0) {
      return unitPriceCents * quantity;
    } else {
      return null;
    }
  } else {
    return null;
  }
}
~~~

**Task:** rewrite using guard clauses while preserving the existing contract.

**Solution approach:**

~~~typescript
function totalPrice(unitPriceCents: number, quantity: number): number | null {
  if (!Number.isSafeInteger(unitPriceCents) || unitPriceCents < 0) {
    return null;
  }

  if (!Number.isSafeInteger(quantity) || quantity <= 0) {
    return null;
  }

  return unitPriceCents * quantity;
}
~~~

**Analysis:** Both functions are equivalent over the input domain considered in the example. The product of two safe integers can still exceed safe integer limits; this is **a limitation already present in the initial function**. If the product requires exact results always, a product check or appropriate money type is needed—yet that should be resolved intentionally outside flattening.

### Scenario B — Error Code Changed

A function checks order status before amount. A maintainer puts the amount guard first because that snippet is shorter. Requests with invalid status and negative amount start receiving a different error.

**Analysis approach:** If error codes are part of the contract, this is a behavior change. Restore the old order or get business approval to change precedence, then add a test for the two-errors-at-once case.

### Scenario C — Return or Continue?

A job iterates 100 orders, processing eligible ones. The fifth order is invalid. A maintainer uses **return** to stop it.

**Analysis approach:** `return` terminates **the entire function**, leaving the remaining 95 orders unexamined. To skip just one order and keep processing others, use **continue**. Confirm the job's error-reporting contract before deciding.

### Scenario D — Should a Switch Be Replaced with Multiple Guards?

A function turns DRAFT, CONFIRMED, and SHIPPED statuses into display strings. All statuses are valid peer cases.

**Analysis approach:** No compelling reason. **switch** can describe the structure more clearly, especially for ensuring exhaustiveness across all statuses. Guard clauses fit better when there is one main flow and exclusion cases.

### Scenario E — Do Guards Cure Every Long Method?

A 200-line method was rewritten with 14 guards at the top, yet afterward still calculates tax, updates inventory, calls payment, and sends emails. Nesting depth dropped sharply.

**Analysis approach:** Insufficient to conclude maintenance issues are solved. Identify each group's responsibility, change frequency, and change causes; if multiple distinct policies are mixed, consider additional responsibility-splitting techniques backed by protective tests.

## 13. Checklist Before Proposing a Refactor

Before opening a pull request converting nested conditions to early returns, check these questions:

- **Intent:** are the guards genuinely conditions that must not proceed?
- **Behavior:** are outputs, exceptions, error codes, and precedence when multiple conditions fail preserved?
- **Data:** are `null`, `undefined`, `NaN`, `0`, deadlines, and edge values handled per contract?
- **Side effects:** are audit logs, notifications, writes, resources, and transactions still handled properly?
- **Testing:** do tests cover success, failure, and key boundary cases?
- **Design:** does flattening solve the real issue, or is there still scattered responsibility?
- **Assessment:** is the code easier to read for maintainers, even if line count or cyclomatic complexity did not drop?

A PR description might state: "Convert not-found, invalid-status, out-of-window, and invalid-amount checks into guard clauses in **evaluateRefund**, preserve error-code precedence, and add tests at the deadline and for multiple simultaneous errors." This helps reviewers understand **goal** and **evidence**, rather than merely hearing "cleaned up Long Method."

## Conclusion

Guard clauses fit well when there is **one identifiable main flow** and **exclusion conditions that can exit safely**. They reduce nesting, place errors close to where they are detected, and clarify satisfied preconditions. However, refactoring must preserve check order, results, side effects, and resource cleanup. Reducing nesting does not necessarily lower cyclomatic complexity or resolve code smells rooted in scattered responsibilities. Measure effectiveness through context, tests, and practical maintainability; use Extract Function, Move Method, or Extract Class when evidence points to deeper responsibility-boundary problems.
