# Handling Intermediate Data and Variable Scope When Extracting Functions

A long method (*Long Method*) usually does more than hold many statements. Processing steps inside it also share temporary variables, repeatedly mutate a value, or depend on results created earlier. When applying **Extract Function/Extract Method**, the real challenge is determining **which data must cross the function boundary**, **which variables should stay local**, and **which state must never be mutated accidentally**.

Within the **Long Method** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module, this lesson helps learners identify responsibility and maintainability risks, inspect context, use tests and metrics sensibly, and then pick an appropriate refactoring. Code with many intermediate variables is not automatically a bug; yet if a maintainer must trace a long chain of assignments just to understand one rule, that is a signal worth investigating.

**Lesson goal:** recognize inputs/outputs of a code block, decide when to return a single value or a result structure, distinguish local variables from shared state, and avoid bugs caused by altering variable scope, processing order, and side effects when extracting functions.

## 1. Why Intermediate Data Makes Extract Function Hard

Consider a function calculating an order total. Within the same scope, you might find:

- `subtotal`: item subtotal, produced in the first step and used by several later steps.
- `tierDiscount`: membership discount calculated from `subtotal`.
- `afterTier`: amount after membership discount, used as input for the promo coupon.
- `couponDiscount`: coupon discount, depending on `afterTier`.
- `afterDiscount`: amount after all discounts, used to compute shipping fee.
- `shippingFee` and `total`: final values returned.

When extracting the discount calculation block, some variables must pass **into** the new function, and some must come **out** so the remainder can continue. If you slice code by line count without analyzing data flow, common bugs include out-of-scope variables, parameters reassigned without callers seeing the new value, stale intermediate state, or inverted formula order.

### Four Variable Roles at an Extraction Boundary

| Role | Sign | What to Do When Extracting |
| --- | --- | --- |
| **Input** | Read inside the block, created outside the block. | Pass the required value/object via parameter or obtain it from an explicitly defined dependency. |
| **Output** | Computed/written in the block, then used afterward outside. | Return via `return`; if multiple related values exist, consider a result object with named fields. |
| **Local-only** | Declared and used entirely inside the block. | Keep as a local variable inside the new function; do not expose in the interface. |
| **Shared state / side effect** | Block modifies an external object, class field, database, log, or emits events. | Document the effect and contract; you may need to separate pure computation from state mutation before extracting. |

A variable can be both **input and output** if the block reads its current value and updates it. For primitive numbers/strings in JavaScript and TypeScript, reassigning a local parameter does not mutate the caller's variable. For objects, mutating properties can affect the object shared by the caller; these two mechanisms must be distinguished.

## 2. Mapping Dependencies Before Choosing Function Boundaries

Read the block to extract top to bottom, noting every variable **read** and **written**, including inside called helpers. A small table is often enough:

| Data | Where Created? | Where Used? | Role When Extracting Discount Block |
| --- | --- | --- | --- |
| `subtotal` | Item-summing block | Discount block, result section | **Input** to discount function |
| `membership`, `couponPercent` | Business inputs | Discount block | **Input** to discount function |
| `afterTier` | Middle of discount block | To compute coupon discount | **Local-only** |
| `tierDiscount`, `couponDiscount` | Discount block | Returned result section | **Output** |
| `afterDiscount` | End of discount block | Shipping fee and result section | **Output** |
| `shippingFee` | After discount block | Computing `total` and result section | **Outside** the extracted block |

Here is a **data-flow diagram** for the example case:

```mermaid
flowchart LR
    A["items"] --> B["subtotal"]
    B --> C["tierDiscount"]
    M["membership"] --> C
    B --> D["afterTier"]
    C --> D
    D --> E["couponDiscount"]
    P["couponPercent"] --> E
    D --> F["afterDiscount"]
    E --> F
    F --> G["shippingFee"]
    F --> H["total"]
    G --> H
```

A fitting boundary wraps the steps from `tierDiscount` through `afterDiscount`: few inputs, calculations belonging to one rule, and meaningful outputs. Conversely, pulling shipping fee into the same discount function could mix two responsibilities because fee calculation has its own rules and rate of change.

**You do not need to draw a diagram for every snippet.** For simple functions, tracking input/output/local-only roles suffices. Use diagrams when multiple assignments and branches make dependency order hard to see.

## 3. Step-by-Step Example: Extracting a Discount Block from a Long Method

Suppose a system has the following rules:

1. Item subtotal equals the sum of `unit price × quantity`, in integer Vietnamese Dong (VND).
2. `gold` members receive 5% off subtotal, rounded down to the nearest VND.
3. Promo codes deduct `couponPercent` percent **from the post-tier-discount amount**, also rounded down.
4. If the post-discount amount is 500,000 VND or more, shipping is free; otherwise the fee is 30,000 VND.
5. Valid inputs are checked before calling: non-negative unit prices and quantities, totals within JavaScript safe integers, and `couponPercent` an integer from 0 to 100.

The signature and return behavior are the current contract. During refactoring, **do not alter rules, order, rounding, or the shipping threshold**.

### 3.1. Code Before Extraction

```ts
type Membership = "regular" | "gold";

type LineItem = Readonly<{
  unitPriceVnd: number;
  quantity: number;
}>;

type OrderInput = Readonly<{
  items: readonly LineItem[];
  membership: Membership;
  couponPercent: number;
}>;

type OrderQuote = Readonly<{
  subtotalVnd: number;
  tierDiscountVnd: number;
  couponDiscountVnd: number;
  shippingFeeVnd: number;
  totalVnd: number;
}>;

function quoteOrder(input: OrderInput): OrderQuote {
  let subtotalVnd = 0;
  for (const item of input.items) {
    subtotalVnd += item.unitPriceVnd * item.quantity;
  }

  let tierDiscountVnd = 0;
  if (input.membership === "gold") {
    tierDiscountVnd = Math.floor(subtotalVnd * 0.05);
  }

  const afterTierVnd = subtotalVnd - tierDiscountVnd;
  const couponDiscountVnd = Math.floor(
    afterTierVnd * input.couponPercent / 100
  );
  const afterDiscountVnd = afterTierVnd - couponDiscountVnd;

  const shippingFeeVnd =
    afterDiscountVnd >= 500_000 ? 0 : 30_000;
  const totalVnd = afterDiscountVnd + shippingFeeVnd;

  return {
    subtotalVnd,
    tierDiscountVnd,
    couponDiscountVnd,
    shippingFeeVnd,
    totalVnd,
  };
}
```

This method is still readable, yet as promotion types and conditions grow, the discount block will expand. The problem is not "too many lines" against a fixed threshold; the risk is **two responsibilities—discount calculation and shipping—mixing across one intermediate variable flow**.

### 3.2. Identifying Inputs and Outputs Before Editing

The block to extract starts at `let tierDiscountVnd = 0` and ends at `const afterDiscountVnd = ...`.

- **Inputs:** `subtotalVnd`, `input.membership`, `input.couponPercent`.
- **Outputs:** `tierDiscountVnd`, `couponDiscountVnd`, `afterDiscountVnd`.
- **Internal variable:** `afterTierVnd` is used only to compute the coupon discount, so it does not need to be exposed outside.
- **Remainder:** `shippingFeeVnd` and `totalVnd` must continue using **afterDiscountVnd**, not `subtotalVnd`.

Choosing these outputs is driven by **what the caller genuinely needs**. If a business report did not need both discount types, you could consider returning only the remaining amount; here `OrderQuote` exposes both discounts, so refactoring must preserve them.

### 3.3. Extracting into a Function Returning a Result Object

```ts
type DiscountBreakdown = Readonly<{
  tierDiscountVnd: number;
  couponDiscountVnd: number;
  afterDiscountVnd: number;
}>;

function calculateDiscounts(
  subtotalVnd: number,
  membership: Membership,
  couponPercent: number
): DiscountBreakdown {
  const tierDiscountVnd =
    membership === "gold" ? Math.floor(subtotalVnd * 0.05) : 0;

  const afterTierVnd = subtotalVnd - tierDiscountVnd;
  const couponDiscountVnd = Math.floor(
    afterTierVnd * couponPercent / 100
  );

  return {
    tierDiscountVnd,
    couponDiscountVnd,
    afterDiscountVnd: afterTierVnd - couponDiscountVnd,
  };
}

function quoteOrder(input: OrderInput): OrderQuote {
  let subtotalVnd = 0;
  for (const item of input.items) {
    subtotalVnd += item.unitPriceVnd * item.quantity;
  }

  const {
    tierDiscountVnd,
    couponDiscountVnd,
    afterDiscountVnd,
  } = calculateDiscounts(
    subtotalVnd,
    input.membership,
    input.couponPercent
  );

  const shippingFeeVnd =
    afterDiscountVnd >= 500_000 ? 0 : 30_000;
  const totalVnd = afterDiscountVnd + shippingFeeVnd;

  return {
    subtotalVnd,
    tierDiscountVnd,
    couponDiscountVnd,
    shippingFeeVnd,
    totalVnd,
  };
}
```

In the post-refactoring example, the types `Membership`, `LineItem`, `OrderInput`, and `OrderQuote` **remain unchanged** from the previous snippet; the new code only adds `DiscountBreakdown` and `calculateDiscounts`, then replaces the discount block inside `quoteOrder`.

Benefits of returning an object with clearly named fields:

- Callers know what each value represents without relying on positional order like a long tuple.
- `afterTierVnd` is an internal detail; callers never see or modify it.
- `calculateDiscounts` can be tested independently of shipping fees and item-list iteration.
- The "calculate discounts" business boundary appears in code; reading `quoteOrder` becomes reading main steps.

However, **do not create an object just to return lots of variables callers never use**. If the number of outputs keeps climbing, re-examine the boundary: are you extracting a block holding multiple responsibilities, or is the outer API demanding too many details?

### 3.4. Verifying Intermediate Values with Tests

Vitest example. Expectations below are computed strictly from **the hypothetical rules in section 3**, not from random test runs:

```ts
import { expect, it } from "vitest";
import { quoteOrder } from "./pricing";

it("preserves discount order and rounding", () => {
  expect(quoteOrder({
    items: [{ unitPriceVnd: 500_000, quantity: 1 }],
    membership: "gold",
    couponPercent: 10,
  })).toEqual({
    subtotalVnd: 500_000,
    tierDiscountVnd: 25_000,
    couponDiscountVnd: 47_500,
    shippingFeeVnd: 30_000,
    totalVnd: 457_500,
  });
});

it("preserves shipping fee threshold", () => {
  expect(quoteOrder({
    items: [{ unitPriceVnd: 500_000, quantity: 1 }],
    membership: "regular",
    couponPercent: 0,
  }).shippingFeeVnd).toBe(0);

  expect(quoteOrder({
    items: [{ unitPriceVnd: 499_999, quantity: 1 }],
    membership: "regular",
    couponPercent: 0,
  }).totalVnd).toBe(529_999);
});

it("preserves results for odd rounding and empty cart", () => {
  const withRounding = quoteOrder({
    items: [{ unitPriceVnd: 101, quantity: 1 }],
    membership: "gold",
    couponPercent: 1,
  });
  expect(withRounding.tierDiscountVnd).toBe(5);
  expect(withRounding.couponDiscountVnd).toBe(0);
  expect(withRounding.totalVnd).toBe(30_096);

  expect(quoteOrder({
    items: [],
    membership: "regular",
    couponPercent: 0,
  }).totalVnd).toBe(30_000);
});
```

The example assumes the project exports `quoteOrder` for the test file; the earlier illustrative code needs `export` added when split into a real module. **Do not change the empty-cart case right inside refactoring** even though a 30,000 VND fee looks strange: it might be a business bug needing specification confirmation and separate handling. Characterization tests reflect current behavior, whereas acceptance tests reflect right requirements.

When comparing before/after behavior, do not compare only `totalVnd`. Two versions could return the same grand total while differing in `tierDiscountVnd` and `couponDiscountVnd`, altering figures on invoices or reports.

## 4. Handling Variables That Are Both Input and Modified

This is a common trap when pulling a calculation out:

```ts
function applyFee(amountVnd: number): void {
  amountVnd += 30_000;
}

let totalVnd = 100_000;
applyFee(totalVnd);
// totalVnd is still 100_000.
```

In JavaScript/TypeScript, parameters with primitive types like `number` hold a copy of the passed value; reassigning the parameter **does not change the caller's variable**. The clear approach:

```ts
function addFee(amountVnd: number, feeVnd: number): number {
  return amountVnd + feeVnd;
}

const totalVnd = addFee(100_000, 30_000); // 130_000
```

With objects, the situation differs:

```ts
type MutableQuote = { totalVnd: number };

function addFeeInPlace(quote: MutableQuote): void {
  quote.totalVnd += 30_000;
}

const quote = { totalVnd: 100_000 };
addFeeInPlace(quote);
// quote.totalVnd is now 130_000.
```

The `quote` parameter is a local variable referencing **the same object**; mutating object properties is visible to the caller. Accidentally switching from passing a `number` to an object, or changing a value-returning function to an in-place mutator, alters side-effect boundaries. An option that is usually easier to verify is taking unchanged inputs and **returning a new value/object**, unless the API intentionally uses mutation and the contract demands it.

### Splitting Multi-Purpose Variables (Split Variable)

```ts
let amount = subtotalVnd;
amount -= tierDiscountVnd;
amount -= couponDiscountVnd;
const shippingFeeVnd = amount >= 500_000 ? 0 : 30_000;
```

The variable `amount` sequentially means "item subtotal," "after membership," and "after coupon." Before extracting the block, clarify each stage:

```ts
const afterTierVnd = subtotalVnd - tierDiscountVnd;
const afterDiscountVnd = afterTierVnd - couponDiscountVnd;
const shippingFeeVnd =
  afterDiscountVnd >= 500_000 ? 0 : 30_000;
```

This is **Split Variable**: each name represents one stable meaning. It makes clear that `afterTierVnd` lives only within the discount section, while `afterDiscountVnd` must pass to the shipping fee step. If a value is recomputed multiple times due to side effects or clock dependencies, do not replace sequential assignments with recomputation without verifying first.

## 5. Limiting Variable Scope to Reduce Coupling

*Scope* is where a variable name can be accessed. Extracting a function changes scope, because local variables of the old function do not automatically exist inside the new one.

### 5.1. Declare at the Narrowest Useful Scope

Unnecessary example:

```ts
function evaluateOrder(input: OrderInput) {
  let couponDiscountVnd = 0;
  let afterTierVnd = 0;

  if (input.couponPercent > 0) {
    // Many unrelated statements...
    afterTierVnd = calculateAfterTier(input);
    couponDiscountVnd =
      Math.floor(afterTierVnd * input.couponPercent / 100);
  }

  // Many other statements...
}
```

If variables are used only inside the discount branch, moving them into that branch's scope limits accidental reads/writes elsewhere:

```ts
if (input.couponPercent > 0) {
  const afterTierVnd = calculateAfterTier(input);
  const couponDiscountVnd =
    Math.floor(afterTierVnd * input.couponPercent / 100);
  // Use values here or return the result explicitly.
}
```

However, if `couponDiscountVnd` is needed for a `return` outside, merely moving `const` into the `if` block makes the name **no longer exist in the outer scope**. In that case, express both branches and the return-value contract:

```ts
function couponDiscountFor(
  afterTierVnd: number,
  couponPercent: number
): number {
  if (couponPercent === 0) return 0;
  return Math.floor(afterTierVnd * couponPercent / 100);
}

const couponDiscountVnd =
  couponDiscountFor(afterTierVnd, input.couponPercent);
```

This function produces a clear output and preserves the no-coupon case. It is appropriate only if `afterTierVnd` has already been computed accurately at the call site and the calculation does not depend on other state from the old block.

### 5.2. Avoid "Promoting" Variables to Fields or Globals Just to Extract

A misguided fix is turning `afterDiscountVnd` from a local variable into `this.afterDiscountVnd` so multiple methods can see it. Doing so makes temporary state persist **beyond a single computation's lifetime**, risking overwrites when the same instance serves multiple orders or concurrent requests.

Instead of:

```ts
class PricingService {
  private afterDiscountVnd = 0;

  calculate(input: OrderInput): number {
    this.calculateDiscountStep(input);
    return this.afterDiscountVnd;
  }

  private calculateDiscountStep(input: OrderInput): void {
    // Writes to shared field as temporary storage.
    this.afterDiscountVnd = 0;
  }
}
```

Keep temporary data within one call and pass/return explicitly:

```ts
class PricingService {
  calculate(input: OrderInput): number {
    const subtotalVnd = input.items.reduce(
      (sum, item) => sum + item.unitPriceVnd * item.quantity,
      0
    );
    const breakdown = calculateDiscounts(
      subtotalVnd,
      input.membership,
      input.couponPercent
    );
    return breakdown.afterDiscountVnd;
  }
}
```

These two snippets **illustrate state structure**, not two fully functionally equivalent versions: the first uses a dummy assignment to show the risk of using fields as temporary variables; the second uses real calculations. In production refactoring, preserve the entire behavior of the original implementation.

### 5.3. Avoid Shadowing and Block-Scope Misunderstandings

```ts
let feeVnd = 30_000;
if (qualifiesForFreeShipping) {
  const feeVnd = 0; // A different variable, existing only inside the if block.
}
// Outer feeVnd is still 30_000.
```

If recomputing a fee by branch, a value-returning expression is easier to follow:

```ts
const feeVnd = qualifiesForFreeShipping ? 0 : 30_000;
```

TypeScript/JavaScript uses block scope for `let` and `const`. When moving code between blocks or functions, check for accidental same-named declarations, out-of-scope accesses, or replacing `let` with `const` before valid assignments finish.

## 6. When a Block Has Too Many Inputs or Outputs

An important signal during extraction is a new signature becoming hard to read:

```ts
function calculateEverything(
  subtotalVnd: number,
  membership: Membership,
  couponPercent: number,
  shippingZone: string,
  isHoliday: boolean,
  rewardPoints: number,
  paymentMethod: string
) {
  // Many different responsibilities...
}
```

There is no absolute rule that a function may have at most three parameters. Yet as parameter count grows, ask:

1. **Do these values describe one concept or bundle multiple responsibilities?** If discount logic does not use `shippingZone`, do not pass it just because it is on `OrderInput`.
2. **Is there a stable parameter group?** For example, `DiscountPolicy` is a real concept expressible as a type, rather than arbitrarily stuffing all data into a `context`.
3. **Do the outputs belong to the same business result?** `DiscountBreakdown` makes more sense than a tuple of three unnamed numbers, whereas an object containing shipping fee, loyalty points, and email text likely signals too wide a boundary.
4. **Are you passing a huge object just to read two properties?** That can increase coupling, hide dependencies, and make tests harder to set up.

For example, if discounts genuinely share one policy:

```ts
type DiscountPolicy = Readonly<{
  tierRate: number;
  couponPercent: number;
}>;

function calculateDiscountBreakdown(
  subtotalVnd: number,
  policy: DiscountPolicy
): DiscountBreakdown {
  const tierDiscountVnd = Math.floor(
    subtotalVnd * policy.tierRate
  );
  const afterTierVnd = subtotalVnd - tierDiscountVnd;
  const couponDiscountVnd = Math.floor(
    afterTierVnd * policy.couponPercent / 100
  );
  return {
    tierDiscountVnd,
    couponDiscountVnd,
    afterDiscountVnd: afterTierVnd - couponDiscountVnd,
  };
}
```

Switching from `membership` to `tierRate` is **an interface design decision**, not an automatic behavior-preserving step: callers must construct the right policy, rates must be validated, and the 5% discount semantics for `gold` members must hold. When a new boundary is not proven equivalent, separate it into its own step with tests.

### Should Closures Be Used to Avoid Passing Parameters?

```ts
function totalAfterTierDiscount(input: OrderInput): number {
  const subtotalVnd = input.items.reduce(
    (sum, item) => sum + item.unitPriceVnd * item.quantity,
    0
  );

  function tierDiscountVnd(): number {
    // Nested function reads subtotalVnd and input from outer scope.
    return input.membership === "gold"
      ? Math.floor(subtotalVnd * 0.05)
      : 0;
  }

  return subtotalVnd - tierDiscountVnd();
}
```

Nested functions can read variables from the enclosing scope, reducing parameter count. Yet they also make dependencies **implicit** and can retain references to mutable data longer than intended. In many cases, a separate function receiving `subtotalVnd` and needed parameters makes isolated testing and scope control clearer. Nested functions remain reasonable when small, strictly internal, and with obvious dependencies; there is no rule banning closures.

## 7. Preserving Order, Side Effects, and Control Flow

Changing variable scope is not merely fixing compiler errors. Extract Function can **alter behavior** if it shifts when data is read or written.

### 7.1. Do Not Recompute a Value If It Can Change

```ts
const inventoryCount = await inventory.getAvailable(sku);
if (inventoryCount > 0) {
  // Series of other operations...
  showAvailability(inventoryCount);
}
```

If you extract `showAvailability` and let the helper **call** `inventory.getAvailable(sku)` again, the two reads may observe two different values. Passing the already-read `inventoryCount` preserves the observation point, if that is what the original code committed to. If an atomic stock reservation decision is needed, that is a different business design requiring appropriate concurrency mechanisms.

### 7.2. Preserve Order of Interdependent Calculations

```ts
const tierDiscountVnd = Math.floor(subtotalVnd * 0.05);
const afterTierVnd = subtotalVnd - tierDiscountVnd;
const couponDiscountVnd =
  Math.floor(afterTierVnd * couponPercent / 100);
```

If moving coupon logic into a helper accidentally computes it on `subtotalVnd` instead of `afterTierVnd`, results change for orders combining both discounts. Example with 500,000 VND, `gold` member, and 10% coupon:

| Calculation Method | Tier Discount | Coupon Discount | After Discounts |
| --- | ---: | ---: | ---: |
| Correct per example rule (coupon on post-tier amount) | 25,000 VND | 47,500 VND | **427,500 VND** |
| Wrongly computing coupon on subtotal | 25,000 VND | 50,000 VND | **425,000 VND** |

Both cases compile and run. Only tests with **combined-discount inputs and boundary cases** easily catch the discrepancy. If a function rounds multiple times, collapsing calculations into one formula may not be equivalent due to rounding points.

### 7.3. Be Careful with `return`, `break`, `continue`, and `throw`

Suppose a loop stops as soon as it sees invalid data:

```ts
function findFirstInvalid(items: readonly LineItem[]): number | undefined {
  for (let index = 0; index < items.length; index++) {
    if (items[index].quantity < 0) {
      return index;
    }
  }
  return undefined;
}
```

When extracting a loop segment, preserve **early-stop semantics**. A `return` inside the extracted function exits only **the new function**, not the parent function automatically. Neither `break` nor `continue` can be moved into another function to control an outer loop directly. Replace them with **explicit return values or result types** handled by the caller:

```ts
const invalidIndex = findFirstInvalid(input.items);
if (invalidIndex !== undefined) {
  throw new Error("Invalid quantity at item index " + invalidIndex);
}
```

If the original code mutated state or returned a value before throwing, preserve exact ordering or confirm the behavior change as a separate requirement.

### 7.4. Sync, Async, and Transactions

Extracting `await` calls must preserve wait points and side-effect ordering. Moving a write into a called function while forgetting `await` can let the caller proceed before the write finishes, altering error reporting and returned state. Conversely, bundling calls into `Promise.all` to look "cleaner" can change ordering and concurrency.

For code running inside a transaction, never move writes outside the transaction boundary during Extract Method. Check transaction lifecycle, isolation, rollback, idempotency, and external events; these are part of observable contracts, not mere code details.

### 7.5. For Class Methods, Check `this` and Shared Fields

When moving a block using `this.config` or `this.repository` into a standalone function, decide how dependencies are passed. If keeping it as a method, check `this` binding/call sites; if passing the whole service into a helper, evaluate coupling. For multi-request applications, **avoid turning per-request temporary variables into fields of a singleton service** just to make extraction easier.

## 8. Choosing Refactoring Techniques by Variable Pattern

| Observed Symptom | Technique or Approach to Try | What to Verify |
| --- | --- | --- |
| A block has one clear final result | **Extract Function**, return one value | Result, rounding, and calculation order remain unchanged. |
| Block has a few results sharing business meaning | **Extract Function** with a named-field **result object** | Callers still receive all data without mixing up field order or names. |
| An `amount` variable is reused across multiple stages | **Split Variable** before extracting | Intermediate values accurately represent each step. |
| Temp variable used once for a pure, cheap calculation | Consider **Inline Variable** or **Replace Temp with Query** | Does not re-run side effects, I/O, mutable reads, or expensive work. |
| Several parameters share a stable business relationship | **Introduce Parameter Object** | Do not create a giant "context" hiding dependencies. |
| Computation mixed with state writes | Extract pure computation first, then **Extract Method** for writes | Side effects, transactions, order, and errors still match contract. |
| Block uses mutable fields across calls | Pass needed state as parameters/returns; reduce shared state | No cross-request data leaks or concurrency bugs. |

**Replace Temp with Query** is sensible only when re-invoking preserves semantics and cost is acceptable. For example, replacing `now = clock.now()` with multiple `clock.now()` calls can yield different timestamps; replacing a repository-fetched variable with repeated queries can observe changed data and raise latency. Do not apply techniques by name while ignoring context.

## 9. Practical Workflow for Safe Function Extraction

```mermaid
flowchart TD
    A["Identify Long Method and clearly nameable logic block"] --> B["List inputs, outputs, local-only, and shared state"]
    B --> C["Check callers, contracts, and existing tests"]
    C --> D{"Outputs or side effects too complex?"}
    D -- "Yes" --> E["Split variables, separate responsibilities, or add baseline tests"]
    E --> B
    D -- "No" --> F["Extract Function with explicit parameters and return"]
    F --> G["Run tests and compare before/after diff"]
    G --> H{"Committed behavior equivalent?"}
    H -- "No" --> I["Fix within step scope or revert"]
    I --> B
    H -- "Yes" --> J["Assess clarity, coupling, and stop when sufficient"]
```

A compact workflow to apply in a real codebase:

1. **State the goal in one sentence.** Example: "Extract discount calculation so `quoteOrder` reveals business steps without changing amounts."
2. **Select a block tied to one meaning.** Do not grab arbitrary lines; look for a block with relatively self-contained inputs/outputs.
3. **Write a read/write table.** Mark inputs, outputs, internals, repeated assignments, and side effects.
4. **Establish needed characterization and acceptance tests.** Cover observable outcomes, not just private helper tests.
5. **Clarify variable names before extracting if needed.** For variables changing meaning repeatedly, apply Split Variable into understandable stages.
6. **Extract Function with a low-coupling contract.** Prefer receiving needed inputs and returning explicit results; do not promote temps to fields/globals.
7. **Verify immediately after one meaningful step.** Read the diff, run tests, check warnings/compiler, inspect error branches and side effects.
8. **Evaluate result and stopping criteria.** Is the code easier to understand? Do parameters/outputs reveal a new overly broad responsibility? If the goal is met, stop.

Good refactoring does not need to turn every expression into a sub-function. Keep a block inline if extracting forces readers to jump across tiny functions without gaining clarity.

## 10. Practice Exercise

Consider the following reporting logic:

```ts
type Sale = { channel: "web" | "store"; amountVnd: number };

function summarizeSales(sales: readonly Sale[]) {
  let webAmountVnd = 0;
  let storeAmountVnd = 0;

  for (const sale of sales) {
    if (sale.channel === "web") {
      webAmountVnd += sale.amountVnd;
    } else {
      storeAmountVnd += sale.amountVnd;
    }
  }

  const totalVnd = webAmountVnd + storeAmountVnd;
  const webShare = totalVnd === 0 ? 0 : webAmountVnd / totalVnd;
  const dominantChannel = webAmountVnd >= storeAmountVnd
    ? "web"
    : "store";

  return { totalVnd, webShare, dominantChannel };
}
```

**Question 1:** If you extract the revenue-summing loop, which variables are input, output, and local-only? Should it return an unnamed two-number tuple?

**Question 2:** If `webAmountVnd` and `storeAmountVnd` are moved into fields on a singleton service so other methods can use them, what is the risk?

**Question 3:** Someone proposes returning only `totalVnd` from the helper, then computing `webShare` by iterating `sales` again. When might that proposal carry extra cost or different behavior?

**Question 4:** If the original tie rule (`webAmountVnd === storeAmountVnd`) returns `"web"`, is changing `>=` to `>` while extracting a pure refactoring?

### Suggested Solution

A fitting boundary is the channel-summing function:

```ts
type ChannelAmounts = Readonly<{
  webAmountVnd: number;
  storeAmountVnd: number;
}>;

function sumByChannel(sales: readonly Sale[]): ChannelAmounts {
  let webAmountVnd = 0;
  let storeAmountVnd = 0;

  for (const sale of sales) {
    if (sale.channel === "web") {
      webAmountVnd += sale.amountVnd;
    } else {
      storeAmountVnd += sale.amountVnd;
    }
  }

  return { webAmountVnd, storeAmountVnd };
}

function summarizeSales(sales: readonly Sale[]) {
  const { webAmountVnd, storeAmountVnd } = sumByChannel(sales);
  const totalVnd = webAmountVnd + storeAmountVnd;
  const webShare = totalVnd === 0 ? 0 : webAmountVnd / totalVnd;
  const dominantChannel = webAmountVnd >= storeAmountVnd
    ? "web"
    : "store";

  return { totalVnd, webShare, dominantChannel };
}
```

`sales` is input; `webAmountVnd` and `storeAmountVnd` are named outputs; `sale` is used only inside the loop. A `[web, store]` tuple works, yet callers must remember element order, so a named-field object is easier to verify in this context.

Promoting the two sums into shared fields can mix results across concurrent calls, leak prior request data, or create leftover state. Recomputing web total from `sales` adds another scan pass; if data is mutable or pulled from a live source, it could also yield inconsistent results between two reads. Changing `>=` to `>` alters behavior on ties, so it is **not a behavior-preserving refactoring** if the current contract favors `web`; it requires a separate business decision and test if desired.

### Minimum Tests to Consider

| Input Data | Key Outcome to Preserve |
| --- | --- |
| Empty array | Total 0; `webShare` is 0; tie-breaker remains `web` per original logic. |
| Web-only 100,000 VND | Total 100,000 VND; web share 1; channel `web`. |
| Web 100,000 VND, store 200,000 VND | Total 300,000 VND; web share `1 / 3`; channel `store`. |
| Web and store both 100,000 VND | Total 200,000 VND; web share 0.5; channel `web` due to `>=`. |
| Multiple interleaved records per channel | Channel totals are independent of record order. |

Tests must match the real business contract; this table describes **the example's behavior**, not a claim about which tie-breaker rule fits every system.

## 11. Checklist When Reviewing an Extract Function Involving Variables

Before concluding a function extraction is sound, ask:

1. **Is the logic boundary meaningful?** Does the extracted function represent a concrete responsibility or merely hide lines?
2. **Is every variable classified correctly?** Have inputs, outputs, local-only variables, and shared state been listed?
3. **Do output variables reach the caller?** Are there cases of reassigning a primitive parameter while expecting the outer variable to change?
4. **Are there subtle mutations?** Does the new function mutate an input object, field, global, repository, or emit events?
5. **Are naming and scope clear?** Is there shadowing, overly long-lived temp variables, or fields persisting across requests?
6. **Are calculation order and error handling preserved?** Especially rounding, early `return`, `throw`, `await`, and transactions.
7. **Does the new API genuinely have low coupling?** Is a huge object passed just for one value, or are unrelated values returned?
8. **Do tests protect the full contract?** Are exposed intermediate results, boundaries, side effects, and key callers verified?
9. **Do benefits outweigh indirection costs?** Does extracting make it easier for readers to spot responsibilities, change rules, and write tests?

**Conclusion:** When breaking down a *Long Method*, treat intermediate variables as **traces of data flow**. A safe extraction draws boundaries around clear responsibilities, keeps internal variables narrowly scoped, passes needed inputs, returns explicit outputs, and verifies every committed behavior. This evidence-based approach improves maintainability without turning refactoring into mechanical line-count edits.
