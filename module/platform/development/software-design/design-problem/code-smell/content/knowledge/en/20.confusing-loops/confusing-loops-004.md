# Choosing Collection Operations or Transformation Pipelines When They Clarify Intent

A loop may compute the right result yet remain hard to read because it simultaneously **filters elements, calculates values, groups items, checks conditions, mutates state, and sorts results**. Maintainers must track multiple temporary variables, several `continue` branches, and an accumulator updated in different ways. This is one manifestation of **Confusing Loops**.

Collection operations such as `filter`, `map`, `reduce`, `find`, `some`, `every`, and `flatMap` can make intent clearer: *what is selected*, *what it becomes*, *how it is combined*. However, a long chain of calls, one with side effects, or one that allocates many intermediate arrays can sometimes be harder to understand than a `for...of` loop with well-named variables.

This lesson belongs to the **Confusing Loops** chapter in the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. The module trains learners to identify code smells such as Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery, verify them with context, tests, and metrics, and choose appropriate refactorings rather than making mechanical edits. The focus here is:

> **Choose collection operations or transformation pipelines when they clearly expose business steps, preserve behavior, and reduce reading effort; keep an explicit loop when it better expresses algorithms, ordering, early exit, or local mutation.**

There is no requirement that “every loop must be replaced with functional programming.” The goal is reducing **cognitive load and maintenance risk**, not minimizing occurrences of the `for` keyword.

## 1. When Does a Loop Become Confusing?

**Confusing Loops** does not simply mean a loop with many lines. The problem usually lies in **readers struggling to determine the invariants, purpose, and side effects of each iteration**.

Common signs include:

- **Multiple responsibilities at once:** one loop filters order statuses, calculates prices, updates a cache, and sends notifications.
- **Multiple interdependent accumulators:** `count`, `total`, `lastIndex`, `currentGroup`, and `shouldStop` change across several branches.
- **Deeply nested branches or hard-to-follow `continue`/`break`:** you have to trace every path to know which elements get processed.
- **External data mutation:** a loop named like a query mutates the input array, caller objects, or shared state.
- **Unnecessary index variables:** using `for (let i = 0; ...)` solely to grab each element when position is unneeded.
- **Duplicated transformations across places:** each service manually filters, maps, and validates the same policy, inviting Duplicate Code.
- **Unclear termination conditions:** nested loops with a flag set to simulate breaking out of the outer loop.

A long loop composed of named steps and clear conditions **is not necessarily a smell**. Conversely, a three-line `reduce` accumulating a complex object, mutating multiple fields, and performing I/O can be far harder to understand.

### 1.1. Key Diagnostic Questions

When reading a loop, try answering each question in one sentence:

1. What is the **input set**? Does element order matter?
2. Does the loop **filter**, **transform**, **group**, **search**, **check a condition**, or **execute side effects**?
3. Must it **traverse everything**, or stop as soon as a result is found?
4. Is any state **mutated outside the loop's scope**?
5. Do the operations have **side effects, exceptions, or asynchrony**?
6. Are there real **time/memory complexity** constraints?
7. If split into multiple steps, would readers see the **business intent** more clearly?

If you must read an entire loop just to learn that its job is “calculate paid revenue by region,” naming and separating steps can add significant value.

## 2. Picking the Right Collection Operation for the Business Question

| Purpose | Usually Suitable Operation | Output | Things to Watch |
| --- | --- | --- | --- |
| Select elements matching a condition | `filter(predicate)` | Array of retained elements | Iterates all elements; does not stop at the first match |
| Turn each element into another value | `map(transform)` | Array with corresponding elements | Avoid mutating source objects unless the contract allows it |
| Sum or fold state | `reduce(reducer, initial)` | Single accumulated value | Complex accumulators can make code hard to read |
| Find the first element | `find(predicate)` | Element or `undefined` | Stops at the first matching element |
| Check if at least one element matches | `some(predicate)` | Boolean | Stops early upon encountering `true` |
| Check if every element passes | `every(predicate)` | Boolean | Stops early upon encountering `false` |
| Turn each element into 0, 1, or many elements | `flatMap(transform)` | Single-level flattened array | Does not automatically flatten arbitrary depth |
| Sort | `sort(compare)` or `toSorted(compare)` where supported | Reordered array | `sort` **mutates the array in place**; ordering and tie-breaks are contractual |
| Group or index | `Map`, loop with named accumulator, or suitable grouping API | Group/key → data | `reduce` is not required for every grouping task |
| Conditional stop, stateful or sequential async | `for...of` / explicit loop | Depends on algorithm | Often clearer than chains and gives better side-effect control |

These are **design suggestions**, not a one-to-one syntax replacement table. For example, `find` is only right if you want **the first element in input order**; when you need the highest-priority element, another criterion must be established.

### 2.1. Distinguishing “Data” from “Actions”

A `filter(...).map(...)` chain usually fits when each step **describes a data transformation**. If the loop actually needs to **send individual messages, update transactions, or await network calls**, it may be more of a **workflow** than a collection transformation. In that case, `for...of` with clear step names and explicit error handling can be easier to understand.

Do not write:

~~~ts
// Anti-pattern: using map solely to perform side effects.
orders.map((order) => {
  audit(order);
  return undefined;
});
~~~

When sequential execution with side effects is needed, a loop can express it more accurately:

~~~ts
for (const order of orders) {
  audit(order);
}
~~~

Here `orders` and `audit` simply illustrate a collection and a synchronous function defined in a use case. If `audit` is asynchronous, `await` and an appropriate error policy are needed—not just swapping `map` for `forEach`.

## 3. Running Example: Paid Revenue Report by Region

Suppose a system needs to generate a revenue report from orders. Illustrative rules:

- **Include only orders with `status === "paid"`**; `pending` and `refunded` orders are excluded.
- Each line amount is `unitPriceCents × quantity`.
- Each order total equals the sum of its lines; each region total equals the sum of paid orders in that region.
- **A region with paid orders that have empty carts still appears with a total of 0** in the illustrative report.
- Results are **sorted by descending total**, breaking ties by ascending region code.
- Money is represented in **cents**, and inputs are validated at the boundary: quantities are positive integers, unit prices are non-negative, and all additions/multiplications stay within JavaScript's safe integer range.

This is a **simplified reporting example**, not covering partial refunds, taxes, exchange rates, shipping fees, historical settlements, or accounting adjustments. When those rules appear, establish the right data source and revenue-recognition policy before refactoring.

### 3.1. Shared Data Types

~~~ts
// revenue-types.ts
export type Region = "north" | "central" | "south";
export type OrderStatus = "paid" | "pending" | "refunded";

export type OrderLine = Readonly<{
  unitPriceCents: number;
  quantity: number;
}>;

export type Order = Readonly<{
  id: string;
  region: Region;
  status: OrderStatus;
  lines: readonly OrderLine[];
}>;

export type RevenueRow = Readonly<{
  region: Region;
  totalCents: number;
}>;
~~~

These types define **data shape at compile time**, not a substitute for runtime checks if inputs come from JSON or untrusted sources. In the reporting example, input validation is assumed to happen at the boundary so data validation does not get mixed into collection-processing intent.

### 3.2. Before: One Loop Doing Multiple Jobs

~~~ts
// revenue-before.ts
import {
  type Order,
  type Region,
  type RevenueRow,
} from "./revenue-types";

export function revenueByRegionBefore(
  orders: readonly Order[]
): RevenueRow[] {
  const totals = new Map<Region, number>();

  for (const order of orders) {
    if (order.status !== "paid") {
      continue;
    }

    let orderSubtotalCents = 0;
    for (const line of order.lines) {
      orderSubtotalCents +=
        line.unitPriceCents * line.quantity;
    }

    const currentCents = totals.get(order.region) ?? 0;
    totals.set(
      order.region,
      currentCents + orderSubtotalCents
    );
  }

  const rows: RevenueRow[] = [];
  for (const [region, totalCents] of totals) {
    rows.push({ region, totalCents });
  }

  rows.sort(
    (a, b) =>
      b.totalCents - a.totalCents ||
      a.region.localeCompare(b.region)
  );
  return rows;
}
~~~

This function is not wrong; the loop uses a `Map` and relatively clear accumulator names. However, to understand the work, readers still have to trace **order filtering**, **subtotal calculation**, **grouping**, **converting Map to array**, and **sorting** sequentially. As revenue calculation rules grow more complex, those responsibilities risk crowding into one block.

**Signal for improvement:** we can describe several parts as steps with clear business names, while keeping a loop for grouping if that remains the easiest to read.

## 4. After: Short Pipeline Combined with a Purposeful Loop

We do not have to write the entire function with `reduce`. We choose:

1. `filter` to select paid orders.
2. `map` to turn each order into a revenue entry by region.
3. `for...of` with `Map` for controlled **grouping**.
4. `Array.from` to convert groups into report rows.
5. `sort` on the **newly created array**, so input data is not mutated.

~~~ts
// revenue.ts
import {
  type Order,
  type OrderLine,
  type Region,
  type RevenueRow,
} from "./revenue-types";

function subtotalCents(lines: readonly OrderLine[]): number {
  return lines.reduce(
    (sum, line) =>
      sum + line.unitPriceCents * line.quantity,
    0
  );
}

function isPaid(order: Order): boolean {
  return order.status === "paid";
}

export function revenueByRegion(
  orders: readonly Order[]
): RevenueRow[] {
  const paidAmounts = orders
    .filter(isPaid)
    .map((order) => ({
      region: order.region,
      amountCents: subtotalCents(order.lines),
    }));

  const totals = new Map<Region, number>();
  for (const { region, amountCents } of paidAmounts) {
    totals.set(
      region,
      (totals.get(region) ?? 0) + amountCents
    );
  }

  return Array.from(
    totals,
    ([region, totalCents]): RevenueRow => ({
      region,
      totalCents,
    })
  ).sort(
    (a, b) =>
      b.totalCents - a.totalCents ||
      a.region.localeCompare(b.region)
  );
}
~~~

### 4.1. Why Did the Example Intentionally Keep `for...of`?

A `reduce` grouping into a `Map` also works, but forces deciding whether to mutate the accumulator or repeatedly build a new Map. The snippet:

~~~ts
const totals = new Map<Region, number>();
for (const { region, amountCents } of paidAmounts) {
  totals.set(
    region,
    (totals.get(region) ?? 0) + amountCents
  );
}
~~~

very directly expresses **“add the amount to the corresponding region group.”** `totals` is strictly **local** state inside the function, never returned directly to callers; mutating the Map here is **owned and bounded**. There is no need to fight mutation at all costs.

### 4.2. How Does the Pipeline Help Maintenance?

| Question When Reading | Before | After |
| --- | --- | --- |
| Which orders are included? | Inspect `continue` branch in loop | `filter(isPaid)` |
| How is an order's amount computed? | Read inner loop and sum variable | `subtotalCents(order.lines)` |
| What does intermediate data mean? | Variable `orderSubtotalCents` scoped inside loop | `paidAmounts`: each paid entry |
| How are orders grouped by region? | Mixed into the order-iteration loop | Separate block with `Map` |
| Where is the output formatted? | `rows`-building loop at end of function | `Array.from(...)` creating report rows |
| Where is output order guaranteed? | `rows.sort` | `sort` at end of pipeline |

Clarity comes from **boundaries between steps and naming**. It does not come from deleting every loop. For large inputs or hot paths, the earlier version allocates fewer intermediate arrays and may still be the better choice; weigh performance evidence in Section 11.

### 4.3. Transformation Steps Diagram

~~~mermaid
flowchart LR
    A["Order list"] --> B["filter: paid orders only"]
    B --> C["map: region + subtotalCents"]
    C --> D["for...of + Map: sum revenue by region"]
    D --> E["Array.from: RevenueRow[]"]
    E --> F["sort: total desc, region asc"]
    F --> G["Report"]
~~~

Each box is a step with a **distinct purpose**. If we later want to change the policy for “which orders count toward revenue,” we know the filter step; if we want to change sorting, we know the final step. That is the practical benefit of expressing bounded transformation chains.

## 5. Verifying Before-and-After Behavior with Tests

Refactoring a loop can change **element order, filter conditions, empty-list handling, callback invocation counts, or rounding locations**. Therefore, a test net with independent business expectations is needed before switching.

### 5.1. Vitest Suite for the Refactored Pipeline

Example using `revenue.ts` and `revenue-types.ts` above:

~~~ts
// revenue.test.ts
import { describe, expect, it } from "vitest";
import { revenueByRegion } from "./revenue";
import { type Order } from "./revenue-types";

const orders: Order[] = [
  {
    id: "p-1",
    region: "north",
    status: "paid",
    lines: [
      { unitPriceCents: 1_500, quantity: 2 },
      { unitPriceCents: 500, quantity: 1 },
    ],
  },
  {
    id: "p-2",
    region: "south",
    status: "paid",
    lines: [{ unitPriceCents: 2_500, quantity: 1 }],
  },
  {
    id: "not-paid",
    region: "south",
    status: "pending",
    lines: [{ unitPriceCents: 99_999, quantity: 1 }],
  },
  {
    id: "refunded",
    region: "north",
    status: "refunded",
    lines: [{ unitPriceCents: 99_999, quantity: 1 }],
  },
  {
    id: "p-3",
    region: "north",
    status: "paid",
    lines: [{ unitPriceCents: 600, quantity: 2 }],
  },
  {
    id: "p-empty",
    region: "central",
    status: "paid",
    lines: [],
  },
];

describe("revenueByRegion", () => {
  it("counts only paid orders, sums lines, and groups regions correctly", () => {
    expect(revenueByRegion(orders)).toEqual([
      { region: "north", totalCents: 4_700 },
      { region: "south", totalCents: 2_500 },
      { region: "central", totalCents: 0 },
    ]);
  });

  it("has clear semantics for empty carts and empty lists", () => {
    expect(revenueByRegion([])).toEqual([]);
    expect(revenueByRegion([
      { id: "e", status: "paid", region: "south", lines: [] },
    ])).toEqual([
      { region: "south", totalCents: 0 },
    ]);
  });

  it("breaks revenue ties by ascending region code", () => {
    const tied: Order[] = [
      {
        id: "b",
        region: "south",
        status: "paid",
        lines: [{ unitPriceCents: 1_000, quantity: 1 }],
      },
      {
        id: "a",
        region: "north",
        status: "paid",
        lines: [{ unitPriceCents: 500, quantity: 2 }],
      },
    ];
    expect(revenueByRegion(tied)).toEqual([
      { region: "north", totalCents: 1_000 },
      { region: "south", totalCents: 1_000 },
    ]);
  });

  it("does not mutate the input list", () => {
    const snapshot = JSON.stringify(orders);
    revenueByRegion(orders);
    expect(JSON.stringify(orders)).toBe(snapshot);
  });
});
~~~

These tests cover **filtering, summation, ordering, empty cases, and non-mutation of input**. They do not prove every monetary edge case is handled. In real systems, test boundary validation, large numbers, time-based policies, and distinctions among `paid`, `refunded`, partial refunds, or adjusted statuses.

### 5.2. Comparing Old and New Implementations on the Same Data

When both implementations share the same contract, **differential tests** can be used:

~~~ts
import { expect, it } from "vitest";
import { revenueByRegionBefore } from "./revenue-before";
import { revenueByRegion } from "./revenue";
import { type Order } from "./revenue-types";

it("matches legacy implementation results on known cases", () => {
  const scenarios: readonly (readonly Order[])[] = [
    [],
    [
      {
        id: "paid-north",
        region: "north",
        status: "paid",
        lines: [{ unitPriceCents: 1_000, quantity: 2 }],
      },
    ],
    [
      { id: "skip", region: "south", status: "pending", lines: [] },
      { id: "empty", region: "central", status: "paid", lines: [] },
    ],
  ];

  for (const scenario of scenarios) {
    expect(revenueByRegion(scenario))
      .toEqual(revenueByRegionBefore(scenario));
  }
});
~~~

This provides additional evidence of **preserving existing behavior**. If the legacy implementation has a bug and the new one copies that bug, differential tests still pass. Therefore, always maintain **independent policy-driven expected tests** like Section 5.1, not just comparisons between two implementations.

### 5.3. Preserving “Observability” Means More Than Identical Output Arrays

For loops with side effects, check:

- Are log/audit/database functions called **the same number of times**?
- Is execution **order** preserved?
- If the callback throws on the third element, are subsequent elements still processed?
- Does it stop early as before?
- Does it mutate objects still held by the caller?
- Does it start async tasks concurrently instead of sequentially?

If any of these change, refactoring has gone beyond “just clarifying a loop”; confirm the contract or separate it into a dedicated functional change.

## 6. Distinguishing `filter`, `find`, `some`, and `every`

These operations have similar names, yet **their stopping semantics and outputs differ**.

### 6.1. Need the First Element: `find`, Not `filter()[0]`

~~~ts
type User = Readonly<{
  id: string;
  active: boolean;
}>;

function firstActive(users: readonly User[]): User | undefined {
  return users.find((user) => user.active);
}
~~~

`find` clearly expresses: **pick the first element matching the condition** and stop as soon as it is found. In contrast, `users.filter((u) => u.active)[0]` typically scans everything to allocate an array even though only one element is needed.

Order matters: if two users are active, `find` returns the one appearing earlier in the input list. If you need the highest-priority user, `find` on an unsorted list **does not satisfy** that contract on its own.

### 6.2. Need to Know If At Least One Matches: `some`

~~~ts
function hasAnyOverdue(invoices: readonly {
  dueAtMillis: number;
  paid: boolean;
}[], nowMillis: number): boolean {
  return invoices.some(
    (invoice) => !invoice.paid &&
      invoice.dueAtMillis < nowMillis
  );
}
~~~

`some` returns `true` upon hitting a matching element and can stop early. There is no need to build a `filter(...)` list and check `length > 0` if only a boolean is needed.

### 6.3. Need All Elements Valid: `every`

~~~ts
function allPositiveQuantities(
  lines: readonly { quantity: number }[]
): boolean {
  return lines.every(
    (line) =>
      Number.isSafeInteger(line.quantity) &&
      line.quantity > 0
  );
}
~~~

**Watch empty arrays:**

- `[].some(predicate)` returns `false`.
- `[].every(predicate)` returns `true` (*vacuous truth*).

If business rules state “an order must have at least one line **and** all quantities positive,” `every` alone is **not enough**:

~~~ts
function hasValidNonEmptyLines(
  lines: readonly { quantity: number }[]
): boolean {
  return lines.length > 0 &&
    lines.every(
      (line) =>
        Number.isSafeInteger(line.quantity) &&
        line.quantity > 0
    );
}
~~~

Switching from `for` to `every` while forgetting the “non-empty” check can seriously alter behavior.

## 7. `map` and `flatMap`: Clarifying an Element's Output

`map` fits when **each input element produces exactly one output element**. `flatMap` fits when one element can produce **0, 1, or many elements** and results are concatenated into a one-dimensional array.

### 7.1. Transforming Each Line Into a DTO

~~~ts
type SaleLine = Readonly<{
  sku: string;
  unitPriceCents: number;
  quantity: number;
}>;

type DisplayLine = Readonly<{
  label: string;
  amountCents: number;
}>;

function toDisplayLines(
  lines: readonly SaleLine[]
): DisplayLine[] {
  return lines.map((line) => ({
    label: line.sku,
    amountCents: line.unitPriceCents * line.quantity,
  }));
}
~~~

The transformation has one clear job: data line → display line. If cancelled lines must be filtered out first, use `filter(...).map(...)` and name the predicate.

### 7.2. One Order Having Multiple Lines: `flatMap`

~~~ts
type OrderWithLines = Readonly<{
  id: string;
  lines: readonly SaleLine[];
}>;

function saleLineReferences(
  orders: readonly OrderWithLines[]
): Array<{ orderId: string; sku: string }> {
  return orders.flatMap((order) =>
    order.lines.map((line) => ({
      orderId: order.id,
      sku: line.sku,
    }))
  );
}
~~~

`flatMap` makes clear: each order expands into **a list of order-line references**. It does not imply the processor automatically validates inventory, syncs prices, or deduplicates SKUs; those rules must be defined separately.

### 7.3. Warning: `map` Is Not a Tool for Every Side Effect

If you use `map` to mutate input objects:

~~~ts
// Anti-pattern if callers expect the input to remain intact.
const changed = lines.map((line) => {
  line.quantity += 1;
  return line;
});
~~~

`changed` is a **new array**, yet the `line` objects inside remain the **mutated original objects**. Using `map` does not automatically guarantee immutability. If the contract requires new output while preserving input, create new objects:

~~~ts
const updated = lines.map((line) => ({
  ...line,
  quantity: line.quantity + 1,
}));
~~~

For deeply nested objects, `{ ...line }` is still only a shallow copy. Whether a deep copy or immutable value objects are needed depends on actual data structure and ownership.

## 8. When to Use `reduce`, and When Not To?

`reduce` is very helpful when it clearly represents a fold with a **simple accumulator**, such as summing quantities:

~~~ts
function totalQuantity(
  lines: readonly { quantity: number }[]
): number {
  return lines.reduce(
    (sum, line) => sum + line.quantity,
    0
  );
}
~~~

This expression reads directly as “sum every `quantity`.” The initial value `0` also defines empty-array handling.

### 8.1. `reduce` with Multi-State Accumulators Can Be Less Clear

~~~ts
// Anti-pattern if state updates require heavy mental tracing:
const result = records.reduce((acc, record) => {
  if (record.active) {
    acc.count++;
    acc.sum += record.amountCents;
    if (record.amountCents > acc.max) {
      acc.max = record.amountCents;
    }
    acc.lastId = record.id;
  }
  return acc;
}, {
  count: 0,
  sum: 0,
  max: 0,
  lastId: "",
});
~~~

If business naming is clear and data is small, this can still work. However, the accumulator holds multiple coupled fields; readers must understand all of them simultaneously. It can be clearer to:

- Separate **filtering** `records.filter(isActive)` and compute needed metrics;
- Use a purposeful `for...of` loop to hold multiple local accumulators;
- Extract `summarizeActiveRecords` and write tests for edge cases;
- If the flow carries multiple responsibilities, split into named steps rather than creating a giant reducer.

**Local mutation inside `reduce` is not automatically wrong**, yet `reduce` syntax does not make it any easier to read. Choose based on clarity of purpose and invariants.

### 8.2. Not Every Grouping Needs `reduce`

Grouping revenue by region can be written with a reducer:

~~~ts
const byRegion = paidAmounts.reduce(
  (map, { region, amountCents }) => {
    map.set(
      region,
      (map.get(region) ?? 0) + amountCents
    );
    return map;
  },
  new Map<Region, number>()
);
~~~

Yet this is still **mutating a Map** with an extra `return map`. If a three-line `for...of` expresses it more clearly, there is no mandatory reason to replace it. `Map` can offer advantages over dynamic objects: key types are explicit and grouping operations are direct.

If you use `reduce` to allocate a new object on **every iteration** via spread:

~~~ts
// Can incur heavy copying when there are many items/groups.
const grouped = paidAmounts.reduce(
  (acc, item) => ({
    ...acc,
    [item.region]: (acc[item.region] ?? 0) + item.amountCents,
  }),
  {} as Record<string, number>
);
~~~

earlier object properties get copied repeatedly. With very few groups, the cost may be negligible, but do not assume this is faster or clearer than a locally constructed `Map`. Measure if the path has performance constraints.

## 9. Transformation Order Is Part of Behavior

A nicely named chain can still **alter semantics** if non-equivalent steps are swapped.

### 9.1. `filter().map()` Is Not Always Equivalent to `map().filter()`

~~~ts
type RawLine = Readonly<{
  active: boolean;
  priceText: string;
}>;

function parseActivePrices(lines: readonly RawLine[]): number[] {
  return lines
    .filter((line) => line.active)
    .map((line) => {
      const price = Number(line.priceText);
      if (!Number.isFinite(price)) {
        throw new Error("Invalid price");
      }
      return price;
    });
}
~~~

Suppose an **inactive** line has `priceText = "invalid"`. The version above **filters first**, so it never calls the parser for that line. If changed to `map(parse).filter(...)`, the parser throws on a line that was supposed to be skipped. To reorder steps, prove that callback evaluations and errors do not change what the contract requires.

**Also check business policy:** are excluded lines permitted to contain invalid data, or must all input lines be validated before filtering? That is a boundary-validation decision, not something to infer from pipeline optimization.

### 9.2. Early Exit Is Not Equivalent to Full Traversal

~~~ts
function firstFailure(
  checks: readonly (() => boolean)[]
): number | undefined {
  for (let i = 0; i < checks.length; i++) {
    if (!checks[i]()) return i;
  }
  return undefined;
}
~~~

This loop stops at the first failing check. Replacing it with `checks.map(check => check())` and then searching for `false` runs **every** callback, potentially causing extra I/O, errors, or side effects. If only the first index is needed, use `findIndex` on the array with a predicate:

~~~ts
function firstFailureIndex(
  checks: readonly (() => boolean)[]
): number | undefined {
  const index = checks.findIndex((check) => !check());
  return index < 0 ? undefined : index;
}
~~~

Both approaches stop early on failure within regular callback arrays. Add tests for **invocation count** if that is part of the contract.

### 9.3. `sort` Mutates Arrays, and `reverse` Mutates Arrays Too

~~~ts
const original = [3, 1, 2];
const sorted = original.sort((a, b) => a - b);

// original is now [1, 2, 3], because sort mutates in place.
~~~

If a function's contract forbids mutating input, allocate a separate array:

~~~ts
function sortedNumbers(values: readonly number[]): number[] {
  return [...values].sort((a, b) => a - b);
}
~~~

Some runtimes support `toSorted`, returning a new array without mutating the source. Check target environments before using this newer API. In all cases, **comparison rules, stability on equal elements, and tie-breakers** must follow the contract; avoid relying on underspecified ordering outcomes.

### 9.4. Sparse Arrays Have Their Own Semantics

In JavaScript, an array with **holes** is not the same as an array containing `undefined` at every slot. `map`, `filter`, `reduce`, and `forEach` generally skip callbacks on empty slots; `find` and some search APIs have different access semantics. `for...of` may visit empty slots as `undefined`.

In domain data validated from JSON, normalize into **dense arrays** (no holes) or explicitly define `undefined` handling. If existing code intentionally handles sparse arrays, add dedicated tests before changing the iteration construct.

## 10. Async: `forEach(async ...)` Is Not How to Await Sequentially

A common mistake when “modernizing” a loop is replacing a `for...of` loop containing `await` with `forEach(async (...) => ...)`, thinking the whole group is awaited.

### 10.1. Anti-Pattern: `forEach` Does Not Await Callback Promises

~~~ts
async function notifyAllWrong(
  users: readonly User[],
  send: (user: User) => Promise<void>
): Promise<void> {
  users.forEach(async (user) => {
    await send(user);
  });
  // The function may finish while send calls are still running.
}
~~~

`forEach` neither collects nor awaits the Promises returned by callbacks. Exceptions/rejections may not propagate as callers expect; completion order is also unguaranteed.

### 10.2. Must Run Sequentially and Stop on Error: `for...of`

~~~ts
type User = Readonly<{ id: string }>;

async function notifySequentially(
  users: readonly User[],
  send: (user: User) => Promise<void>
): Promise<void> {
  for (const user of users) {
    await send(user);
  }
}
~~~

This function waits for each iteration to finish before starting the next. If `send` rejects, the function stops and rejects; later elements **are not sent**. That may be essential for ordered workflows or steps depending on earlier results.

### 10.3. Independent Tasks Can Run Concurrently: `Promise.all`

~~~ts
async function notifyConcurrently(
  users: readonly User[],
  send: (user: User) => Promise<void>
): Promise<void> {
  await Promise.all(
    users.map((user) => send(user))
  );
}
~~~

`Promise.all` launches tasks from the Promises created inside `map`, then waits for the group to succeed or rejects when one Promise rejects. **It does not automatically cancel other tasks when one task fails.** For thousands of requests, do not run unbounded concurrency by default; use appropriate concurrency limits, backpressure, rate limits, and retries.

**Choose based on the contract:**

| Requirement | Usually Appropriate Approach |
| --- | --- |
| Next step depends on previous step | `for...of` with `await` |
| Must stop immediately on error without starting later tasks | `for...of` with `await` |
| Independent tasks, small count, parallelism allowed | `Promise.all(items.map(...))` |
| High volume, rate/connection limits | Coordinator with a **concurrency limit** |
| Want to collect all successes and failures | Consider `Promise.allSettled` with an error-aggregation policy |

Do not switch from sequential to concurrent execution under the banner of “loop refactoring.” That can change **side-effect ordering, performance, error behavior, retries, and consistency**.

## 11. Performance and Memory: Pipelines Are Not Free

In JavaScript, `filter` and `map` on arrays typically allocate **intermediate result arrays**. A chain:

~~~ts
const summary = orders
  .filter(isPaid)
  .map(toAmount)
  .filter(isPositive)
  .map(toDisplayRow);
~~~

can allocate multiple arrays and traverse elements multiple times. For a dataset of a few dozen or hundred items, this cost is usually acceptable if the code is easier to understand. For pipelines processing millions of records, allocations and GC can become substantial costs.

### 11.1. Comparison by Algorithmic Structure

| Approach | Expected Time in Reporting Example | Extra Memory | Strengths |
| --- | --- | --- | --- |
| Single `for...of` processing orders and Map | Linear in total orders + lines, plus group sorting cost | Mainly Map and results | Few intermediate arrays, easy state control |
| `filter → map → for...of Map` | Still linear in orders + lines, plus group sorting | Extra `paid` and `paidAmounts` arrays | Clear business steps, easy to test each step |
| `reduce` into Map | Linear under normal Map lookup assumptions | Map and results | Can be short, though complex accumulators hurt readability |
| Building new array via spread each iteration | Can incur high repeated copying as size grows | Many temporary arrays | Handy for small structures, watch out on hot paths |
| Repeated linear filter + find | Can approach quadratic if every item scans the whole set | Depends on implementation | Easy to write but scales poorly |

For large datasets, a `Map` or index avoids repeated linear searches:

~~~ts
// Poor fit when many lookups happen: linear scan each time.
function findPrice(
  sku: string,
  prices: readonly { sku: string; cents: number }[]
): number | undefined {
  return prices.find((item) => item.sku === sku)?.cents;
}

// When looking up repeatedly on the same set, build an index.
const priceIndex = new Map(
  prices.map((item) => [item.sku, item.cents] as const)
);
const foundPrice = priceIndex.get("sku-1");
~~~

The `prices` reference in the second example assumes it is already in scope. Choosing `Map` must account for **duplicate SKU semantics**: `new Map` retains the last occurrence's value, whereas `find` returns the first occurrence. If duplicate keys exist, switching from `find` to `Map` **does not preserve behavior** unless duplicate handling is confirmed.

### 11.2. Do Not Trade Clarity for an Unverified Speed Assumption

Evaluate on representative data:

- Element count, object sizes, and number of distinct groups;
- CPU time, allocation count, peak memory, and GC;
- End-to-end task time, including I/O if any;
- Stability under high load, not just a microbenchmark;
- Change complexity and real defect rates of the new approach.

If a `for...of` version is clearer and faster under real load, **keeping `for...of` is the right call**. If a pipeline clarifies intent without violating performance constraints, the pipeline can be worthwhile. There is no universal rule that “functional is always slow” or “functional is always fast.”

## 12. Guide for Choosing a Loop Refactoring

~~~mermaid
flowchart TD
    A["Encounter confusing loop"] --> B["Name behavior, inputs, outputs, side effects"]
    B --> C{"Is the goal pure data transformation?"}
    C -- "No" --> D["Consider for...of, workflow, state machine, or named helpers"]
    C -- "Yes" --> E{"Need early stopping?"}
    E -- "Yes" --> F["find / some / every / findIndex or explicit break"]
    E -- "No" --> G{"Are there distinct filter/transform stages?"}
    G -- "Yes" --> H["filter / map / flatMap, name each step"]
    G -- "No" --> I["Simple reduce or purposeful loop"]
    H --> J["Evaluate grouping, sorting, and intermediate data"]
    I --> J
    D --> K["Check ordering, errors, side effects, and async"]
    F --> K
    J --> K
    K --> L["Write before/after tests and measure if hot path"]
    L --> M{"Clearer and preserves contract?"}
    M -- "Yes" --> N["Accept refactoring"]
    M -- "No" --> O["Adjust or keep original loop"]
~~~

Wait — let me double check the fence marker in VI for 004 line 867-886! In VI line 867 it is `~~~mermaid` and line 886 is `~~~`. Do NOT put triple backticks inside `~~~`! Let's make sure we write exact `~~~` at line 886! Let's check the rest of 004 carefully.

### Step 1 — Name the Desired Outcome

Instead of “I want to use `reduce`,” say: **“sum paid order amounts by region, then sort descending.”** The use case name gives criteria for choosing the operation.

### Step 2 — Record Existing Behavior

List empty cases, thresholds, duplicate elements, invalid data, ordering, exceptions, and side effects. If the existing loop has bugs, note them separately to distinguish **bug fixes** from **behavior-preserving refactoring**.

### Step 3 — Choose Boundaries for Each Transformation

A pipeline is usually easy to read when each step has a clear role like `filterPaidOrders`, `toRevenueAmount`, `groupByRegion`, `sortRevenueRows`. However, **creating a function for every one-line lambda is not mandatory**; names help when they express a domain concept or non-trivial logic.

### Step 4 — Check State Handling

Does it mutate input or caller objects? Are defensive copies made where needed? Does it open mutation paths to caches or module globals? A loop using local accumulators is usually safe; a chain whose callbacks mutate shared objects can still be a Mutable Data or Global Data smell.

### Step 5 — Confirm Ordering and Async Semantics

Verify early exit, predicate evaluation order, result order, rounding points, in-place `sort` mutations, and `await` behavior. This is usually where refactors that seem like “syntax swaps” alter behavior.

### Step 6 — Evaluate via Tests and Maintenance Cost

Run characterization tests, business tests, and integration tests when I/O is involved. If performance matters, benchmark on representative load. Ask a reviewer: **looking at the new steps, can you quickly answer “which orders are counted” and “how is money aggregated”?**

## 13. Misconceptions to Avoid

**“Having `for` means it is a code smell.”** False. A short `for...of` loop with clear intent and local mutation is a great choice in many algorithms.

**“Switching to `reduce` is functional so it must be easier to read.”** No. A reducer with many fields, nested `if`s, and accumulator mutation can be harder to follow than a loop.

**“`map` never mutates.”** No. `map` creates a result array, but callbacks can still mutate source elements or global state.

**“`filter` then taking the first element equals `find` in every case.”** No. `find` stops early; `filter` builds the whole array and can invoke the predicate many more times.

**“`every` can be used to check that a list has at least one valid element.”** No. On an empty array, `every` returns `true`; add a non-empty check if business rules require it.

**“Swapping the order of `filter` and `map` does not affect results.”** Not always true: exceptions, side effects, invalid data, and evaluation order can change.

**“`forEach(async)` waits for everything to finish.”** No. `forEach` does not await callback Promises; use `for...of await` or an appropriate Promise pattern.

**“A multi-step pipeline is always faster.”** No. Intermediate arrays and allocations have costs, especially on hot paths.

**“Switching from `find` to a `Map` lookup is always equivalent.”** Not if duplicate keys exist or first-match vs. last-match selection differs.

**“Refactoring only requires totals to match.”** Insufficient if ordering, call counts, errors, or mutated state are part of the contract.

## 14. Diagnostic and Technique-Selection Exercises

### Scenario A — Find the First Overdue Order

Code uses `orders.filter(isOverdue)[0]`. Data can be very large; only the first order in an already-defined priority order is needed.

**Question:** Which operation should it switch to?

**Hint:** `find(isOverdue)` expresses the exact intent and stops early. Verify `isOverdue` has no side effects that must run on every element, and that the list already has the right priority order.

### Scenario B — Only Want to Know If Errors Exist

A function builds `invalid = lines.filter(notValid)` and returns `invalid.length > 0`. There is no need to list errors.

**Question:** What should be considered?

**Hint:** Consider `lines.some(notValid)`. If the system must collect **all** error messages or perform auditing on every line, switching to `some` skips lines after the first error; do not refactor mechanically.

### Scenario C — Report That Filters, Prices, and Groups

An 80-line loop skips unpaid orders, calculates line items, sums by region, and finally sorts. The function has no I/O.

**Question:** How can intent be clarified?

**Hint:** Separate intents: `filter(isPaid)` → `map(toAmount)` → group with `Map` → sort. Keep `for...of` in the grouping step if clearer than a complex reducer. Test empty groups, regions with no paid orders, tie-breaks, and non-mutation of input.

### Scenario D — `reduce` with 12 State Fields

A reviewer asks to convert a readable `for...of` loop into a `reduce` with an accumulator holding 12 fields, each branch updating multiple fields.

**Question:** How should you evaluate this?

**Hint:** Ask what real benefit it provides. Keeping the loop with named helpers and clear invariants, or separating responsibilities first, may be better. **Fewer lines does not mean lower cognitive load.**

### Scenario E — Sending Emails in Order

A workflow requires notification 1 to finish sending before notification 2 starts. A developer converts `for...of await` to `Promise.all(items.map(send))`.

**Question:** What changed?

**Hint:** That is a behavioral change: tasks can run concurrently, side-effect order is unguaranteed, and one task's failure does not cancel others. Keep sequential processing if required by the contract.

### Scenario F — Sorting a Cached Array

A function receives `products` from a cache and calls `products.sort(comparePrice)` for display. Other requests observe the cached order changed.

**Question:** How do you prevent this?

**Hint:** If source array order must be preserved, use `[...products].sort(comparePrice)` or `toSorted` on supported runtimes. With mutable element objects, copying the outer array alone does not isolate mutations to individual products.

### Scenario G — Indexing Prices by SKU

Old code used `prices.find((p) => p.sku === sku)` to grab the first price. A new approach builds `new Map(prices.map(...))`. Historical data sometimes has two records with the same SKU.

**Question:** Are these equivalent?

**Hint:** By default, `Map` keeps **the last record's** value for a key, unlike `find` which picks the first record. Define duplicate handling or normalize data before switching, rather than comparing time complexity alone.

### Scenario H — Inactive Line Has an Invalid Price

The old pipeline `filter(isActive).map(parsePrice)` is changed by a developer to `map(parsePrice).filter(isActive)` to “avoid iterating multiple times.”

**Question:** Is this safe?

**Hint:** Parsing prices of inactive lines may throw errors, meaning the reordering is not equivalent. Check whether the boundary requires validating every line and add a test case with an inactive line and an invalid price.

### Scenario I — Loop with `break` When Quota Is Reached

An algorithm takes jobs in order until a CPU budget is exhausted; each step reduces remaining budget. A developer suggests `jobs.map(processJob)` for brevity.

**Question:** Should you switch to `map`?

**Hint:** `map` processes every element and offers no early exit with the same semantics. An explicit loop with a clear budget variable, guard, and `break` can be easier to read and more accurate. If extracting, name a helper for the “enough budget remaining” decision and test ordering/stopping.

## 15. Checklist When Reviewing Loops and Pipelines

- [ ] Stated **a single sentence describing the business goal** of the loop.
- [ ] Distinguished filtering, transforming, folding, searching, condition checking, grouping, and side effects.
- [ ] Chose `filter`, `map`, `reduce`, `find`, `some`, `every`, and `flatMap` by semantics, not style preference.
- [ ] Considered keeping `for...of` when early exit, sequential async, or local mutation is clearer.
- [ ] Confirmed **processing order**, **short-circuiting**, exceptions, and callback invocation counts are preserved.
- [ ] Checked **empty lists, duplicate keys, numeric thresholds, and tie-breaks**.
- [ ] Checked whether `sort`/`reverse` mutates caller arrays or caches.
- [ ] Avoided `map` solely for side effects and `forEach(async)` when tasks must be awaited.
- [ ] Checked aliasing and mutation of **element objects**, not only the outer array.
- [ ] Included business-expectation tests and before/after comparison tests where appropriate.
- [ ] Measured CPU, memory, and allocations if the function is on a hot path, without inferring from code brevity.
- [ ] Evaluated post-refactor: are steps clearly named, fewer responsibilities mixed, and policy-edit locations easier to find?

### Key Takeaways

**Collection operations and transformation pipelines are tools to express intent, not goals in themselves.** Given a confusing loop, identify the behavior to preserve, separate truly independent stages into `filter`, `map`, `reduce`, or named helpers, yet keep an explicit loop where it better expresses grouping, early stopping, local mutation, or workflows. Refactoring succeeds when readers understand **which steps data flows through and why**, tests prove the contract is unchanged, and performance costs fit the context.
