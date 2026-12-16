# Detecting Objects with Confusing Intermediate States

**Temporary Field** is a code smell that appears when an object property **is meaningful only during a brief phase or a specific execution flow**, yet is kept as state of the entire object. At other times, the field must hold `null`, a default value, or a "not yet computed" marker. When multiple temporary fields coexist, readers cannot easily tell which combinations are valid, which method must run first, and whether the result still corresponds to the current input.

A `null` field or a variable used in phases is **not automatically a code smell**. Many objects have valid lifecycle states: an order awaiting payment, an unopened connection, a transaction being recorded. What warrants investigation is when **data belonging exclusively to a single execution** is kept at object scope longer than necessary, introducing *temporal coupling*, stale values, and hard-to-verify update paths.

In the **Temporary Field** chapter of the Code Smell module, we combine inspecting responsibilities, dependencies, tests, and change history to decide whether to use local variables, extract a single-run processing object, group into a parameter object, or maintain an explicit state model. The mindset is the same as when studying Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery: identify maintainability risks **before refactoring**, rather than mechanically deleting a field just because it is occasionally empty.

After this lesson, you will be able to:

- Identify fields initialized only during a processing phase and intermediate state combinations that are hard to explain.
- Distinguish state **belonging to an object's lifecycle** from data **belonging only to a single call or processing session**.
- Spot bugs caused by wrong call order, mutated input data, stale caches, or two requests sharing one instance.
- Choose ways to reduce temporary state while preserving caller contracts and verifying with characterization tests.

## 1. Core Sign: A Field Meaningful Only "After Calling ..."

Consider a sales report builder:

```ts
class ReportDraft {
  title: string | null = null;
  rows: ReadonlyArray<SaleLine> | null = null;
  lineTotalsVnd: ReadonlyArray<number> | null = null;
  grandTotalVnd: number | null = null;
  renderedText: string | null = null;
}
```

Ask what each field means:

- `title` and `rows` exist only after calling `prepare(input)`.
- `lineTotalsVnd` and `grandTotalVnd` exist only after calling `calculate()`.
- `renderedText` exists only after calling `render()`.
- After `prepare()` for another report, values computed in the previous run must be cleared; missing a single field can mix old data with new data.

To understand a method, we cannot just read its parameters—we must also deduce **which methods have run beforehand**. If `render()` works only after `prepare()` and `calculate()`, the instance's state becomes a **hidden** precondition.

With five "present/absent" fields, formally one can imagine up to `2^5 = 32` presence combinations. Yet the valid flow in the example has only four meaningful states: *unprepared*, *prepared*, *calculated*, *rendered*. The number 32 merely illustrates cognitive load, **not the number of states actually reachable via all public API paths**.

| Expected Phase | `title`, `rows` | `lineTotalsVnd`, `grandTotalVnd` | `renderedText` |
| --- | --- | --- | --- |
| Unprepared | `null` | `null` | `null` |
| Prepared | Present | `null` | `null` |
| Calculated | Present | Present | `null` |
| Rendered | Present | Present | Present |

Combinations like "`renderedText` is present while `lineTotalsVnd` is missing", or "`rows` changed while totals still reflect old `rows`" carry no valid meaning. The more separate write paths exist, the harder it becomes to avoid such combinations.

### Signals Worth Looking For in Code Reviews

| Signal | Verification Question | Risk |
| --- | --- | --- |
| Multiple `nullable` fields used only within one group of methods | Why do they live on the instance instead of one processing run's scope? | Hidden phases, many `null` check branches |
| Caller must invoke `initialize → compute → finish` in exact order | Is the order a business contract or an artifact of the implementation? | Temporal coupling, errors when skipping a step |
| One method clears several fields back to `null` | Is temporary processing state being simulated with long-lived data? | Forgotten resets, stale cache retained |
| Field references input that can be mutated externally | Does the object truly own an input snapshot? | Computed from data A, displayed with data B |
| Instance is reused across multiple requests or async tasks | Can two executions interleave? | Cross-request context mixing |
| A few fields serve only report formatting | Could they be local variables or a result object? | Business object bloated by temporary data |

Do not confuse Temporary Field with *Data Class*: Data Class concerns **data and behavior placed across wrong responsibilities**; Temporary Field concerns **fields lacking continuous meaning throughout the instance's lifecycle**. Both code smells can appear together, but the real problem must be resolved at the right boundary.

## 2. Example Contract: Generating One Report Is One Unit of Work

Suppose a system outputs a simple plain-text sales report, governed by these **example rules**:

1. `title` is trimmed at both ends and must not be empty or contain newline characters.
2. The report has at least one line. Each `sku` after `trim()` contains only uppercase letters A–Z, digits 0–9, hyphens, or underscores.
3. `quantity` is a positive safe integer; `unitPriceVnd` is a non-negative safe integer, denominated in VND.
4. `lineTotalVnd = quantity × unitPriceVnd`; line totals and products must stay within JavaScript safe integer bounds.
5. Lines are printed in exact input order with fixed formatting. A successfully generated report must not change on its own if the caller modifies the input array **after** generation completes.
6. The same valid input must yield the same result, regardless of whether other reports were generated previously.

This is not a real-world accounting or CSV export specification: there are no taxes, discounts, exchange rates, decimal rounding, CSV escaping, or permissions. We choose a simple boundary to focus on the **lifetime scope of intermediate data**.

Type declarations and helpers shared by both before/after examples:

```ts
type SaleLine = Readonly<{
  sku: string;
  quantity: number;
  unitPriceVnd: number;
}>;

type SalesReportInput = Readonly<{
  title: string;
  lines: ReadonlyArray<SaleLine>;
}>;

function normalizeTitle(rawTitle: string): string {
  const title = rawTitle.trim();
  if (title.length === 0 || /[\r\n]/.test(title)) {
    throw new Error("INVALID_TITLE");
  }
  return title;
}

function normalizeSku(rawSku: string): string {
  const sku = rawSku.trim();
  if (!/^[A-Z0-9_-]+$/.test(sku)) {
    throw new Error("INVALID_SKU");
  }
  return sku;
}

function calculateLineTotalVnd(line: SaleLine): number {
  normalizeSku(line.sku);
  if (!Number.isSafeInteger(line.quantity) || line.quantity <= 0) {
    throw new Error("INVALID_QUANTITY");
  }
  if (!Number.isSafeInteger(line.unitPriceVnd) ||
      line.unitPriceVnd < 0) {
    throw new Error("INVALID_PRICE");
  }
  const total = line.quantity * line.unitPriceVnd;
  if (!Number.isSafeInteger(total)) {
    throw new Error("LINE_TOTAL_OVERFLOW");
  }
  return total;
}

function sumLineTotalsVnd(totals: ReadonlyArray<number>): number {
  let sum = 0;
  for (const total of totals) {
    const next = sum + total;
    if (!Number.isSafeInteger(next)) {
      throw new Error("REPORT_TOTAL_OVERFLOW");
    }
    sum = next;
  }
  return sum;
}

function describeSaleLine(line: SaleLine, lineTotalVnd: number): string {
  return normalizeSku(line.sku) + " | " +
    line.quantity + " x " + line.unitPriceVnd +
    " = " + lineTotalVnd + " VND";
}

function formatReportText(
  title: string,
  descriptions: ReadonlyArray<string>,
  totalVnd: number
): string {
  return "SALES REPORT: " + title + "\n" +
    descriptions.join("\n") + "\nTOTAL: " + totalVnd + " VND";
}
```

Pure helpers keep the focus on **how lifecycles are organized**, rather than two differing calculation algorithms. If real legacy code repeats validation conditions across multiple methods, that is also a sign of Duplicate Code; consolidating them into one place must rely on genuinely identical semantics and tests.

## 3. Before Refactoring: An Object Carrying Temporary Data Across Three Steps

The following class appears protected by `private` and call-order errors. Yet each phase leaves a set of fields meaningful only **temporarily**:

```ts
class SalesReportBuilderBefore {
  private reportTitle: string | null = null;
  private rows: ReadonlyArray<SaleLine> | null = null;
  private lineTotalsVnd: ReadonlyArray<number> | null = null;
  private grandTotalVnd: number | null = null;
  private renderedText: string | null = null;

  prepare(input: SalesReportInput): void {
    const title = normalizeTitle(input.title);
    if (input.lines.length === 0) {
      throw new Error("EMPTY_REPORT");
    }
    this.reportTitle = title;
    this.rows = input.lines; // Holds reference to the caller's array.
    this.lineTotalsVnd = null;
    this.grandTotalVnd = null;
    this.renderedText = null;
  }

  calculate(): void {
    if (this.rows === null) {
      throw new Error("NOT_PREPARED");
    }
    const totals = this.rows.map(calculateLineTotalVnd);
    const total = sumLineTotalsVnd(totals);
    this.lineTotalsVnd = totals;
    this.grandTotalVnd = total;
    this.renderedText = null;
  }

  render(): string {
    if (this.reportTitle === null || this.rows === null ||
        this.lineTotalsVnd === null || this.grandTotalVnd === null) {
      throw new Error("NOT_CALCULATED");
    }
    const descriptions = this.rows.map(
      (line, index) => describeSaleLine(line, this.lineTotalsVnd![index])
    );
    this.renderedText = formatReportText(
      this.reportTitle, descriptions, this.grandTotalVnd
    );
    return this.renderedText;
  }

  getCachedText(): string {
    if (this.renderedText === null) {
      throw new Error("NOT_RENDERED");
    }
    return this.renderedText;
  }
}
```

Example valid call path:

```ts
const builder = new SalesReportBuilderBefore();
builder.prepare({
  title: "Week 1",
  lines: [
    { sku: "SKU-1", quantity: 2, unitPriceVnd: 100_000 },
    { sku: "SKU-2", quantity: 1, unitPriceVnd: 50_000 },
  ],
});
builder.calculate();
const report = builder.render();

// SALES REPORT: Week 1
// SKU-1 | 2 x 100000 = 200000 VND
// SKU-2 | 1 x 50000 = 50000 VND
// TOTAL: 250000 VND
```

The methods can be invoked properly, yet multiple fields on the same instance must be kept synchronized across phases. Whenever an intermediate calculation (such as tax or shipping fee) is added, a developer must determine where to reset the new field, which step computes it, and which phase may read it.

## 4. Pointing Out Concrete Bugs Instead of Concluding from Field Count

### 4.1. Call-Order Dependency

```ts
const b = new SalesReportBuilderBefore();

// b.calculate();   // NOT_PREPARED
// b.render();      // NOT_CALCULATED
// b.getCachedText(); // NOT_RENDERED

b.prepare({
  title: "Week 2",
  lines: [{ sku: "A-01", quantity: 1, unitPriceVnd: 30_000 }],
});
// b.render();      // NOT_CALCULATED: missing calculate().
b.calculate();
b.render();        // Only valid now.
```

These errors prove the class enforces a **phased call protocol**. That may be a genuine requirement for a long-running processor, but if the sole purpose is "accept data and produce a string", forcing callers to remember three methods is unnecessary overhead. The `prepare → calculate → render` order should be an **implementation detail**, not necessarily a public API.

### 4.2. Computed Data and Displayed Data No Longer Match

```ts
const mutableRows = [
  { sku: "A-01", quantity: 2, unitPriceVnd: 100_000 },
];

const old = new SalesReportBuilderBefore();
old.prepare({ title: "Batch A", lines: mutableRows });
old.calculate(); // Computes lineTotalVnd = 200000.

// Caller mutates the same object before render.
mutableRows[0].quantity = 3;
const inconsistent = old.render();

// Output contains: A-01 | 3 x 100000 = 200000 VND
// The new quantity no longer matches the amount computed for the old quantity.
```

TypeScript's `ReadonlyArray` and `Readonly<...>` restrict writes **through the type system** at compile time; they do not freeze a mutable array still held by the caller. Because the builder stores `input.lines` directly, calculation and rendering can read **two different logical versions** of the same data. This is stronger evidence than "many fields are bad": the output can be semantically wrong even though every individual value is valid.

### 4.3. Two Executions Can Overwrite Each Other's Context

An instance reused in a server application or held in a singleton can be shared by multiple tasks. Look at the illustrative sequence:

```text
Task A                         Shared SalesReportBuilderBefore     Task B
prepare(report A)            -> fields hold A
await load extra data
                                                        prepare(report B)
                             <- fields hold B
                                                        calculate()
                                                        render() -> B
calculate()
render() -> B (instead of A)
```

If every request gets its own builder and input cannot be mutated between steps, this scenario does not happen. However, when an API relies on temporary instance state, **instance lifetime becomes a critical architectural decision**. Never assume a singleton is safe just because the class holds no customer names in public fields.

### 4.4. Currently Correct Resets Can Still Break Later

The example's `prepare()` properly clears `lineTotalsVnd`, `grandTotalVnd`, and `renderedText`, so it **does not intentionally contain a reset bug** along the current call path. Even so, if a `taxTotalVnd` field is added later and someone forgets to reset or recompute it, the object can retain results from the previous run.

This is a **structural risk**: correctness depends on every method knowing and updating the right set of fields per phase. One should not claim code already has a concrete bug without proving it via a runnable case, nor ignore the cost of maintaining state combinations.

## 5. After Refactoring: Single Call, Temporary Data in Local Scope

Because the report in the example is generated completely in one go, we can apply **Extract Function / Replace Temporary Field with Local Variable**: the function receives input, snapshots required values, computes, formats, and returns a result. No builder needs to retain phases.

```ts
type SalesReport = Readonly<{
  title: string;
  totalVnd: number;
  text: string;
}>;

function generateSalesReport(input: SalesReportInput): SalesReport {
  const title = normalizeTitle(input.title);
  if (input.lines.length === 0) {
    throw new Error("EMPTY_REPORT");
  }

  // Capture primitive values of each line within the same call.
  const capturedLines: SaleLine[] = input.lines.map((line) => ({
    sku: line.sku,
    quantity: line.quantity,
    unitPriceVnd: line.unitPriceVnd,
  }));

  const lineTotalsVnd = capturedLines.map(calculateLineTotalVnd);
  const totalVnd = sumLineTotalsVnd(lineTotalsVnd);

  const descriptions = capturedLines.map((line, index) =>
    describeSaleLine(line, lineTotalsVnd[index])
  );
  const text = formatReportText(title, descriptions, totalVnd);
  return Object.freeze({ title, totalVnd, text });
}

const result = generateSalesReport({
  title: "Week 1",
  lines: [
    { sku: "SKU-1", quantity: 2, unitPriceVnd: 100_000 },
    { sku: "SKU-2", quantity: 1, unitPriceVnd: 50_000 },
  ],
});

console.log(result.totalVnd); // 250000
console.log(result.text);
// SALES REPORT: Week 1
// SKU-1 | 2 x 100000 = 200000 VND
// SKU-2 | 1 x 50000 = 50000 VND
// TOTAL: 250000 VND
```

**What improved?**

- `capturedLines`, `lineTotalsVnd`, `totalVnd`, and `descriptions` **live only for the duration of the call**. There is no need to reset them before the next turn.
- There are no `NOT_PREPARED` or `NOT_CALCULATED` states for the new API: the caller invokes one function with a clear contract.
- Input lines are copied into new objects of primitives before calculation. Once the function returns, mutating the original array **cannot alter the generated `text`**.
- The function performs no I/O, holds no global cache, and does not mutate input; independent calls are easy to test.
- The returned result contains only strings/numbers, frozen at runtime via `Object.freeze`; it holds no references to mutable internal data. `Readonly` remains only a TypeScript type-level guarantee.

Here, copying values suffices because all fields are strings/numbers. If records contained nested arrays, objects, or mutable `Date` instances, a shallow copy would not guarantee all inner references are decoupled from the caller. Choose a snapshot strategy matching the actual data and cost.

### Comparing the Processing Paths

```mermaid
flowchart LR
  subgraph Before["Before: temporary state on instance"]
    P["prepare(input)"] --> T["fields: title, rows"]
    T --> C["calculate()"]
    C --> S["fields: lineTotals, grandTotal"]
    S --> R["render()"]
    R --> X["field: renderedText"]
  end
  subgraph After["After: state scoped to a single call"]
    I["generateSalesReport(input)"] --> L["local capturedLines + totals"]
    L --> O["SalesReport { totalVnd, text }"]
  end
```

| Criterion | Builder Before | Function After |
| --- | --- | --- |
| Ordering required from caller | Must remember three steps | Single call |
| Intermediate data | Multiple fields meaningful by phase | Local variables |
| Instance reuse | Requires properly resetting all fields | No stateful instance |
| Mutable reference from caller | Holds caller's `rows` | Snapshots each line before computing |
| Preserved behavior | Result on valid call path with unchanged input | Keeps same formula/format on that path |
| API impact | Has `prepare/calculate/render` | Moves to `generateSalesReport`, callers must be checked |

**Compatibility note:** The API changed from three methods to one function. For callers using the builder as a **public protocol**, this is not an equivalent replacement in signature or error timing. Migrate callers in a controlled way or retain a temporary compatibility adapter; never delete an API serving other systems unannounced.

### Do We Need a New Class to "Wrap All Three Steps"?

If report generation involves many complex helpers sharing single-run data, a **method object** living solely for that run may be reasonable:

```ts
class ReportGenerationRun {
  constructor(private readonly input: SalesReportInput) {}

  execute(): SalesReport {
    return generateSalesReport(this.input);
  }
}
```

This illustrative class **adds no value over the pure function**, since it merely forwards a single call. It should not be kept in the example's simple solution. A method object is only worth considering when a large group of helpers shares a responsibility, per-run data is complex enough to encapsulate, and instances **are not reused across multiple requests**. Do not cure Temporary Field by spawning a new *Lazy Class*.

## 6. Verifying Before/After with Tests, Not Just "Feels Cleaner"

A structural change must prove that the **valid usage path** still computes exact amounts, line order, formatting, and error reporting. For the old class, we define a test-only adapter function invoking the prescribed sequence:

```ts
import { describe, expect, it } from "vitest";

function generateTextBefore(input: SalesReportInput): string {
  const builder = new SalesReportBuilderBefore();
  builder.prepare(input);
  builder.calculate();
  return builder.render();
}

function generateTextAfter(input: SalesReportInput): string {
  return generateSalesReport(input).text;
}

const variants = [
  { name: "builder before", generate: generateTextBefore },
  { name: "function after", generate: generateTextAfter },
];

const validInput: SalesReportInput = {
  title: " Week 1 ",
  lines: [
    { sku: "SKU-1", quantity: 2, unitPriceVnd: 100_000 },
    { sku: "SKU-2", quantity: 1, unitPriceVnd: 50_000 },
  ],
};

const expectedText =
  "SALES REPORT: Week 1\n" +
  "SKU-1 | 2 x 100000 = 200000 VND\n" +
  "SKU-2 | 1 x 50000 = 50000 VND\n" +
  "TOTAL: 250000 VND";

for (const variant of variants) {
  describe(variant.name, () => {
    it("preserves format, ordering, and VND total", () => {
      expect(variant.generate(validInput)).toBe(expectedText);
    });

    it("rejects empty reports", () => {
      expect(() => variant.generate({ title: "A", lines: [] }))
        .toThrow("EMPTY_REPORT");
    });

    it("rejects invalid titles", () => {
      expect(() => variant.generate({
        title: "  ", lines: validInput.lines,
      })).toThrow("INVALID_TITLE");
    });

    it("rejects invalid SKUs", () => {
      expect(() => variant.generate({
        title: "A",
        lines: [{ sku: "BAD,SKU", quantity: 1, unitPriceVnd: 10 }],
      })).toThrow("INVALID_SKU");
    });

    it("rejects non-integer or non-positive quantities", () => {
      for (const quantity of [0, -1, 1.5, Number.NaN]) {
        expect(() => variant.generate({
          title: "A",
          lines: [{ sku: "A-01", quantity, unitPriceVnd: 10 }],
        })).toThrow("INVALID_QUANTITY");
      }
    });

    it("rejects invalid unit prices", () => {
      expect(() => variant.generate({
        title: "A",
        lines: [{ sku: "A-01", quantity: 1, unitPriceVnd: -1 }],
      })).toThrow("INVALID_PRICE");
    });

    it("detects line product exceeding safe integer range", () => {
      expect(() => variant.generate({
        title: "A",
        lines: [
          {
            sku: "A-01",
            quantity: 2,
            unitPriceVnd: Number.MAX_SAFE_INTEGER,
          },
        ],
      })).toThrow("LINE_TOTAL_OVERFLOW");
    });

    it("detects report total overflow across lines", () => {
      expect(() => variant.generate({
        title: "A",
        lines: [
          { sku: "A-01", quantity: 1, unitPriceVnd: Number.MAX_SAFE_INTEGER },
          { sku: "B-01", quantity: 1, unitPriceVnd: 1 },
        ],
      })).toThrow("REPORT_TOTAL_OVERFLOW");
    });
  });
}
```

These test cases state **concrete expected outcomes**, rather than merely comparing two versions against each other. If both miscalculate a rule identically, matching outputs do not prove business correctness. Testing boundary values like `Number.MAX_SAFE_INTEGER` helps catch arithmetic bugs a refactoring might accidentally mask.

### Testing Specific Phases of the Legacy API

```ts
it("builder requires exact call order", () => {
  const builder = new SalesReportBuilderBefore();
  expect(() => builder.calculate()).toThrow("NOT_PREPARED");
  expect(() => builder.render()).toThrow("NOT_CALCULATED");
  expect(() => builder.getCachedText()).toThrow("NOT_RENDERED");

  builder.prepare(validInput);
  expect(() => builder.render()).toThrow("NOT_CALCULATED");
  builder.calculate();
  expect(builder.render()).toBe(expectedText);
  expect(builder.getCachedText()).toBe(expectedText);
});

it("builder can be reused when state is properly reset", () => {
  const builder = new SalesReportBuilderBefore();
  builder.prepare(validInput);
  builder.calculate();
  builder.render();

  builder.prepare({
    title: "Week 2",
    lines: [{ sku: "A-02", quantity: 1, unitPriceVnd: 2_000 }],
  });
  expect(() => builder.getCachedText()).toThrow("NOT_RENDERED");
  builder.calculate();
  expect(builder.render()).toBe(
    "SALES REPORT: Week 2\nA-02 | 1 x 2000 = 2000 VND\nTOTAL: 2000 VND"
  );
});
```

These tests must be kept **as long as the legacy builder protocol remains a supported contract**. Once the new API has replaced all callers, there is no need to keep forcing the system to raise `NOT_PREPARED`—that was an artifact of the legacy protocol intentionally removed.

### Verifying Bugs Caused by Mutable References

```ts
it("old builder can mix new quantity with old total", () => {
  const source = [{ sku: "A-01", quantity: 2, unitPriceVnd: 100_000 }];
  const builder = new SalesReportBuilderBefore();
  builder.prepare({ title: "Batch A", lines: source });
  builder.calculate();

  source[0].quantity = 3;
  expect(builder.render()).toContain(
    "A-01 | 3 x 100000 = 200000 VND"
  );
});

it("generated result does not change with source array", () => {
  const source = [{ sku: "A-01", quantity: 2, unitPriceVnd: 100_000 }];
  const result = generateSalesReport({ title: "Batch A", lines: source });

  source[0].quantity = 3;
  expect(result.text).toContain("A-01 | 2 x 100000 = 200000 VND");
  expect(result.totalVnd).toBe(200_000);
});
```

The first test **demonstrates buggy behavior in the prior design**, not a business expectation to preserve. The second test proves a generated result no longer depends on the source array. This is an intentional quality/safety improvement; if any caller relied on mutating data after `calculate()` and expecting `render()` to pick up the new value, the new API requires resubmitting data to generate a new report.

### Concurrency/Reentrancy Considerations in Integration Tests

Because the new function retains no state from previous calls, two calls for Week A and B cannot overwrite **each other's local variables** within the same instance. That does not automatically guarantee an application is completely free of race conditions: if shared data sources, caches, output files, or transactions are modified, additional tests at the appropriate layer are needed. For the old builder, an interleaved two-task test can prove sharing an instance is unsafe.

## 7. When Is Multi-Phase State Valid Design?

Do not use `generateSalesReport` to dismiss every workflow with `queued`, `running`, `completed`, or `failed`. A long-running report export job that spans multiple requests or recovers after crashes has a **real lifecycle**. Here, the phases are domain/architectural concepts, not merely temporary variables of a short algorithm.

The key is to **make the state model explicit**, rather than using multiple nullable fields and hoping callers understand them. For example:

```ts
type ReportJobState =
  | Readonly<{
      phase: "queued";
      jobId: string;
    }>
  | Readonly<{
      phase: "running";
      jobId: string;
      startedAtMs: number;
    }>
  | Readonly<{
      phase: "completed";
      jobId: string;
      finishedAtMs: number;
      result: SalesReport;
    }>
  | Readonly<{
      phase: "failed";
      jobId: string;
      finishedAtMs: number;
      reason: string;
    }>;

function describeJob(job: ReportJobState): string {
  switch (job.phase) {
    case "queued":
      return "Queued: " + job.jobId;
    case "running":
      return "Running since " + job.startedAtMs;
    case "completed":
      return "Completed, total " + job.result.totalVnd + " VND";
    case "failed":
      return "Failed: " + job.reason;
  }
}
```

With a discriminated union on `phase`, a `queued` state cannot simultaneously demand `finishedAtMs` per the type declaration. This is a **clearer model of valid states** than an object where every field is optional. Still, when receiving state from untrusted JSON/databases, TypeScript does not validate at runtime; parsers and validated state transitions are required. Furthermore, time constraints like `finishedAtMs >= startedAtMs` must be enforced by domain logic if the system retains both timestamps.

| If State Serves... | Option Worth Considering | What Must Be Verified |
| --- | --- | --- |
| A synchronous calculation with no meaning outside the call | Local variables, pure functions | Inputs/outputs and errors still match requirements |
| A complex helper group for a single report generation run | Short-lived method object or parameter object | No shared state across requests; clear owner |
| A long-lived job with identity, retries, restarts | Explicit state machine, job entity, persistence | Phase transitions, idempotency, concurrency |
| A UI wizard step with an incomplete draft | Separate draft state and validation on submit | Distinguish half-entered data from committed domain state |
| An expensive calculation result reused many times | Keyed cache with invalidation policy | Do not return stale results when input/policy changes |

**Distinguishing the boundary:** an actual "draft" being edited by a user across multiple screens is valid workflow state. By contrast, variables like `lineTotalsVnd` or `descriptions` used solely to complete **one report generation** generally do not need to exist between requests or across API phases.

### What If the `prepare → calculate → render` Protocol Must Be Kept?

Some libraries, frameworks, or external callers already rely publicly on this contract. In that case, one can use a **compatibility adapter** or a dedicated per-session processing object, keeping required phase errors. One can also use distinct phase types, such as `UnpreparedReport`, `PreparedReport`, and `CalculatedReport`, exposing only valid methods on each result. Changing signatures like that is an API change requiring a migration plan, not just renaming methods.

One approach is to reduce Temporary Fields in the core algorithm **before** removing the adapter layer; the adapter remains intentionally for compatibility contracts. Do not claim "the code smell is completely gone" if callers still face unclear state, yet do not break a live public API solely to reduce field counts.

## 8. Responsibility Boundaries: Input, Execution, Result, and Persisted Data

We can divide the example's data into four groups with different lifetimes:

| Data Kind | Who Owns It? | Lifetime | Example |
| --- | --- | --- | --- |
| Caller-supplied input | Caller / parser | Until the use case ends; may be mutated by caller | `SalesReportInput` |
| Intermediate data | A single report generation | Inside `generateSalesReport` | `capturedLines`, `lineTotalsVnd` |
| Published result | Result recipient | After computation finishes | `SalesReport.text`, `totalVnd` |
| Job/persistence state (if any) | Job service/repository | Across multiple requests, with version/lifecycle | `ReportJobState` |

When single-use data sits inside a shared instance, its lifetime has been **extended unnecessarily**. When data truly needs to live long because a job is running, forcing it into local variables of a single HTTP request is the wrong design. Technical choices therefore depend on **real lifetimes**, not line-count metrics.

Additionally, a report function might read from a database, call APIs, or write files. Do not cram all I/O into one overly long function just to avoid Temporary Fields. An application service can **load a valid snapshot** from a repository and invoke a pure calculation function; the storage layer can manage a long-running job via transactions/retries. If code becomes a Long Method, consider Extract Function with explicit parameters; do not revert to turning every intermediate variable into a field "to make splitting helpers easier".

## 9. Fixes for Temporary Field That Often Backfire

### 9.1. Simply Changing `null` to a Default Value

Setting `grandTotalVnd = 0` from the constructor can mislead readers into thinking the report has been calculated and the actual total is 0. Since `0` is a valid result, it **cannot indicate** whether calculation has run. Changing the sentinel without changing the contract merely hides the unready state.

If an "uncalculated" state is a real concept, express it explicitly via named phases or a result type. If not, removing the intermediate field from the object's lifecycle is simpler.

### 9.2. Adding a Flag for Every Temporary Field

`isPrepared`, `hasCalculated`, and `wasRendered` increase logical combinations rather than reducing them. A non-`null` `renderedText` alongside `wasRendered=false` creates two sources of truth. When a multi-phase workflow is needed, use **one overall state with phase-transition rules**, not multiple booleans that can contradict one another.

### 9.3. Resetting Across Too Many Methods

If `prepare()`, `calculate()`, `render()`, and `reset()` each clear a different subset of temporary fields, maintainers easily miss one when adding a new field. The "computing A requires clearing B" relationship is a form of temporal coupling invisible from individual field types. Centralizing state in a short-lived processing unit or using immutable results generally reduces places needing synchronization.

### 9.4. Passing a Builder Across Asynchronous Tasks

A shared instance storing `currentRows` and `currentTotals` across `await` points is easily overwritten by another task. Even though JavaScript is single-threaded, **code before and after `await` can interleave with other tasks**. Each request can own a dedicated builder, use per-run immutable data, or manage transactions/jobs via locks and versions when resources are genuinely shared.

### 9.5. Packing Fields into an Overly Long-Lived `Context`

Moving five fields into `ProcessingContext` and storing one context instance as a singleton **does not change the essence of the problem**. A context is valuable when its lifetime and ownership are defined: created for a single turn, passed to that turn's helpers, and then discarded. A context is not a dumping ground for everything without a clear home.

### 9.6. Turning Everything into Lazy Properties

`getTotalVnd()` computing and caching on first call can make an API look tidy, but if `rows` can still change, the cached result easily goes stale. Lazy computation is a performance choice; it requires **cache keys, input immutability conditions, and an invalidation policy**, not merely renaming a temporary field.

### 9.7. Merging Multiple Phases into One Giant Function

The `generateSalesReport` solution is allowed to call pure helpers like `calculateLineTotalVnd` and `formatReportText`. If all validation, DB queries, normalization, emailing, PDF export, and logging are crammed into a 500-line method, Temporary Field may turn into **Long Method/Large Class**. Separate along clear responsibilities; intermediate data can still be passed as parameters or named results.

### 9.8. Removing Temporary Fields While Altering Error Flows

The old builder threw `NOT_PREPARED` if `calculate()` was called too early, or detected an invalid SKU only during `calculate()`. A single-call API no longer has analogous phases. The **output of the valid call path** can be preserved, while the public contract regarding call order, error timing, and mutating input between steps is a change requiring review. If this is an externally consumed SDK, the transition needs a migration roadmap.

## 10. Verified Detection and Refactoring Workflow

A workflow usable in code reviews:

1. **List suspect fields.** Record type, initialization site, where `null`/defaults are assigned, reading and writing methods, and when the field is actually meaningful. Read all usage paths of the **assigned class**, not only the method that just caused a bug.
2. **Determine true lifetime.** Does the data belong to the whole entity, a long-running job, or a single call? If a field is business state like `paymentStatus`, do not remove it just because it changes by phase.
3. **Draw a phase table.** Columns are fields, rows are valid phases. Point out invalid combinations and methods enforcing call order. Ask who guarantees those preconditions.
4. **Gather bug/cost evidence.** Wrong-order errors, stale outputs, mixed request state, shared mutable arrays, number of reset sites, unit test complexity, and logic change history. Do not set a rule like "three nullable fields require refactoring".
5. **Write characterization tests.** Capture success results, formatting, errors, boundary data, instance reuse, and behavior when input mutates. Separate behavior to preserve from old bugs to actively prevent.
6. **Choose the smallest sufficient boundary.** Local variables and pure helpers for single-call data; narrowly scoped method objects for complex logic; state machines/job entities when progress genuinely spans multiple requests.
7. **Migrate callers under control.** If replacing three calls with one, update call sites, public contracts, DI, async orchestration, tests, and documentation. Keep adapters when compatibility is a real requirement.
8. **Remove redundant temporary state.** Delete fields, resets, guards, and caches that no longer have a job once all callers migrate. Do not leave two parallel calculation paths side by side indefinitely when there is one shared rule owner.
9. **Check integration boundaries.** If data arrives from DB/HTTP, runtime parsing/validation is required. If async or shared jobs exist, protect concurrency/idempotency separately. Pure functions do not automatically fix storage-layer races.
10. **Evaluate results with evidence.** Do readers still need to know "call method B after A" to get a report? Did phase-only fields and reset sites decrease? Are tests easier to set up? Was any real state requirement lost?

### Short Decision Model

```mermaid
flowchart TD
  A["Detect field used only in certain phases"] --> B{"Do phases have business meaning and span multiple calls?"}
  B -- "Yes" --> C["Model state machine/job with explicit transitions"]
  B -- "No" --> D{"Is data needed only within one processing run?"}
  D -- "Yes" --> E["Local variables + helpers/parameter object"]
  D -- "Unclear" --> F["Investigate callers, lifecycle, I/O, and tests"]
  E --> G{"Complex logic, multiple helpers sharing context?"}
  G -- "Yes" --> H["Consider a per-run method object"]
  G -- "No" --> I["Pure functions / immutable result"]
```

The diagram is a questioning tool, not a mandatory algorithm. A workflow can combine real job state with pure functions for **each calculation step**. Keeping the right boundaries avoids both extremes: temporary state sprawling across an object, or an overly complex pipeline forced into one unmaintainable function.

### Reading Metrics Properly

| Signal | Helpful Hint | What Cannot Be Inferred Alone |
| --- | --- | --- |
| Multiple fields receiving `null` in constructor | Data may become ready by phase | Every `null` is a Temporary Field |
| Many reset assignments inside `prepare()` | Coupling exists between phases | Resets are always wrong in every workflow |
| Tests must call 3–4 methods to verify one result | API may expose implementation order | Any multi-step workflow is invalid |
| Stale total bugs or reports belonging to wrong request | Strong evidence of misused temporary state | Root cause is definitely only the builder |
| Class count increases after refactoring | Method object / state model may have been introduced | Design is better simply due to more classes |
| Repeated I/O calls within a job | Dangerous retries or reentrancy may exist | Temporary data is the sole cause |

Metrics like class length, nullable field count, method count, LCOM, or test coverage only **guide investigation**. Examine them alongside change history, bug impact, and business rules before making technical decisions.

## 11. Code Reading and Design Debate Exercises

**Scenario A — Three phases just to sum numbers.**

```ts
class CartSummaryBuilder {
  private items: number[] | null = null;
  private total: number | null = null;

  load(items: number[]): void {
    this.items = items;
    this.total = null;
  }

  sum(): void {
    if (this.items === null) throw new Error("NOT_LOADED");
    this.total = this.items.reduce((a, b) => a + b, 0);
  }

  getTotal(): number {
    if (this.total === null) throw new Error("NOT_SUMMED");
    return this.total;
  }
}
```

**Question:** What are the signs of Temporary Field? What function could replace it?

Hint: `items` and `total` live solely to serve one calculation, while callers must remember `load → sum → getTotal`. Unless there is a reason to keep state longer than a single call, a function `sumCartItems(items)` that validates input and returns the sum is clearer. If the data represents money or has bounds, preserve safe-integer rules rather than blindly copying an unvalidated `reduce`.

**Scenario B — Input changes between two phases.**

```ts
const rows = [{ sku: "A-01", quantity: 2, unitPriceVnd: 100_000 }];
const b = new SalesReportBuilderBefore();
b.prepare({ title: "A", lines: rows });
b.calculate();
rows[0].quantity = 4;
const text = b.render();
```

**Question:** Why can the output be wrong even after `calculate()` completed?

Hint: the total was calculated with quantity = 2, yet `render()` reads the reference now holding quantity = 4. A consistent snapshot for the run or a function processing the entire run and returning an immutable result is needed. Adding `readonly` to TypeScript parameters does not prevent the caller from mutating the original array.

**Scenario C — Is it really a temporary field?**

A `Payment` has `status: "created" | "authorized" | "captured"` and `capturedAtMs: number | null`. `capturedAtMs` is non-`null` only after the payment is captured.

**Question:** Should `capturedAtMs` be deleted just because the field does not always hold a value?

Hint: not by default. It may be a **business milestone in the payment lifecycle**, not a temporary result of one method. State transitions and the relationship between `status === "captured"` and the timestamp should be protected, while defining the exact meaning of the timestamp and rollback/refund possibilities. If the model permits many invalid `null` combinations, consider an explicit state type.

**Scenario D — Builder used across `await`.**

```ts
async function buildA(shared: SalesReportBuilderBefore, input: SalesReportInput) {
  shared.prepare(input);
  await Promise.resolve(); // Yield to allow another task to run.
  shared.calculate();
  return shared.render();
}
```

**Question:** What happens if task B calls `shared.prepare(inputB)` while A is paused?

Hint: A can end up calculating from input B because the instance's state was altered. Use a separate instance per job or process via local parameters. For state that must be shared, design proper ownership, serialization, and concurrency—not just `private`.

**Scenario E — Cache keyed by source value.**

A rendering engine keeps `cachedSvg` because rendering is CPU-intensive. Source data changes only via `updateGeometry`, which always clears the cache. `render` recomputes when the cache is empty.

**Question:** Is this definitely a Temporary Field that should be deleted?

Hint: insufficient evidence. Caching may yield measured performance benefits with a clear invalidation policy. Inspect all geometry update paths, key/cache correctness, and reuse frequency rather than just spotting a `null` field. Only consider removing or redesigning if caching offers no benefit or stale bugs recur.

**Scenario F — A multi-hour file-generation job.**

A job has `phase`, `progressPercent`, `startedAtMs`, and `completedAtMs`, persisted so it can resume after a restart.

**Question:** Should all of these become local variables in one HTTP request?

Hint: no. The job has an identity and durable lifecycle; state must survive across requests. Model the phases, progress conditions, versioning, and real state transitions properly. Do not label every phased field "temporary" just because it occasionally lacks a value.

**Scenario G — A solution that only looks free of temporary fields.**

A team replaces `SalesReportBuilderBefore` with `ReportContextSingleton` holding `currentRows`, `currentTotals`, `currentTitle`, and `currentOutput`, having every helper use that singleton.

**Question:** Is this a successful refactoring?

Hint: no. The fields still outlive individual runs and still need careful resetting, and are even more broadly shared. Putting them in a **per-run** context, passing explicitly, or using pure helpers addresses the lifecycle issue.

**Scenario H — Deprecating the builder protocol.**

An SDK has publicly exposed `prepare`, `calculate`, and `render` across multiple client versions. The team wants to replace them with `generateSalesReport` and delete the three old methods in the same patch.

**Question:** What must be done besides testing the total amount?

Hint: audit contracts and callers; define a migration path, deprecation timeline, public errors, and compatibility handling. A temporary adapter can be retained, yet do not claim full equivalence when signatures and call orders change.

## 12. Checklist for Detecting Objects with Confusing Intermediate States

### Identifying Lifecycles

- Is this field **meaningful across the entire object lifecycle**, or only after a call like `prepare`, `calculate`, or `render`?
- How many phases are genuinely meaningful? Which `null`/value combinations are invalid?
- Must callers remember a call sequence just to obtain a simple result?
- Must multiple fields be reset or recomputed together when starting a new piece of work?
- Is the instance created per turn, or can it live inside a singleton, cache, DI container, or long-running job?

### Verifying Data and Errors

- Are references held to mutable inputs the caller could still modify?
- Do computed values and rendered fields belong to **the same data snapshot**?
- If a calculation step fails, what phase is the instance left in? Could stale results remain and be misread?
- Do tests cover ordering, boundary values, error paths, instance reuse, and critical async interleaving scenarios?

### Choosing the Right Technique

- Can local variables or pure helpers solve it without adding classes?
- If using a parameter object/method object, does it have a **per-run lifetime** and clear responsibility?
- If phases are real business concepts, is there a state machine or transition contract instead of scattered flags?
- If the field is a cache, are there keys, measured gains, an invalidation policy, and stale-data tests?
- If changing a public API, have callers, DI, errors, and compatibility paths been reviewed?
- Does the new structure reduce temporal coupling and reset burden **without** turning into a new Long Method or Lazy Class?

**Key takeaway:** Temporary Field becomes a problem when **the state of a short-lived processing step is stretched into the state of the whole object**, forcing everyone to remember "what was called before" and "which field is still valid". Verify with phase tables, call sites, tests, and real bugs; return intermediate data to its proper lifetime, or model phases explicitly if they are genuine business concepts. The goal is clear responsibilities, fewer meaningless state combinations, and protected behavior—not deleting every field that can ever be `null`.
