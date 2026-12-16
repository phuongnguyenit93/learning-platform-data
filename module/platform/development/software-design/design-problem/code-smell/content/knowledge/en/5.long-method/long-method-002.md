# Detecting Multiple Abstraction Levels and Business Steps in One Function

## Learning Objectives

**Long Method** is a code smell most commonly spotted first by counting lines. However, the reason a function is hard to understand is not just line count: readers may have to switch constantly between **business intent**, **decision rules**, **algorithmic details**, and **infrastructure operations**. A function can also string together too many **business steps** without clarifying each step's ordering, state, and responsibility.

Within the **Long Method** chapter, this lesson focuses on the skill of **detecting multiple abstraction levels and multiple business steps inside one function**, thereby forming hypotheses about maintenance risk. This is part of the diagnostic mindset for code smells such as **Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery**: verify with context, tests, and metrics before choosing a refactoring technique, rather than mechanically slicing functions just to make them shorter.

After this lesson, you will be able to:

- Distinguish a **business-meaningful step** from an **implementation detail** of that step.
- Spot where a method is mixing abstraction levels, responsibilities, and side effects.
- Determine when multiple steps in one function represent **reasonable orchestration**, and when they make changes dangerous.
- Map behavior flow, state, and callers to decide which boundaries should be extracted.
- Propose `Extract Function` or other techniques along with **applicability conditions**, tests, and verification criteria.

## 1. What Does "Multiple Abstraction Levels" Mean?

**Abstraction level** expresses how much detail a piece of code exposes to the reader. The following examples describe the same order processing flow at different levels:

| View Level | Example | What the Reader Wants to Understand |
| --- | --- | --- |
| **Business goal** | "Confirm an order" | What outcome does the system commit to? |
| **Workflow steps** | "Validate order → calculate price → charge → save result → notify" | What happens before/after and what depends on what? |
| **Business rule** | "GOLD customers get 5% off the eligible subtotal" | What are the decision conditions and outcomes? |
| **Algorithmic detail** | Loop calculating each line item, integer checks, summing total | By what formula is the value computed? |
| **Infrastructure detail** | Calling SDK, running SQL statements, mapping DTOs, publishing messages | How is the technical interaction implemented? |

These are view levels *for analysis*, not a mandatory hierarchy for every system.

A readable function usually keeps statements at the same level to tell **a unified story**. For example, when reading an orchestrating function, we want to see key business steps and failure points rather than tracing through every addition or SDK format conversion.

**Sign of mixed levels:** the function says "charge order", suddenly dives into validating each `quantity` and computing `lineTotal`, returns to calling the gateway, and then dives into building string templates for an email. The reader has to shift mental gears repeatedly.

### Quick Diagnostic Questions

- Can the function's intent be described in **one sentence**?
- Do statements in the function tell a story at the same level, or interleave policies, loops, HTTP/SQL, and formatting?
- Can a block of code be given **a business-meaningful name** without hiding important invariants?
- When reading top to bottom, is it clear **which step must occur before which**?
- If one rule changes, which unrelated steps must be read or edited?

Not every loop between business statements is wrong. The decisive question is **whether the detail obstructs understanding the purpose and change boundaries**.

## 2. How Are "Multiple Business Steps" Different from "Multiple Responsibilities"?

A workflow can require multiple steps while still having **one clear orchestration responsibility**.

For example, `checkout()` might have to:

1. Validate payment eligibility and order data.
2. Calculate the amount.
3. Call the payment gateway.
4. Finalize the order status.
5. Publish an event for other departments to handle.

That can be **one use case**: "execute order checkout." Having five steps does not prove the function violates the **Single Responsibility Principle (SRP)**. Conversely, if the same function also decides discount policies, marketing email rules, and report formatting—each changing for an independent need—that is a sign responsibilities may be mixed.

Comparison:

| Situation | Initial Assessment | What to Verify |
| --- | --- | --- |
| Short function listing `validate → price → charge → persist` | May be a reasonable **orchestrator** | Are ordering, transactions, retries, and errors clear? |
| Long function with a 30-line pricing loop interleaved between `validate` and `charge` | May mix **abstraction levels** | Is the pricing logic pure and safely extractable? |
| One function managing pricing, marketing email content, and analytics data | May mix **reasons to change** | Who owns each rule; do they change independently? |
| Long pure function containing a complex algorithm whose steps are tightly coupled | May be long yet **cohesive** | Would splitting make invariants harder to prove? |

**A function with many steps** is not necessarily a serious smell; **a function that mixes levels, hides state, or couples independent changes together** is what deserves close inspection.

## 3. Identifying via a TypeScript Example

Suppose a checkout feature has the following simplified code. All repositories, SDKs, and pricing rules in the example are illustrative and not yet a complete production design.

```ts
type Item = {
  sku: string;
  unitPriceVnd: number;
  quantity: number;
};

type CheckoutCommand = {
  orderId: string;
  customerId: string;
  requestId: string;
  items: readonly Item[];
};

async function checkout(command: CheckoutCommand) {
  const customer = await customerRepo.get(command.customerId);
  if (!customer?.active) {
    throw new Error("CUSTOMER_NOT_ELIGIBLE");
  }

  if (command.items.length === 0) {
    throw new Error("EMPTY_ORDER");
  }

  let subtotalVnd = 0;
  for (const item of command.items) {
    if (!Number.isSafeInteger(item.unitPriceVnd)
        || item.unitPriceVnd < 0
        || !Number.isSafeInteger(item.quantity)
        || item.quantity <= 0) {
      throw new Error("INVALID_ITEM");
    }

    const lineTotal = item.unitPriceVnd * item.quantity;
    if (!Number.isSafeInteger(lineTotal)
        || !Number.isSafeInteger(subtotalVnd + lineTotal)) {
      throw new Error("INVALID_AMOUNT");
    }
    subtotalVnd += lineTotal;
  }

  const discountVnd = customer.tier === "GOLD"
    ? Math.round(subtotalVnd * 0.05)
    : 0;
  const payableVnd = subtotalVnd - discountVnd;

  const payment = await paymentGateway.charge({
    orderId: command.orderId,
    amountVnd: payableVnd,
    idempotencyKey: command.requestId
  });

  await orderRepo.savePaid({
    orderId: command.orderId,
    amountVnd: payableVnd,
    transactionId: payment.transactionId
  });

  await eventBus.publish({
    type: "OrderPaid",
    orderId: command.orderId
  });

  return { orderId: command.orderId, payableVnd };
}
```

### Reading by "Level" Instead of Counting Lines

| Segment in `checkout()` | Abstraction Level | Role |
| --- | --- | --- |
| Fetch customer and check `active` | Workflow + conditional rule | Determine eligible party |
| Check `items.length` | Input rule | Reject empty order |
| Loop, `Number.isSafeInteger`, multiply/add | Algorithmic detail | Safely compute subtotal under assumptions |
| Check GOLD tier and compute 5% | Business policy | Determine promotion discount |
| `paymentGateway.charge()` | Infrastructure orchestration | Request payment collection |
| `orderRepo.savePaid()` | State persistence orchestration | Record paid order |
| `eventBus.publish()` | Integration orchestration | Broadcast result to interested parties |

Inside the same function, we read the high-level story **"charge payment then save status"** while also tracking loop details and discount rules. This is **observable evidence** of mixing abstraction levels. However, it is not yet enough to conclude that extracting every block into new services is right.

### Things to Verify Before Editing

- **Monetary values:** use integer VND? Does 5% rounding match the business contract? Can unit price or quantity be negative or out of range?
- **Policy:** does GOLD apply to new orders or also to recalculating old invoices? Are there coupons, taxes, or shipping fees?
- **Errors:** do callers rely on `EMPTY_ORDER`, `INVALID_ITEM`, `INVALID_AMOUNT`, and the error-checking order?
- **State:** does `savePaid` check whether the order was already `PAID`? Are concurrent requests handled?
- **Integration:** within what scope does the gateway guarantee the `requestId` idempotency key? How do retries or timeouts behave?
- **Event publishing:** if payment was collected and the DB saved, yet `publish` fails, is there a retry/outbox or reconciliation mechanism?

These questions do not mean the code is definitely wrong. They help identify **what may be extracted without altering the contract** and what needs more evidence.

## 4. Labeling "Steps" and Abstraction Levels for Visibility

A quick reading technique is writing **business verbs** over groups of statements:

```text
checkout
  ├─ validate customer and order
  ├─ calculate subtotal
  │    ├─ validate quantity and unit price
  │    ├─ multiply unit price × quantity
  │    └─ sum line totals
  ├─ determine discount amount
  ├─ charge payment
  ├─ record paid order
  └─ publish result
```

The diagram has two tiers: **what needs to be done** and **how one thing is done**. When both tiers are mixed into one long function body, readers easily miss key business decision points.

Another diagram shows the main path and failure points:

```mermaid
flowchart TD
    A["Receive checkout request"] --> B{"Customer and order valid?"}
    B -- "No" --> X["Return error"]
    B -- "Yes" --> C["Calculate subtotal and discount"]
    C --> D["Request payment"]
    D --> E["Record paid status"]
    E --> F["Publish OrderPaid event"]
    F --> G["Return result"]
```

The diagram illustrates **the happy path** and input validation errors; it does not fully cover timeouts, failures after charging, or concurrency races. Avoid using this simple diagram as proof that the transaction is safe.

### The "Top-Down Reading" Test

Read the function body and try retelling it in one sentence:

> "Check eligibility, calculate payable amount, charge payment, record, and publish the result."

If the reader must interrupt the sentence to explain how `lineTotal` is calculated, how the array is iterated, or how SDK types are mapped, there may be a block **that should be named and have its details hidden at a lower level**. Conversely, statements protecting transaction invariants or deciding error branches may need to stay visible at the orchestration layer.

## 5. Checking Extraction Boundaries: What Belongs to the Same Step?

A code block worth considering for extraction into a function needs a **nameable purpose** and a clear contract:

| Code Block | Inputs | Output / Effects | Extractability |
| --- | --- | --- | --- |
| Calculate subtotal from items | Item list | Amount or input error | **Usually easy**, if rules are self-contained with no I/O |
| Decide discount | Subtotal and customer tier info | Discount amount | Can be extracted as policy; must confirm rounding / effective timing |
| Confirm eligibility | Customer, order, and rules | Decision or error | Extractable once data/exceptions to preserve are clear |
| Charge payment | Amount, request identifier | Gateway transaction | **Higher risk**: retry, timeout, idempotency |
| Save order and publish event | Status / transaction | DB and message | Needs consistency, ordering, and failure recovery understanding |

**Data boundaries** help reveal when too many dependencies are being hidden. If an extracted function takes 12 parameters of temporary state variables and must return 7 variables for the caller to continue, the extracted block may not be self-contained. Consider a **Parameter Object**, grouping by business object, or re-evaluating the split point before adding layers.

**Side-effect boundaries** matter more than layout tidiness. A block that simultaneously calls a gateway, updates variables, and retries may hold tightly coupled invariants. Extracting this arbitrarily can make execution order hard to control.

## 6. Extract Function Example: Separating Algorithm from Workflow

After verifying pricing requirements in the example, the subtotal calculation can be extracted into a separate function **with no I/O**:

```ts
type Item = {
  sku: string;
  unitPriceVnd: number;
  quantity: number;
};

function calculateSubtotalVnd(items: readonly Item[]): number {
  if (items.length === 0) {
    throw new Error("EMPTY_ORDER");
  }

  let subtotalVnd = 0;

  for (const item of items) {
    if (!Number.isSafeInteger(item.unitPriceVnd)
        || item.unitPriceVnd < 0
        || !Number.isSafeInteger(item.quantity)
        || item.quantity <= 0) {
      throw new Error("INVALID_ITEM");
    }

    const lineTotal = item.unitPriceVnd * item.quantity;
    if (!Number.isSafeInteger(lineTotal)
        || !Number.isSafeInteger(subtotalVnd + lineTotal)) {
      throw new Error("INVALID_AMOUNT");
    }
    subtotalVnd += lineTotal;
  }

  return subtotalVnd;
}
```

This function needs only **one dataset** and returns **one result**. It preserves the validation order and corresponding errors of the illustrative subtotal calculation. If the product requires `BigInt`, decimal, fractional money, or other limits, that requires a separate business decision; do not change number types when merely refactoring structure.

The checkout section can now be read at a higher workflow level:

```ts
async function checkout(command: CheckoutCommand) {
  const customer = await customerRepo.get(command.customerId);
  if (!customer?.active) {
    throw new Error("CUSTOMER_NOT_ELIGIBLE");
  }

  const subtotalVnd = calculateSubtotalVnd(command.items);
  const discountVnd = customer.tier === "GOLD"
    ? Math.round(subtotalVnd * 0.05)
    : 0;
  const payableVnd = subtotalVnd - discountVnd;

  const payment = await paymentGateway.charge({
    orderId: command.orderId,
    amountVnd: payableVnd,
    idempotencyKey: command.requestId
  });

  await orderRepo.savePaid({
    orderId: command.orderId,
    amountVnd: payableVnd,
    transactionId: payment.transactionId
  });

  await eventBus.publish({
    type: "OrderPaid",
    orderId: command.orderId
  });

  return { orderId: command.orderId, payableVnd };
}
```

This is a **small refactoring step**: the loop details now sit behind the name `calculateSubtotalVnd`. The order of calling the gateway, DB, and event bus is unchanged.

You may further consider extracting `calculatePayableVnd`, but only after knowing whether the discount policy belongs to the same domain, is shared elsewhere, and needs timing/version parameters. **Do not extract more just to reduce line count.**

### Signs of a Poor Extracted Function Name

- `processData()`, `handleStuff()`, or `stepTwo()` convey no meaning.
- The name says "validate" while inside it also writes to the DB or sends messages.
- The name says "calculate" while the function silently mutates `order.status`.
- The name is long because it chains multiple actions with "and": `validateAndChargeAndNotify()`, likely warranting a responsibility review.
- Callers must know too many details of the new function (passing loop variables, temporary counters, and status flags).

Name functions **by contract and business meaning**, not by current syntax.

## 7. With Multiple Business Steps, What Must Remain Visible at the Orchestration Layer?

Not all details should be hidden. The orchestration layer should clearly show:

- **Dependency ordering:** e.g., calculate price before charging; gateway result determines the next status.
- **Business branching points:** payment declined, invalid order status, duplicate request.
- **Transaction and failure boundaries:** which actions can be rolled back or compensated, and which have already occurred in external systems.
- **Observable inputs, outputs, and effects:** what callers and consumers rely on.
- **Anti-duplication and concurrency rules:** what prevents processing the same business action twice.

Clear orchestration often still has multiple sequential steps. For example:

```ts
async function fulfillPaidOrder(orderId: string) {
  const order = await loadAndValidatePaidOrder(orderId);
  const allocation = await reserveStock(order);
  await scheduleShipment(order, allocation);
  await recordFulfillment(order, allocation);
}
```

This is **only a structural outline**, not a complete implementation. If `reserveStock` succeeds yet `scheduleShipment` fails, the workflow needs a verified recovery, compensation, or retry mechanism. Naming each step clearly does not automatically solve cross-system consistency.

A list of multiple high-level calls can be the best way to express **a business workflow that genuinely has multiple stages**. Do not hide everything inside `runEverything()` just to leave the function at one line.

## 8. Distinguishing Three Commonly Confused Causes

### 8.1. A Long Algorithm at a Single Abstraction Level

Data processing algorithms, parsers, or optimization routines can be long and contain many interdependent branches. If all steps belong to one algorithm with shared invariants, splitting into too many tiny functions can make variable tracing harder.

**How to diagnose:** check whether segments have independent inputs/outputs, can be named after algorithm phases, and whether tests protect invariants. Length is a signal, not a conclusion.

### 8.2. Multiple Steps in a Valid Use Case

Order confirmation typically has to call validation, pricing, payment capture, data persistence, and event publishing. An orchestrating function has the responsibility of **arranging the workflow**; that does not necessarily mean multiple independent "reasons to change."

**How to diagnose:** try changing a pricing rule. If the orchestration layer does not need to understand detailed math, the boundary is clearer. If the workflow depends on ordering and protects invariants, keep the transaction story visible.

### 8.3. Truly Mixed Responsibilities

A function that simultaneously handles payment, decides email campaign content, computes loyalty points, and formats a CSV report can change for different stakeholders. This may relate to **SRP**, and requires checking whether it is creating a **Large Class** or **Shotgun Surgery** when one rule must be edited in multiple places.

**How to diagnose:** identify rule owners, co-change history, shared data, and callers. Only then consider `Extract Class`, separate policies, or an integration port.

## 9. Refactoring Techniques: Choose Based on Proven Issues

| Confirmed Problem | Technique to Consider | Conditions to Apply |
| --- | --- | --- |
| Algorithmic details interleaved between workflow steps | **Extract Function/Method** | Block has clear input/output contract; preserves errors and effects |
| Complex conditions obscuring business rules | **Decompose Conditional** or named predicate function | Condition has stable meaning; preserves order/short-circuiting without altering behavior |
| Multiple parameter variables belonging to one concept | **Introduce Parameter Object** | Parameter group is meaningful, not gratuitous data wrapping |
| Same rule duplicated across callers | **Extract Function/Policy** if semantics match | Verified effective timing, rounding, and error cases |
| Function has independent responsibility and private state | **Extract Class** or move policy to domain object | Clear data ownership and reason to change |
| Orchestrator depends on vendor details | **Introduce Port/Adapter** | Genuine integration/testing need; port contract reflects business language |
| Multiple steps with long-lived state, retries, and external waits | **Extract workflow / Process Manager**, if appropriate | Evidence of asynchronous process, state, and recovery |
| Reasonable length due to cohesive algorithm | **Keep as is or only improve names/tests** | Further splitting makes invariants harder to track or fails to reduce maintenance risk |

`Extract Method` is not the end goal. Every extraction must preserve **meaning, behavior, observable ordering, and state ownership**.

## 10. Testing Before Refactoring: Protecting What Breaks Easily

To know whether extracting a function is safe, confirm the **current contract** and compare it with the right business rules. A **characterization test** records existing behavior without assuming that behavior is already right; if a bug is found, fixing it should be described and tested as an intentional behavior change.

Test suite for the checkout example:

| Case | What to Observe | Appropriate Test |
| --- | --- | --- |
| Valid order with REGULAR/GOLD | Subtotal, discount, payable match policy | Pricing unit test |
| Empty items list | `EMPTY_ORDER` error at the right contract point | Unit/characterization |
| Invalid unit price / quantity | `INVALID_ITEM` or `INVALID_AMOUNT` per agreed scope | Unit |
| Customer missing or inactive | No charge, returns `CUSTOMER_NOT_ELIGIBLE` | Service-level test |
| Payment gateway declines | Not recorded as `PAID` after decline | Integration/contract |
| Gateway timeout after possible charge | Retry does not create unintended duplicate charge | Integration with timeout/reconciliation simulation |
| Two concurrent checkouts for same order | Preserves anti-double-charge invariant and consistent state | Concurrency/integration |
| Saving order or publishing event fails | Recovery or reconciliation per agreed design | Integration/failure-path |

Extracting the subtotal function itself can be checked with a small case table:

```ts
// Illustrative pseudo-test; replace assertions with the project's test runner.
assertEqual(calculateSubtotalVnd([
  { sku: "A", unitPriceVnd: 25000, quantity: 2 },
  { sku: "B", unitPriceVnd: 10000, quantity: 3 }
]), 80000);

assertThrows(
  () => calculateSubtotalVnd([]),
  "EMPTY_ORDER"
);

assertThrows(
  () => calculateSubtotalVnd([
    { sku: "A", unitPriceVnd: 10000, quantity: 0 }
  ]),
  "INVALID_ITEM"
);
```

Do not use a sequential unit test to claim a payment workflow is safe under **concurrency, retries, and network timeouts**. Tests must match the risk level and actual interaction mechanism.

### Preserving Error Ordering and Side Effects When Extracting

A purely structural refactoring must be careful with ordering:

- If `customer.active` was previously checked **before** `items.length`, swapping the order can change the error callers observe when both are invalid.
- If `publish` runs before writing to the DB, consumers might see uncommitted state; swapping them during refactoring can be a **behavior change**, even if the end state often looks similar.
- If extracting a block that uses a mutable variable, shifting when it is read or written can produce different results.
- If moving code across `try/catch` or changing synchronous calls to asynchronous, preserve error propagation and observable ordering.

Therefore, before extracting, note the **inputs, outputs, side effects, error types, and ordering** for the target block.

## 11. Using Metrics to Locate Risk, Not for Automated Verdicts

Several metrics are useful when looking for Long Method:

- **Line count and branch count:** help narrow down functions worth reading; there is no universal threshold proving code must be split.
- **Cyclomatic complexity:** number of independent control-flow branches; reminds us to check untested paths.
- **Cognitive complexity / nesting depth:** estimates reading difficulty from multi-level `if`, `for`, or error handling.
- **Number of side-effect operations:** DB, gateway, event, file, cache calls; indicates failure-path analysis is needed.
- **Fan-out and caller count:** number of dependencies and consumers; indicates blast radius when contracts change.
- **Change coupling / regression bugs:** multiple files changing together or a function repeatedly patched for bugs; helps spot scattered responsibilities.

Evaluate **both quantitatively and qualitatively**. A 70-line function with three clear pure steps and good tests may be easier to maintain than a 20-line function making three infrastructure calls with no recovery mechanism. Metrics point to **where to ask the next question**, rather than choosing refactorings for humans.

## 12. Diagnosis and Handling Workflow in a Pull Request

You can apply these steps when reviewing a Long Method:

1. **Identify the real difficulty:** "Changing the discount policy requires editing the middle of checkout and risks breaking payment" is more specific than "the function is 50 lines."
2. **Write the function's purpose in one sentence:** describe inputs, outputs, and key commitments.
3. **Label abstraction levels:** tag *workflow*, *rule*, *algorithm*, and *infrastructure* on code blocks; look for confusing level transitions.
4. **List business steps:** record order, conditions, flowing data, and side effects.
5. **Separate orchestration from mixed responsibilities:** see who owns each rule and whether reasons to change are genuinely independent.
6. **Form a refactoring hypothesis:** "Extracting the subtotal calculation into a pure function will make the workflow clearer without changing results."
7. **Note unknowns:** error contracts, edge cases, transactions, retries, and callers/consumers; resolve only within the edit scope.
8. **Lock down behavior with appropriate tests:** at least happy path, invalid inputs, and affected integration paths.
9. **Extract one verifiable step:** run tests, verify ordering and side effects; avoid modifying business policies simultaneously unless requested.
10. **Re-evaluate code clarity:** from the new function body, is the workflow faster to understand, are responsibility boundaries clearer, and were pointless dependencies added?

If issues remain after the first step, choose the next step based on new evidence. Do not assume a function must be broken into as many small functions as possible.

### Compact Diagnostic Note for Review

```text
Function / use case: checkout(command)
Observed smell: subtotal calculation details interleaved inside payment workflow
Change goal: allow editing/testing pricing rules independently
Abstraction levels: validation → pricing loop → policy → gateway → DB → event
Invariants to keep: amounts, error codes, side-effect order, verified idempotency
Unknowns: gateway contract and error recovery on retry
Proposed step: Extract Function calculateSubtotalVnd(items)
Tests: subtotal, invalid inputs; integration test preserving checkout flow
Done criteria: same results/errors; checkout body reads clearly by business step
```

## 13. Self-Practice Exercise

Given the following method in an online learning application:

```ts
async function enrollStudent(studentId: string, courseId: string) {
  const student = await studentRepo.get(studentId);
  const course = await courseRepo.get(courseId);

  if (!student || !course || !course.open) {
    throw new Error("ENROLLMENT_NOT_ALLOWED");
  }

  const activeEnrollments = await enrollmentRepo.countActive(studentId);
  if (activeEnrollments >= 5) {
    throw new Error("LIMIT_REACHED");
  }

  let fee = course.baseFeeVnd;
  if (student.membership === "PREMIUM") {
    fee = Math.round(fee * 0.9);
  }
  if (course.category === "COMMUNITY") {
    fee = 0;
  }

  await paymentGateway.charge(studentId, fee);
  await enrollmentRepo.create({ studentId, courseId, feeVnd: fee });
  await mailer.sendEnrollmentNotice(student.email, course.title);

  return { studentId, courseId, feeVnd: fee };
}
```

Answer for yourself:

1. Which **abstraction levels** appear in the same function? Label each group of statements.
2. List the **business steps** in exact order and point out where side effects occur.
3. What extracted function names could you give the enrollment limit rule and tuition fee calculation? What data does each function need?
4. Why shouldn't `charge()`, `create()`, and `sendEnrollmentNotice()` be extracted arbitrarily into three steps before checking error handling?
5. If both `COMMUNITY` and `PREMIUM` apply, what is the current result? If the order of those two branches is swapped, does behavior change?
6. Propose three tests to lock down behavior before refactoring and one unknown question to verify with the business team.

### Reference Hints

- **Workflow:** load data, confirm eligibility, calculate fee, charge payment, create enrollment, send notification. **Rules:** maximum 5 active courses, 10% off for PREMIUM, free for COMMUNITY. **Infrastructure:** repositories, gateway, mailer.
- You can consider a **pure** `calculateEnrollmentFeeVnd(student, course)` function to clarify the policy; only extract the limit check if the contract is clear and the source of `countActive` is known.
- In the current code, `COMMUNITY` is evaluated **after** PREMIUM so the final fee is `0`; if swapped, PREMIUM would apply a discount to `0` and the result is still `0` in this example, yet you must not assume all rules commute. If promotions later use a fixed deduction, order may matter.
- Concurrency conditions need verification: could two enrollment requests both observe `countActive < 5` and create enrollments exceeding the limit? How is it handled if charging succeeds yet creating enrollment or sending email fails?
- Typical tests: hitting the limit does not charge payment; PREMIUM on a paid course produces the right amount; COMMUNITY is free per policy. Include integration tests for failure paths when modifying steps with I/O.

Extracting the entire function is not mandatory; what matters is **being able to justify abstraction levels, boundaries, and invariants** before making changes.

## 14. Key Takeaways

A Long Method is worth investigating when readers must **alternate between the business story and low-level details**, or when multiple steps with state, side effects, and independent reasons to change are intertwined. Distinguish **a valid multi-step workflow** from **mixed responsibilities**.

When refactoring, start by asking: **"At what level is this function telling its story, which details interrupt the story, and how will extraction preserve the contract?"** Then choose the smallest meaningful boundary and verify with tests and relevant metrics. The goal is **code that is clearer, easier to change, and safer**, not merely making functions shorter.
