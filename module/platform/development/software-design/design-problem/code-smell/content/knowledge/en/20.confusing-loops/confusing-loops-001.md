# Identifying Loops That Obscure Processing Intent

A piece of code iterates over the line items in an order. Inside a single **for** loop, it validates data, skips unselected items, sums prices, counts physical products, collects SKUs, and throws an error when the total exceeds a limit. The result may be correct, but anyone modifying it has to read every statement and trace the variables just to understand **what decisions the loop is making**. When a small requirement is added, such as “exclude unselected items from the total price,” it is very easy to place the condition in the wrong spot and unintentionally change another processing step.

This is a situation that suggests **Confusing Loops**. The issue is not the presence of **for**, **while**, or **forEach** keywords; it is when **the intent of the processing is obscured by loop control mechanics, multiple state variables, branching, side effects, or unrelated steps mixed together**.

This lesson belongs to the **Confusing Loops** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module, where learners practice identifying Long Method, Large Class, Duplicate Code, Feature Envy, Shotgun Surgery, and other design smells using **context, tests, metrics, and change history**. The focus here is reading out a loop's intent, verifying behavior before editing, and then choosing between **naming, Extract Function, splitting phases, using map/filter/reduce, using a clear loop, or changing nothing**. The goal is not to maximize the number of functions or eliminate every loop.

## 1. Learning Objectives

After this lesson, you can:

1. Recognize the signs of confusing loops: multiple responsibilities, nested conditions, hard-to-follow counters, temporary state, unclear **break/continue**, and side effects.
2. Express a loop as **named processing operations**: validation, filtering, transformation, aggregation, element lookup, condition checking, or recording results.
3. Distinguish when to use **for...of**, **filter**, **map**, **reduce**, **find**, **some**, **every**, and grouping operations.
4. Refactor a TypeScript snippet while preserving the **dataset, ordering, error conditions, iteration behavior, currency units, and acceptable complexity**.
5. Spot commonly accompanying bugs: **off-by-one**, mutating an array while iterating over it, expensive nested loops, and **forEach(async ...)** not awaiting Promises.
6. Design tests and measurements to evaluate readability, regression risk, and cost of change, rather than judging solely by line count.

## 2. A Loop Is a Control Structure, Not a Code Smell by Itself

A **loop** describes how to iterate: where to start, when to continue, how to advance the control variable, and where to stop. However, **the business logic usually cares about what is being computed**: selected lines, total price, shippable SKUs, the first element matching a condition, or whether all lines are valid.

A loop is easy to understand when **its intent and output data** can be recognized relatively quickly, variables are clearly named, invariants are preserved, and operations share a reason to change. Conversely, if understanding what it does requires mentally simulating every increment of **i**, every **continue** branch, and each accumulator variable, there may be an opportunity for improvement.

### 2.1. A Short, Clear `for` Loop Is Completely Reasonable

~~~ts
function sumQuantities(quantities: readonly number[]): number {
  let total = 0;
  for (const quantity of quantities) {
    total += quantity;
  }
  return total;
}
~~~

This is an **aggregation** operation with an appropriate name. It does not yet check integer bounds or input data, so it is only a structural example. There is no default reason to replace it with **reduce** if the team finds the loop above easier to read. Business rules and arithmetic checks need to be added when used in a real environment.

### 2.2. Signs Worth Investigating

| Sign | Example | Question to Answer |
| --- | --- | --- |
| Multiple tasks in one loop | Validating, pricing, logging, and sending emails together | Can pure decisions be separated from side effects? |
| Deeply nested conditions | Multiple **if/else**, **continue**, **break** | Which business condition does each branch serve? |
| Multiple accumulators | **total**, **count**, **found**, **previous**, **result** | Do these values belong to the same aggregation operation? |
| Using an index unnecessarily | Repeated **arr[i]**, **arr[i + 1]** | Can elements be iterated directly with **for...of**? |
| Modifying the collection during iteration | **splice()** followed by incrementing **i** | Could elements be skipped or ordering broken? |
| Nested loops | Searching for each SKU across the entire catalog | Is an index/map needed if the dataset is large? |
| Mixing I/O with data processing | **await** inside a loop, writing to DB per line | Are ordering, transactions, request count, and concurrency intentional? |
| Naming after machine mechanics | **processLoop**, **doItems** | Can it be named after the outcome or business operation? |

A loop with multiple variables is **not automatically wrong**: a streaming algorithm may need to compute multiple statistics in **a single pass** to save memory. Consider data complexity, performance requirements, and behavior-preservation constraints.

## 3. Read Intent Before Reading Syntax

When encountering a confusing loop, express it in a sentence:

**“Given dataset X, select/validate/transform/aggregate Y according to rule Z, then return result W.”**

For example, instead of “loop from i = 0 to n, check selected, add a, and push b,” try describing it as: **“Calculate the total amount of selected lines and build a list of physical SKUs to ship, preserving appearance order.”** This sentence identifies both the outcomes and the conditions that may need protection.

### 3.1. Common Intents

| Intent | Tool or Expression | Verification Question |
| --- | --- | --- |
| **Filter** elements | **filter**, conditional loop | Is the condition applied before or after validation? |
| **Transform each element** | **map**, loop building a new result | Are ordering and element count preserved? |
| **Aggregate a single result** | **reduce**, loop with an accumulator | Are the initial value and combination rule right? |
| **Find the first element** | **find**, loop with **break** | “First” in what order, and are there side effects? |
| **At least one element matches** | **some** | Is early stopping allowed? |
| **Every element satisfies** | **every** | Is an empty set considered valid? |
| **Group** | **Map**, dictionary, or grouping algorithm | Are keys unique, and does order matter? |
| **Sequential processing with I/O** | **for...of** + **await** | Must the previous step finish first? |
| **Single pass with multiple stats** | **for...of** with clear names or a concise reducer | Would splitting into multiple passes increase cost? |

A technique does not create intent on its own: a **reduce** containing many branches and mutating multiple auxiliary objects is sometimes harder to understand than the original **for** loop. The name and contract of the operation matter more than using “functional” syntax.

### 3.2. Distinguishing Results, Filtering Conditions, and Side Effects

A loop might both **compute a total** and **send notifications**. These two tasks differ in retryability, testability, and failure modes. You can extract a pure computation function to produce a list of decisions, followed by a use case that executes side effects. However, if the application requires transactions or streaming processing, boundaries must be chosen based on requirements rather than mechanically applying a “one function per step” rule.

## 4. Running Case: Summarizing Order Lines

Suppose the checkout UI sends multiple order lines. The system needs to:

- Validate **every line**, including unselected ones, because they are part of the input payload that must be valid.
- Sum the price only for **lines with selected = true**.
- Count the number of selected **physical** units for shipping processing.
- Collect selected **physical SKUs in order of appearance**, **without automatically deduplicating repeated SKUs**.
- Not mutate the input array or order lines.
- Use **integer cents** to avoid floating-point money arithmetic, while detecting totals outside the **Number.MAX_SAFE_INTEGER** range.

This is an **illustrative contract** for the lesson, excluding taxes, shipping fees, discounts, or inventory. In a real product, totals must also be calculated from **trusted server-side prices**, rather than trusting client-supplied prices as the source of truth.

### 4.1. Data Types

~~~ts
type OrderLine = Readonly<{
  sku: string;
  quantity: number;
  unitPriceCents: number;
  kind: "physical" | "digital";
  selected: boolean;
}>;

type OrderSummary = Readonly<{
  subtotalCents: number;
  physicalUnits: number;
  physicalSkus: readonly string[];
}>;
~~~

For this example, a SKU has 1 to 20 uppercase letters, digits, or hyphens. Quantity is from **1 to 10,000**; unit price is from **0 to 1,000,000,000 cents**. These bounds are only to make the lesson easy to test, **not a default policy for every e-commerce platform**. The total can still exceed the safe integer limit if there are too many lines, so overflow checks during addition are still required.

## 5. Hard-to-Read Loop Version: Multiple Decisions Crowded Together

~~~ts
function summarizeOrderLinesLegacy(
  lines: readonly OrderLine[]
): OrderSummary {
  let subtotalCents = 0;
  let physicalUnits = 0;
  const physicalSkus: string[] = [];

  for (let i = 0; i < lines.length; i++) {
    const x = lines[i];
    if (
      typeof x.sku !== "string" ||
      !/^[A-Z0-9-]{1,20}$/.test(x.sku) ||
      !Number.isSafeInteger(x.quantity) ||
      x.quantity < 1 ||
      x.quantity > 10_000 ||
      !Number.isSafeInteger(x.unitPriceCents) ||
      x.unitPriceCents < 0 ||
      x.unitPriceCents > 1_000_000_000 ||
      (x.kind !== "physical" && x.kind !== "digital") ||
      typeof x.selected !== "boolean"
    ) {
      throw new Error("INVALID_ORDER_LINE");
    }

    if (!x.selected) continue;
    const value = x.quantity * x.unitPriceCents;
    if (subtotalCents > Number.MAX_SAFE_INTEGER - value) {
      throw new Error("ORDER_TOTAL_OVERFLOW");
    }
    subtotalCents += value;

    if (x.kind === "physical") {
      physicalSkus.push(x.sku);
      if (
        physicalUnits > Number.MAX_SAFE_INTEGER - x.quantity
      ) {
        throw new Error("ORDER_QUANTITY_OVERFLOW");
      }
      physicalUnits += x.quantity;
    }
  }

  return { subtotalCents, physicalUnits, physicalSkus };
}
~~~

Under the assumptions above, the code can produce the right result. However, the loop carries **at least four readability responsibilities**: structural validation, line-selection decision, price summation, and physical-item collection. The long condition pushes the main goal to the bottom; variables **x** and **value** do not explain their meaning as clearly as **line** or **lineTotalCents**.

This is a **smell of obscured intent**, not proof that the `for` loop must be removed. Simply replacing the whole thing with a **reduce** statement containing the same number of branches could be even harder to read. The first step is stating the contracts being protected and checking the impact of changes.

### 5.1. Things That Must Not Be Changed Accidentally

1. **Unselected lines are still validated.** Moving **filter(selected)** before validation would allow invalid data on unselected lines to go undetected.
2. **Duplicate physical SKUs are preserved.** Replacing the array with a **Set** would drop repeated occurrences; that is a behavioral change.
3. **SKU order matches input line order.** Using **sort** or grouping could alter the ordering.
4. **Selected digital lines are still included in the subtotal**, though not added to `physicalUnits`.
5. **Lines are not mutated.** Setting **selected = false** or **quantity = ...** inside an aggregation operation would create side effects outside the contract.
6. **Arithmetic errors remain guarded.** Overflow checks must not be dropped simply because the loop is converted to chained methods.

### 5.2. Two Interpretations of “Unselected” Data

Another product might want to **skip unselected lines completely, including validation**. That is a different contract, and also potentially reasonable. In this lesson we intentionally **validate everything** to illustrate step ordering. Before refactoring, clarify the actual requirements through tests and business discussion; do not apply a single blanket assumption to every checkout flow.

## 6. Write Characterization Tests Before Changing Structure

We construct data containing physical lines, digital lines, repeated SKUs, and unselected lines:

~~~ts
import assert from "node:assert/strict";

const exampleLines: readonly OrderLine[] = [
  {
    sku: "BOOK-A",
    quantity: 2,
    unitPriceCents: 1_500,
    kind: "physical",
    selected: true
  },
  {
    sku: "EBOOK",
    quantity: 1,
    unitPriceCents: 990,
    kind: "digital",
    selected: true
  },
  {
    sku: "BOOK-A",
    quantity: 1,
    unitPriceCents: 1_500,
    kind: "physical",
    selected: true
  },
  {
    sku: "OTHER",
    quantity: 3,
    unitPriceCents: 500,
    kind: "physical",
    selected: false
  }
];

assert.deepEqual(summarizeOrderLinesLegacy(exampleLines), {
  subtotalCents: 5_490,
  physicalUnits: 3,
  physicalSkus: ["BOOK-A", "BOOK-A"]
});

assert.deepEqual(summarizeOrderLinesLegacy([]), {
  subtotalCents: 0,
  physicalUnits: 0,
  physicalSkus: []
});
~~~

The total of **5,490 cents** equals 3,000 + 990 + 1,500; the **OTHER** line is excluded. `physicalUnits` = 2 + 1 = 3; **BOOK-A appears twice** in `physicalSkus` because that is the chosen contract. Tests help the maintainer know what the “correct result” is before editing the loop.

### 6.1. Test Conditions Easy to Break Accidentally

~~~ts
const invalidUnselected: readonly OrderLine[] = [{
  sku: "BAD",
  quantity: 0,
  unitPriceCents: 100,
  kind: "physical",
  selected: false
}];

assert.throws(
  () => summarizeOrderLinesLegacy(invalidUnselected),
  /INVALID_ORDER_LINE/
);

const tooLarge: readonly OrderLine[] = Array.from(
  { length: 901 },
  () => ({
    sku: "BIG",
    quantity: 10_000,
    unitPriceCents: 1_000_000_000,
    kind: "digital" as const,
    selected: true
  })
);

assert.throws(
  () => summarizeOrderLinesLegacy(tooLarge),
  /ORDER_TOTAL_OVERFLOW/
);
~~~

**901 × 10,000 × 1,000,000,000 = 9.01 × 10^15** cents, exceeding **Number.MAX_SAFE_INTEGER = 9,007,199,254,740,991**. This test checks cumulative overflow, not realistic store pricing. Other important tests include malformed SKUs, invalid `kind` values when data arrives from JSON, and verifying the input array is not mutated.

### 6.2. Characterization Tests Should Not Lock In a Bug as Required Behavior

If an old loop accidentally skips the first line or double-counts money, a **characterization test** can record the bug while investigating the root cause. However, once confirmed as a bug, the final regression tests should reflect **the required behavior**, rather than continuing to force the program to produce wrong results. Clearly separate **behavior-preserving refactoring** from **bug fixes or business changes** in PRs or commits.

## 7. Minimal Refactoring: Name Intent, Keep a Single Pass

When aggregating multiple values in **a single pass** and ordering must be preserved, **for...of** can be very clear. First, extract input validation into a named function:

~~~ts
function assertValidOrderLine(line: OrderLine): void {
  if (
    typeof line.sku !== "string" ||
    !/^[A-Z0-9-]{1,20}$/.test(line.sku) ||
    !Number.isSafeInteger(line.quantity) ||
    line.quantity < 1 ||
    line.quantity > 10_000 ||
    !Number.isSafeInteger(line.unitPriceCents) ||
    line.unitPriceCents < 0 ||
    line.unitPriceCents > 1_000_000_000 ||
    (line.kind !== "physical" && line.kind !== "digital") ||
    typeof line.selected !== "boolean"
  ) {
    throw new Error("INVALID_ORDER_LINE");
  }
}
~~~

In a real system, **raw** HTTP data must be parsed from **unknown** before being narrowed to **OrderLine**. This function illustrates runtime checks for fields according to the contract. Extracting it does not remove validation; it makes clear that validation is **a step with its own responsibility**.

A more readable version that **still uses a single-pass loop**:

~~~ts
function summarizeOrderLines(
  lines: readonly OrderLine[]
): OrderSummary {
  let subtotalCents = 0;
  let physicalUnits = 0;
  const physicalSkus: string[] = [];

  for (const line of lines) {
    assertValidOrderLine(line);
    if (!line.selected) continue;

    const lineTotalCents = line.quantity * line.unitPriceCents;
    if (subtotalCents > Number.MAX_SAFE_INTEGER - lineTotalCents) {
      throw new Error("ORDER_TOTAL_OVERFLOW");
    }
    subtotalCents += lineTotalCents;

    if (line.kind === "physical") {
      if (
        physicalUnits > Number.MAX_SAFE_INTEGER - line.quantity
      ) {
        throw new Error("ORDER_QUANTITY_OVERFLOW");
      }
      physicalUnits += line.quantity;
      physicalSkus.push(line.sku);
    }
  }

  return { subtotalCents, physicalUnits, physicalSkus };
}
~~~

In this version, **the intent of each step is easier to see**: validate a line, skip unselected lines, add money, then handle physical items specifically. We do not force the reader to track index **i** unnecessarily. **continue** is still used because here it expresses a clear **guard clause**: unselected lines do not contribute to the result.

These are **two alternative versions** of the same logic, not code meant to be combined in one file and both called in production. A shared test suite can be used to compare behavior.

### 7.1. Why Not Extract Every Statement Into a Helper?

If we create **addMoney()**, **increaseQuantity()**, **appendSku()**, and **handleSelectedLine()** just to wrap each addition or push, the reader ends up jumping across files. **Extract Function** is useful when the extracted part has **a standalone meaning and contract**, not as a goal to shrink every block's line count at all costs.

### 7.2. A Single Loop Is Not Always Optimal

If the business logic adds many complex statistics or unrelated rules, packing them into one loop can turn into a **Long Method**. In that case, consider separating the **validation phase**, **line-selection phase**, **aggregation phase**, or dedicated components. However, if the input is very large or processed as a stream, multiple passes and temporary arrays can become a significant cost. The decision should be based on data size and real profiling.

## 8. When Intent Can Be Expressed with `filter`, `map`, and `reduce`

Collection operators help readers see the **relationship between input and output**. However, you should not use a chain of operations merely because it looks more modern:

~~~ts
// Assume each line has already been validated under the same contract.
function selectedPhysicalSkus(
  lines: readonly OrderLine[]
): string[] {
  return lines
    .filter(line => line.selected && line.kind === "physical")
    .map(line => line.sku);
}
~~~

The two operations have distinct purposes: **filter** selects lines that are selected and physical, and **map** extracts only the SKU. For regular JavaScript arrays, both preserve the order of retained elements; duplicate SKUs still appear multiple times. This function clearly expresses intent if only **a list of SKUs** is needed.

### 8.1. Using `reduce` for a Simple Single-Result Aggregation

~~~ts
function selectedQuantityTotal(
  lines: readonly OrderLine[]
): number {
  return lines.reduce((total, line) => {
    return line.selected ? total + line.quantity : total;
  }, 0);
}
~~~

This example only demonstrates the intent of summing quantities; it **does not yet replace the validation and overflow checks** of the main use case. If moved into production code, the corresponding invariants must be preserved.

**reduce** can be easy to understand when the accumulator is **a single result** and the callback has simple logic. With an accumulator object holding five arrays, four counters, several flags, and nested branches, a reducer can be **harder to read** than a **for...of** loop. Adding type annotations or creating many tiny callbacks does not automatically clarify the purpose.

### 8.2. Step Order Affects Behavior

Suppose the use case requires **validating all lines**, including unselected ones. The following chain **changes the contract**:

~~~ts
// NOT equivalent to the requirement in Section 4:
const onlySelected = exampleLines.filter(line => line.selected);
onlySelected.forEach(assertValidOrderLine);
~~~

An invalid line with **selected = false** will not be checked. A way to preserve the contract when you want multiple phases:

~~~ts
for (const line of exampleLines) {
  assertValidOrderLine(line);
}
const selected = exampleLines.filter(line => line.selected);
~~~

This adds an extra pass, but **clearly separates two independent phases**. If the dataset is small or medium and not on a hot path, the readability benefit may be worth the cost. For non-rewindable streams or very large collections, consider keeping a single pass with explicit guards.

### 8.3. `map` Is Not a Good Place for Side Effects

~~~ts
// Hard to read: using map only to mutate an external variable.
let accumulatedCents = 0;
exampleLines.map(line => {
  if (line.selected) {
    accumulatedCents += line.unitPriceCents * line.quantity;
  }
  return null;
});
~~~

Here the array returned by **map** is unused; only the side effect matters. If the intent is to perform an action for each element, **for...of** or synchronous **forEach** expresses it better. If you want to **create a new array**, use **map** returning new values. Monetary calculation here also still requires validation and overflow checks as shown earlier.

## 9. When to Use `find`, `some`, and `every` Instead of Managing Flags Manually?

A loop often appears solely to find the first element or check a condition:

~~~ts
function hasSelectedPhysicalItem(lines: readonly OrderLine[]): boolean {
  return lines.some(
    line => line.selected && line.kind === "physical"
  );
}

function firstSelectedDigitalLine(
  lines: readonly OrderLine[]
): OrderLine | undefined {
  return lines.find(
    line => line.selected && line.kind === "digital"
  );
}

function allSelectedLinesHavePositiveQuantity(
  lines: readonly OrderLine[]
): boolean {
  return lines
    .filter(line => line.selected)
    .every(line => line.quantity > 0);
}
~~~

The functions above **do not validate the entire payload** like the main use case; they illustrate specific queries. **some** returns `true` when at least one element matches; **find** returns the first matching element in traversal order; **every** returns `true` only when all checked elements satisfy the condition.

### 9.1. Early Stopping Can Matter

**some**, **every**, and **find** typically **stop as soon as enough information is known**. If the predicate only inspects data, this is a benefit. However, if the predicate also logs, updates counters, or checks all elements to detect errors, replacing a full-traversal loop with **some** can lose side effects and errors on subsequent elements.

### 9.2. Empty Sets Have Specific Semantics

In JavaScript, **[].some(predicate)** returns **false**, whereas **[].every(predicate)** returns **true**. “All elements are valid” may be logically true for an empty set; however, an order with zero lines might not be allowed to check out. If the requirement is **at least one line and all lines valid**, both must be checked:

~~~ts
function canSubmit(lines: readonly OrderLine[]): boolean {
  return lines.length > 0 &&
    lines.every(line => line.selected && line.quantity > 0);
}
~~~

This is only an **illustrative** contract. You should not assume every line must be selected in a real application. The key point is **choosing the right empty-set semantics**, not merely converting a **for** loop to **every**.

## 10. `break`, `continue`, and Multi-Level Conditionals

**break** and **continue** are not wrong. They become confusing when readers cannot tell **which loop is being exited** or **which logic is being skipped**.

### 10.1. Guard Clauses Often Simplify Loops

~~~ts
function selectedSkus(lines: readonly OrderLine[]): string[] {
  const skus: string[] = [];
  for (const line of lines) {
    if (!line.selected) continue;
    skus.push(line.sku);
  }
  return skus;
}
~~~

Placing a guard at the top of the loop removes a level of **if** wrapping the entire block below. If there are multiple consecutive guards, consider **their order**, because validation, authorization, or side effects might need to run even for skipped lines.

### 10.2. Nested Loops with `break` at the Wrong Level

~~~ts
// Example to revisit when you only want to check whether at least one match exists.
let matched = false;
for (const line of exampleLines) {
  for (const candidate of ["BOOK-A", "EBOOK"]) {
    if (line.sku === candidate) {
      matched = true;
      break; // Only exits the candidate loop.
    }
  }
}
~~~

**break** only exits the innermost loop, so the **line** loop continues running. If all you need to know is **whether any SKU is in the allowed set**, you can use **Set** and **some**:

~~~ts
const allowedSkus = new Set(["BOOK-A", "EBOOK"]);
const matched = exampleLines.some(line => allowedSkus.has(line.sku));
~~~

The latter expresses **existential intent** more clearly. However, if the old code needed to find **all** matches, record positions, or perform side effects on subsequent lines, **some** is not equivalent. The change is only justified when the contract truly is “at least one.”

### 10.3. Index-Based Loops Are Reasonable When the Index Is Meaningful

If you need to compare the current element with the previous one, implement a sliding window, or traverse a matrix, a **for loop with index `i`** can be more natural. You should not use **for...of** and manually maintain an extra counter if the index itself is an essential part of the algorithm.

## 11. Nested Loops: Can Obscure Intent and Computational Cost

Suppose each order line needs to look up details in a catalog:

~~~ts
type CatalogItem = Readonly<{
  sku: string;
  title: string;
}>;

function describeLinesSlow(
  lines: readonly OrderLine[],
  catalog: readonly CatalogItem[]
): string[] {
  const titles: string[] = [];

  for (const line of lines) {
    let found: CatalogItem | undefined;
    for (const item of catalog) {
      if (item.sku === line.sku) {
        found = item;
        break;
      }
    }
    if (!found) throw new Error("UNKNOWN_SKU");
    titles.push(found.title);
  }

  return titles;
}
~~~

With **n** lines and **m** products in the catalog, linear search inside each iteration can take **O(n × m)** time in the worst case. The code may be correct and fast enough for a small catalog; you cannot conclude optimization is needed if the data is small or the function is rarely called.

### 11.1. Named Indexing and Handling Duplicate Keys

~~~ts
function indexCatalogBySku(
  catalog: readonly CatalogItem[]
): Map<string, CatalogItem> {
  const bySku = new Map<string, CatalogItem>();
  for (const item of catalog) {
    if (bySku.has(item.sku)) {
      throw new Error("DUPLICATE_CATALOG_SKU");
    }
    bySku.set(item.sku, item);
  }
  return bySku;
}

function describeLines(
  lines: readonly OrderLine[],
  catalog: readonly CatalogItem[]
): string[] {
  const bySku = indexCatalogBySku(catalog);
  return lines.map(line => {
    const item = bySku.get(line.sku);
    if (!item) throw new Error("UNKNOWN_SKU");
    return item.title;
  });
}
~~~

Building the index takes expected **O(m)** time, looking up each SKU takes expected **O(1)** on average, for an expected total of **O(n + m)**. This is asymptotic analysis for a hash-backed `Map` and suitable data, **not a guarantee of specific runtime**. This approach also consumes **O(m)** extra memory. If the catalog is very small, creating a `Map` may not be worth the overhead.

**Behavioral difference to watch:** the old loop picked **the first matching record** when the catalog had duplicate SKUs; the indexed version above **rejects duplicate SKUs**. If duplicate catalog entries are invalid data under the contract, this is a useful check, but it is still a **behavioral change** that needs confirmation. If refactoring must preserve selecting the first record, the index must be built according to that policy and verified with tests.

### 11.2. Do Not Optimize the Wrong Bottleneck

If the catalog is fetched via one SQL query per line, the bigger issue may be **N+1 queries**, not loop syntax. In that case, the solution may be a **batch query** or changing how data is queried. A neat-looking loop can still execute thousands of I/O operations; examine profiling data and actual request counts.

## 12. Mutating a Collection While Iterating

A subtle bug occurs when iterating an array by index while calling **splice()** on elements:

~~~ts
const numbers = [1, 2, 4, 5];

for (let i = 0; i < numbers.length; i++) {
  if (numbers[i] % 2 === 0) {
    numbers.splice(i, 1);
  }
}

// The result in this case is [1, 4, 5], not [1, 5].
~~~

When removing **2**, the element **4** shifts into the current position; **i++** causes the loop to skip over it. This is a concrete bug caused by **index control and mutation interacting**. Not every `splice` inside a loop is wrong, but readers must understand exactly how indices shift.

### 12.1. When the Goal Is Creating a New List

~~~ts
const original = [1, 2, 4, 5];
const onlyOdd = original.filter(value => value % 2 !== 0);

// original is still [1, 2, 4, 5].
// onlyOdd is [1, 5].
~~~

**filter** expresses the intent “keep only odd elements” and does not mutate the input array. If business logic requires **in-place array mutation**, choose another algorithm with a clear contract: for example, iterating backward with **splice** or using a compaction mechanism. You should not switch from in-place to copying if callers rely on sharing the same array reference.

### 12.2. `sort` Also Has a Side Effect

**Array.sort()** sorts **in place**. If you only want a list for display, you can copy the array first and then sort. However, if the input must preserve order for generating documents, changing the sort or using a **Set** will break the contract even if the code looks shorter.

## 13. Asynchronous Loops: `forEach` Does Not Await Promises

A common bug pattern in TypeScript/JavaScript is:

~~~ts
async function sendAllWrong(
  ids: readonly string[],
  send: (id: string) => Promise<void>
): Promise<void> {
  ids.forEach(async id => {
    await send(id);
  });
  // The function may finish before send completes for the elements.
}
~~~

**forEach** does not await the Promises returned by the async callback. If **send()** throws an error, it can become an **unhandled rejected Promise** rather than being handled by the caller of **sendAllWrong**. This is not only hard to read, it can also violate the use case's **“all sent”** guarantee.

### 13.1. When Processing Must Be Sequential and Stop on Error

~~~ts
async function sendAllSequentially(
  ids: readonly string[],
  send: (id: string) => Promise<void>
): Promise<void> {
  for (const id of ids) {
    await send(id);
  }
}
~~~

The next call runs only after the previous call finishes. **Completion order** follows array order when each call succeeds; when **send** throws, the loop stops and the function's Promise rejects. This contract fits when there are ordering dependencies or you want to fail fast on error.

### 13.2. When Tasks Are Truly Independent

~~~ts
async function sendAllConcurrently(
  ids: readonly string[],
  send: (id: string) => Promise<void>
): Promise<void> {
  await Promise.all(ids.map(id => send(id)));
}
~~~

**Promise.all** waits for all calls to succeed or **rejects upon encountering the first failed Promise**. However, other calls that have already started **are not automatically canceled** when one call fails. Therefore, this approach is only appropriate when tasks are independent, the volume will not cause overload, and the failure contract tolerates already-started side effects. If concurrency must be bounded, use a controlled **concurrency limiter/queue** rather than firing tens of thousands of I/O calls just to avoid a `for` loop.

**Promise.all** preserves element order in the **results** array, but **completion order and side-effect order** can differ. If payment gateway calls, audit logging, or state updates must happen in order, do not replace a sequential loop with a parallel map.

### 13.3. Do Not Replace a Sequential Loop with Parallel Execution Just for Speed

If each iteration reads inventory and updates the same SKU, **running in parallel** can create race conditions. Conversely, for many independent resource reads, running sequentially can unnecessarily increase latency. The choice involves **business rules, infrastructure limits, and consistency**, not just code aesthetics.

## 14. Loops with Databases, Networks, and Side Effects

A loop can be short yet perform a huge amount of I/O:

~~~ts
async function loadProductTitles(
  skus: readonly string[],
  repository: {
    findTitle(sku: string): Promise<string | null>;
  }
): Promise<string[]> {
  const titles: string[] = [];
  for (const sku of skus) {
    const title = await repository.findTitle(sku);
    if (title === null) throw new Error("UNKNOWN_SKU");
    titles.push(title);
  }
  return titles;
}
~~~

The code expresses intent clearly, but with 5,000 SKUs it can trigger **5,000 queries**. An optimization might be batch querying and mapping results by SKU, with explicit policies for missing items, duplicates, and ordering. Changing syntax to **map** should not be considered an I/O optimization if the repository is still called per item.

### 14.1. Atomicity of a Batch of Operations

If a loop creates orders, deducts inventory, and emits events per line, determine the **transaction unit**: one line or the entire order? Splitting into multiple handler functions does not automatically guarantee rollback when the third line fails. You may need transactions, outbox, idempotency, or an appropriate compensation mechanism. **Splitting a loop for readability** and **designing data consistency** are related tasks, but one does not replace the other.

### 14.2. Logging Can Alter Timing and Ordering

Logging inside a loop helps observability, but should not become a source of data for business decisions. When splitting or running in parallel, log count, log order, and **correlation ID** attachment may change; tests should focus on contracted side effects rather than tightly locking down unimportant implementation details.

## 15. Balancing Clarity with Performance and Memory

A single loop can validate, filter, and compute multiple statistics in **O(n)** time and **O(k)** memory for the result. Splitting into **validate → filter → map → reduce** can increase pass count, intermediate arrays, and allocation pressure. Both approaches may remain **O(n)**, yet their practical costs differ.

| Choice | Common Benefits | Costs or Risks |
| --- | --- | --- |
| **Single-pass `for...of`** | Few allocations, easy ordering preservation, stream-friendly | Can accumulate too many responsibilities |
| **Multi-phase `filter/map/reduce`** | Clear intent per operation, composable for small data | Multiple passes, intermediate arrays, easy to shift validation order |
| **`reduce` accumulator object** | Can aggregate multiple results in one pass | Callback easily bloats into hard-to-read branching blocks |
| **`Map`/`Set`** | Key/existence lookups are expressive and often fast | Memory overhead; duplicates and ordering need explicit contracts |
| **Sequential async processing** | Preserves order, step-by-step error control | Higher latency when tasks are independent |
| **`Promise.all`** | Increases concurrency for independent tasks | Pressure on external systems, harder to control side effects and cancellation |

Complexity figures are algorithmic estimates, **insufficient on their own to choose a design for every system**. With small datasets, readability may matter more than a few temporary arrays; when processing millions of rows or large streams, single-pass execution may be a critical requirement. Use **profiling/benchmarking on representative data** before trading away clarity for optimization.

### 15.1. Preserving Arithmetic Semantics and Units

Money calculations require knowing cents, weight units, rounding rules, and integer bounds. Moving a sum to **reduce** without overflow protection can corrupt monetary values, especially on large datasets. **Structural refactoring does not grant permission to change arithmetic policy.**

### 15.2. Streaming and Result Stability

When input is a non-rewindable iterator/stream, **validate all, then filter, then reduce** may be infeasible without buffering data. A single loop with named steps can still be the clearest and most memory-efficient option. If results must be withheld until all data is valid, choose an appropriate buffering or commit protocol.

## 16. Distinguishing Confusing Loops from Legitimately Complex Algorithms

Not every loop with many branches is a code smell. A parser, compressor, graph algorithm, or state machine may require state variables and multiple branches because **the algorithm itself has irreducible complexity**.

Ask:

- Do the branches together serve **a single algorithmic concept**, or are unrelated business tasks mixed together?
- Are state variables given clear names and invariants?
- Can meaningful steps be extracted without fragmenting control flow?
- Does extracting functions force passing too many intermediate variables back and forth?
- Are there tests for boundary conditions, ordering, and complexity?

### 16.1. Sometimes Renaming Variables Is a Big Enough Improvement

Changing **x**, **k**, **v** to **line**, **selectedCount**, **lineTotalCents**, or names that indicate units can help readers immediately. You may not need to build a **LoopProcessor**, **IterationManager**, or new class. **The smallest level of abstraction that solves the problem** is usually the right choice.

### 16.2. Do Not Create Abstractions Just to Hide a Confusing Loop

~~~ts
class LoopProcessor {
  run(lines: readonly OrderLine[]): OrderSummary {
    return summarizeOrderLinesLegacy(lines);
  }
}
~~~

This class merely forwards to the old loop without naming a new policy or isolating side effects. It does not clarify intent; maintainers still have to open the original function. **Extract Class** is useful when there is an independent responsibility and lifecycle, not just because a method contains the **for** keyword.

## 17. Testing and Verification After Refactoring

After replacing with **summarizeOrderLines** from Section 7, use the same data and expectations:

~~~ts
assert.deepEqual(summarizeOrderLines(exampleLines), {
  subtotalCents: 5_490,
  physicalUnits: 3,
  physicalSkus: ["BOOK-A", "BOOK-A"]
});

assert.deepEqual(summarizeOrderLines([]), {
  subtotalCents: 0,
  physicalUnits: 0,
  physicalSkus: []
});

assert.throws(
  () => summarizeOrderLines(invalidUnselected),
  /INVALID_ORDER_LINE/
);

assert.throws(
  () => summarizeOrderLines(tooLarge),
  /ORDER_TOTAL_OVERFLOW/
);
~~~

These are **behavioral tests**, not tests asserting that the code uses **for...of**, **reduce**, or an arbitrary number of helpers. The outputs and invariants are the contracts that matter.

### 17.1. Verification Matrix to Consider

| Scenario | Expectation |
| --- | --- |
| Empty list | Empty/zero result per contract |
| Only unselected lines | Excluded from subtotal, but still validated |
| Selected digital line | Added to money; does not add `physicalUnits`/SKU |
| Two physical lines with same SKU | Keeps both occurrences if required by contract |
| One invalid line at the end of the array | Detects error even if earlier lines were provisionally computed |
| Total exceeding safe integer | Throws error, does not return misrounded total |
| Input array reused | Original data is not mutated |
| Loop with break/continue | No items that should be processed are lost |
| Async processing | Result is confirmed only after required work completes |
| Very large dataset | Does not incur memory/latency beyond acceptable limits |

### 17.2. Use Differential Testing Carefully

When refactoring an old algorithm that is not yet fully understood, you can run **the same dataset** through the before/after versions and compare results, errors, and side effects. However, if both versions share a bug, matching outputs **do not prove correctness against requirements**. Combine **business-contract tests**, characterization tests, and logic review.

### 17.3. Check Mutated Data or Shared State

If the old loop mutated input objects, refactoring to **map** creating new objects may affect callers relying on the old references. Check **mutation**, ordering, callback invocation counts, and mid-loop failure handling. For code handling multiple threads, workers, or requests, add concurrency tests at the appropriate layer if shared state can affect results.

## 18. Process for Reading, Evaluating, and Improving a Loop

### Step 1. State Inputs, Outputs, and Invariants

Do not start with “change `for` to `reduce`.” Write a sentence: **“From selected lines, calculate subtotal and physical SKUs in order; every line must be valid.”**

### Step 2. Label Each Segment Inside the Loop

Mark **validation**, **filter**, **map**, **aggregate**, **search**, **mutation**, **I/O**, and **error handling**. If one branch does multiple unrelated jobs, it is a candidate for splitting or changing boundaries.

### Step 3. Find Where Results Depend on Order

Check **break**, **continue**, index updates, **sort**, **Set**, callback order, exception handling, and async calls. Ask which behaviors are observed by users or external systems.

### Step 4. Write Tests Describing Current and Desired Behavior

Create empty, error, duplicate, start/end-of-array, and large-total datasets; document accepted behavior. If the old code has a bug, document the bug separately from refactoring.

### Step 5. Choose the Smallest Refactoring

- **Rename Variable** when names and units are missing.
- **Guard Clause / restructuring conditionals** when nested branches are hard to read.
- **Extract Function** for validation or named domain rules.
- **filter/map/reduce/find/some/every** when they directly express intent.
- **for...of** when a clear single pass or sequential operations are needed.
- **Map/Set** when key/existence lookups are needed, with explicit contracts for duplicates and ordering.
- **Batch I/O or transactions** when the main issue is query count or consistency.

### Step 6. Run Tests, Type-Check, and Re-read Complexity

Verify no side effects were dropped, errors are not handled unexpectedly differently, and pass counts did not grow excessively. Assess hot spots via profiling rather than guessing.

### Step 7. Evaluate Using a Follow-Up Change

For example, add a requirement: “only selected physical SKUs are scheduled for shipping.” Can a maintainer locate the relevant condition immediately? Do they have to simulate the loop flow less? Do tests catch a forgotten condition? That is a practical signal of design quality.

## 19. Relationship to Other Code Smells in the Module

| Code Smell | How Loops Can Be Involved | Verification Before Changing |
| --- | --- | --- |
| **Long Method** | A loop contains many processing blocks and long branches | Are there named business steps to extract, or would over-splitting fragment the flow? |
| **Large Class** | A service contains many loops processing unrelated data groups | Do the operations share the same responsibility and reason to change? |
| **Duplicate Code** | Multiple places filter/compute the same rule with slightly different conditions | Do they share the same **business knowledge**, or just similar syntax? |
| **Feature Envy** | A loop in an external service repeatedly reads and mutates an entity's internal data | Does the behavior belong on the entity/value object, or is the use case coordinating multiple objects? |
| **Shotgun Surgery** | Changing one rule forces editing multiple loops in controllers, services, and batch jobs | Can **one source of decision** be centralized while keeping valid boundaries? |

Confusing loops can also appear alongside **Mutable Data** when multiple accumulators or shared objects are mutated across stages. Moving helpers outside while still mutating shared state may leave the risk intact. Proper refactoring clarifies **ownership, lifecycle, and side effects**, not just loop syntax.

### 19.1. Do Not Apply DRY Prematurely

Two loops with similar syntax—where one calculates shipping fees and the other calculates commissions—may have **separate policies and reasons to change**. Forcing them into a **UniversalLoopProcessor** with multiple flags can create the wrong abstraction. Merge logic only when there is evidence that both places enforce **the same rule**.

## 20. Evaluating with Metrics, Change History, and Reader Feedback

| Observation | What Does It Suggest? | Limitation |
| --- | --- | --- |
| Branch count, loop nesting depth | Reading effort may be high | Complex algorithms may legitimately need branches |
| Number of accumulators and mutable flags | Are there multiple responsibilities or hard-to-track state? | A single pass computing multiple stats can be efficient |
| Count of **break/continue** | Risk of skipping steps or unclear exit points | Simple guard clauses can use `continue` effectively |
| Number of collection passes | Did CPU/memory cost rise after refactoring? | A few passes over small data do not matter |
| Queries / HTTP calls inside loop | Is there an N+1 or unnecessary I/O issue? | Some requirements genuinely demand sequential calls |
| Off-by-one, missing-item, mutation bugs | Is there evidence of hard-to-control behavior? | Bugs also depend on validation and tests |
| Files edited together on policy changes | Is a rule duplicated or scattered? | One change may normally require updating multiple contracts |
| Time to locate edit points and review | Is intent clearer after refactoring? | Depends on reviewer experience and requirement difficulty |
| CPU/memory profiles with real data | Are loops a bottleneck? | Microbenchmarks do not always reflect production |

There is no universal threshold such as “a loop over 15 lines is a smell” or “more than one loop is bad design.” Metrics help **prioritize investigation**; decisions rest on contracts and usage evidence.

## 21. Practice Exercises and Suggested Solutions

### Exercise 1. One Loop Doing Three Jobs

~~~ts
function inspectScores(scores: readonly number[]): {
  passed: number[];
  total: number;
} {
  const passed: number[] = [];
  let total = 0;
  for (const score of scores) {
    if (score >= 0) total += score;
    if (score >= 50) passed.push(score);
  }
  return { passed, total };
}
~~~

**Question:** Should this be changed to **filter + reduce**?

**Hint:** First name the two intents: **sum of non-negative scores** and **list of passing scores**. They can be split into separate filter/aggregate operations if data is small, or kept in a single pass when performance matters. Clarify whether negative scores are invalid data or simply excluded from the total; if they are invalid, switching to throwing an error is a **behavioral change**, not just refactoring.

### Exercise 2. Empty Set and `every`

An application has:

~~~ts
const isAllReady = tasks.every(task => task.ready);
~~~

**Question:** When **tasks = []**, what is the value? Is that always appropriate for enabling a “Complete” button?

**Hint:** **every** returns **true** on an empty array. If business rules allow completion only when **there is at least one task** and all are ready, add **tasks.length > 0**. Do not replace a loop with a **non-empty** check using `every` and miss that contract.

### Exercise 3. `break` at the Wrong Level

Two nested loops check whether any line has an allowed SKU. After a match, **break** exits the SKU-list loop, while the lines loop keeps running.

**Hint:** If the result is only a boolean and the predicate has no side effects, use **Set** and **some** to express “exists.” If all matches must be returned or data kept in order, choose the corresponding operation; do not use `some` just for shorter code.

### Exercise 4. Removing Elements in a `for` Loop

Why might the **splice()** snippet in Section 12 skip the number **4** after removing **2**?

**Hint:** Because subsequent elements shift left while index **i** still increments. If the goal is creating a new array, **filter** is clearer. If in-place mutation is required, iterate backward or adjust the index with proper tests.

### Exercise 5. Async `forEach`

A use case calls:

~~~ts
invoiceIds.forEach(async id => {
  await sendInvoice(id);
});
return { sent: invoiceIds.length };
~~~

**Question:** Why might the API report “sent” prematurely?

**Hint:** **forEach** does not await the callback's Promises. If completion must happen sequentially, use **for...of + await**; if independent, use an appropriate wait-all mechanism such as **Promise.all** and define error handling, concurrency limits, and side effects. Do not assume **Promise.all** rolls back already-succeeded sends.

### Exercise 6. Two Catalogs with Duplicate SKUs

The old loop found the first catalog item matching a SKU. The new version puts the catalog into a **Map** via **set** per record, making the last record win.

**Hint:** This is a behavioral change due to duplicate-key handling. If SKUs must be unique, confirm the rule and add tests rejecting duplicates. If duplicates are valid data and “first” is needed, build the index conditionally, setting only when the key is absent. **Map does not automatically preserve the old loop's duplicate policy.**

### Exercise 7. Loop Calculating Total Price

A developer replaces a subtotal loop with:

~~~ts
const subtotal = lines
  .filter(line => line.selected)
  .reduce((sum, line) => sum + line.unitPriceCents * line.quantity, 0);
~~~

**Question:** Compared to the main example's contract, what checks might be lost?

**Hint:** It loses validation for unselected lines, drops safe-integer overflow checks, fails to produce `physicalUnits`/SKUs, and may mislead readers into thinking client-sent prices are trusted. A short formula is not enough; preserve all outputs and invariants, or separate named, tested operations.

### Exercise 8. When to Keep a Single Pass?

A service processes a stream of millions of rows. It must validate each row and aggregate three metrics before writing one summary record; the stream cannot be rewound.

**Hint:** Keeping a single-pass **for...of / for await...of** with clear variable names and helpers can be better than building three intermediate arrays. Distinguish synchronous vs. asynchronous streams, error handling, memory limits, and ensure incomplete results are not committed if a row fails.

## 22. Summary

**Confusing Loops is a signal that loop control mechanics obscure the purpose of the processing.** A block of code can work yet be hard to modify because multiple tasks, branches, accumulators, and side effects are tangled together. Even so, a clear **for...of** or a single-pass algorithm with multiple accumulated values is **not automatically a code smell**.

Start with **inputs, outputs, invariants, ordering, and side effects**. Name actions such as validation, filtering, transformation, aggregation, and lookup; write tests for outputs, boundary cases, duplicates, arithmetic, and errors. Then choose **Extract Function, guard clauses, map/filter/reduce, find/some/every, Map/Set, or keeping the existing loop** according to intent and real complexity. With I/O and async code, check **await ordering, concurrency, transactions, and load limits**, because changing syntax does not guarantee preserving behavior.

**Good refactoring is not about deleting all loops, but about making it immediately clear which rules the processing protects, where changes belong, and how it is verified.** Line count, helper count, or functional style are merely means; **maintainability and correctness confirmed by context and tests** are the goal.
