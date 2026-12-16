# Separating Processing Steps When Each Purpose Needs Separate Understanding

> **Chapter:** Confusing Loops  
> **Focus:** When a single loop filters, computes, updates state, builds output data, and calls external services, readers struggle to recognize the purpose of each segment as well as the impact of changing execution order. Identify steps with distinct meanings, verify data dependencies and observable behavior before deciding to split into multiple passes, named helpers, or a clear pipeline. The goal is improving maintainability, not banning loops or automatically replacing every **for** with **map/filter/reduce**.

## Learning Objectives

After this lesson, you can:

1. Identify loops that are confusing because they **mix multiple purposes** such as validation, filtering, accumulation, transformation, anomaly detection, and side effects.
2. Analyze **data flow and inter-step dependencies** to decide when splitting into multiple passes is safe and when keeping a single pass while extracting named operations is better.
3. Preserve **output order, skip conditions, early exit, error timing, mutable state, and side-effect ordering** when refactoring.
4. Choose among **Split Loop**, **Extract Function**, **Replace Loop with Pipeline**, **Introduce Explaining Variable**, named queries, or keeping the loop unchanged based on intent and workload characteristics.
5. Use tests, performance measurements, and business context to evaluate refactoring rather than applying mechanical rules based on statement or line counts.

## 1. A Confusing Loop Does Not Mean a Long Loop

Loops are a natural way to process a dataset. A twenty-line loop maintaining a clear **algorithmic invariant** can be easier to understand than three five-line loops passing intermediate state around.

Problems arise when a loop becomes a place where **decisions belonging to different responsibilities** are interleaved. To understand a single result, readers must trace multiple accumulators, **continue** and **break** conditions, output arrays, and side-effecting operations inside the same flow.

~~~typescript
for (const line of orderLines) {
  if (line.quantity <= 0) {
    issues.push({ sku: line.sku, reason: "NON_POSITIVE_QUANTITY" });
    continue;
  }

  subtotalVnd += line.unitPriceVnd * line.quantity;
  if (line.taxable) {
    taxableSubtotalVnd += line.unitPriceVnd * line.quantity;
  }
  if (line.inventoryAvailable < line.quantity) {
    shortages.push({
      sku: line.sku,
      missingUnits: line.quantity - line.inventoryAvailable
    });
  }
  previewRows.push({
    sku: line.sku,
    quantity: line.quantity,
    lineTotalVnd: line.unitPriceVnd * line.quantity
  });
}
~~~

The loop above does **at least four jobs**: classifying invalid lines, calculating totals, checking inventory, and building preview data. Each individual operation is straightforward. The difficulty is that when modifying one task, a developer must inspect conditions and state belonging to the others.

Still, it **may not need immediate splitting**: if data can only be read once, memory limits are strict, or operations must happen per element in order, keeping a single pass can be more appropriate. Diagnosis requires **execution context and tests**.

### 1.1. A Cohesive Loop Can Be Kept As Is

~~~typescript
function sumQuantities(
  lines: readonly Readonly<{ quantity: number }>[]
): number {
  let total = 0;
  for (const line of lines) {
    total += line.quantity;
  }
  return total;
}
~~~

This is a single **accumulation** pass: one purpose, one state variable, and no external side effects. Switching to **reduce** may match team conventions, but does not automatically improve correctness or clarity.

### 1.2. “Separating Steps” Has at Least Three Different Meanings

| Approach | Structural Change | When Suitable |
| --- | --- | --- |
| **Split Loop** | One multi-task loop is replaced by **multiple passes**, each with a single purpose. | Data source can be re-iterated, steps are relatively independent, and results are easy to verify. |
| **Extract Function inside the same loop** | Keep one pass, but move behaviors into named functions. | Per-item processing order must be preserved, or source is read-only-once. |
| **Pipeline** | Express filtering, transformation, grouping, or aggregation using functions and intermediate collections. | Collection-shaped data where each step has clear semantics and intermediate allocation cost is acceptable. |

These three approaches are not always equivalent. Choosing the wrong one can alter error timing, write order, or stream compatibility.

## 2. Analyzing the Purpose of Each Part Inside the Loop

Before deleting or moving statements, try naming the **outputs** and **decisions** of each section.

| Purpose | Example in Loop | Result to Preserve |
| --- | --- | --- |
| **Validation / classification** | **quantity <= 0**, record issue, skip. | Set of accepted lines and list of errors per contract. |
| **Filtering** | Use only qualifying lines. | Which items remain and in what order. |
| **Aggregation** | Sum **subtotalVnd** or count quantities. | Correct totals and rounding/unit rules. |
| **Searching** | Find the first violating item. | Which item is selected and whether it stops early. |
| **Transformation** | Build **previewRows** from valid items. | Output shape, content, and ordering. |
| **Partitioning** | Split into out-of-stock / in-stock groups. | Grouping rules and whether an item can belong to multiple groups. |
| **Mutation** | Modify fields or input array. | State ownership and impact on other aliases. |
| **I/O / side effect** | Write DB, call network, emit events, or log. | Ordering, invocation count, partial failures, retries, and idempotency. |

If a loop mixes several rows from this table, ask: **do these tasks need to know each other's results on each iteration?** If not, they are candidates for separation by purpose.

### 2.1. Start with Output Variables and Write Paths

~~~typescript
const accepted: Item[] = [];
const warnings: Warning[] = [];
let total = 0;
let highest = Number.NEGATIVE_INFINITY;

for (const item of items) {
  // ...
}
~~~

Multiple output variables are a **clue**, not sufficient proof. A single-pass algorithm returning multiple statistics may intentionally maintain **the same dataset and the same invariant**, making multi-pass splitting counterproductive.

Examine which variables **are written by which branches**, **which steps read them afterward**, and whether there are **implicit dependencies** on statement order.

### 2.2. Do Not Look Only at the Number of `if` Statements

A parser algorithm has many **if**, **switch**, **continue**, and state variables yet still serves **one purpose: parsing tokens according to a grammar**. Splitting automaton branches into independent passes would destroy its meaning.

Conversely, a ten-line loop that both updates a database and sends emails may need **responsibility** separation despite having very few branches.

### 2.3. Name by *Decision*, Not by Loop Shape

Names like **loop1**, **processItems**, and **handleData** do not clarify purpose. Names like **classifyOrderLines**, **calculateSubtotals**, **findInventoryShortages**, and **buildPreviewRows** show what each step decides and returns.

A name is most helpful when it reflects a **verified business contract**. Do not call a function **validateAllLines** if it only checks positive quantity without checking SKU, price, or purchase eligibility.

## 3. When Does Mixing Purposes Create a Real Code Smell?

Look for **explainable maintenance consequences**, rather than judging by shape alone.

### 3.1. Changing One Rule Touches Unrelated Logic

For example, a new requirement allows `quantity = 0` for promotional gift lines. When updating the filter condition, a developer must inspect subtotal, inventory, preview, and warning handling because everything sits in one loop.

When steps have separate responsibilities, extracting **valid-line classification** lets subsequent steps accept only **already-accepted data**, narrowing the scope of reasoning.

### 3.2. Temporary Variable Playing Multiple Roles

~~~typescript
let value = 0;
for (const item of items) {
  value = item.unitPriceVnd * item.quantity;
  subtotalVnd += value;
  if (item.taxable) {
    value = Math.floor(value * taxRate);
    taxVnd += value;
  }
}
~~~

**value** initially holds the line amount, then becomes the line tax; reading further makes it easy to confuse meanings. Simply splitting into **lineTotalVnd** and **lineTaxVnd** with distinct names may suffice, without necessarily creating multiple loops.

This is where **Split Temporary Variable** or **Introduce Explaining Variable** often adds value before larger structural changes.

### 3.3. Multiple `continue` Statements Hide the Effective Dataset

~~~typescript
for (const learner of learners) {
  if (!learner.active) continue;
  if (learner.isDeleted) continue;
  if (!learner.hasConsent) continue;
  // Compute scores and build report...
}
~~~

To know who appears in the report, one must read all guards. A **selectReportableLearners** function with a clear contract can make the input dataset for calculation easier to understand.

However, if the condition set is used in only one place and is very short, keeping guards at the top of the loop can also be clear. **Do not extract just to hide conditions in another file.**

### 3.4. Side Effects Interleaved with Computations

~~~typescript
for (const request of requests) {
  await repository.save(request);
  const amount = calculateAmount(request);
  await notification.send(request.id, amount);
}
~~~

Here the decision to verify first is the **execution contract**: must `save` succeed before `calculate`/`send`? If `calculate` fails, was the request already persisted? Can notifications be sent twice on retry? Splitting into three passes—**save all → calculate all → notify all**—can drastically alter behavior.

**Understand side effects before splitting a loop.**

## 4. Running Example: Reviewing Order Lines

Suppose an educational-materials platform generates an **order preview** from product lines and checks for anomalies. A single loop is doing four jobs:

1. Recording lines with invalid quantities.
2. Calculating subtotal and taxable subtotal.
3. Identifying lines with insufficient inventory.
4. Building the line list for the preview UI.

### 4.1. Illustrative Contract

To compare refactorings on solid ground, the lesson uses these assumptions:

- **OrderLine** has `sku`, **quantity**, **unitPriceVnd**, **inventoryAvailable**, and **taxable**.
- Example inputs have been validated at the boundary: `sku` is non-empty, **unitPriceVnd** and **inventoryAvailable** are non-negative integers within processing bounds; **quantity** alone can be non-positive so it gets recorded as an issue.
- Lines with **quantity <= 0** are excluded from subtotal, inventory checks, and preview; they produce an issue with reason **NON_POSITIVE_QUANTITY**.
- Lines with **quantity > 0** keep **original input order**; the example assumes no requirement to merge duplicate SKUs.
- Subtotal = sum of **unitPriceVnd × quantity** over valid lines.
- Taxable subtotal sums only valid lines with **taxable = true**; the example does not calculate tax amounts or tax rounding rules yet.
- If **inventoryAvailable < quantity**, create a shortage with **missingUnits = quantity - inventoryAvailable**. Stock shortage **does not automatically exclude** a line from preview or subtotal.
- The function is synchronous, reads input only, and returns new data; it does not write to a database, call external services, or mutate the input array.

This is a **hypothetical contract for learning how to split loops**, not a general e-commerce specification. In real systems, confirm handling of duplicate SKUs, negative quantities, currencies, inventory at quote time, and integers exceeding safe bounds.

### 4.2. Explicit Data Types

~~~typescript
type OrderLine = Readonly<{
  sku: string;
  quantity: number;
  unitPriceVnd: number;
  inventoryAvailable: number;
  taxable: boolean;
}>;

type LineIssue = Readonly<{
  sku: string;
  reason: "NON_POSITIVE_QUANTITY";
}>;

type InventoryShortage = Readonly<{
  sku: string;
  missingUnits: number;
}>;

type PreviewRow = Readonly<{
  sku: string;
  quantity: number;
  lineTotalVnd: number;
}>;

type OrderReview = Readonly<{
  subtotalVnd: number;
  taxableSubtotalVnd: number;
  issues: readonly LineIssue[];
  shortages: readonly InventoryShortage[];
  previewRows: readonly PreviewRow[];
}>;
~~~

The **Readonly** keyword restricts writes through TypeScript variables of these types, but **does not freeze objects at runtime**. The example only assumes stable input during a synchronous call; if consumers could mutate the same objects concurrently through aliases, handle ownership/snapshots separately.

### 4.3. Before Refactoring: One Pass, Four Outputs

~~~typescript
function reviewOrderBefore(
  lines: readonly OrderLine[]
): OrderReview {
  const issues: LineIssue[] = [];
  const shortages: InventoryShortage[] = [];
  const previewRows: PreviewRow[] = [];
  let subtotalVnd = 0;
  let taxableSubtotalVnd = 0;

  for (const line of lines) {
    if (line.quantity <= 0) {
      issues.push({
        sku: line.sku,
        reason: "NON_POSITIVE_QUANTITY"
      });
      continue;
    }

    const lineTotalVnd = line.unitPriceVnd * line.quantity;
    subtotalVnd += lineTotalVnd;

    if (line.taxable) {
      taxableSubtotalVnd += lineTotalVnd;
    }

    if (line.inventoryAvailable < line.quantity) {
      shortages.push({
        sku: line.sku,
        missingUnits: line.quantity - line.inventoryAvailable
      });
    }

    previewRows.push({
      sku: line.sku,
      quantity: line.quantity,
      lineTotalVnd
    });
  }

  return {
    subtotalVnd,
    taxableSubtotalVnd,
    issues,
    shortages,
    previewRows
  };
}
~~~

**Read carefully before changing:**

| Block | Purpose | Required Input | Output / Mutated Variable |
| --- | --- | --- | --- |
| **if (quantity <= 0)** | Classify and skip invalid lines. | `quantity`, `sku`. | `issues`; **continue** decision. |
| **lineTotal/subtotal** | Compute line total and overall total. | `quantity`, `unitPriceVnd`. | `subtotalVnd`. |
| **if (taxable)** | Sum the taxable portion. | `taxable`, `lineTotalVnd`. | `taxableSubtotalVnd`. |
| **if (inventoryAvailable < quantity)** | Detect inventory shortage. | `quantity`, `inventoryAvailable`, `sku`. | `shortages`. |
| **previewRows.push(...)** | Transform display data. | `sku`, `quantity`, `lineTotalVnd`. | `previewRows`. |

An invalid line is added to **issues** and then **does not** pass through the remaining four steps. An out-of-stock line is still counted in subtotal and still appears in preview. These are two behaviors easily broken when moving **continue** or **filter**.

### 4.4. Concrete Data for Predicting Results

~~~typescript
const exampleLines: readonly OrderLine[] = [
  {
    sku: "BOOK-A", quantity: 2, unitPriceVnd: 100_000,
    inventoryAvailable: 5, taxable: true
  },
  {
    sku: "VIDEO-B", quantity: 3, unitPriceVnd: 50_000,
    inventoryAvailable: 1, taxable: false
  },
  {
    sku: "BOOK-C", quantity: 0, unitPriceVnd: 70_000,
    inventoryAvailable: 7, taxable: true
  }
];
~~~

Expected result:

| Output | Value | Explanation |
| --- | --- | --- |
| **subtotalVnd** | **350,000** | BOOK-A: 200,000; VIDEO-B: 150,000; BOOK-C excluded. |
| **taxableSubtotalVnd** | **200,000** | Only BOOK-A is taxable among valid lines. |
| **issues** | BOOK-C – NON_POSITIVE_QUANTITY | `quantity = 0`. |
| **shortages** | VIDEO-B – missing 2 units | Needed 3, available 1. |
| **previewRows** | BOOK-A then VIDEO-B | Preserves order and keeps out-of-stock line. |

When refactoring, this result is **one piece of evidence checking behavior**, not enough to prove equivalence across all inputs.

## 5. Choosing Boundaries: Classify First, Then Process by Purpose

For the **synchronous, side-effect-free, re-iterable input** function in Section 4, the parts can be expressed as:

~~~text
OrderLine[]
   |
   v
classifyLines
   |------------------------> issues
   |
   v
accepted lines
   |-----------> calculateTotals
   |-----------> findInventoryShortages
   |-----------> buildPreviewRows
                         |
                         v
                    OrderReview
~~~

Key shift: **the classification step determines the valid input set once**, so subsequent steps do not need to repeat the quantity check.

### 5.1. Extracting the Classification Step

~~~typescript
type ClassifiedLines = Readonly<{
  accepted: readonly OrderLine[];
  issues: readonly LineIssue[];
}>;

function classifyLines(
  lines: readonly OrderLine[]
): ClassifiedLines {
  const accepted: OrderLine[] = [];
  const issues: LineIssue[] = [];

  for (const line of lines) {
    if (line.quantity <= 0) {
      issues.push({
        sku: line.sku,
        reason: "NON_POSITIVE_QUANTITY"
      });
    } else {
      accepted.push(line);
    }
  }

  return { accepted, issues };
}
~~~

This function **classifies by the single confirmed quantity rule**, without adding extra validation arbitrarily. **accepted** holds references to the original **OrderLine** objects without cloning each one; in this example steps run synchronously and read-only, so that fits. If callers can mutate input concurrently or hold aliases, re-examine snapshot boundaries.

### 5.2. Extracting Total Calculation

~~~typescript
type OrderTotals = Readonly<{
  subtotalVnd: number;
  taxableSubtotalVnd: number;
}>;

function calculateTotals(
  accepted: readonly OrderLine[]
): OrderTotals {
  let subtotalVnd = 0;
  let taxableSubtotalVnd = 0;

  for (const line of accepted) {
    const lineTotalVnd = line.unitPriceVnd * line.quantity;
    subtotalVnd += lineTotalVnd;
    if (line.taxable) {
      taxableSubtotalVnd += lineTotalVnd;
    }
  }

  return { subtotalVnd, taxableSubtotalVnd };
}
~~~

**Why keep both additions in the same loop?** They serve **one purpose of computing monetary totals**, using the same **lineTotalVnd** and the same line ordering. Splitting into two passes just to achieve “one variable per loop” is not necessarily clearer or cheaper.

### 5.3. Extracting Inventory Shortage Detection

~~~typescript
function findInventoryShortages(
  accepted: readonly OrderLine[]
): readonly InventoryShortage[] {
  const shortages: InventoryShortage[] = [];

  for (const line of accepted) {
    if (line.inventoryAvailable < line.quantity) {
      shortages.push({
        sku: line.sku,
        missingUnits: line.quantity - line.inventoryAvailable
      });
    }
  }

  return shortages;
}
~~~

This function **does not exclude lines** from price calculation. It only **reports inventory status**; follow-up actions (allowing backorders, blocking checkout, notifying out-of-stock) belong to other use cases and require separate specifications.

### 5.4. Extracting Preview Data Transformation

~~~typescript
function buildPreviewRows(
  accepted: readonly OrderLine[]
): readonly PreviewRow[] {
  return accepted.map(line => ({
    sku: line.sku,
    quantity: line.quantity,
    lineTotalVnd: line.unitPriceVnd * line.quantity
  }));
}
~~~

Here **map** clearly expresses **each valid input produces exactly one output row**, preserving order. If creating the preview makes HTTP/DB calls or has side effects, do not assume a pure **map** suffices.

### 5.5. Coordinator Function After Refactoring

~~~typescript
function reviewOrderAfter(
  lines: readonly OrderLine[]
): OrderReview {
  const { accepted, issues } = classifyLines(lines);
  const { subtotalVnd, taxableSubtotalVnd } =
    calculateTotals(accepted);

  return {
    subtotalVnd,
    taxableSubtotalVnd,
    issues,
    shortages: findInventoryShortages(accepted),
    previewRows: buildPreviewRows(accepted)
  };
}
~~~

Notable points:

- Step names show **the flow of data** without having to read five kinds of state at once.
- **accepted** is determined once and reused by later steps.
- Small functions have **no side effects**, making each responsibility easy to test.
- The coordinator shows **logical order**: classify first, use valid lines for the rest.
- Aggregation is still handled in one loop without forcing every addition apart.
- Input references are only read within a single synchronous call; for sources changing over time, verify snapshots.

### 5.6. Changes That Look Small Yet Break Behavior

| Change | Possible Consequence |
| --- | --- |
| Computing subtotal on original **lines**, not **accepted**. | Lines with `quantity <= 0` can corrupt the total. |
| Putting only **in-stock** lines into `accepted`. | Out-of-stock lines disappear from subtotal and preview, violating the example contract. |
| Using **filter(...).sort(...)** before building preview. | Output row order changes; **sort** also mutates the array it is called on. |
| Using a **Set** by SKU without a deduplication requirement. | Duplicate-SKU lines and original order can be lost. |
| Summing via a map structure keyed by SKU. | Lines with duplicate SKUs can overwrite each other. |
| Returning results that do not preserve **issues** in detection order. | UI/tests may display warnings in a different order. |
| Replacing **quantity <= 0** with a stricter condition in the same step. | Changes the accepted input set; this is a requirement change, not pure refactoring. |

## 6. Testing Before-and-After Behavior

A good refactor does not merely “compile”; it must **prove both versions return the required results for the same valid inputs**.

### 6.1. Regression Tests for the Running Example

~~~typescript
// Jest/Vitest; types and functions defined in Sections 4–5.
describe("reviewOrder split-loop refactoring", () => {
  const lines: readonly OrderLine[] = [
    {
      sku: "BOOK-A",
      quantity: 2,
      unitPriceVnd: 100_000,
      inventoryAvailable: 5,
      taxable: true
    },
    {
      sku: "VIDEO-B",
      quantity: 3,
      unitPriceVnd: 50_000,
      inventoryAvailable: 1,
      taxable: false
    },
    {
      sku: "BOOK-C",
      quantity: 0,
      unitPriceVnd: 70_000,
      inventoryAvailable: 7,
      taxable: true
    }
  ];

  const expected: OrderReview = {
    subtotalVnd: 350_000,
    taxableSubtotalVnd: 200_000,
    issues: [
      { sku: "BOOK-C", reason: "NON_POSITIVE_QUANTITY" }
    ],
    shortages: [
      { sku: "VIDEO-B", missingUnits: 2 }
    ],
    previewRows: [
      { sku: "BOOK-A", quantity: 2, lineTotalVnd: 200_000 },
      { sku: "VIDEO-B", quantity: 3, lineTotalVnd: 150_000 }
    ]
  };

  it("preserves the expected review result", () => {
    expect(reviewOrderBefore(lines)).toEqual(expected);
    expect(reviewOrderAfter(lines)).toEqual(expected);
  });

  it("keeps empty-input behavior", () => {
    const empty: OrderReview = {
      subtotalVnd: 0,
      taxableSubtotalVnd: 0,
      issues: [],
      shortages: [],
      previewRows: []
    };

    expect(reviewOrderBefore([])).toEqual(empty);
    expect(reviewOrderAfter([])).toEqual(empty);
  });

  it("reports multiple invalid lines in input order", () => {
    const invalid: readonly OrderLine[] = [
      {
        sku: "A", quantity: -1, unitPriceVnd: 10_000,
        inventoryAvailable: 0, taxable: false
      },
      {
        sku: "B", quantity: 0, unitPriceVnd: 30_000,
        inventoryAvailable: 1, taxable: true
      }
    ];
    const before = reviewOrderBefore(invalid);
    const after = reviewOrderAfter(invalid);

    expect(after).toEqual(before);
    expect(after.issues.map(issue => issue.sku)).toEqual(["A", "B"]);
    expect(after.previewRows).toEqual([]);
    expect(after.subtotalVnd).toBe(0);
  });

  it("does not mutate the input lines", () => {
    const input = lines.map(line => ({ ...line }));
    const snapshot = input.map(line => ({ ...line }));

    reviewOrderAfter(input);

    expect(input).toEqual(snapshot);
  });
});
~~~

These tests guard the **specified** outcomes. Writing only **expect(after).toEqual(before)** can let both versions be identically wrong and still pass, so an **independent expected result** is essential.

### 6.2. Additional Tests to Consider Based on Real Contracts

| Case | Question to Verify |
| --- | --- |
| **No lines** | Are totals 0 and result lists empty? |
| **All lines invalid** | Are all issues present with no subtotal/preview? |
| **Last line invalid** | Are earlier lines still processed per contract? |
| **Out of stock** | Is that line still included in subtotal and preview as specified? |
| **Two lines with same SKU** | Should both be kept or merged per requirements? |
| **Line order** | Do preview and issues preserve appearance order? |
| **Zero values** | Are any skipped due to **||** or truthy checks? |
| **Large numbers and rounding** | Could **Number.MAX_SAFE_INTEGER** overflow, or is a more accurate currency type needed? |
| **Unintended input mutation** | Could **sort/reverse/splice** alter the original collection? |
| **Nested data** | Does the snapshot need deep cloning or conversion to value objects? |

Not every test in the table is needed for every real function. Choose based on **context, failure impact, and input contract**.

## 7. Keeping a Single Pass While Naming Operations

In some situations, **splitting into multiple passes** is unsuitable:

- Input is a non-rewindable stream.
- Actions must execute **in per-element order**.
- Memory cannot accommodate intermediate collections.
- Multiple steps depend on the result just computed for **the current item**.
- Performance analysis shows multiple passes add significant overhead.

Then, separating **code purposes** does not necessarily mean splitting **iteration passes**.

~~~typescript
type LineDecision = Readonly<{
  issue: LineIssue | null;
  lineTotalVnd: number | null;
  shortage: InventoryShortage | null;
  previewRow: PreviewRow | null;
}>;

function evaluateLine(line: OrderLine): LineDecision {
  if (line.quantity <= 0) {
    return {
      issue: {
        sku: line.sku,
        reason: "NON_POSITIVE_QUANTITY"
      },
      lineTotalVnd: null,
      shortage: null,
      previewRow: null
    };
  }

  const lineTotalVnd = line.unitPriceVnd * line.quantity;
  return {
    issue: null,
    lineTotalVnd,
    shortage: line.inventoryAvailable < line.quantity
      ? {
          sku: line.sku,
          missingUnits: line.quantity - line.inventoryAvailable
        }
      : null,
    previewRow: {
      sku: line.sku,
      quantity: line.quantity,
      lineTotalVnd
    }
  };
}
~~~

Afterward, the main loop still performs **one pass** and accumulates the returned data:

~~~typescript
function reviewOrderOnePass(
  lines: readonly OrderLine[]
): OrderReview {
  const issues: LineIssue[] = [];
  const shortages: InventoryShortage[] = [];
  const previewRows: PreviewRow[] = [];
  let subtotalVnd = 0;
  let taxableSubtotalVnd = 0;

  for (const line of lines) {
    const decision = evaluateLine(line);

    if (decision.issue !== null) {
      issues.push(decision.issue);
      continue;
    }

    // By evaluateLine's contract, a non-issue branch
    // always returns a valid lineTotalVnd and previewRow.
    if (decision.lineTotalVnd === null ||
        decision.previewRow === null) {
      throw new Error("Invalid line decision");
    }

    subtotalVnd += decision.lineTotalVnd;
    if (line.taxable) {
      taxableSubtotalVnd += decision.lineTotalVnd;
    }
    if (decision.shortage !== null) {
      shortages.push(decision.shortage);
    }
    previewRows.push(decision.previewRow);
  }

  return {
    subtotalVnd,
    taxableSubtotalVnd,
    issues,
    shortages,
    previewRows
  };
}
~~~

**Trade-off:** A single pass preserves data order and avoids allocating an `accepted` array, but **LineDecision** introduces several nullable fields and an invariant check to guarantee consistency. For a small problem, **reviewOrderBefore** might even be easier to read than this approach. It is **an option when a single-pass constraint exists**, not a pattern to force onto every loop.

Another option is calling short helpers directly inside the loop without creating a large **LineDecision**:

~~~typescript
for (const line of lines) {
  if (!isAcceptedLine(line)) {
    issues.push(issueFor(line));
    continue;
  }

  addLineToTotals(line, totals);
  addShortageIfAny(line, shortages);
  previewRows.push(previewRowFor(line));
}
~~~

This is a **structural sketch**; the helpers and **totals** must be defined according to the actual contract. It keeps one pass while still clarifying the name of each responsibility. However, a helper like **addLineToTotals** has a side effect on **totals**: callers of the API must know that; in many cases a function returning a value that is explicitly aggregated is easier to verify.

### 7.1. Do Not Over-Split Into Meaningless Delegating Functions

Names like **processLineStep1**, **processLineStep2**, and **processLineStep3** do not express meaning. If understanding a three-line calculation requires opening five files, refactoring may have created **Middle Man** or **Speculative Generality**.

A good level of separation is one where each function has an **expressible responsibility**, a clear input/output contract, and makes reviewing isolated changes easier.

## 8. `filter/map/reduce` Pipelines: Where Clearer, Where Risky?

Collection-processing functions let you express steps in language closer to **intent**:

~~~typescript
const acceptedLines = lines.filter(line => line.quantity > 0);

const previewRows = acceptedLines.map(line => ({
  sku: line.sku,
  quantity: line.quantity,
  lineTotalVnd: line.unitPriceVnd * line.quantity
}));

const subtotalVnd = previewRows.reduce(
  (sum, row) => sum + row.lineTotalVnd,
  0
);
~~~

Here the reader sees a **select → transform → sum** pipeline. However, to also obtain **issues**, **shortages**, and **taxableSubtotalVnd**, you must add steps with clear contracts, not just swap each `for` statement for a shorter combinator.

### 8.1. Not Every Step Needs an Intermediate Array

- Array's **filter** and **map** allocate new arrays.
- **reduce** can combine results without creating a new result array, but a complex accumulator can turn into a **God Accumulator**.
- **some/every/find** can exit early; replacing them with **filter** followed by a length check loses this property.
- **for...of** is often easier to read when there are multiple branches, error paths, or intentional side effects.
- With **generators/iterators**, iteration can consume the source; a lazy pipeline behaves differently from multi-pass Array operations.

**Choose syntax that expresses intent**, rather than following preferences like “functional is always better than imperative” or vice versa.

### 8.2. A New Smell: One `reduce` Doing Everything

~~~typescript
const result = lines.reduce((acc, line) => {
  if (line.quantity <= 0) {
    acc.issues.push({ sku: line.sku, reason: "NON_POSITIVE_QUANTITY" });
    return acc;
  }
  const amount = line.quantity * line.unitPriceVnd;
  acc.subtotalVnd += amount;
  if (line.taxable) acc.taxableSubtotalVnd += amount;
  if (line.inventoryAvailable < line.quantity) {
    acc.shortages.push({
      sku: line.sku,
      missingUnits: line.quantity - line.inventoryAvailable
    });
  }
  acc.previewRows.push({
    sku: line.sku,
    quantity: line.quantity,
    lineTotalVnd: amount
  });
  return acc;
}, initialReview);
~~~

This merely **changes the surface syntax** of the original loop: the accumulator holds many states and still mixes every responsibility. **reduce** does not automatically fix Confusing Loops; in fact, if readers must inspect **initialReview** defined elsewhere, reading can become harder.

### 8.3. A Good Pipeline Can Share Intermediate Data

In the example, since `previewRows` already contains **lineTotalVnd**, summing from `previewRows` can avoid recomputing line totals. However, **taxableSubtotalVnd** needs to know **taxable**; if preview rows lack that field, do not bloat a UI DTO just for business calculation convenience.

**Optimizing data reuse must not distort responsibility boundaries.** You can keep a pure **lineTotalVnd(line)** helper and call it in two steps, or keep totals from a separate calculation step if clearer.

## 9. Early-Stopping Conditions Change Semantics

A pass with **break**, **return**, **some**, **every**, or **find** can stop as soon as enough information is gathered. Splitting into multiple passes or processing everything first before returning changes execution order and work done.

~~~typescript
function firstInvalidSku(
  lines: readonly OrderLine[]
): string | null {
  for (const line of lines) {
    if (line.quantity <= 0) return line.sku;
  }
  return null;
}
~~~

This function returns **the first invalid SKU**; it does not build a list of all errors. Replacing it with:

~~~typescript
function allInvalidSkus(
  lines: readonly OrderLine[]
): readonly string[] {
  return lines
    .filter(line => line.quantity <= 0)
    .map(line => line.sku);
}
~~~

changes the contract from **find first** to **collect all**, potentially increasing cost and altering error detection timing. Even if the caller takes **allInvalidSkus(lines)[0]**, subsequent elements have already been inspected.

### 9.1. Early Exit Can Be Very Important

- A **find first item** query does not need to scan millions of remaining elements.
- Validation may require **returning the first error** according to priority policy.
- Reading a stream may incur I/O per element.
- In search algorithms, stopping conditions are part of **invariants and practical complexity**.

If a new requirement asks to list **all errors**, that is an **intentional behavioral change**, not mere refactoring.

### 9.2. A `continue` May Apply to Many Steps, Not Necessarily All

In the order example, **quantity <= 0** excludes a line from all results except **issues**. If a new requirement wants invalid lines still shown in the preview for user correction, we can no longer share the exact same **accepted** set for the preview. Then **different steps have different input streams**, and separating them makes this difference clearer.

Do not force one filter across every step just because the old loop had one **continue**. Check against **the confirmed rule for each output**.

## 10. Side-Effect Ordering: A Strong Reason *Not* to Split Into Multiple Passes

Consider a batch of transactions:

~~~typescript
async function processBefore(
  requests: readonly Request[]
): Promise<void> {
  for (const request of requests) {
    await repository.save(request);
    await notifier.sendReceipt(request.id);
  }
}
~~~

The current contract may be **save each request, then send the receipt for that exact request**. A refactor that looks like it separates responsibilities:

~~~typescript
async function processAfterNaive(
  requests: readonly Request[]
): Promise<void> {
  for (const request of requests) {
    await repository.save(request);
  }
  for (const request of requests) {
    await notifier.sendReceipt(request.id);
  }
}
~~~

**Not equivalent.**

| Event | One Pass Per Item | Two Passes by Purpose |
| --- | --- | --- |
| Order for two requests A, B | `save(A) → notify(A) → save(B) → notify(B)`. | `save(A) → save(B) → notify(A) → notify(B)`. |
| If **save(B)** fails | A may already have been notified. | A has not been notified yet. |
| If **notify(A)** fails | B may not have been saved yet. | B has already been saved. |
| External system observation | May receive event A before B is saved. | Receives notifications after both are saved. |
| Retry | Set of completed operations differs. | Requires different retry/idempotency policies. |

If you want to split **read/write/notify** into **stages** for a new contract, you need explicit business decisions and reliability design; in real systems this also involves transactions, outbox, idempotency, timeouts, and partial failures.

### 10.1. Keep One Pass, Extract Named Operations

~~~typescript
async function persistThenNotify(
  request: Request
): Promise<void> {
  await repository.save(request);
  await notifier.sendReceipt(request.id);
}

async function processWithNamedOperation(
  requests: readonly Request[]
): Promise<void> {
  for (const request of requests) {
    await persistThenNotify(request);
  }
}
~~~

Here per-request ordering is preserved; the named function states the intent **save then notify**. However, this function still does not automatically guarantee **atomicity** between the DB and the receipt service. Clear naming improves readability; it does not replace complete error-handling design.

### 10.2. “Validate Entire Batch First” Can Also Change Behavior

Suppose old code processes item by item:

~~~typescript
for (const item of items) {
  validate(item);
  await save(item);
}
~~~

Changed to:

~~~typescript
for (const item of items) validate(item);
for (const item of items) await save(item);
~~~

If the third item is invalid, the old code may already have saved the first two items; the new code saves nothing. The second approach **may be safer under new requirements**, but it is a batch contract change requiring approval and tests—not just “Split Loop.”

## 11. Errors, Exceptions, and Observation Timing

Even without I/O, splitting a loop can change **the order in which exceptions are raised**.

~~~typescript
function transformAndCheck(items: readonly Item[]): Result[] {
  const results: Result[] = [];
  for (const item of items) {
    const normalized = normalize(item); // May throw.
    checkBusinessRule(normalized);      // May throw.
    results.push(project(normalized));  // May throw.
  }
  return results;
}
~~~

If changed to **normalize all → check all → project all**, when item A fails **checkBusinessRule** and item B fails **normalize**, the first observed error can change. In the per-item version, **check(A)** runs before **normalize(B)**; in the multi-pass version, **normalize(B)** runs before **check(A)**.

### 11.1. Error Checklist When Changing Order

Before switching from one pass to multiple passes, ask:

1. Can each step **throw** or return an error?
2. Which error has **business priority**?
3. Do callers rely on **the first error** or an ordered list of errors?
4. Are there logs, metrics, audits, or callbacks executed before an error occurs?
5. Does changing validation order leak **sensitive information**?
6. Is there cleanup or a **finally** block that must run after processing each item?

Do not create a long string of isolated pure steps if doing so forces tracing an important failure path across too many modules. Naming and structure should make reasoning about **both success and failure paths** easier.

### 11.2. With Numeric Operations, Addition Order Can Also Matter

Floating-point numbers do not have exact arithmetic associativity. If splitting steps accidentally **sorts** data or groups and adds in a new order, totals can differ slightly due to rounding order. For money, you must also follow **units, safe bounds, and rounding policies**.

In the example we assume integer VND within safe bounds and additions preserving line order; outside those assumptions, add tests for large numbers and proper monetary types.

## 12. Multi-Pass, Memory, and Performance: Finding the Right Balance

Splitting into multiple passes does not automatically worsen asymptotic complexity. For example, with **n** lines:

- One linear loop: roughly **n** item steps.
- Four linear loops: roughly **4n** item steps, still **O(n)** for a fixed pass count.
- Creating **accepted** and result collections requires additional memory, typically up to **O(n)** depending on element count and output shape.

However, **Big-O does not capture practical cost**. With large datasets, multiple passes can increase memory reads, allocations, garbage-collector pressure, and reduce locality. Conversely, small steps can be easier to optimize individually or reuse across other flows.

### 12.1. Trade-Off Table

| Aspect | One Pass, Multiple Tasks | Multiple Passes by Purpose |
| --- | --- | --- |
| **Clarity of each responsibility** | Can suffer when there are many branches/variables. | Usually better if steps are independent and named. |
| **Pass count** | Low, good for streaming and large data. | Higher, constant-factor overhead and re-reads. |
| **Intermediate collections** | May avoid extra input collections. | May require `accepted`/`normalized` plus output arrays. |
| **Test independence** | Tests must set up multi-purpose expectations at once. | Validation, aggregation, projection can be tested separately. |
| **Side-effect order** | Per-element, easy to keep local sequence. | May shift to per-stage execution; requires confirmation. |
| **Early stopping** | Easy with `return`/`break`. | May read more elements if split inappropriately. |
| **Read-once inputs** | Works well with iterators/streams. | May be infeasible without buffering. |
| **Changing a single policy** | May touch branches sharing the same loop. | More localized if responsibilities are properly delineated. |

### 12.2. When to Measure?

If the loop processes **a few dozen items** in a UI use case, clear readability usually outweighs premature optimization. If it handles **millions of records**, sits on a hot path, or has latency/memory constraints, benchmark under a **representative workload** before accepting extra passes.

Avoid claiming “splitting loops is definitely four times slower” or “the compiler optimizes it all away”: outcomes depend on runtime, data, allocations, cache, GC, and per-step work.

### 12.3. Avoid Turning One Pass Into `O(n²)` via Nested Lookups

~~~typescript
// With n lines, scanning the entire collection with find for each line
// can incur quadratic cost.
for (const line of lines) {
  const matchingStock = stockRows.find(row => row.sku === line.sku);
  // ...
}
~~~

If **stockRows** is of comparable size to **lines**, repeated **find** can reach **O(n²)**. A step building **Map<sku, stock>** and looking up per line can improve complexity for suitable data. However, define handling for **duplicate SKUs**, ordering, and missing items; do not alter semantics just to optimize.

**Separating steps can also improve performance** when it reveals a repeated lookup that can be pre-indexed.

## 13. Streams, Generators, and Non-Reiterable Sources

This is a key counterexample to mechanical “Split Loop.”

~~~typescript
function* readThreeLines(): Generator<number> {
  yield 10;
  yield 20;
  yield 30;
}

const source = readThreeLines();

let sum = 0;
for (const value of source) {
  sum += value;
}

let count = 0;
for (const value of source) {
  count += 1;
}

// sum = 60, but count = 0: the generator was already consumed.
~~~

With generators/iterators, the first pass can exhaust all values. Running multiple loops over **the same iterator** is not like running multiple loops over **an array**.

### 13.1. Three Options

1. **One pass, named helpers:** preserve the stream source and compute multiple results via a clear reducer/collector.
2. **Buffer sufficiently small data:** convert the iterator to a collection first, then process in multiple steps; accept the memory and loading-time cost.
3. **Streaming/lazy pipeline:** structure steps as transforms/filters processing item by item; understand stream coordination, errors, and backpressure.

With file/network streams, also consider:

- Backpressure and producer/consumer speed.
- Mid-stream errors or disconnects.
- Guaranteed cleanup.
- Source data mutating if queries are reopened.
- Record ordering, replay, and retry capability.

Do not apply **array.filter/map** to huge sources without checking the cost of materializing everything.

### 13.2. Re-Reading Data May **Differ from the First Read**

An immutable in-RAM collection can be safely iterated multiple times within one call. However, if each pass is **a new database query** or reads a paginated API, data can change between passes. Then totals and lists may come from **two different snapshots**.

Distinguish:

- **Splitting into two passes over one reliable snapshot**;
- **Performing two reads from an externally mutable source**.

If consistency is needed, you may need a transaction with an appropriate isolation level, a snapshot/version, or loading data into a stable set first. That is a **consistency** requirement, not merely loop structure.

## 14. Asynchronous Operations and Concurrency

Moving **await** or switching from sequential to concurrent execution is not pure refactoring.

### 14.1. Two Approaches with Different Contracts

~~~typescript
// Sequential: the next task starts after the previous finishes.
for (const item of items) {
  await sendToProvider(item);
}

// Concurrent: tasks can interleave;
// completion timing and errors can differ.
await Promise.all(items.map(item => sendToProvider(item)));
~~~

**Promise.all** does not guarantee side effects finish in input order; it returns results in input order when all succeed, yet tasks may execute concurrently. If one promise rejects, already-started tasks are not automatically canceled. With providers enforcing rate limits, retries, or idempotency, the two approaches can differ substantially.

If the goal is **clarifying intent**, do not switch to parallelism in the same step. Concurrency changes require separate tests and review.

### 14.2. Watch Mutations Before/After `await`

~~~typescript
for (const order of orders) {
  const quote = calculateQuote(order);
  await saveQuote(order.id, quote);
  order.status = "QUOTED";
}
~~~

If **order** is shared with another consumer, it may be mutated during **await**; the saved result and subsequent state fall out of sync. Moving all calculations ahead of all saves can alter when state is observed.

Solutions may require **snapshots**, ownership, or storage-level transactions/versioning, not just splitting the loop. This is where Confusing Loops intersects **Mutable Data** and **Global Data**.

## 15. Choosing a Refactoring Technique by Symptom

| Evidenced Sign | Technique to Consider | Value | What to Avoid |
| --- | --- | --- | --- |
| One pass performs multiple **independent** jobs on re-iterable data. | **Split Loop**. | Each step has clear inputs/outputs and names. | Changing side-effect order or error order. |
| Must preserve a single per-item pass. | **Extract Function**, naming helpers/operations. | Clear responsibilities while preserving order. | Creating pass-through functions that add no meaning. |
| Steps are pure **filter → transform → aggregate**. | **Replace Loop with Pipeline**. | Concise, testable data flow. | Giant `reduce`; intermediate arrays causing memory pressure. |
| One temporary variable is reassigned with multiple meanings. | **Split Temporary Variable**, **Introduce Explaining Variable**. | Clear role of values at each step. | Splitting the loop when renaming two variables suffices. |
| Loop mixes **query** with hidden **mutation**. | **Separate Query from Modifier** when contract allows. | Callers know when side effects occur. | Splitting an atomic read–write into two independent calls. |
| Many places branch on mode/status similarly. | **Extract Policy/Move Method** when it is the same decision. | Reduces Duplicate Code / Repeated Switches. | Merging unrelated policies into a God Policy. |
| Steps must maintain an invariant or state machine. | Keep a structured loop or extract named states. | Protects ordering rules. | Splitting passes in a way that breaks the invariant. |
| Processing very large datasets / streams. | Single-pass collector or streaming pipeline. | Reduces materialization and read counts. | Re-iterating an exhausted iterator or loading everything into RAM. |
| DB/HTTP/event side effects present. | Separate pure logic from I/O, keep orchestration clear. | Easy to test decisions while protecting transactions. | Moving I/O into separate passes that alter ordering. |

**Technique names are not the final decision.** You must explain why the technique addresses the concrete difficulty caused by the existing code.

## 16. Relationship to Other Code Smells

| Code Smell | Intersection with Confusing Loops | What to Distinguish |
| --- | --- | --- |
| **Long Method** | Multiple purposes mixed in one loop make a method long and hard to read. | A long but cohesive algorithm may legitimately need a single loop. |
| **Large Class** | A class coordinates validation, pricing, DB writes, and notifications inside one method/loop. | Splitting a loop does not replace separating class responsibilities. |
| **Duplicate Code** | Loops in multiple places compute the same policy or filter under the same contract. | Syntactically similar filters may reflect different business policies. |
| **Feature Envy** | A loop deeply reads/mutates another object's state to make decisions for it. | Reading a DTO to build a report does not automatically prove envy. |
| **Shotgun Surgery** | Changing a validity condition forces editing multiple duplicated loops/filters. | Multiple consumers using already-computed results is not duplicated decision logic. |
| **Mutable Data** | A loop mutates input or shared accumulators via aliases, causing timing-dependent behavior. | Local accumulators scoped inside a loop are usually reasonable. |
| **Global Data** | A loop depends on module/singleton state changing across iterations. | A pure loop taking explicit inputs can safely run multiple passes. |
| **Repeated Switches** | Multiple loops across the codebase branch by mode/status in the same way. | Centralizing one decision does not mean removing every switch. |
| **Speculative Generality** | A loop is replaced by an engine/registry/strategy for steps with no variants. | Extracting a few named pure functions is usually enough for current needs. |

### 16.1. Do Not Turn Loop Splitting Into Class Fragmentation

If you start with one reporting function, do not assume you need **ValidationStrategyRegistry**, **AggregationEngine**, **ProjectionFactory**, and a DI container just to handle four fixed steps.

A few pure functions in the same module can let readers separate purposes without adding many classes. Only when **real variation constraints**, I/O dependencies, or independent responsibilities emerge should you consider dedicated classes/interfaces.

### 16.2. Do Not Use Split Loop to Dodge an Ownership Problem

If three services unexpectedly mutate **order.totalVnd**, splitting one loop into three passes can multiply the places requiring edits. Identify **who owns the total**, whether it should be computed on read, or updated through an API enforcing invariants. The root issue here is **Mutable Data**, not loop count.

## 17. Verified Refactoring Workflow

### Step 1 — State the Symptom Using a Concrete Change

Write specifically: “Every time the valid quantity rule changes, I have to re-understand subtotal, stock shortages, and preview inside one loop.” Or: “The loop both saves to DB and emits events, making error paths hard to test.” Avoid saying “the loop is too long so it is bad.”

### Step 2 — Define Contracts and Outcomes

Document inputs, outputs, result order, skip conditions, early exits, errors, side effects, and arithmetic rules. If a stream or database source is involved, determine whether it is re-iterable and has a stable snapshot.

### Step 3 — Label Each Part Inside the Loop

Find **validate/filter**, **aggregate**, **transform**, **search**, **mutate**, and **I/O call** blocks. Link each block to the variables it reads/writes. One block can serve multiple outputs sharing a purpose; do not force every variable into its own step.

### Step 4 — Check Dependencies Between Steps

Ask:

- Does step B need the result of A **for the same item**?
- If A runs over all items before B, does behavior change?
- Which error is detected first?
- Does it mutate source state or depend on values read at specific moments?
- Are there side-effect or transaction orders that must be preserved?

If the answers are unclear, **do not rush to Split Loop**.

### Step 5 — Establish Characterization Tests and Expected Results

From the contract, write tests for empty input, valid items, invalid items, ordering, multiple errors, boundary data, and critical side-effect paths. Compare before/after against independent expected results, not just against each other.

### Step 6 — Choose the Smallest Change

Rename variables first if sufficient. If still hard to follow, extract named helpers within the same loop. When steps are independent and input is re-iterable, split into clear passes. Do not introduce frameworks that do not serve the current use case.

### Step 7 — Migrate Incrementally and Re-Test

Preserve filters, result order, and stopping branches. With side-effecting code, do not switch from **per-item** to **per-stage** processing on your own. Split into small PRs if needed to isolate bugs.

### Step 8 — Re-Measure Performance and Readability

For hot paths, benchmark representative workloads and measure allocations/memory. For ordinary business code, test against a concrete change request: can a developer locate the right function to edit, understand its impact, and run targeted tests?

### Step 9 — Review Boundaries and Prevent Overengineering

After refactoring, if a reader must traverse six classes and five adapters just to compute a subtotal, you have over-split. If multiple helpers still mutate the same accumulator or rely on globals, the root cause remains unsolved. Good design should feature **clearer data flow and fewer hidden decisions**.

## 18. Case Distinctions in Code Review

### Scenario A — Interleaved Filtering and Aggregation

A loop drops order lines missing quantity, sums subtotal, and builds preview rows.

**Diagnosis:** Candidate for splitting **classify → aggregate → preview** if the input is a pure collection, re-iterable, and steps are independent. Protect behavior of excluded lines and preview order. This lesson's main example illustrates this direction.

### Scenario B — A Graph Traversal Algorithm

A **DFS** loop marks visited, pushes onto a stack, and updates node parents with multiple conditions.

**Diagnosis:** The operations form a single **algorithmic invariant**. Splitting into “mark all nodes → traverse all nodes” would be wrong. Better naming, invariant comments, and cyclic-graph tests help more than forcing multiple passes.

### Scenario C — Loop Checking Inventory Then Reserving

A loop walks an order, checks stock, and decrements stock per item. Someone proposes “check all, then deduct all.”

**Diagnosis:** This is an **atomicity/transaction and concurrency** issue. If the contract is all-or-nothing, switching to two phases can work **when data is protected by a transaction**; otherwise, stock can change between check and write. Do not treat this automatically as behavior-preserving refactoring.

### Scenario D — Loop Sending Emails and Recording History

Each email is marked as sent only after sending succeeds. Someone proposes saving all sent statuses first and then sending all emails.

**Diagnosis:** Changes side-effect ordering and error handling. Keep a per-item pass or design an explicit workflow/outbox with a new contract and failure tests. Do not Split Loop mechanically.

### Scenario E — Two Statistics in One Pass

A loop computes **min** and **max** of a million numbers in memory with no external writes.

**Diagnosis:** Both statistics serve one purpose—**describing the value range**—and can be computed in one pass with tiny accumulators. Splitting into two passes is unlikely to improve readability; if `min`/`max` are needed or tested separately, extracting helpers can be considered.

### Scenario F — `filter/map/reduce` Chain with Too Many Passes

Code filters a million records into an array, maps another array, then reduces, even though only a single total number is needed.

**Diagnosis:** The pipeline looks clear but may incur heavy allocations. If profiling confirms a hot path, a well-named single-pass accumulator may fit better. Do not claim optimization without measurements.

### Scenario G — Generator Iterated Only Once

A function reads a file as a generator; the first loop checks for errors, and the second tries to count records. The second loop gets 0.

**Diagnosis:** The source was consumed. Use a single-pass collector, controlled buffering, or reopen the source with proper snapshot/consistency guarantees. This is not merely a style issue.

### Scenario H — Same Validation Duplicated Across Passes

After refactoring, **calculateSubtotal**, **buildPreview**, and **findShortage** each write **if (quantity <= 0) continue**, and later one function drifts to **< 0**.

**Diagnosis:** Wrong boundary split, duplicating a policy. A **classifyLines** step or a named, contract-tested predicate can prevent drift. If each step genuinely has a different policy, do not force them to share the same filter.

### Scenario I — Report Building Mutates Original Data

A reporting loop calls **items.sort(...)** before building a preview, causing the cart UI order to change too.

**Diagnosis:** **sort** mutates the original array; copy first, use a non-mutating sort if supported by the runtime, and test ordering. This is an ownership / Mutable Data issue regardless of loop count.

### Scenario J — Priority-Ordered Validation

A form returns the **first error** in priority order: permission → data → quota. The team splits it into three loops over fields and returns all errors.

**Diagnosis:** Priority behavior and error payload changed. If the new goal is listing all errors, get confirmation; do not call it a simple refactor.

### Scenario K — `Promise.all` Replacing `for await`

To make it “concise and fast,” a team converts a sequential API-calling loop to **Promise.all**.

**Diagnosis:** Concurrency, provider load, ordering, and failure handling changed. Requires separate contracts, rate limits, and testing. Outside the scope of pure Split Loop.

### Scenario L — Multiple Passes Querying the Database Each Time

The total step queries the DB, and the preview step queries the DB again, while records can change between the two queries.

**Diagnosis:** Results may not come from the same snapshot. Confirm consistency requirements, use an appropriate transaction/snapshot, or read once into a stable collection; do not naively run multiple passes over a mutable external source.

## 19. Self-Check Exercises

### Exercise 1 — Identify Purposes

A loop filters out withdrawn learners, sums scores, finds the highest scorer, and builds a CSV export table.

**Question:** Which tasks can be separated? What must be checked first?

**Hint:** Filtering, aggregating, finding max, and projecting are distinct purposes. Check whether the input is re-iterable, CSV row ordering, score rounding, withdrawn-learner rules, mutable sources, and performance. You can split into **selectEligible**, **calculateSummary**, and **buildExportRows** if the contract permits.

### Exercise 2 — When Not to Split Loop by Stages

~~~typescript
for (const job of jobs) {
  await save(job);
  await publish(job.id);
}
~~~

**Question:** Why should you not default to changing this into one loop that saves all jobs followed by one loop that publishes all jobs?

**Hint:** Side-effect ordering and partial-failure paths change. If saving the second job fails, the old code may already have published the first job; the new code publishes nothing. Confirm the contract and design transactions/outbox/idempotency.

### Exercise 3 — Changing `continue` Breaks Subtotal

The original function ran **continue** when `quantity <= 0`. After refactoring, **calculateTotals(lines)** receives the raw original input instead.

**Question:** What went wrong?

**Hint:** Invalid lines are no longer excluded from the total. Pass the **accepted** set or apply a single predicate with a clear contract; test zero and negative quantities.

### Exercise 4 — Is One Loop with Two Sums a Smell?

**calculateTotals** in Section 5 computes both `subtotal` and `taxableSubtotal` in one pass.

**Question:** Why did the lesson not split it into two loops?

**Hint:** Both serve the same responsibility of computing monetary totals, use the same `lineTotalVnd`, and follow the same input order. Splitting them could add a pass without clarifying intent.

### Exercise 5 — Does `reduce` Automatically Cure Code Smells?

A developer replaces an entire complex loop with a 50-line **reduce** whose accumulator holds eight arrays and six numbers.

**Question:** Why can this still be a Confusing Loop?

**Hint:** Syntax changed without separating responsibilities or dependencies. Look at step naming, invariants, and relationships among accumulators—do not grade code quality by whether **reduce** is used.

### Exercise 6 — Consumed Iterator

A generator yields records from a file. The team runs a first loop to validate and a second loop to aggregate on the same generator object.

**Question:** Is the second result reliable?

**Hint:** No; the generator may be exhausted. Use a single-pass collector or size-bounded buffering; if reopening the file, consider whether the source could have changed.

### Exercise 7 — Early Stop with `find`

Old code used **find** to get the first failing learner. After refactoring, it uses **filter** and picks the first element.

**Question:** What changed?

**Hint:** **filter** traverses and allocates for all elements, losing short-circuiting. If the predicate has side effects or throws, behavior can also change. Use **find** when the contract is finding the first match.

### Exercise 8 — Error Order Changed

Old code ran normalize then validate per item; new code normalizes all items first and validates all items afterward.

**Question:** Are observable exceptions preserved?

**Hint:** Not necessarily. A validation error on an earlier item can be overtaken by a normalization error on a later item. Test inputs with multiple error types and verify priority.

### Exercise 9 — Data Mutated Between Passes

Step 1 computes a total from the database, Step 2 builds a preview with another query, and prices change between the two steps.

**Question:** Why might the two results disagree?

**Hint:** They do not share the same snapshot. Use a transaction with appropriate isolation, read once into stable data, or use versioning per contract; multiple passes in RAM are not equivalent to two queries against a mutable source.

### Exercise 10 — Multi-Pass Performance

An **O(n)** loop is changed into four **O(n)** loops over an in-memory array.

**Question:** What is the new asymptotic complexity? Is it guaranteed to be four times slower?

**Hint:** Still **O(n)** for a fixed pass count; actual cost depends on per-pass work, caching, memory, and allocations. Measure on real workloads if this is a hot path.

### Exercise 11 — Side Effects Cannot Be Parallelized Arbitrarily

The old loop used sequential **await** to send notifications. The team switched to **Promise.all(items.map(send))**.

**Question:** Is this still a behavior-preserving refactor?

**Hint:** Unlikely; execution/completion order, concurrency, rate limits, and failure semantics all changed. Require explicit approval and dedicated tests.

### Exercise 12 — Finding the Smallest Change

A loop is only ten lines long, but variable **value** first means `lineTotal` and later means `taxAmount`.

**Question:** Are multiple passes or a new class needed?

**Hint:** Probably not. Renaming to **lineTotalVnd** and **lineTaxVnd**, keeping one loop, and testing rounding may be enough. Choose the change that targets the exact source of confusion.

### Exercise 13 — Statistics Over One Million Numbers

A pure loop computes `min`, `max`, and `sum`. There is no I/O; the goal is summarizing a large dataset.

**Question:** Do you keep one pass or split into three passes?

**Hint:** Either can be valid. If the current code is clear and load is heavy, one pass with small accumulators works well. If the computations are used/tested independently and cost is acceptable, splitting can aid maintenance. Judge by contract and measurements, not slogans.

### Exercise 14 — `sort` Mutates Input

To “separate steps,” a developer writes **const sorted = items.sort(compare)** and passes `sorted` to a builder.

**Question:** Why could callers be affected?

**Hint:** `Array.sort` mutates in place. **sorted** and **items** are the same array; the caller's ordering changes. If a separate snapshot/sort is needed, copy first and test that original input is preserved.

### Exercise 15 — Same Filter or Different Filters?

A new rule states that lines with `quantity = 0` must still appear in the preview so users can edit them, but must not be included in the subtotal.

**Question:** Should the same **accepted** list continue to be passed to every step?

**Hint:** No, because output contracts now differ. Separate data sources for **subtotal** and **preview** under clear names/conditions and update tests. This is a business requirement change, not just cleanup.

## 20. Diagnostic Note Template for Code Review

| Item | Question to Answer |
| --- | --- |
| **Loop under review** | Does it process a collection, generator, DB query, or stream? |
| **Mixed purposes** | Validation, filtering, aggregation, search, transformation, mutation, I/O? |
| **Inputs and outputs** | Which collections/variables are created, read, mutated, and returned? |
| **Skipped cases** | Which outcomes are affected by **continue/return/break**? |
| **Invariants and order** | Are there requirements on output order, error reasons, state sequence, or side effects? |
| **Step dependencies** | Does a later step need the previous step's result/state for the same item? |
| **Is source re-readable?** | Stable array, single-use iterator, stream, snapshotted DB, or mutable data? |
| **Side-effect paths** | Could save, publish, notify, log, transaction, retry, or idempotency change order? |
| **Smallest choice** | Rename variables, Extract Function, Split Loop, pipeline, state machine, or keep as is? |
| **Correctness evidence** | Expected results, before/after tests, edge cases, missing/duplicate items, ordering, and exceptions. |
| **Performance evidence** | Data size, pass counts, memory, allocations, hot paths, and benchmarks. |
| **Counter-evidence** | Do single-pass invariants, early exit, streaming, or order dependencies make splitting dangerous? |
| **Success criteria** | Readers grasp each purpose; changing one policy has clear scope; behavior and load meet contract. |

## Key Takeaways

- **Confusing Loops** does not mean “a long loop” or “many `if`s.” The telling sign is **multiple purposes and hard-to-reason-about state** mixed in the same pass.
- **Separating purposes does not necessarily mean separating passes**. When per-item ordering or stream processing is required, extracting helpers within one pass can fit better.
- **Split Loop** helps when steps are independent, inputs are re-iterable, and there are no unintended changes to errors or side effects.
- **`filter/map/reduce` pipelines** express pure data flow nicely, but a giant **reduce** is just a complex loop in different syntax.
- **Preserve contracts before optimizing form**: **continue** conditions, output order, zero values, short-circuiting, throw timing, numeric rounding, and save/publish ordering must all be checked.
- **Multiple `O(n)` passes are still `O(n)`** for a fixed number of passes, yet practical time/memory cost can matter; measure under load constraints.
- **Streams and database sources are not like stable arrays**. Iterators may be read-once; repeated queries may return two different snapshots.
- **Do not split mechanically just to spawn classes**. Choose the separation level that lets a maintainer understand, test, and change one responsibility with fewer hidden dependencies.

When preparing to edit a loop, ask three questions in order: **“What single purpose does each part serve?”**, **“If I change execution order or pass count, what observable behavior changes?”**, and **“What is the smallest split that improves readability and verification?”** Only when the answers are confirmed by context, data, and tests is separating steps a valuable refactoring rather than a mere syntax swap.
