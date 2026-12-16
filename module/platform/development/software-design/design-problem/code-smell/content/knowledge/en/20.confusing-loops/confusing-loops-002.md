# Analyzing a Loop That Simultaneously Filters, Transforms, Accumulates, and Updates State

An order-processing loop can perform four tasks within a few dozen lines: **skip invalid orders**, **build report export data**, **sum total revenue**, and **mark orders as exported**. When revenue is wrong, it is unclear whether the bug lies in the filter condition, the pricing formula, or the state update. When export policy needs to change, editing a single `continue` branch can alter both the report and the persisted data.

This is a signal of **Confusing Loops**: a single iteration flow carries multiple purposes with dependencies among intermediate variables, accumulators, and write operations. However, a loop doing multiple things **is not automatically bad code**. There are cases where a single pass over the data is intentional to save time/memory or preserve side-effect ordering. The goal is to **identify each responsibility, verify the contract, and choose an appropriate level of separation**, rather than converting every `for` loop into a `filter().map().reduce()` chain.

This lesson belongs to the **Confusing Loops** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module, which focuses on identifying code smells such as *Long Method*, *Large Class*, *Duplicate Code*, *Feature Envy*, and *Shotgun Surgery*, gathering evidence via context, tests, and metrics, and refactoring with verification. The direct focus here is **analyzing a loop that simultaneously filters, transforms, accumulates, and updates state**.

**Expected outcome:** after this lesson, learners can trace data flow across each iteration, identify invariants that must hold, pinpoint side-effect sites, write tests for ordering and state, distinguish behavior-preserving splits from splits that change transaction boundaries, and know when to keep a single loop while clarifying its internal structure.

## 1. Four Responsibilities That Can Intertwine in One Loop

A loop is not just a control structure. It can also be **the execution path for multiple responsibilities**.

| Responsibility | Key Question | Clues in Code | Risk If Unclear |
| --- | --- | --- | --- |
| **Filter** | Which elements are processed? | `if (...) continue`, `break`, multi-branch conditions | Skipped elements, wrong filter order, different behavior on missing data. |
| **Transform / map** | What data does a valid element become? | Price calculation, DTO creation, formatting, normalization | Unintended formula changes, direct mutation of source objects. |
| **Accumulate / reduce** | How is the overall batch result aggregated? | `total += ...`, `counts[key]++`, `results.push(...)` | Miscounting, double-counting, failing to reset state between runs. |
| **Update state (mutate / side effect)** | After processing, what changes in the original data or external world? | `order.exportedAt = ...`, DB writes, publishing events | Updating too early, mutating data elsewhere via aliases, leaving inconsistent state on mid-batch error. |

One iteration typically follows the chain:

```text
input → check conditions → compute values → append to output
                                         ↘ add to totals
                                          ↘ update source state
```

**Two things to distinguish:**

- `rows.push(row)` mutates a **local result array** just created inside the function. This is a form of mutation, but usually easy to control because the function owns the array and has not shared it yet.
- `order.exportedAt = timestamp` mutates an **input object** to which callers or other services may hold references. This is a side effect extending beyond the return value and must have an explicit contract.

The issue is not the number of `+=` operators, but that **changes with different scopes and responsibilities are placed inside the same hard-to-verify flow**.

## 2. Signs for Investigation, Not Yet a Verdict

Read a loop from the outside in and look for these signs:

1. **One `continue` condition governs multiple outcomes.** Changing the filter condition may simultaneously inflate revenue and mark additional orders.
2. **Multiple accumulators have different lifecycles.** `rows`, `totalVnd`, `countByRegion`, and `lastProcessedId` are updated together; it is unclear when each resets.
3. **A transformation depends on data outside the iteration.** The formula relies on shared config/singletons or previously accumulated totals.
4. **Inputs are mutated.** Sorting the source array, assigning element fields, deleting items while iterating, or altering an iterator.
5. **There is I/O or `await` inside the loop.** Event ordering, retries, and partial failure become part of the contract.
6. **Mix of `break`, `continue`, `return`, and exceptions.** Hard to determine which elements were processed, accumulated, and updated before early termination.
7. **A small change requires editing multiple spots in the same loop.** For instance, adding an export field touches filtering, mapping, aggregation, and marking logic.
8. **Tests only inspect the final output**, without checking mutated source data or update order.

There is no rule saying “a loop with more than three responsibilities must be split into four passes.” A streaming algorithm that needs to read millions of records once can still be good design, provided **its internal steps are explicit, its ordering contract is clear, and it is testable**.

## 3. Running Case: Single-Pass Order Data Export

Suppose a service prepares a batch export of paid orders. **Assumed specification** for the example:

1. Select only orders with `status === "paid"`, `archived === false`, and `exportedAt === null`.
2. Compute item amount as `unitPriceVnd × quantity`.
3. `gold` tier customers receive a **5% discount on the item amount**, floored to the nearest VND; `standard` tier receives no discount.
4. Each selected order produces one `ExportRow`, preserving **original appearance order** in the input list.
5. Accumulate `totalRevenueVnd` and count orders by `north`/`south`, **only for selected orders**.
6. After appending the row and adding to totals, set `order.exportedAt = timestamp` on the source object.
7. Data has already been validated at the boundary: prices/quantities are non-negative integers within a safe range, `timestamp` is a valid timestamp string per contract, and IDs and regions are valid. These are example assumptions, **not TypeScript runtime guarantees**.

Point 6 describes **the legacy behavior of the batch-preparation function**. In a real file-export/data-persistence system, marking an order as “exported” **before the file is successfully created or sent** can be a workflow bug; we will **distinguish preserving legacy behavior during refactoring from fixing the business transaction**.

### 3.1. Illustrative Data Types

```ts
type Region = "north" | "south";
type OrderStatus = "pending" | "paid" | "cancelled";
type CustomerTier = "standard" | "gold";

type Order = {
  id: string;
  status: OrderStatus;
  archived: boolean;
  exportedAt: string | null;
  region: Region;
  customerTier: CustomerTier;
  unitPriceVnd: number;
  quantity: number;
};

type ExportRow = Readonly<{
  orderId: string;
  region: Region;
  amountVnd: number;
  exportedAt: string;
}>;

type ExportSummary = Readonly<{
  rows: readonly ExportRow[];
  totalRevenueVnd: number;
  countByRegion: Readonly<Record<Region, number>>;
}>;
```

`Order.exportedAt` is an **intentionally mutable field in the current version**. `ExportRow` and `ExportSummary` are declared readonly at the TypeScript level to encourage reading the result without modifying it; this **does not deep-freeze at runtime** or protect against all aliases that could mutate objects.

### 3.2. Before Refactoring: All Tasks in a Single Loop

```ts
export function exportOrders(
  orders: Order[],
  timestamp: string
): ExportSummary {
  const rows: ExportRow[] = [];
  let totalRevenueVnd = 0;
  const countByRegion: Record<Region, number> = {
    north: 0,
    south: 0,
  };

  for (const order of orders) {
    // 1. Filter.
    if (
      order.status !== "paid"
      || order.archived
      || order.exportedAt !== null
    ) continue;

    // 2. Transform: compute price and create record.
    const subtotalVnd = order.unitPriceVnd * order.quantity;
    const discountVnd = order.customerTier === "gold"
      ? Math.floor(subtotalVnd * 0.05)
      : 0;
    const amountVnd = subtotalVnd - discountVnd;
    const row: ExportRow = {
      orderId: order.id,
      region: order.region,
      amountVnd,
      exportedAt: timestamp,
    };

    // 3. Accumulate.
    rows.push(row);
    totalRevenueVnd += amountVnd;
    countByRegion[order.region] += 1;

    // 4. Update source object state.
    order.exportedAt = timestamp;
  }

  return { rows, totalRevenueVnd, countByRegion };
}
```

In this loop, **the filter condition, discount formula, report data, three accumulations, and exported marking** all live in the same region. Each individual operation is fairly simple; the hard part is **the relationship among them**.

For instance, if someone moves `order.exportedAt = timestamp` **before the filter condition**, pending or archived orders could also get marked. If `countByRegion[...]++` is moved **before `continue`**, the summary counts unexported orders too. If price calculation is extracted without preserving when `customerTier` is read, values could change if the source is mutated.

## 4. Tracing One Pass with Concrete Numbers

Consider a list in order: a paid order in the north, an unpaid order, a gold order in the south, an archived order, and a previously exported order.

| ID | Status | Region / Tier | Price × Qty | Other Conditions | Result |
| --- | --- | --- | --- | --- | --- |
| `ORD-01` | paid | north / standard | 100,000 × 2 | Not archived, unexported | Selected: **200,000đ** |
| `ORD-02` | pending | south / standard | 60,000 × 2 | Unexported | **Skipped**, not paid |
| `ORD-03` | paid | south / gold | 150,000 × 2 | Not archived, unexported | Selected: 300,000 − 15,000 = **285,000đ** |
| `ORD-04` | paid | north / standard | 75,000 × 1 | Archived | **Skipped** |
| `ORD-05` | paid | north / standard | 90,000 × 1 | `exportedAt` already set | **Skipped** |

Result of the first call:

- `rows` contains **ORD-01 before ORD-03**.
- `totalRevenueVnd = 200_000 + 285_000 = 485_000`.
- `countByRegion = { north: 1, south: 1 }`.
- Only `ORD-01` and `ORD-03` get `exportedAt = timestamp`.
- If called **a second time with the same objects after the first call**, those two orders are no longer eligible and the new batch has **0 rows**, total **0đ**, and 0 counts for both regions.

These are the **observable invariants** that must be preserved when refactoring without changing policy. A refactor test that checks `totalRevenueVnd` without checking `exportedAt` could miss critical bugs.

### 4.1. Per-Iteration Analysis Table

| Step | Reads Input? | Creates New Output? | Modifies Accumulator? | Mutates Input? |
| --- | --- | --- | --- | --- |
| Check `status`, `archived`, `exportedAt` | Yes | No | No | No |
| Compute `subtotal` and `discount` | Yes | Local values | No | No |
| Create `ExportRow` | Yes | Yes | No | No |
| `rows.push`, add money, increment count | May read `region` | Yes, in result array | **Yes, local** | No |
| Assign `order.exportedAt` | Yes | No | No | **Yes, via source reference** |

Within the loop scope, `rows` and the aggregate variables are created fresh per call, so they normally do not leak across calls. Conversely, `Order` is owned by the caller and passed by reference: the function's side effect **does not disappear when the function returns**.

### 4.2. Data Path and Write Path

```mermaid
flowchart TD
    A["Current Order"] --> B{"paid, !archived, not exported?"}
    B -- "No" --> C["Skip / continue to next item"]
    B -- "Yes" --> D["Compute subtotal and discount"]
    D --> E["Create ExportRow"]
    E --> F["Append row + add revenue + count region"]
    F --> G["Write order.exportedAt on source object"]
    G --> H["Iterate next element"]
    C --> H
```

**Point to highlight in review:** after `E` and `F`, the report row is already formed; after `G`, the source object changes, and the filter condition for the **next** run also changes.

## 5. Questions to Ask Before Splitting a Loop

Do not start by searching for `filter()` and `reduce()`. Answer six questions first:

1. **Which inputs are eligible?** Which conditions decide whether an element is counted, included in the list, and updated?
2. **Is the transformation pure?** Does it only compute values from the element, or does it silently mutate `order`, caches, or shared counters?
3. **How do the accumulators relate?** Do all of them count over the exact same set of elements, or must one metric include skipped items?
4. **When do side effects occur?** Before or after row creation, after I/O, after validating the entire batch, or after commit?
5. **Are there ordering constraints?** Is there a requirement to preserve input order, stop early, emit events in order, or handle partial failure on error?
6. **Can input objects share aliases?** Could two slots in the array point to the same `Order`, or could objects be mutated by another callback?

### A Useful Tool: Read/Write Table

| Component | Reads | Writes | Owner to Identify |
| --- | --- | --- | --- |
| `orders` | Loop traversal | Array size unchanged in example | Caller |
| `order.status`, `archived` | Eligibility condition | None | Domain/order owner |
| `order.exportedAt` | Eligibility condition | Updated by export function | Owner of export-marking workflow |
| `order.unitPriceVnd`, `quantity`, `customerTier` | Pricing formula | None | Domain/order owner |
| `rows` | Return value | `push` | `exportOrders` call |
| `totalRevenueVnd` | Return | `+=` | `exportOrders` call |
| `countByRegion` | Return | Increment count | `exportOrders` call |
| `timestamp` | Row creation and marking | None | Caller, shared value for the batch |

From this table we see that **source state is written in only one place**, while aggregate variables are local. A safe refactoring step can start by **naming the filter and transformation logic** without changing when the source field is written.

## 6. Characterization Tests: Protecting Both Results and Side Effects

For legacy functions, write tests describing **existing behavior**. If the product wants to change policy or fix a “mark before writing file” bug, those new requirements need separate acceptance tests and changes; do not slip them in silently during a PR intended only to clarify a loop.

### 6.1. Tests Covering Filter Conditions, Ordering, and Amounts

```ts
import { expect, it } from "vitest";
import { exportOrders } from "./order-export";

it("filters, transforms, aggregates, and marks only selected orders", () => {
  const timestamp = "2026-12-01T00:00:00.000Z";
  const orders: Order[] = [
    {
      id: "ORD-01", status: "paid", archived: false,
      exportedAt: null, region: "north",
      customerTier: "standard", unitPriceVnd: 100_000,
      quantity: 2,
    },
    {
      id: "ORD-02", status: "pending", archived: false,
      exportedAt: null, region: "south",
      customerTier: "standard", unitPriceVnd: 60_000,
      quantity: 2,
    },
    {
      id: "ORD-03", status: "paid", archived: false,
      exportedAt: null, region: "south",
      customerTier: "gold", unitPriceVnd: 150_000,
      quantity: 2,
    },
    {
      id: "ORD-04", status: "paid", archived: true,
      exportedAt: null, region: "north",
      customerTier: "standard", unitPriceVnd: 75_000,
      quantity: 1,
    },
    {
      id: "ORD-05", status: "paid", archived: false,
      exportedAt: "2026-11-20T00:00:00.000Z", region: "north",
      customerTier: "standard", unitPriceVnd: 90_000,
      quantity: 1,
    },
  ];

  const summary = exportOrders(orders, timestamp);

  expect(summary).toEqual({
    rows: [
      {
        orderId: "ORD-01", region: "north",
        amountVnd: 200_000, exportedAt: timestamp,
      },
      {
        orderId: "ORD-03", region: "south",
        amountVnd: 285_000, exportedAt: timestamp,
      },
    ],
    totalRevenueVnd: 485_000,
    countByRegion: { north: 1, south: 1 },
  });

  expect(orders.map(o => o.exportedAt)).toEqual([
    timestamp,
    null,
    timestamp,
    null,
    "2026-11-20T00:00:00.000Z",
  ]);
  expect(orders.map(o => o.id)).toEqual([
    "ORD-01", "ORD-02", "ORD-03", "ORD-04", "ORD-05",
  ]);

  const second = exportOrders(orders, timestamp);
  expect(second).toEqual({
    rows: [],
    totalRevenueVnd: 0,
    countByRegion: { north: 0, south: 0 },
  });
});
```

This test uses **Vitest**; it assumes `exportOrders` and `Order` are exported from module `order-export.ts`. Code snippets in this lesson are comparative versions—**do not place identically named functions in the same file**.

### 6.2. Checking Thresholds and Rounding

Do not choose only numbers that yield exact round discounts. For example, a `gold` order with `unitPriceVnd = 19_999` and `quantity = 1`:

```text
subtotalVnd = 19_999
discountVnd = floor(19_999 × 0.05) = floor(999.95) = 999
amountVnd   = 19_999 − 999 = 19_000
```

If a refactor accidentally uses `Math.round` instead of `Math.floor`, the amount becomes **18,999đ**. If the discount is calculated on a different base, the bug may also surface only in a few cases.

### 6.3. Testing the Same Object Appearing Twice

A less obvious detail: the input list may contain **two references to the same object**.

```ts
it("an aliased repeated object is processed only once", () => {
  const repeated: Order = {
    id: "ORD-X", status: "paid", archived: false,
    exportedAt: null, region: "north",
    customerTier: "standard", unitPriceVnd: 80_000,
    quantity: 1,
  };
  const summary = exportOrders(
    [repeated, repeated],
    "2026-12-01T00:00:00.000Z"
  );

  expect(summary.rows.map(row => row.orderId)).toEqual(["ORD-X"]);
  expect(summary.totalRevenueVnd).toBe(80_000);
});
```

Because the original version **marks the object after processing the first occurrence**, the second iteration sees `exportedAt !== null` and skips it. If replaced by `orders.filter(isEligible).map(...)` before updating state, **both slots pass the filter condition**. This is an example where splitting a loop into multiple passes **can change behavior**.

**Do not infer that all orders with the same `id` must be merged.** Two distinct object references sharing an ID may represent invalid data requiring handling under a separate contract. The test here only documents **the aliasing behavior of the exact same object** in the legacy version.

## 7. Refactoring Approach 1: Keep One Loop, Extract Decisions

If the immediate goal is **making the loop easy to read while preserving side-effect ordering**, a small and easily verifiable option is moving **filtering** and **calculation** into clearly named functions, while the loop handles orchestration.

### 7.1. Pure Functions for Filtering and Transformation

```ts
function isEligibleForExport(order: Readonly<Order>): boolean {
  return order.status === "paid"
    && !order.archived
    && order.exportedAt === null;
}

function calculateExportAmountVnd(order: Readonly<Order>): number {
  const subtotalVnd = order.unitPriceVnd * order.quantity;
  const discountVnd = order.customerTier === "gold"
    ? Math.floor(subtotalVnd * 0.05)
    : 0;
  return subtotalVnd - discountVnd;
}

function toExportRow(
  order: Readonly<Order>,
  amountVnd: number,
  timestamp: string
): ExportRow {
  return {
    orderId: order.id,
    region: order.region,
    amountVnd,
    exportedAt: timestamp,
  };
}
```

**Clearly separated roles:** `isEligibleForExport` only decides whether to select; `calculateExportAmountVnd` only computes price; `toExportRow` only constructs the record. None of them write to source objects or global state.

### 7.2. Orchestration Loop Preserving Update Timing

```ts
export function exportOrders(
  orders: Order[],
  timestamp: string
): ExportSummary {
  const rows: ExportRow[] = [];
  let totalRevenueVnd = 0;
  const countByRegion: Record<Region, number> = {
    north: 0, south: 0,
  };

  for (const order of orders) {
    if (!isEligibleForExport(order)) continue;

    const amountVnd = calculateExportAmountVnd(order);
    const row = toExportRow(order, amountVnd, timestamp);

    rows.push(row);
    totalRevenueVnd += amountVnd;
    countByRegion[order.region] += 1;

    // Side effect preserved at the exact position of the legacy version.
    order.exportedAt = timestamp;
  }

  return { rows, totalRevenueVnd, countByRegion };
}
```

After this step:

- **Single pass** and **input ordering** are preserved.
- No elements are added or lost due to filtering repeatedly over the same array.
- Writing `exportedAt` still occurs **immediately after accumulating** each valid element.
- A repeated alias in input is still skipped on the later iteration, matching legacy behavior.
- Each helper can be unit-tested independently on edge cases; however, full-batch tests remain essential because the loop has side effects.

This is a form of **Extract Function** and **naming business decisions**. Not every loop containing four activities needs to be split into four passes. A short orchestration loop that is easy to trace and has a clear owner can **be a good stopping point**.

### 7.3. What This First Step Does Not Solve

`exportOrders` still both **builds a summary** and **marks the source**. A reader might expect computing a summary to be a read-only operation. If so, consider renaming to reflect the side effect, separating prepare/commit phases, or changing the workflow—but that is a separate contract decision.

When a batch is written to a file or sent over an API, “already marked” does not mean **the external destination actually received the result**. Extract Function does not solve transactions, retries, idempotency, or file-write failures.

## 8. Refactoring Approach 2: Split Into Purpose-Clear Phases

When the real requirement is **preparing data without mutating input**, validating the entire batch before committing, or using results for a preview, you can separate:

1. **Select:** choose eligible orders.
2. **Map:** create pairs of source object and `ExportRow`.
3. **Reduce:** compute revenue and counts over selected rows.
4. **Commit/update:** set `exportedAt` at an **approved boundary**.

This is a **design choice that can change behavior on failure or when sources mutate**; it should not be called a semantics-preserving refactor of the old loop by default.

### 8.1. Separating the Filter Phase, Accounting for Aliased Objects

```ts
function selectEligibleOrders(orders: readonly Order[]): Order[] {
  const selected: Order[] = [];
  const seen = new Set<Order>();

  for (const order of orders) {
    if (!isEligibleForExport(order) || seen.has(order)) {
      continue;
    }
    seen.add(order);
    selected.push(order);
  }
  return selected;
}
```

`seen` preserves a specific property of the old loop: **the same object repeated in the input is selected only once in a batch**. `Set<Order>` compares by **reference identity** rather than merging distinct objects sharing an ID.

If the domain **guarantees the input never contains duplicate aliases**, `seen` can be removed and the invariant documented at the boundary. Do not keep extra memory for an impossible case **if a strong contract already guarantees it**.

### 8.2. Preparing Rows and Summary Without Updating the Source

```ts
type PlannedRow = Readonly<{
  sourceOrder: Order;
  row: ExportRow;
}>;

type ExportPlan = Readonly<{
  plannedRows: readonly PlannedRow[];
  summary: ExportSummary;
}>;

function prepareExportPlan(
  orders: readonly Order[],
  timestamp: string
): ExportPlan {
  const plannedRows: PlannedRow[] = selectEligibleOrders(orders).map(
    order => ({
      sourceOrder: order,
      row: toExportRow(
        order,
        calculateExportAmountVnd(order),
        timestamp
      ),
    })
  );

  const totals = plannedRows.reduce(
    (acc, planned) => {
      acc.totalRevenueVnd += planned.row.amountVnd;
      acc.countByRegion[planned.row.region] += 1;
      return acc;
    },
    {
      totalRevenueVnd: 0,
      countByRegion: { north: 0, south: 0 } as Record<Region, number>,
    }
  );

  return {
    plannedRows,
    summary: {
      rows: plannedRows.map(planned => planned.row),
      totalRevenueVnd: totals.totalRevenueVnd,
      countByRegion: totals.countByRegion,
    },
  };
}

function markPlannedOrders(
  plan: ExportPlan,
  timestamp: string
): void {
  for (const planned of plan.plannedRows) {
    planned.sourceOrder.exportedAt = timestamp;
  }
}
```

The preparation phase only **reads orders** and builds rows/summary; it mutates **local** accumulators rather than `sourceOrder.exportedAt`. The update phase is **named and called explicitly**.

However, `ExportPlan` still holds `sourceOrder` by **reference**. It is not an immutable snapshot of source state; if a caller or another process mutates the order after planning, marking it may no longer match the initial condition. Real transactional guarantees require looking at **versioning/locking, retries, and idempotency** at the persistence layer.

### 8.3. Observing Before and After the Update

```ts
const timestamp = "2026-12-01T00:00:00.000Z";
const order: Order = {
  id: "ORD-PLAN", status: "paid", archived: false,
  exportedAt: null, region: "north", customerTier: "standard",
  unitPriceVnd: 120_000, quantity: 1,
};

const plan = prepareExportPlan([order], timestamp);
console.log(plan.summary.totalRevenueVnd); // 120_000
console.log(order.exportedAt);             // null

markPlannedOrders(plan, timestamp);
console.log(order.exportedAt);             // timestamp
```

This separation is very useful if the application needs a **preview**, data validation, or sending the batch to a writer **before marking as exported**. However, when and under what conditions `markPlannedOrders` is called must be designed from business rules; for example, do not promise that a file write and a DB update are atomic.

### 8.4. Difference in Error Handling

Suppose the third element has an abnormal value causing the mapper to throw an error:

- **Single-pass loop version:** the first two orders may already have `exportedAt` marked before the error occurs. There is **partial mutation**.
- **Prepare-plan-then-commit version:** errors during planning occur **before the marking operation**, so the batch's `exportedAt` fields have not been modified by the commit phase.

This can be a **very valuable improvement**, but it is also a **behavioral change on failure**. If an API or external system relies on per-item partial processing, update the contract and tests intentionally rather than claiming “splitting into filter/map/reduce is equivalent.”

## 9. Pitfalls When Turning One Loop Into Multiple Passes

### 9.1. Processing Order and Results

`filter` and `map` preserve relative ordering of selected elements on regular arrays, whereas **`sort` changes ordering**, and `Set` or `Map` have their own rules. If output requires preserving input order, capture that in a test.

A loop with `break` on encountering an invalid item is not equivalent to `filter` scanning the whole list before `reduce`; the new version may read elements the old code never touched.

### 9.2. When Is the Filter Condition Evaluated?

In the original loop, `order.exportedAt` is updated after each element. In `orders.filter(isEligibleForExport).map(...)`, **all elements are filtered before any element is marked**. With the same object referenced twice, the result differs as shown in Section 6.3's test.

Separating the filter phase also changes when other properties are read: if they use getters, proxies, or callbacks with side effects, you cannot assume early reads and late reads are equivalent.

### 9.3. Data Mutated During Iteration

```ts
const values = [1, 2, 3, 4];
for (let i = 0; i < values.length; i++) {
  if (values[i] % 2 === 0) {
    values.splice(i, 1); // Shifts indices of subsequent elements.
  }
}
console.log(values); // [1, 3] — both even numbers were removed.
```

In this example, removing `2` shifts `3` to index 1; the loop increments `i` and skips `3` (harmless because `3` is odd). Then `4` is still inspected and removed, yielding **[1, 3]**. To see the **actual skipped-element bug**, use a sequence with **two consecutive elements to remove**:

```ts
const consecutive = [1, 2, 4, 5];
for (let i = 0; i < consecutive.length; i++) {
  if (consecutive[i] % 2 === 0) {
    consecutive.splice(i, 1);
  }
}
console.log(consecutive); // [1, 4, 5] — 4 was skipped.
```

**When cleaning up code, avoid changing both the source collection mutation and the traversal algorithm simultaneously.** If business logic wants to exclude items conditionally, `filter` creates a new result array, but you must verify aliases of the original array and the mutate/do-not-mutate input contract.

### 9.4. Fewer Loops Do Not Always Mean Lower Total Cost

```ts
const selected = orders.filter(isEligibleForExport);
const rows = selected.map(order =>
  toExportRow(order, calculateExportAmountVnd(order), timestamp)
);
const totalRevenueVnd = rows.reduce(
  (sum, row) => sum + row.amountVnd,
  0
);
```

This snippet makes the stages clear, but allocates at least `selected` and `rows`. With `n` inputs and `k` selected elements, it remains linear time in `n + k` when inner operations are constant-time, yet **increases pass count and O(k) intermediate memory** compared to accumulating directly into output in one pass. In many use cases that cost is acceptable; for very large datasets or streams, consider memory limits and incremental processing.

**Do not trade correctness for “one line shorter.”** A chain of collection operators is not inherently easier to read than a `for` loop with clear responsibilities.

### 9.5. Exceptions and Side Effects in Mappers

`filter`, `map`, and `reduce` on `Array` normally invoke callbacks in specified order; however, if a callback calls an external API, mutates `order`, or throws an error, **a multi-phase pipeline has different side-effect timing**. Changing code requires inspecting everything observable: write order, audit/logs, events, exceptions, and returned data.

## 10. Loops with `await` and I/O: Do Not Accidentally Change Concurrency Semantics

A loop loading data and writing state may be processing **sequentially**:

```ts
for (const order of orders) {
  if (!isEligibleForExport(order)) continue;
  const receipt = await loadReceipt(order.id);
  await writeReceipt(receipt);
  order.exportedAt = timestamp;
}
```

In this example, each element is loaded and written in turn before being marked. **Do not automatically convert it** to:

```ts
await Promise.all(
  orders.filter(isEligibleForExport).map(async order => {
    const receipt = await loadReceipt(order.id);
    await writeReceipt(receipt);
    order.exportedAt = timestamp;
  })
);
```

The two snippets are **not equivalent in concurrency or failure semantics**:

- `Promise.all` starts multiple operations and lets them overlap; completion order **no longer follows input order**.
- If one Promise rejects, `Promise.all` rejects, but other operations **are not automatically canceled**; they may still write or mark later.
- If multiple orders share an external resource dependency, you may hit rate limits or cause lock contention.
- Calls may read shared objects/global state; interleaving across `await` exposes aliasing or scoping bugs.
- With non-idempotent writers, retries can create duplicate data even if the rows from the mapper are right.

This does not mean “always use sequential `for`.” If business rules allow parallel processing, bounded concurrency, batching, queues, or workers can be appropriate; **that is a contract and operational decision** requiring tests, not an aesthetic change to eliminate a loop.

### Transaction Boundaries and the Marking Problem

If the DB must be updated only after a successful write, a logical boundary could be:

```text
Select eligible orders
  → prepare records/values
  → write to destination per contract
  → confirm success
  → mark at persistence layer with version/idempotency condition
```

The sequence above is **a model for discussion**. Across files, databases, and message brokers, there is no single ACID transaction covering all of them by default. You may need outbox patterns, intermediate states, optimistic locking, or compensation mechanisms. **Do not turn a loop split into an exactly-once promise without proving it.**

## 11. When to Keep a Single Pass vs. Split Phases?

| Context | Pragmatic Direction | Reason |
| --- | --- | --- |
| Short loop, named selection/calculation logic, per-element update is the contract | **Keep `for`**, small Extract Function | Easy to trace, preserves order and partial progress. |
| Need to reuse filtering or pricing formulas across multiple places | **Extract pure predicates and mappers** | Single source of truth, testable independently. |
| Need to preview the list before mutating the source | **Separate prepare from commit** | Avoids mutating input during the read-only phase. |
| Need to validate **the whole batch** before writing | **Separate prepare phase** with error tests | Avoids partial mutation on preparation errors; error contract changes intentionally. |
| Must process a very large data stream | **Single-pass streaming** with clear helpers | Avoids materializing intermediate sets unnecessarily. |
| Processing has order-sensitive I/O / side effects | **Keep orchestration clear and integration-test** | Avoids altering ordering, retries, and transaction boundaries. |
| Many state variables scoped inside an overly long loop | **Extract Function / Split Variable / per-iteration Method Object** depending on data | Reduces clutter without promoting local variables to singleton Temporary Fields. |
| Each element has its own workflow/domain command | Extract **owned commands**, let the loop invoke them | Avoids hiding state-update rules inside generic utilities. |

**The value of splitting:** clarifying “what is selected,” “what is computed,” “how it is aggregated,” and “who owns state mutations.” Value is not measured merely by lines removed or new methods created.

### Trap of an Overly Generic Abstraction

```ts
function processAnything(
  items: unknown[],
  shouldSkip: (x: unknown) => boolean,
  transform: (x: unknown) => unknown,
  accumulate: (x: unknown) => void,
  mutate: (x: unknown) => void,
  mode: string
) {
  // A generic engine with vague responsibilities and error conditions.
}
```

This is an **API illustrating a suspect abstraction**, not recommended code. Replacing a messy loop with an engine taking many callbacks and a `mode` parameter can simply **hide** logic and make debugging harder. If there is a real need for a batch-processing framework with multiple consumers, define concrete contracts first—do not create a “universal” handler just to remove duplicate code.

## 12. Analyzing with Metrics and Practical Evidence

A few metrics help diagnosis, though they do not replace reading the execution path:

| Signal | What to Ask? | Limitations |
| --- | --- | --- |
| **Responsibilities in loop** | How many filter conditions, calculations, accumulators, and write sites exist? | No automatic threshold like “≥ 4 is a smell.” |
| **Count of `continue`/`break`/`return`** | Are there many exit paths making state hard to track? | One guard clause can make a loop clearer. |
| **Variables updated** | Are there many totals/counts that must stay in sync? | Mutating local variables is less risky than writing shared state. |
| **Source writes or I/O sites** | Are there multiple side effects and distinct owners? | Even a single side effect can be critical if it breaks transactions. |
| **Cyclomatic complexity** | Are branches and paths hard to test? | A low number does not prove there are no aliases/races. |
| **Bug and diff history** | Have filter edits broken totals or state? | Examine root causes; one large commit alone does not prove a smell. |
| **Coverage and mutation testing** | Do tests distinguish branches and verify side effects? | High coverage does not guarantee strong assertions. |
| **Large-data profiling** | Does phase splitting incur memory or latency costs? | Do not optimize before verifying a sensitive path. |

For example, a three-line loop calling `sendPayment` in a callback can carry huge operational risk. A 30-line loop updating local accumulators can be easy to review if well-structured and thoroughly tested.

## 13. Review Workflow for a Multi-Responsibility Loop

```mermaid
flowchart TD
    A["See loop that filters, maps, reduces, mutates"] --> B["Write input/output and state contracts"]
    B --> C["Mark all reads/writes and continue/break paths"]
    C --> D["Write tests for ordering, boundaries, aliases, errors, and repeat calls"]
    D --> E{"Must side effects stay per-element?"}
    E -- "Yes" --> F["Keep for + extract pure predicates/mappers"]
    E -- "No or need preview" --> G["Consider select → map → aggregate → commit"]
    F --> H["Compare behavior and diff"]
    G --> I["Verify new contracts for errors, mutation, transactions"]
    I --> H
    H --> J{"Tests and contracts all pass?"}
    J -- "Not yet" --> K["Investigate differences and narrow fixes"]
    K --> B
    J -- "Pass" --> L["Evaluate cost, stop when clear enough"]
```

### Action Steps

1. **Write one sentence describing the loop's purpose.** If the sentence requires multiple different verbs, separate the steps for analysis.
2. **Define the selected element set.** Specify `null` cases, statuses, ordering, and every skip condition.
3. **Map reads and writes.** Distinguish local outputs from input mutation, DB writes, or events.
4. **Record invariants.** Which rows contribute to totals, can counts duplicate, is order preserved, and which states change if a batch fails?
5. **Write characterization tests.** Cover formulas, boundary conditions, ordering, repeat calls, shared aliases, and errors if needed.
6. **Pick the smallest step.** Extracting functions for conditions and mappers may suffice; splitting the loop into multiple passes is not mandatory.
7. **If splitting phases**, analyze clearly where evaluation and update timing change; examine concurrency, transactions, and partial failure.
8. **Run typecheck/unit/integration tests according to risk and read the diff.** Verify you did not accidentally change `>=`, `Math.floor`, input order, field names, or update timing.
9. **Re-evaluate complexity.** If the pipeline increases memory or scatters logic too widely, a well-named loop may be the better option.
10. **Stop when sufficient.** Do not expand into rewriting the entire batch-processing system if the goal is simply clarifying one risky loop.

## 14. Common Mistakes When “Cleaning Up” Loops

**Turning every `for` into `filter().map().reduce()` without checking behavior.** The filter phase runs earlier than the marking phase, yielding different results for repeated aliases or mutable state.

**Aggregating over a different set than the exported set.** Reordering `continue` and `total +=` can include excluded orders in totals.

**Splitting in a way that loses ordering.** Introducing `sort` or `Promise.all` causes rows/events to no longer follow input order.

**Changing `Math.floor` or threshold comparisons during a split.** This is a policy change that can skew monetary values, not pure refactoring.

**Changing error behavior without rewriting the contract.** Preparing the whole batch before commit can prevent partial updates, but is not equivalent to per-item processing until failure.

**Letting a mapper silently mutate input.** A function named `toExportRow` should construct a row; if it also assigns `order.exportedAt`, the side effect remains hidden.

**Promoting accumulators to singleton fields.** Wanting to use multiple helpers is no reason to store `currentTotal` and `currentRows` on a shared service; this can introduce *Temporary Field*, *Global Data*, or race conditions.

**Reusing summary objects across calls.** Each export run needs properly scoped, freshly initialized accumulators; sharing arrays/Maps can leak amounts across batches.

**Assuming `Readonly` prevents runtime mutation.** TypeScript `Readonly` does not deep-freeze. An alias can still mutate objects if contracts/ownership are uncontrolled.

**Filtering then writing to DB without idempotency.** If retried after a timeout, an order can be written or emit events twice. This is a business/distributed contract that `reduce` cannot solve.

**Splitting into many phases on huge datasets without measuring cost.** Memory for intermediate arrays and streaming ability may matter; optimize based on real numbers.

**Removing an intentionally performance-tuned loop just because it is long.** If a hot path has been measured and well tested, prefer naming helpers, commenting key invariants, or adding tests before altering structure.

## 15. Exercise: Stock Alerts That Filter, Aggregate, and Mark

Inspect a function generating a list of proposed stock alerts:

```ts
type Warehouse = "hn" | "hcm";

type StockItem = {
  sku: string;
  warehouse: Warehouse;
  stock: number;
  reorderPoint: number;
  muted: boolean;
  lastAlertedAt: string | null;
};

type StockAlert = Readonly<{
  sku: string;
  warehouse: Warehouse;
  missingUnits: number;
}>;

type StockAlertBatch = Readonly<{
  alerts: readonly StockAlert[];
  totalMissingUnits: number;
  alertCountByWarehouse: Readonly<Record<Warehouse, number>>;
}>;

function buildStockAlerts(
  items: StockItem[],
  timestamp: string
): StockAlertBatch {
  const alerts: StockAlert[] = [];
  let totalMissingUnits = 0;
  const alertCountByWarehouse: Record<Warehouse, number> = {
    hn: 0, hcm: 0,
  };

  for (const item of items) {
    if (
      item.stock >= item.reorderPoint
      || item.muted
      || item.lastAlertedAt !== null
    ) continue;

    const missingUnits = item.reorderPoint - item.stock;
    alerts.push({
      sku: item.sku,
      warehouse: item.warehouse,
      missingUnits,
    });
    totalMissingUnits += missingUnits;
    alertCountByWarehouse[item.warehouse] += 1;
    item.lastAlertedAt = timestamp;
  }

  return { alerts, totalMissingUnits, alertCountByWarehouse };
}
```

Assumptions: stock and reorder point are non-negative integers; `lastAlertedAt` prevents regenerating the same alert on subsequent calls, and the example **does not actually send notifications yet**.

### Questions

1. Mark the four responsibilities: **filter, transform, accumulate, state update**. Which variables are local, and which belong to caller-owned objects?
2. If `stock === reorderPoint`, does the item generate an alert? Is changing `>=` to `>` a behavior-preserving refactor?
3. Given the input:
   - `SKU-A`, `hn`, `stock=3`, `reorderPoint=5`, not muted, not yet alerted;
   - `SKU-B`, `hcm`, `stock=5`, `reorderPoint=5`, not yet alerted;
   - `SKU-C`, `hcm`, `stock=1`, `reorderPoint=4`, `muted=true`;
   - `SKU-D`, `hn`, `stock=2`, `reorderPoint=6`, `lastAlertedAt` already set.

   What are `alerts`, `totalMissingUnits`, and `alertCountByWarehouse`?
4. Propose an Extract Function approach **without changing marking order**, then describe when alert creation and notification sending must be fully separated into distinct phases.
5. If the same `StockItem` instance appears twice in `items`, what happens with the current loop? Why might an `items.filter(...).map(...)` pipeline change the result?
6. If sending an alert over HTTP times out, **when is it right to mark `lastAlertedAt`**? Can you answer this solely from loop syntax?

### Solution Guide

**Question 1:** `if (...) continue` filters; subtracting `reorderPoint - stock` and creating `StockAlert` transforms; `alerts.push`, `totalMissingUnits +=`, and `alertCountByWarehouse[...]++` accumulate into local data; `item.lastAlertedAt = timestamp` mutates the source object.

**Question 2:** No alert is generated because `stock >= reorderPoint` is `true`. Changing `>=` to `>` would select items **right at the threshold**, changing the contract.

**Question 3:** Only `SKU-A` qualifies, with `missingUnits = 5 - 3 = 2`. Result:

```ts
{
  alerts: [{ sku: "SKU-A", warehouse: "hn", missingUnits: 2 }],
  totalMissingUnits: 2,
  alertCountByWarehouse: { hn: 1, hcm: 0 },
}
```

Only `SKU-A.lastAlertedAt` is set to `timestamp`; the other items keep their initial values. Running again immediately on the same objects, `SKU-A` is no longer eligible.

**Question 4:** You can extract:

```ts
function needsStockAlert(item: Readonly<StockItem>): boolean {
  return item.stock < item.reorderPoint
    && !item.muted
    && item.lastAlertedAt === null;
}

function makeStockAlert(item: Readonly<StockItem>): StockAlert {
  return {
    sku: item.sku,
    warehouse: item.warehouse,
    missingUnits: item.reorderPoint - item.stock,
  };
}
```

Then still use one `for...of`: check `needsStockAlert`, build `makeStockAlert`, sum/count, and **finally** mark `lastAlertedAt`. This reduces inline logic while preserving observable order. If actual notifications must succeed before marking, separate **prepare → send → confirm**, with explicit error, retry, and idempotency contracts.

**Question 5:** The first occurrence marks the object, and the second sees `lastAlertedAt !== null` and skips it. A pipeline filtering everything before marking selects both occurrences of the same reference, causing duplicate counts or sends. If an invariant ensures no duplicate object references in input, document and enforce that invariant rather than relying on it silently.

**Question 6:** It depends on **the business contract and delivery mechanism**. Marking before sending can lose alerts if sending fails; marking after sending can still double-send if a timeout occurs after the target system processed the request but before the client received confirmation. Consider delivery status, retry mechanisms, idempotency keys, outbox, or appropriate transactions; moving one statement inside a loop is not enough to solve it.

## 16. Review Checklist for Multi-Responsibility Loops

1. **Is the loop's purpose clearly stated?** Can each filter, transform, accumulate, and state-update operation be named?
2. **Is the eligibility condition properly scoped?** Are `continue`, `break`, and `return` branches understood and tested?
3. **Do accumulators share the same input set?** Are sums/counts executed before filtering or after state updates?
4. **Do transformation formulas have clear contracts?** Units, calculation order, thresholds, rounding, and missing data?
5. **Are there mutations beyond local outputs?** Source objects, aliases, caches, databases, events?
6. **Who owns write operations and write timing?** Before/after I/O, after validation, or after commit?
7. **Is output order part of the contract?** Do phase splits introduce sorting, early exit, or concurrency that changes it?
8. **Can elements point to the same object?** Are repeated aliases and duplicate IDs handled according to domain rules?
9. **When an exception occurs at element k, were earlier elements already updated?** Does phase splitting alter partial-failure semantics?
10. **Are there `await` calls or callbacks changing read/write timing?** Would `Promise.all` alter concurrency or retries?
11. **Are there tests for both outputs and side effects?** Filtering, amounts, counters, ordering, mutated sources, and repeat calls?
12. **What is the smallest refactoring option?** Keep `for` with pure helpers, or is there a genuine need to split select/map/aggregate/commit?
13. **Does multi-pass cost fit the data scale?** Are there measured streaming requirements or memory limits?
14. **Are unnecessary abstractions being introduced?** A generic utility can be harder to understand than a well-named loop.
15. **Are public contracts and errors preserved or changed intentionally?** Do not label every write-timing change a pure refactor.
16. **Is there a stopping criterion?** Is the loop clear enough, testable, and is state-update ownership explicit?

**Conclusion:** A loop that filters, transforms, accumulates, and updates state is not necessarily wrong; problems arise when **selection conditions, aggregated results, and side effects depend on each other without being clearly expressed**. Trace every read/write path, identify invariants, and test both outputs and state. **Keep a single pass with pure helpers** when ordering and per-item side effects must be preserved; **split into phases** when previews, whole-batch validation, or intentional commit-boundary changes are needed. Refactoring quality is measured by **correctness, clear responsibility, and controlled risk**, not by the number of loops or lines removed.
