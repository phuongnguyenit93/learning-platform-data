# Extracting Functions by Intent and Naming Steps for Clarity

When reading a long method, maintainers often have to keep many details in mind at once: input checks, calculations, persistence operations, notifications, and error handling. When a single small branch changes, they must re-scan the whole block to avoid breaking other steps. **Extract Function/Method** helps break a method into parts whose names describe *intent*, so the orchestration layer shows what the system is doing and each sub-function explains how.

This lesson belongs to the **Long Method** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. The module covers detecting code smells such as **Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery**, verifying with **context, tests, and metrics**, and selecting appropriate refactorings. Here, the focus is on using **meaningful names and clear responsibility boundaries** when breaking down a **Long Method**, rather than slicing mechanically by line count.

After this lesson, you will be able to:

1. Identify business steps that can be named inside a long function.
2. Choose extraction boundaries from **intent, inputs/outputs, and side effects**.
3. Perform **Extract Function/Method** while preserving processing order, results, and error behavior.
4. Choose names that let readers understand the main flow without opening every helper function.
5. Recognize when to stop extracting, when a larger design change is needed, and how to verify with tests.

## 1. What Does Extracting Functions by Intent Mean?

**Long Method** signals that a method may be carrying too many details, abstraction levels, or responsibilities, making reading and editing difficult. It is not defined solely by a threshold like 30, 50, or 100 lines: a pure, long yet coherent algorithm can be easier to understand than a 25-line method mixing validation, pricing, network calls, and state updates.

**Extracting by intent** means identifying a group of statements that perform **one step explainable by a name**, then moving that group into a function with a clear contract. For example, in an order flow:

~~~text
checkoutOrder
  ├── validateCheckoutRequest
  ├── calculateCheckoutTotalVnd
  ├── inventory.reserve
  ├── orders.save
  └── receipts.send
~~~

Readers can grasp the *sequence* right in the main method. When they need the discount policy, they open the total calculation function; when they need ineligible customer cases, they open the validation function.

Extracting by intent differs from splitting by line count:

| Splitting Approach | Signs | Common Consequence |
| --- | --- | --- |
| **By line count** | Create a function every 10–15 lines; name them `step1()`, `processPart2()` | The main method stays hard to understand; readers must open sub-functions to see what happens |
| **By syntax shape** | Every loop or `if` statement becomes its own function | Many tiny functions split up a single intent, increasing navigation cost |
| **By intent** | Turn statement groups into steps with clear business names or technical responsibilities | Flow reads at a single abstraction level; easier to locate edits and write tests |

You do not need to apply Extract Function to every code block. Extract only when **the new name genuinely provides information**, clarifies responsibility, reduces duplication, or creates a useful testing/change boundary.

## 2. Finding Intent Before Touching Code

Before editing, read through top to bottom and write sentences describing *what happens*, without naming operators:

- "Reject empty orders or inactive customers."
- "Calculate total amount according to promotion rules and delivery zone."
- "Reserve stock for items to purchase."
- "Save the order."
- "Send receipt after saving the order."

Then match each sentence to its corresponding code block. If you cannot assign an honest name to a block, that block may contain multiple intents, or the business requirement is not yet sufficiently understood.

**Three questions before extracting:**

1. **What is the input/output contract?** Which values does the sub-function use, what does it return, and what errors can it throw?
2. **Does it have side effects?** Does it read/write a database, send requests, emit events, mutate objects, or only compute?
3. **Is the sequence mandatory?** Must stock be reserved before saving the order? Must the receipt be sent after saving? When one step fails, may subsequent steps run?

These questions prevent refactorings that make code look cleaner while altering the system contract.

## 3. End-to-End Example: A Checkout Method Doing Too Many Things

Suppose a retail system has the following business rules:

1. Cart must contain at least one line item and the customer must be active.
2. Item subtotal is the sum of `unitPriceVnd × quantity` across lines.
3. **GOLD** tier customers who are active and have at least **500 points** receive a **10%** discount on the subtotal. Round after applying the discount.
4. **REMOTE** delivery adds **50,000 VND** after the discount.
5. The system **reserves stock → saves the order → sends the receipt** in that exact order.

To keep focus on Long Method, the example assumes **`unitPriceVnd` and `quantity` were already validated beforehand**, and dependencies honor their contracts. In a real system, you must define anti-tampering price checks, authorization, quantity limits, transactions, and error handling per architecture.

Types used in the example:

~~~typescript
type OrderLine = {
  productId: string;
  unitPriceVnd: number;
  quantity: number;
};

type Customer = {
  id: string;
  email: string;
  tier: "STANDARD" | "GOLD";
  active: boolean;
  points: number;
};

type CheckoutRequest = {
  customer: Customer;
  lines: OrderLine[];
  deliveryZone: "LOCAL" | "REMOTE";
};

type CheckoutResult = {
  orderId: string;
  totalVnd: number;
};

type CheckoutDependencies = {
  inventory: {
    reserve(lines: OrderLine[]): Promise<void>;
  };
  orders: {
    save(data: { customerId: string; totalVnd: number }): Promise<string>;
  };
  receipts: {
    send(data: {
      orderId: string;
      email: string;
      totalVnd: number;
    }): Promise<void>;
  };
};
~~~

### 3.1. Before Refactoring

~~~typescript
async function checkoutOrder(
  request: CheckoutRequest,
  dependencies: CheckoutDependencies
): Promise<CheckoutResult> {
  if (request.lines.length === 0) {
    throw new Error("Cart is empty");
  }
  if (!request.customer.active) {
    throw new Error("Customer is inactive");
  }

  let subtotalVnd = 0;
  for (const line of request.lines) {
    subtotalVnd += line.unitPriceVnd * line.quantity;
  }

  let totalVnd = subtotalVnd;
  if (
    request.customer.tier === "GOLD" &&
    request.customer.active &&
    request.customer.points >= 500
  ) {
    totalVnd = Math.round(subtotalVnd * 0.9);
  }
  if (request.deliveryZone === "REMOTE") {
    totalVnd += 50_000;
  }

  await dependencies.inventory.reserve(request.lines);
  const orderId = await dependencies.orders.save({
    customerId: request.customer.id,
    totalVnd
  });
  await dependencies.receipts.send({
    orderId,
    email: request.customer.email,
    totalVnd
  });
  return { orderId, totalVnd };
}
~~~

This method is not excessively long by every standard, yet it mixes **two levels of work**: business decisions (discount eligibility, delivery fee) and orchestrating side-effecting operations. If promotion rules change frequently in the future, maintainers must edit `checkoutOrder()` directly and inspect unrelated steps as well.

**Important point:** there is no evidence this code is functionally wrong. The refactoring in this lesson aims to **preserve behavior** and clarify steps. If a pricing policy is found to violate specification, that is a bug fix to handle and test separately.

### 3.2. Grouping Blocks by Intent Instead of Line Position

| Current Block | Intent to Express | Inputs / Outputs | Side Effects |
| --- | --- | --- | --- |
| First two checks at top | `validateCheckoutRequest` | `request`; returns `void` or throws error | No intentional I/O |
| Loop summing items | `calculateSubtotalVnd` | `lines` → item subtotal | None |
| GOLD check and `Math.round` | `applyGoldDiscountVnd` | subtotal, `customer` → discounted amount | None |
| REMOTE fee condition | `calculateDeliveryFeeVnd` | `deliveryZone` → delivery fee | None |
| Combining item total and fee | `calculateCheckoutTotalVnd` | `request` → total amount | None |
| Reserve/save/send receipt | Orchestration `checkoutOrder` | `request` and `dependencies` → checkout result | Yes, preserving mandatory order |

These are **proposed boundaries**; creating every single function is not mandatory in every codebase. In this example, splitting pricing policies helps illustrate the difference between *calculating item subtotal*, *applying promotions*, and *calculating delivery fee*. In a simple one-off function, keeping cohesive calculations together can be easier to read.

## 4. After Refactoring: The Main Method Tells the Business Story

The functions below reuse the types defined in section 3. They preserve the conditions, rounding, I/O ordering, and return value of the original example.

~~~typescript
function validateCheckoutRequest(request: CheckoutRequest): void {
  if (request.lines.length === 0) {
    throw new Error("Cart is empty");
  }
  if (!request.customer.active) {
    throw new Error("Customer is inactive");
  }
}

function calculateSubtotalVnd(lines: OrderLine[]): number {
  return lines.reduce(
    (subtotalVnd, line) =>
      subtotalVnd + line.unitPriceVnd * line.quantity,
    0
  );
}

function applyGoldDiscountVnd(
  subtotalVnd: number,
  customer: Customer
): number {
  const isEligible =
    customer.tier === "GOLD" &&
    customer.active &&
    customer.points >= 500;

  return isEligible ? Math.round(subtotalVnd * 0.9) : subtotalVnd;
}

function calculateDeliveryFeeVnd(
  deliveryZone: CheckoutRequest["deliveryZone"]
): number {
  return deliveryZone === "REMOTE" ? 50_000 : 0;
}

function calculateCheckoutTotalVnd(
  request: CheckoutRequest
): number {
  const subtotalVnd = calculateSubtotalVnd(request.lines);
  const discountedSubtotalVnd = applyGoldDiscountVnd(
    subtotalVnd,
    request.customer
  );
  const deliveryFeeVnd = calculateDeliveryFeeVnd(
    request.deliveryZone
  );

  return discountedSubtotalVnd + deliveryFeeVnd;
}

async function checkoutOrder(
  request: CheckoutRequest,
  dependencies: CheckoutDependencies
): Promise<CheckoutResult> {
  validateCheckoutRequest(request);
  const totalVnd = calculateCheckoutTotalVnd(request);

  await dependencies.inventory.reserve(request.lines);
  const orderId = await dependencies.orders.save({
    customerId: request.customer.id,
    totalVnd
  });
  await dependencies.receipts.send({
    orderId,
    email: request.customer.email,
    totalVnd
  });

  return { orderId, totalVnd };
}
~~~

**How to read the result:** `checkoutOrder()` now shows work at the **orchestration layer**: validate inputs, calculate total, reserve stock, save, send receipt, return result. Anyone interested in GOLD rule details can open `applyGoldDiscountVnd()`; anyone who only needs the checkout flow does not need to read loyalty point conditions.

Several points are intentionally preserved:

- **Empty cart is checked before inactive customer**; if both are invalid, the first error message remains `"Cart is empty"`.
- Discount applies only to **subtotal**, using `Math.round` **before** adding delivery fee; it does not accidentally discount shipping by 10%.
- `reserve → save → send` still executes sequentially; if `reserve` fails, `save` and `send` are not called.
- `orderId` is obtained from the save operation and used in the receipt as before.
- Pure calculation functions are not turned into places that write data or send emails.

Switching the `for` loop to `reduce` in the example keeps the subtotal snippet short and clear; in a real refactor, verify number types, addition order, and edge cases. To minimize change surface when needed, you can **keep the original loop** inside `calculateSubtotalVnd()`; Extract Function does not require rewriting the algorithm.

## 5. Naming Steps: Names Must Explain *Why*

Function names are the primary tool enabling Extract Function to improve readability. A good name compresses detail into a **trustworthy concept**; a poor name forces readers to open the function and guess.

| Confusing Name | Why It Is Weak | Clearer Intent Name | Condition for the Name to Be Honest |
| --- | --- | --- | --- |
| `step1()` | Only states position in a sequence | `validateCheckoutRequest()` | Function actually validates checkout conditions |
| `doMath()` | Does not say what quantity is computed | `calculateSubtotalVnd()` | Returns item subtotal, before other fees |
| `checkVip()` | "VIP" and "check" lack a contract | `isEligibleForGoldDiscount()` | Returns boolean eligibility per GOLD policy |
| `fixPrice()` | Does not say what adjustment happens | `applyGoldDiscountVnd()` | Returns discounted price per GOLD rule |
| `handleZone()` | Missing outcome | `calculateDeliveryFeeVnd()` | Calculates delivery fee, does not orchestrate shipping |
| `saveEverything()` | Scope is vague | `saveOrder()` | Saves only the order or matches exact repository action |
| `notify()` | Unclear notification kind | `sendReceipt()` | Actually sends receipt, has side effect |

### 5.1. Names Express Conditions, Not Syntax

~~~typescript
// Name describes only the expression.
function checkThreeFields(customer: Customer): boolean {
  return customer.tier === "GOLD" &&
    customer.active &&
    customer.points >= 500;
}

// Name states the business rule.
function isEligibleForGoldDiscount(
  customer: Customer
): boolean {
  return customer.tier === "GOLD" &&
    customer.active &&
    customer.points >= 500;
}
~~~

However, do not extract every `if` into a boolean function. Extract when the condition represents **a domain concept** that is likely to change, needs explanation, or obscures the main flow. If a condition is simply `if (items.length === 0)`, extracting `isListEmpty(items)` may only increase navigation steps.

### 5.2. Names Must Be Honest About Side Effects and Abstraction Level

Do not name a database-writing function `getOrder()`, and do not name a pure calculation `sendTotal()`. In many projects, `calculate`/`compute` suggest pure value calculation, whereas `save`/`send`/`reserve` signal external effects. These conventions are **communication expectations** and must match team contracts.

Look at the call site:

~~~typescript
// Still hard to read despite splitting into multiple functions:
check(request);
const x = doPrice(request);
await processA(x);
await processB(x);

// Expresses sequence and responsibility:
validateCheckoutRequest(request);
const totalVnd = calculateCheckoutTotalVnd(request);
await inventory.reserve(request.lines);
await orders.save({ customerId: request.customer.id, totalVnd });
~~~

Good names also match the **abstraction level** of the caller. An orchestrating method should not mix `sendReceipt()` with very low-level operations like `buffer[2] = value`, unless that detail is genuinely necessary to understand the flow.

## 6. Controlling Data Crossing Function Boundaries

To extract properly, identify every variable the code block **reads from outside**, **writes to outside**, and **mutates in place**. A sign of a well-bounded helper is that its inputs and results can be described without relying on much hidden state.

| Boundary Type | Example | Assessment |
| --- | --- | --- |
| **Values in → value out** | `calculateSubtotalVnd(lines): number` | Usually easy to test, easy to understand, low coupling |
| **Business object in → domain result** | `calculateCheckoutTotalVnd(request): number` | Reasonable if that data is actually needed; see if input can be narrowed |
| **Reading many unrelated local variables** | `step(a,b,c,d,e,f)` | Likely wrong extraction scope or data not grouped by concept |
| **Mutating outer variables via closure** | `updateTotal()` silently modifies `totalVnd` | Easy to miss changed data; consider returning a value |
| **Performing I/O, returning effect result** | `orders.save(data): Promise<id>` | Reasonable if side effect is explicit in name/contract |

### 6.1. Do Not Push State Outside Just to Extract

Unhelpful example:

~~~typescript
let totalVnd = 0;

function updateTotal(): void {
  // Reads request from closure and mutates outer totalVnd.
  totalVnd = request.lines.reduce(
    (sum, line) => sum + line.unitPriceVnd * line.quantity,
    0
  );
}

updateTotal();
~~~

In this illustration, `request` lives in the enclosing scope. `updateTotal()` has two hidden dependencies: reading `request` and writing `totalVnd`. When there is no special state requirement, a `calculateSubtotalVnd(request.lines)` function that **takes data and returns a result** is easier to understand.

Do not mechanically turn every function into a pure function. Operations such as reserving stock and saving orders **inherently require side effects**; what matters is that they sit at clear boundaries and are not hidden inside functions named `calculate`.

### 6.2. When Too Many Parameters Appear

Suppose after extracting we get:

~~~typescript
calculateQuote(
  customerTier,
  customerPoints,
  customerActive,
  subtotalVnd,
  deliveryZone,
  couponCode,
  orderCreatedAt
);
~~~

This can signal that values belong to **concepts** like `Customer`, `Cart`, `PromotionContext`, or `PricingPolicy`. Consider grouping related parameters into a meaningful type/object, or adjusting the function boundary. Do not create a giant `Context` just to avoid declaring parameters; that easily turns into **Long Parameter List** and vague dependencies under a new wrapper.

If extracting a group of lines requires passing in and returning many state variables (`subtotal`, `total`, `isValid`, `error`, `index`), that block may not yet represent an independent intent. Re-examine the boundary or use a result object aligned with a domain concept.

## 7. Preserving Behavior with Tests Before and After Refactoring

Refactoring is a **structural** change with the expectation that **observable behavior does not change**. Behavior includes not only return values, but also **exceptions, call order, invocation counts, persisted data, and interactions with dependencies**.

### 7.1. Business Case Table to Lock Down

Under the hypothetical rules of the example:

| Customer / Delivery | Item Subtotal | Discount | Delivery Fee | Expected Total |
| --- | ---: | ---: | ---: | ---: |
| STANDARD, LOCAL | 200,000 | 0 | 0 | **200,000 VND** |
| GOLD active, 500 points, LOCAL | 200,000 | 20,000 | 0 | **180,000 VND** |
| GOLD active, 500 points, REMOTE | 200,000 | 20,000 | 50,000 | **230,000 VND** |
| GOLD active, **499** points, REMOTE | 200,000 | 0 | 50,000 | **250,000 VND** |
| GOLD **inactive**, REMOTE | Any | Not computed | Not computed | **Throws error**, no I/O |
| Empty cart | 0 | Not computed | Not computed | **Throws error**, no I/O |

The **499/500 points** boundary test is especially valuable: even changing `>=` to `>` while moving code breaks the rule, even though the new method looks very readable.

### 7.2. Testing Behavior on the Public API

Vitest example. Types and `checkoutOrder()` are those defined above; the test snippet assumes they are imported from the corresponding module in the codebase.

~~~typescript
import { describe, expect, it } from "vitest";

describe("checkoutOrder", () => {
  it("calculates GOLD remote total and preserves side-effect order", async () => {
    const events: string[] = [];
    const dependencies: CheckoutDependencies = {
      inventory: {
        reserve: async () => { events.push("reserve"); }
      },
      orders: {
        save: async () => {
          events.push("save");
          return "order-123";
        }
      },
      receipts: {
        send: async () => { events.push("send"); }
      }
    };
    const request: CheckoutRequest = {
      customer: {
        id: "customer-1",
        email: "customer@example.test",
        tier: "GOLD",
        active: true,
        points: 500
      },
      deliveryZone: "REMOTE",
      lines: [
        { productId: "item-1", unitPriceVnd: 100_000, quantity: 2 }
      ]
    };

    const result = await checkoutOrder(request, dependencies);

    expect(result).toEqual({
      orderId: "order-123",
      totalVnd: 230_000
    });
    expect(events).toEqual(["reserve", "save", "send"]);
  });
});
~~~

In practice, add tests for standard customers, points below threshold, empty cart, inactive customer, and failures of each dependency. Specifically:

- `reserve` fails ⇒ neither `save` nor `send` is called.
- `save` fails ⇒ `send` is not called.
- `send` fails ⇒ the current checkout call also fails **after the order was saved**, just as before refactoring.

The last point is **existing behavior to record**, not advice on transaction design. A real system may need outbox, retries, idempotency, or compensation; that is a **separate architectural change** with different tests and requirements. Do not sneak new transactional behavior into a PR whose purpose is Extract Function.

### 7.3. Characterization Tests When Specifications Are Missing

For legacy code without tests, you can write **characterization tests** to record how the system actually behaves on key cases. However, if old behavior **violates requirements**, a test recording it does not make that behavior right: consult the business owner and separate bug fixes from refactoring whenever feasible.

Pricing and side-effect tests provide stronger evidence than merely comparing method length before and after.

## 8. Step-by-Step Extract Function/Method Workflow

Do not slice an entire function at once and only then run tests. An easier-to-review sequence:

1. **Confirm the contract:** note inputs, outputs, boundary rules, side effects, ordering, and key error messages.
2. **Mark named phases:** pick only line groups with clear intent and reasonably clean data boundaries.
3. **Protect behavior:** add/run relevant tests, especially error-prone branches and side effects.
4. **Start with the lowest-risk block:** usually pure calculations (like `calculateSubtotalVnd`) before touching I/O operations.
5. **Apply Extract Function with semantics-aware tooling** if available, then inspect parameters, local variables, return values, and names.
6. **Name by purpose:** read the calling function like prose. If you still only have `doPart1` and `doPart2`, rethink the boundaries.
7. **Run tests/typecheck and inspect diff** after each small change; check that side effects were neither moved, duplicated, nor dropped.
8. **Repeat if beneficial:** continue extracting pricing policy; stop once the main method is clear and sub-functions are cohesive.
9. **Evaluate practical impact:** where do you find and edit a delivery fee change now? Did dependency coupling decrease?

**Not every step must** be its own commit, yet keep diffs small enough to pinpoint bugs if tests fail.

### 8.1. Technical Pitfalls When Extracting

| Risk | Example | How to Control |
| --- | --- | --- |
| **Changing order** | Calculating fee after saving the order when it was previously calculated before | Keep order of calculations affecting data and I/O |
| **Changing boundary conditions** | `points >= 500` becomes `points > 500` | Test 499, 500, 501; inspect diff |
| **Changing rounding point** | Rounding after adding delivery fee instead of after discount | Test odd prices and rounding rules |
| **Duplicating side effects** | Calling `reserve()` both inside helper and outside | Define explicit side-effect boundaries; test call counts |
| **Changing error precedence** | Merging validation so inactive error appears before empty cart error | Test error/exception order if observable |
| **Hiding implicit dependencies** | Sub-function reads global config, current time, or closure variables | Pass needed dependencies explicitly |
| **Altering async semantics** | Forgetting `await` or switching to `Promise.all` | Keep sequence and semantics unless asked to change |
| **Handling transactions improperly** | Extracting a function and adding retry/rollback at the same time | Treat that as a separate task; avoid scope creep |

Extracting functions is not a license to ignore **call overhead, allocations**, or hot-path performance. For most application logic, readability comes first; for processing millions of items or latency-sensitive loops, benchmark before/after if overhead could be significant.

## 9. When Should You Stop Extracting?

A sign of good refactoring is knowing when to **stop**. Consider pausing when:

- **The expression is already clear:** `if (items.length === 0)` can be clearer than `if (isEmpty(items))` if there is no domain concept behind it.
- **Lines are tightly coupled within one algorithm:** splitting every calculation step into separate helpers can force readers to jump constantly across files.
- **Names add no meaning:** `processPartA()` and `processPartB()` merely shift complexity elsewhere.
- **The sub-function needs too much state:** 8–10 parameters or many variables passed in and out likely mean the boundary was chosen poorly.
- **The extracted function is used once, very short, and hides no detail:** it may not add readability, reuse, or testability value.
- **Refactoring crosses public/transaction boundaries:** moving code might change call ordering, consistency, or access control.
- **New names/functions expose unnecessary details to other classes:** shrinking lines in one class while raising system-wide coupling may not be an improvement.

**A function can be long and still reasonable** if it implements a cohesive, easy-to-follow algorithm, is accurately named, is well-tested, and splitting cost outweighs benefits. Treat Long Method as a **diagnostic signal**, not an absolute law.

## 10. Relationship to Other Code Smells

Extract Function can reveal—yet does not by itself fix—all design issues:

| Related Smell | What Can Be Revealed During Extraction? | Where to Look Next |
| --- | --- | --- |
| **Large Class** | After extraction, one class still owns multiple independent responsibility groups | Inspect the whole class; consider **Extract Class** if boundaries fit |
| **Duplicate Code** | Two functions in two flows compute the same item pricing policy | Verify identical rules before sharing the calculation |
| **Feature Envy** | New helper reads only fields of `Customer` to decide promotion eligibility | Determine whether the rule belongs to `Customer` or a `PricingPolicy` |
| **Shotgun Surgery** | Changing one policy requires editing multiple services/files | Inspect change history and business knowledge ownership |
| **Mysterious Name** | Names like `calc2` and `checkFlag` hide step intent | Name by actual output/behavior and contract |

For instance, `calculateCheckoutTotalVnd()` still inspects `Customer` properties directly. That might be a **Feature Envy suspicion**, yet moving the logic onto `Customer` is only right if that object **genuinely owns** the eligibility rule. If discounts vary by campaign, a `PricingPolicy` might fit better. Do not create a new class simply because you noticed another smell while refactoring a Long Method.

Similarly, merging code purely because syntax looks alike can wrongly couple independent business rules. Each refactoring direction requires its own evidence.

## 11. Analysis and Extraction Exercises

### Exercise A — Naming Steps

Read the simplified function:

~~~typescript
async function process(report: Report, deps: Dependencies) {
  if (!report.ownerId) throw new Error("Owner required");
  if (report.rows.length === 0) throw new Error("No rows");

  const csv = report.rows
    .map(row => row.join(","))
    .join("\n");

  const destination = deps.pathFor(report.ownerId);
  await deps.storage.write(destination, csv);
  await deps.notifications.send(report.ownerId, destination);
}
~~~

Assume `Report` contains `ownerId: string`, `rows: string[][]`; `Dependencies` provides `pathFor`, `storage.write`, `notifications.send`. The CSV snippet only illustrates flow and **does not handle CSV value escaping**; a real system needs a library or proper CSV serialization rules to preserve data integrity.

Identify at least two blocks with **intent-based** names, and state each block's parameters and side effects. You might propose:

| Block | Candidate Name | Rationale |
| --- | --- | --- |
| Two input checks | `validateReportForExport(report)` | One step checking export preconditions |
| Converting rows to CSV | `serializeReportToCsv(report.rows)` | Pure data transformation; easy to unit test |
| Resolving path | `buildReportDestination(ownerId)` or keep `deps.pathFor` | Determines storage target; name must reflect real contract |
| Writing and notifying | Keep `storage.write` then `notifications.send` visible in orchestrator | Effect order is valuable information for readers |

**Note:** you do not have to extract writing and sending into a vague `finish()` function. If extracted, the name must convey both effects and their order while preserving error behavior.

### Exercise B — Spotting a Refactor That Can Change Behavior

Before:

~~~typescript
const discountedVnd = Math.round(subtotalVnd * 0.9);
const totalVnd = discountedVnd + shippingFeeVnd;
~~~

A proposed refactor:

~~~typescript
function calculateTotalVnd(
  subtotalVnd: number,
  shippingFeeVnd: number
): number {
  return Math.round((subtotalVnd + shippingFeeVnd) * 0.9);
}
~~~

Question: the new name looks clear, yet does the function preserve behavior? **No.** The new code applies the discount to **the shipping fee as well**; previously only the item subtotal was discounted. With `subtotalVnd = 200_000` and `shippingFeeVnd = 50_000`, the original result is **230,000 VND**, whereas the new result is **225,000 VND**.

A version preserving the original rule:

~~~typescript
function calculateTotalAfterItemDiscountVnd(
  subtotalVnd: number,
  shippingFeeVnd: number
): number {
  const discountedSubtotalVnd = Math.round(subtotalVnd * 0.9);
  return discountedSubtotalVnd + shippingFeeVnd;
}
~~~

This example shows that a good name **does not prove code is right**; tests and semantic checks before/after are required.

### Exercise C — Should This Be Extracted?

A function contains only:

~~~typescript
function isEmptyCart(cart: { lines: OrderLine[] }): boolean {
  return cart.lines.length === 0;
}
~~~

If this condition appears only once in `checkout` and readers grasp it immediately, writing `cart.lines.length === 0` directly can work fine. If "cart is considered empty" is a more complex **domain rule** (for instance, ignoring canceled lines), `isCartEmpty()` can be an appropriate boundary. **Business rules and comprehension value** matter more than helper length.

## 12. Checklist Before Completing Extract Function

- [ ] Each sub-function has **one intent expressible by a name**, not just `stepN`.
- [ ] The main method expresses **the processing sequence** at a relatively consistent abstraction level.
- [ ] Parameters, return values, and mutated state are explicit; no accidental hidden dependencies.
- [ ] Pure calculation functions do not silently perform I/O or mutate external state.
- [ ] Boundary conditions, `if` ordering, rounding timing, and return values are preserved.
- [ ] `await` order, dependency call counts, written data, and exception behavior remain accurate.
- [ ] Meaningful tests and relevant typecheck/build checks have been run or planned for verification.
- [ ] New names reflect **actual business rules and contracts**, not merely syntax.
- [ ] Rules with different semantics were not merged solely due to similar code.
- [ ] The benefit of each new function outweighs added navigation, coupling, and parameter costs.

**Remember:** Extract Function/Method succeeds when it helps readers see **the intent of each step**, know **where to make changes**, and **verify that behavior remains intact**. With Long Method, the useful question is not "how many functions should I split this into?" but "which responsibilities can be accurately named with clear enough boundaries to change safely?". Naming by intent, locking behavior with tests, and stopping once the flow is clearer is evidence-based refactoring, rather than mechanical editing.
