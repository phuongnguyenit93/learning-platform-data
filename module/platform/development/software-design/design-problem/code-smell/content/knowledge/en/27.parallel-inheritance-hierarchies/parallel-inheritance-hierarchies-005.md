# Using Object Composition When Two Behavioral Dimensions Need to Vary Independently

A reporting system originally has **SalesTextReport** and **InventoryTextReport**. When JSON support is added, the development team adds **SalesJsonReport** and **InventoryJsonReport**. Later come returns reports (**Returns**) and CSV format: every extension request demands more combined classes, more class-selection branches, and many near-identical tests. In another variant, the system maintains two parallel hierarchies **SalesReport/InventoryReport** and **SalesExporter/InventoryExporter**: adding a report subclass forces adding a matching exporter subclass. These are manifestations worth investigating of **Parallel Inheritance Hierarchies**.

The root cause can be **two independent axes of change forced into the same inheritance structure**. The report kind decides *which metrics to compute*, while the output format decides *how those metrics are represented as text, JSON, or CSV*. When every pair of choices becomes a subclass, the system mixes two reasons to change. **Object composition** can allow choosing a **content-building strategy** and a **formatting strategy** separately, then combining them at a clear boundary.

However, seeing two similar hierarchies does not mean you must automatically apply **Bridge** or **Strategy**. Sometimes class pairs must travel together because their contracts genuinely differ; sometimes a short branch is easier to read than a fleet of interfaces. This lesson belongs to the **Parallel Inheritance Hierarchies** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. We will diagnose responsibility and maintainability issues using context, tests, and metrics, then choose proportionate refactorings rather than restructuring mechanically. This thinking connects with code smells like **Long Method, Large Class, Duplicate Code, Feature Envy**, and **Shotgun Surgery**.

## 1. What Are Parallel Inheritance Hierarchies?

A typical symptom is **whenever a subclass is added to hierarchy A, a corresponding subclass must be added to hierarchy B** for the system to keep working:

~~~text
Report hierarchy             Exporter hierarchy

Report                       ReportExporter
  |                               |
  +-- SalesReport                 +-- SalesReportExporter
  |
  +-- InventoryReport             +-- InventoryReportExporter
  |
  +-- ReturnsReport    ------->   +-- ReturnsReportExporter
          (newly added)                  (must be added too)
~~~

If **SalesReportExporter** must cast to **SalesReport** to call specific methods, and other exporters cast to their corresponding types too, the two hierarchies are not genuinely decoupled. The system suffers from **one change rippling across multiple classes** even when the business request seemed to alter only reports.

Another form is a **combinatorial explosion of subclasses** when two axes of variation are fused into class names:

~~~text
                    FORMAT
               TEXT     JSON     CSV
KIND  SALES    SalesText SalesJson SalesCsv
      INVENTORY InvText  InvJson   InvCsv
      RETURNS   RetText  RetJson   RetCsv
~~~

If there are **m content kinds** and **n formats** supported, a per-pair subclass design can require up to **m × n** concrete classes. This count applies **only in a design where every pair has its own class**, not as a claim that every real system supports all pairs or has costs equal strictly to class count.

### 1.1. Recognizing Similar-Looking Yet Distinct Forms

| Form | Signal | Why examine it? |
| --- | --- | --- |
| **Two hierarchies traveling together** | Adding **GoldAccount** requires adding **GoldAccountSerializer** | Processing may be tied to concrete subtypes instead of a shared contract |
| **One combinatorial hierarchy** | **SalesText**, **SalesJson**, **InventoryText**, **InventoryJson** | Two independent reasons to change multiplied together |
| **Multiple matching switches** | Multiple places branch by kind and format | Easily becomes **Repeated Conditionals**, even without inheritance |
| **Inheritance only to reuse a few helpers** | Subclass is not truly a kind of base | May be **Inappropriate Inheritance** |
| **Two valid hierarchies** | Parser and serializer have separate published lifecycles/contracts | Must not be merged arbitrarily if not substitutable or composable by contract |

What warrants investigation is not the **`extends` keyword** itself, but the **change relationship**: when one dimension changes, why must the other know and be edited too?

## 2. Distinguishing Two Truly Independent Behavioral Dimensions

In the running example, we ask two separate questions:

- **Dimension A — Report Content (Report Kind):** take input entries and compute *revenue* or *total item units*?
- **Dimension B — Presentation Format (Output Format):** turn a meaningful result into *TEXT* or *JSON*?

Suppose the two dimensions are independent in the sense that:

1. Adding **RETURNS** only requires defining how a metric is computed and labeled; existing TEXT/JSON formatters **do not need to know what RETURNS is**.
2. Adding **CSV** only requires defining how to represent a result model; SALES/INVENTORY calculations **do not need to know what CSV is**.
3. Every supported combination yields consistent output via an explicitly agreed **intermediate data model**.
4. Adding a rule to SALES does not make JSON change structure just because it is SALES, unless the contract explicitly specifies that difference.

Then we can organize:

~~~text
                  renderReport(request)
                           |
              +------------+------------+
              |                         |
              v                         v
      Select metric builder      Select formatter
              |                         |
      +-------+--------+       +--------+-------+
      |                |       |                |
   SALES           INVENTORY   TEXT            JSON
      |                |       |                |
      +-------+--------+       +--------+-------+
              |                         ^
              v                         |
             ReportView ----------------+
             (shared model)
~~~

**Independence of change does not mean zero collaboration.** Both components still agree on the **ReportView** interface, error handling, and execution order. The goal is to **reduce coupling between variants**, not eliminate every dependency.

### 2.1. Ask "If I Add X, Where Must I Edit?"

| Change | When two dimensions are cleanly split | Sign they are not independent yet |
| --- | --- | --- |
| Add **RETURNS** | Add metric builder, declare supported kind, test policy | Must edit text formatter, JSON formatter, and format-specific classes just so they know RETURNS |
| Add **CSV** | Add CSV formatter, declare format, test wire contract | Must add **SalesCsv**, **InventoryCsv** with duplicated calculation logic |
| Change SALES formula | Only SALES policy and related business tests | Must edit SalesText/SalesJson/SalesCsv classes |
| Change JSON format | Only JSON formatter and JSON contract tests | Must edit each class for every report kind |

If every **kind × format** pair truly has distinct behavior, the table above **does not apply**. In that case, an overly narrow shared model may hide important rules; re-examine responsibility boundaries.

## 3. What Is the Cost of Inheriting to "Pre-Build Every Combination"?

Suppose a parent class defines **render()**, and concrete subclasses combine both axes:

~~~text
                   ReportVariant
                      / | | \
                     /  | |  \
            SalesText   ...   InventoryJson
~~~

Each class must know **both what content to compute and how to format it**. When business calculations are copied across formats, that is **Duplicate Code**. When adding a format forces editing many classes, that is **Shotgun Surgery**. When the base collects methods and flags for every combination, it can become a **Large Class**. When a subclass uses only parts of the base, the **is-a** relationship may be weak.

Still, verify **what is genuinely duplicated**. Two classes both returning a string do not mean they share a contract. A legal JSON report with digital signature fields differing from a handwritten-signature text report may require its own policy; forcing a shared formatter could drop responsibilities.

### 3.1. Why Class Count Is Not the Only KPI

A large class count can be justified if each class is **a policy with its own reason to change**, independently tested and used. A shorter `GenericEverythingRenderer` full of `if/else` and casts is not necessarily better. Measure **edit sites when adding a variant**, **cost of understanding contracts**, **risk of cascading changes**, and **test reliability**.

## 4. Crucial Prerequisite: Finding a Just-Right Intermediate Model

For two dimensions to stay independent, they need to meet at a shared contract:

~~~ts
type ReportMetric = Readonly<{
  label: string;
  value: number;
}>;

type ReportView = Readonly<{
  title: string;
  metric: ReportMetric;
}>;
~~~

The report policy decides **label** and **value**. The formatter takes **title + metric** and decides how to render it. Thus TEXT does not care whether the label came from SALES or INVENTORY; JSON does not need to know the revenue formula.

**Do not choose a shared model merely because splitting classes looks convenient.** If reports contain 100-column tables, charts, multiple metrics, and authorization rules, a `{label, value}` model is insufficient. You need a model accurately representing the content and support bounds, or to group reports by real structure. An overly generic abstraction trying to cover everything can become **Speculative Generality/Premature Generalization**.

### 4.1. Steps to Validate the Shared Model

- Does the current set of report kinds truly produce the same shape of content?
- What must be preserved regarding **units, labels, precision, field order, and nulls**?
- Does the formatter need to know the report kind to render accurately? If so, is that a **business requirement** or just a legacy artifact?
- Are there side effects or I/O inside report policies, or are they pure calculations?
- Do public callers rely on concrete classes, data types, or extension points of the old hierarchy?

## 5. TypeScript Example: Problem and Public Contract

The example illustrates a synchronous report-generation API. To analyze behavior preservation, we state the **contract before restructuring**:

1. Public API **renderReport(request): string** accepts a **ReportRequest** with **title**, **kind**, **format**, **entries**.
2. **ReportKind** currently supports **"SALES"** and **"INVENTORY"**. **ReportFormat** currently supports **"TEXT"** and **"JSON"**.
3. **title** must be a non-empty string. If **title.length === 0**, throw **RangeError("EMPTY_TITLE")**, without auto-trimming whitespace.
4. If `kind` is unsupported at runtime, throw **Error("UNSUPPORTED_KIND")**. If `kind` is valid yet `format` is unsupported, throw **Error("UNSUPPORTED_FORMAT")**. **Validation order** is title → kind → format, before computing metrics.
5. Each **Entry** has **sku: string**, **quantity: number**, **unitPriceVnd: number**. These are assumed normalized: `quantity` is a non-negative safe integer, `unitPriceVnd` is a non-negative safe integer, `sku` is a string; sums/products stay within **Number.isSafeInteger**. These are **preconditions** of the example, not an external input-validation API.
6. SALES computes **sum of quantity × unitPriceVnd** over entries; metric label is **"Doanh thu (VND)"**. INVENTORY computes **sum of quantity**; label is **"Số lượng hàng"**.
7. TEXT returns exactly two lines: **title**, then **label + ": " + value**, joined by **\n**, with no trailing newline. No locale-specific number formatting.
8. JSON returns **JSON.stringify** of **{ title, metric: { label, value } }** with keys in the illustrated order; no extra kind/format metadata. String format is verified in tests.
9. Does not mutate **request** or **entries**, perform I/O, log, emit events, or cache. Calls carry no state between runs.
10. Only **renderReport** and types **ReportRequest/ReportKind/ReportFormat/Entry** are the supported public surface. Internal variant classes in the old version **are not an extension API**; no subclasses or plugins outside the repository depend on them.

Condition 10 is a critical premise: if concrete classes were exported or used via DI/reflection/SDKs, deleting them can be a breaking change even when **renderReport** returns the exact same string. All amounts, labels, and formats here are **illustrative rules**, not production system data.

### 5.1. Shared Data Types

~~~ts
export type ReportKind = "SALES" | "INVENTORY";
export type ReportFormat = "TEXT" | "JSON";

export type Entry = Readonly<{
  sku: string;
  quantity: number;
  unitPriceVnd: number;
}>;

export type ReportRequest = Readonly<{
  title: string;
  kind: ReportKind;
  format: ReportFormat;
  entries: readonly Entry[];
}>;
~~~

Inputs are typed **readonly** at the TypeScript level, yet that does not deep-freeze runtime objects or prevent JavaScript callers from passing invalid domain values. The example focuses on **separating two behavioral dimensions**, without silently adding new validation or altering invalid-data error policies.

## 6. Before Refactoring: One Class Per Combination

In the before version, four internal classes inherit **ReportVariant**; each class computes the metric for its kind and renders the result for its format. The snippet below is a **complete module**, an independent alternative to the after version:

~~~ts
export type ReportKind = "SALES" | "INVENTORY";
export type ReportFormat = "TEXT" | "JSON";
export type Entry = Readonly<{
  sku: string;
  quantity: number;
  unitPriceVnd: number;
}>;
export type ReportRequest = Readonly<{
  title: string;
  kind: ReportKind;
  format: ReportFormat;
  entries: readonly Entry[];
}>;

abstract class ReportVariant {
  abstract render(request: ReportRequest): string;
}

class SalesTextReport extends ReportVariant {
  render(request: ReportRequest): string {
    const revenue = request.entries.reduce(
      (sum, entry) => sum + entry.quantity * entry.unitPriceVnd,
      0
    );
    return request.title + "\nDoanh thu (VND): " + revenue;
  }
}

class SalesJsonReport extends ReportVariant {
  render(request: ReportRequest): string {
    const revenue = request.entries.reduce(
      (sum, entry) => sum + entry.quantity * entry.unitPriceVnd,
      0
    );
    return JSON.stringify({
      title: request.title,
      metric: { label: "Doanh thu (VND)", value: revenue },
    });
  }
}

class InventoryTextReport extends ReportVariant {
  render(request: ReportRequest): string {
    const totalUnits = request.entries.reduce(
      (sum, entry) => sum + entry.quantity,
      0
    );
    return request.title + "\nSố lượng hàng: " + totalUnits;
  }
}

class InventoryJsonReport extends ReportVariant {
  render(request: ReportRequest): string {
    const totalUnits = request.entries.reduce(
      (sum, entry) => sum + entry.quantity,
      0
    );
    return JSON.stringify({
      title: request.title,
      metric: { label: "Số lượng hàng", value: totalUnits },
    });
  }
}

export function renderReport(request: ReportRequest): string {
  if (request.title.length === 0) {
    throw new RangeError("EMPTY_TITLE");
  }

  switch (request.kind) {
    case "SALES":
      switch (request.format) {
        case "TEXT":
          return new SalesTextReport().render(request);
        case "JSON":
          return new SalesJsonReport().render(request);
        default:
          throw new Error("UNSUPPORTED_FORMAT");
      }

    case "INVENTORY":
      switch (request.format) {
        case "TEXT":
          return new InventoryTextReport().render(request);
        case "JSON":
          return new InventoryJsonReport().render(request);
        default:
          throw new Error("UNSUPPORTED_FORMAT");
      }

    default:
      throw new Error("UNSUPPORTED_KIND");
  }
}
~~~

**Observed maintenance issues:**

- The revenue formula appears in both **SalesTextReport** and **SalesJsonReport**. The unit-count formula appears in both INVENTORY classes.
- Label/formatting details repeat in each combination. Changing the JSON schema means checking multiple classes.
- Adding CSV tends to add **SalesCsvReport** and **InventoryCsvReport**. Adding RETURNS forces adding **ReturnsTextReport**, **ReturnsJsonReport**, and other formats.
- Dispatcher **renderReport** selects both dimensions using nested switches. Each new variant grows the branches to audit.
- To understand an output, readers must locate the exact paired class rather than seeing independent responsibilities clearly.

**We cannot conclude the old design has broken behavior.** With two kinds and two formats, it may run reliably and stay stable. The code smell warns that **change cost across two axes may be multiplying**. Decisions to refactor should rely on real extension frequency, omission bugs, test difficulty, and independence of the two policies.

## 7. After Refactoring: Composing Content Builder with Formatter

We separate two responsibilities:

- **MetricBuilder** takes entries and builds **ReportMetric** by kind.
- **ReportFormatter** takes **ReportView** and renders a string by format.

Coordinator **renderReport** validates, picks the two components, and composes the result. The public API from section 5.1 is preserved.

### 7.1. A Complete Module Replacing the Previous Version

~~~ts
export type ReportKind = "SALES" | "INVENTORY";
export type ReportFormat = "TEXT" | "JSON";
export type Entry = Readonly<{
  sku: string;
  quantity: number;
  unitPriceVnd: number;
}>;
export type ReportRequest = Readonly<{
  title: string;
  kind: ReportKind;
  format: ReportFormat;
  entries: readonly Entry[];
}>;

type ReportMetric = Readonly<{
  label: string;
  value: number;
}>;

type ReportView = Readonly<{
  title: string;
  metric: ReportMetric;
}>;

type MetricBuilder = (entries: readonly Entry[]) => ReportMetric;
type ReportFormatter = (view: ReportView) => string;

const metricBuilders = new Map<ReportKind, MetricBuilder>([
  ["SALES", entries => ({
    label: "Doanh thu (VND)",
    value: entries.reduce(
      (sum, entry) => sum + entry.quantity * entry.unitPriceVnd,
      0
    ),
  })],
  ["INVENTORY", entries => ({
    label: "Số lượng hàng",
    value: entries.reduce(
      (sum, entry) => sum + entry.quantity,
      0
    ),
  })],
]);

const formatters = new Map<ReportFormat, ReportFormatter>([
  ["TEXT", view =>
    view.title + "\n"
      + view.metric.label + ": " + view.metric.value
  ],
  ["JSON", view => JSON.stringify({
    title: view.title,
    metric: {
      label: view.metric.label,
      value: view.metric.value,
    },
  })],
]);

export function renderReport(request: ReportRequest): string {
  if (request.title.length === 0) {
    throw new RangeError("EMPTY_TITLE");
  }

  const buildMetric = metricBuilders.get(request.kind);
  if (buildMetric === undefined) {
    throw new Error("UNSUPPORTED_KIND");
  }

  const format = formatters.get(request.format);
  if (format === undefined) {
    throw new Error("UNSUPPORTED_FORMAT");
  }

  const metric = buildMetric(request.entries);
  return format({ title: request.title, metric });
}
~~~

**What improved:**

1. SALES and INVENTORY only decide **the formula + metric label**. They know nothing about format.
2. TEXT and JSON only decide **how to render ReportView**. They know nothing about kind.
3. For a new kind sharing the same metric contract, you can add a builder without editing formatters.
4. For a new format expressible from `ReportView`, you can add a formatter without editing builders.
5. **renderReport** is a clear coordinator preserving the contract order **title → kind → format → compute metric → format output**.
6. No subclasses per kind–format pair remain. The module uses **function-level composition**, without forcing a class for every policy.

**What stayed the same:** signature, values, labels, JSON keys, newlines, errors, and validation order of the public API. **Map** is used strictly as an internal lookup table, unexported so callers cannot mutate it; **Map.get** returns `undefined` for missing keys so the runtime boundary still throws the exact errors before processing entries.

### 7.2. Why Use Functions Instead of Two New Class Hierarchies?

Composition does not require "everything must be a class object." Functions are values that can be passed, selected, and composed. Here, both policies are pure with no per-instance state or dependencies, so:

~~~text
metricBuilders: kind -> function(entries) -> metric
formatters:      format -> function(view) -> string
~~~

suffices to express the intent. If each policy later gains configuration, dependencies, private caches, or lifecycles, **objects with clear interfaces** may fit better. Only add constructors, factories, or DI containers when there is a verified need.

### 7.3. Composition Does Not Automatically Eliminate All Bugs

A formatter can accidentally drop a metric or add a wrong default. A builder can use the wrong unit. A coordinator can look up a policy with the wrong key. Therefore, the main benefit here is **separating responsibilities and reducing edit sites**, not guaranteeing correctness automatically. Contract tests remain necessary.

## 8. Contract Testing Before and After

This Vitest suite is written from the section 5 specification, uses **only the public API**, and can run against either section 6 or section 7. It has no dependency on internal class names.

~~~ts
import { describe, expect, it } from "vitest";
import {
  renderReport,
  type Entry,
  type ReportRequest,
  type ReportKind,
  type ReportFormat,
} from "./report";

const entries: readonly Entry[] = Object.freeze([
  Object.freeze({
    sku: "A",
    quantity: 2,
    unitPriceVnd: 50_000,
  }),
  Object.freeze({
    sku: "B",
    quantity: 3,
    unitPriceVnd: 10_000,
  }),
]);

function input(
  kind: ReportKind,
  format: ReportFormat,
  title: string
): ReportRequest {
  return { kind, format, title, entries };
}

describe("renderReport public contract", () => {
  it("preserves SALES TEXT output and two-line order", () => {
    expect(renderReport(input("SALES", "TEXT", "Tháng 12")))
      .toBe("Tháng 12\nDoanh thu (VND): 130000");
  });

  it("preserves SALES JSON with exact keys and values", () => {
    expect(renderReport(input("SALES", "JSON", "Tháng 12")))
      .toBe('{"title":"Tháng 12","metric":{"label":"Doanh thu (VND)","value":130000}}');
  });

  it("preserves INVENTORY in both TEXT and JSON", () => {
    expect(renderReport(input("INVENTORY", "TEXT", "Kho")))
      .toBe("Kho\nSố lượng hàng: 5");
    expect(renderReport(input("INVENTORY", "JSON", "Kho")))
      .toBe('{"title":"Kho","metric":{"label":"Số lượng hàng","value":5}}');
  });

  it("preserves zero value when entries are empty", () => {
    const request: ReportRequest = {
      title: "Rỗng",
      kind: "SALES",
      format: "TEXT",
      entries: [],
    };
    expect(renderReport(request))
      .toBe("Rỗng\nDoanh thu (VND): 0");
  });

  it("checks title before both kind and format", () => {
    const request = {
      title: "",
      kind: "OTHER" as ReportKind,
      format: "XML" as ReportFormat,
      entries,
    };
    expect(() => renderReport(request))
      .toThrow(new RangeError("EMPTY_TITLE"));
  });

  it("checks kind before format when both are invalid", () => {
    const request = {
      title: "Hợp lệ",
      kind: "OTHER" as ReportKind,
      format: "XML" as ReportFormat,
      entries,
    };
    expect(() => renderReport(request))
      .toThrow(new Error("UNSUPPORTED_KIND"));
  });

  it("throws exact error when format is unsupported", () => {
    const request = input(
      "SALES",
      "XML" as ReportFormat,
      "Tháng 12"
    );
    expect(() => renderReport(request))
      .toThrow(new Error("UNSUPPORTED_FORMAT"));
  });

  it("does not mutate input data or retain state between calls", () => {
    const request = Object.freeze(
      input("INVENTORY", "TEXT", "Kho")
    );
    const first = renderReport(request);
    const second = renderReport(
      input("SALES", "TEXT", "Tháng 12")
    );

    expect(first).toBe("Kho\nSố lượng hàng: 5");
    expect(second).toBe("Tháng 12\nDoanh thu (VND): 130000");
    expect(renderReport(request)).toBe(first);
    expect(entries[0]).toEqual({
      sku: "A",
      quantity: 2,
      unitPriceVnd: 50_000,
    });
  });
});
~~~

**What these tests protect:** all four existing kind–format pairs, exact values, JSON contract, empty-input behavior, distinguishing the three errors and their priority order, and not mutating inputs or holding state between calls. Intentionally casting **"OTHER"/"XML"** only tests runtime values outside the union—not how untrusted production input should be handled.

**Limitations:** these tests do not prove every future formatter is right; adding CSV needs new CSV contract tests. Code blocks serve the lesson only and **do not claim to have been executed in a repository**. STEP 4 only authors content; academic/execution checks happen in a separate quality step.

## 9. Extending One Dimension Without Editing the Other

The next two scenarios illustrate **design benefits**, not changes required immediately. They extend the contract, so they must be treated as **new features with dedicated tests**, not lumped into proving the refactoring in section 7.

### 9.1. Adding a Report Kind

Suppose the business confirms a **RETURNS** kind computing total returned units and also using **ReportView**:

~~~ts
// Illustrates extending ReportKind and registry:
// type ReportKind = "SALES" | "INVENTORY" | "RETURNS";
const returnsBuilder: MetricBuilder = entries => ({
  label: "Số lượng hoàn trả",
  value: entries.reduce(
    (sum, entry) => sum + entry.quantity,
    0
  ),
});

// Register in the module where the registry is initialized:
// metricBuilders.set("RETURNS", returnsBuilder);
~~~

In this example, TEXT and JSON formatters **need no edits** because both still read only **ReportView**. If RETURNS later carries negative numbers, multiple metrics, return reasons, or its own schema, design an accurate metric/model instead of cramming everything into one number.

### 9.2. Adding a New Format

Suppose users want CSV with a header and one data row:

~~~ts
function csvCell(value: string): string {
  // Escape double quotes and wrap the value in double quotes.
  return '"' + value.replace(/"/g, '""') + '"';
}

const csvFormatter: ReportFormatter = view =>
  "title,label,value\n"
    + csvCell(view.title) + ","
    + csvCell(view.metric.label) + ","
    + view.metric.value;

// When adding "CSV" to ReportFormat in a new feature release:
// formatters.set("CSV", csvFormatter);
~~~

**This snippet only illustrates the extension point**, not a production-ready CSV implementation. The **csvCell** helper handles basic field quoting (commas, double quotes, and newlines), yet production needs specifications for encoding, line endings, multiple records, real CSV parser tests, and formula-injection mitigation for spreadsheets. Only once those requirements are clear should the new format ship to production.

After adding CSV, the SALES/INVENTORY builders need no knowledge of CSV **if the ReportView contract still provides sufficient data**. A format change can touch only the formatter and new tests—which is how you verify the two axes are decoupled.

## 10. Composition, Strategy, and Bridge: Related Yet Not Identical

Three concepts often appear when fixing parallel hierarchies:

- **Composition:** an object or coordinating function **holds/references collaborators** instead of relying on an inheritance branch representing every combination.
- **Strategy:** encapsulating **an interchangeable behavior**, typically with a shared interface or function signature; e.g., `MetricBuilder` for SALES/INVENTORY.
- **Bridge:** decoupling an **abstraction** from its **implementation** into two independently evolving dimensions linked by a reference rather than a combinatorial subclass tree.

In the reporting example, **renderReport** composes a `MetricBuilder` and a `ReportFormatter`; that is **composition using strategy functions**. It achieves a goal close to **Bridge**—separating two axes—without needing literal `Abstraction`/`Implementor` classes to gain the benefit.

### 10.1. When Real Objects Are Needed Instead of Functions

A system whose exporters connect to storage destinations or whose formatters carry locale configs can use interfaces:

~~~ts
type ReportView = Readonly<{
  title: string;
  metric: Readonly<{ label: string; value: number }>;
}>;

interface ReportFormatter {
  format(view: ReportView): string;
}

class TextFormatter implements ReportFormatter {
  format(view: ReportView): string {
    return view.title + "\n"
      + view.metric.label + ": " + view.metric.value;
  }
}

class ReportPresenter {
  constructor(private readonly formatter: ReportFormatter) {}

  present(view: ReportView): string {
    return this.formatter.format(view);
  }
}
~~~

**This is a standalone architectural sketch, not meant to compile alongside the section 7 module**: `ReportView`/`ReportFormatter` types are redeclared so the snippet is self-contained. When composing stateful instances, clarify **scope**, write access, lifecycle, and thread safety. A DI container does not automatically make shared mutable state safe.

### 10.2. Do We Need to Create m × n Objects?

No. With **m builders** and **n formatters** that are reusable, this design typically only implements **m + n policies**, plus one shared coordinator. Yet **m + n** counts *independent policies in the assumed model*; if pairs have dedicated logic or APIs need per-combination wrappers, actual components can rise. What to measure is **change paths** and **independence**, not merely class counts.

## 11. Two One-to-One Hierarchies: When to Switch to Delegation?

Returning to the two-hierarchy example:

~~~ts
abstract class Report {}
class SalesReport extends Report {}
class InventoryReport extends Report {}

abstract class Exporter {}
class SalesExporter extends Exporter {}
class InventoryExporter extends Exporter {}
~~~

If **SalesExporter** only knows how to read **SalesReport** and **InventoryExporter** only knows how to read **InventoryReport**, adding **ReturnsReport** typically pulls in **ReturnsExporter**. You can consider placing **ReportView** construction on the report side, while exporters accept a shared **ReportView**:

~~~ts
type ReportView = Readonly<{
  title: string;
  metric: Readonly<{ label: string; value: number }>;
}>;

interface ReportSource {
  buildView(): ReportView;
}

interface ReportOutput {
  render(view: ReportView): string;
}

class ReportPipeline {
  constructor(
    private readonly source: ReportSource,
    private readonly output: ReportOutput
  ) {}

  render(): string {
    return this.output.render(this.source.buildView());
  }
}
~~~

With this design, adding a **ReportSource** kind does not require a same-named **Exporter**; adding a **ReportOutput** kind does not force modifying **ReportSource**. **ReportPipeline** simply coordinates two small contracts.

This is a **dedicated delegation example**, not a drop-in replacement for the section 5 API. If the old **Report** and **Exporter** types are public or subclassed outside the repository, you need a compatibility facade/adapter or versioned migration. Do not delete published hierarchies simply because internal code switched to composition.

## 12. Preserving Contracts When Moving from Inheritance to Composition

Changing class structure can affect more than the final output value:

| Observable aspect | Refactoring risk | How to verify |
| --- | --- | --- |
| **Class names, constructors, methods** | Callers can no longer instantiate old subclasses | Public API inventory, compile consumers, adapters/versioning |
| **Subtype identity** | **`instanceof SalesTextReport`** is no longer true | If part of contract, keep wrapper classes or migrate |
| **Dispatch/overrides** | Protected hooks are no longer invoked at expected times | Test extension points and external subclasses |
| **Return values** | Labels, calculations, rounding, units differ | Contract tests from specification |
| **JSON/wire shape** | Key order, property names, nulls differ | Actual boundary serialization tests |
| **Errors** | Format checked before kind, or errors swallowed | Test both invalid inputs together, error types/messages |
| **Side-effect ordering** | Formatter performs I/O, called more/fewer times | Test events, audits, transaction/call order |
| **State/lifetime** | Singleton strategy holds per-request data previously in separate instances | Scope/callback/concurrency tests as needed |
| **Object identity** | Switched from cached object to fresh snapshot | Test references if callers rely on identity |
| **Performance** | Allocating many objects/repeated serialization | Benchmark representative workloads if sensitive |
| **Out-of-domain data** | Lookup table returns undefined or picks another default | Runtime validation, error contracts |

In this lesson, we **kept the public function**, so no adapters were needed for the four hypothetical internal classes. In a real library with exported classes, deleting classes or altering protected signatures **is no longer a fully compatible refactoring**. Classify it as an API change and handle it separately.

### 12.1. Validation Order Is Also Behavior

In the example, when **title is empty**, **kind is invalid**, and **format is invalid**, both versions throw **EMPTY_TITLE**. When title is valid yet both kind and format are invalid, **UNSUPPORTED_KIND** fires first. If builders or formatters performed I/O or side effects during construction, moving the selection point could alter order and frequency. In the lesson's pure version, registries hold functions and perform no I/O.

### 12.2. Do Not "Fix While There" Domain Input Bugs in a Structural PR

In the example, we assumed entries are normalized and totals do not overflow safe integers. If production receives raw JSON directly, quantity, unit price, lists, and total limits must be checked. However, **adding new validation can alter error types or timing**, so it needs separate requirements, tests, and review instead of being hidden inside a "Replace Inheritance with Delegation" PR.

## 13. Signs That Two Dimensions Are Not Truly Independent

Sometimes splitting axes looks clean on paper yet fails business reality:

1. **Some content kinds permit only one format** due to legal or security regulations.
2. **One format needs specialized data** (e.g., HTML with interactive links, PDF with signatures) absent from the shared model.
3. **Execution order and side effects depend on the pair**: PDF financial reports must be digitally signed, while text is internal-only.
4. **Access permissions differ**: internal JSON contains detailed data while public text must redact fields.
5. **Pair-specific strategies exist**: e.g., rounding rules for SALES in one specific format required by an external contract.
6. **The two axes actually always change together** as a product bundle or published protocol.

In those cases, you can:

- Keep a few **named special cases** at the coordination boundary instead of hiding them inside a generic formatter.
- Separate into **richer result models** when content types share a genuinely extensible structure.
- Use **combination-specific policies** when it is a true domain rule, without forcing every pair to have one.
- Maintain two distinct APIs if security, timing, or lifecycle goals differ.
- Keep inheritance with clear contracts when that is the less complex representation.

**Do not equate "axes can vary independently" with "every combination is allowed."** A service may support multiple data kinds and formats while permitting only a subset of **kind × format** pairs. When needed, an explicit **capability matrix** with clear ownership and tests is safer than allowing every pair unconditionally.

## 14. State, Dependencies, and Concurrency When Composing Objects

In section 7's pure code, both registries hold **stateless functions**, so calls are independent. In real systems, policies can hold state:

~~~ts
class UnsafeFormatter {
  private currentTitle = "";

  async format(
    view: ReportView,
    pause: () => Promise<void>
  ): Promise<string> {
    this.currentTitle = view.title;
    await pause();
    return this.currentTitle;
  }
}
~~~

If the same **UnsafeFormatter** is shared across requests, call A sets title A and awaits, call B sets title B, and A may return B. **Composition does not automatically eliminate shared mutable state.** Determine whether **inputs belong per call** or **per instance**, choose proper lifecycles, and test interleaving across awaits/callbacks.

A sound approach for per-call title:

~~~ts
class StatelessFormatter {
  async format(
    view: ReportView,
    pause: () => Promise<void>
  ): Promise<string> {
    await pause();
    return view.title;
  }
}
~~~

**This example assumes ReportView remains stable during the call**; TypeScript's **Readonly** only guards at compile time and does not prevent another reference from mutating the object at runtime. For complex objects, snapshots or clear ownership may be required. When a formatter performs I/O, failure/retry/cancellation and transaction risks must also be addressed separately.

### 14.1. Dependency Injection Is Not Mandatory

An application can pick two strategies at the composition root and pass them to a coordinator via constructor. That makes swapping collaborators easier in tests when I/O exists or policies have multiple real implementations. Yet introducing a system-wide DI container just to replace four report classes with two pure-function maps can be **overkill**.

## 15. Diagnosing Parallel Hierarchies in a Codebase

### 15.1. Start from Real Changes, Not Only Class Names

Find commits where adding **one kind** forced adding a matching class in another hierarchy. Check whether code contains hardcoded **typeA → typeB** mappings, subtype casts, paired switches, or class names combining two dimensions.

Illustrative **ripgrep** commands (not repository scan results):

~~~bash
rg -n "extends |implements |abstract class " src
rg -n "SalesText|SalesJson|InventoryText|InventoryJson" src
rg -n "instanceof |switch\s*\(|case " src
rg -n "ReportExporter|ReportFormatter|ReportVariant" src
~~~

Search hits only surface candidates. Classes wired dynamically via DI, registries, reflection, or plugins may not appear directly. Similar names do not prove coupling; inspect contracts, call graphs, and change history.

### 15.2. Build a Responsibility Matrix

| Component | Content axis | Format axis | Likelihood to change when adding a report kind |
| --- | --- | --- | --- |
| Old **SalesTextReport** | Yes | Yes | May force creating more combined classes |
| Old **SalesJsonReport** | Yes | Yes | May force creating more combined classes |
| New **SalesMetricBuilder** | Yes | No | Add/edit appropriate builder |
| New **InventoryMetricBuilder** | Yes | No | No edit needed when SALES changes formula |
| New **TextFormatter** | No | Yes | No edit needed if ReportView contract holds |
| New **JsonFormatter** | No | Yes | No edit needed if ReportView contract holds |
| **renderReport** | Picks & composes | Picks & composes | May add registration/enum, embeds no algorithms |

Words like **may** and **if** matter: a specialized public contract can legitimately cause adding a kind or format to touch multiple places. Do not treat every multi-file change as a smell.

### 15.3. Ask Reviewers and Business Owners

When adding a kind, must the business approve each format separately? Do policies share the same lifecycle? Who owns the JSON/CSV contract? Do external plugins use subclasses? Static analysis tools cannot answer these questions on their own.

## 16. Metrics and Evidence Supporting Decisions

| Metric / evidence | What does it help evaluate? | Limitation |
| --- | --- | --- |
| Number of **m × n** combination subclasses | Structural duplication across two axes | Does not reflect difficulty or quality of individual policies |
| Times adding a class in hierarchy B when adding to A | Degree of "lockstep" between hierarchies | May be a mandatory protocol contract |
| Number of type-pair selection branches | Risk of missing edits when adding variants | A small valid pair set may need mapping |
| Places duplicating the same formula | **Duplicate Code** and cost of policy changes | Syntactically similar formulas may have different owners |
| Files edited when adding a kind/format | Independence of evolution | A valid cross-layer feature still edits multiple files |
| Missing-pair deployment bugs | Direct evidence of maintenance risk | Zero reported bugs does not prove safety |
| Tests repeated per combination | Opportunity for contract-based shared testing | Pairs with unique rules still need dedicated tests |
| Frequency of content/format policy changes | Independence of reasons to change | Short history may not reflect future changes |
| Review time for an equivalent change | Actual maintainability | Depends on difficulty, author, and scope |
| Allocations/latency after composition | New runtime cost | Needs appropriate benchmarks if performance-sensitive |

**Do not optimize a single metric** such as "reduce subclass count" or "reduce line count." A shared interface forcing every formatter to inspect `kind` and handle dozens of exceptions can make the system **harder to maintain** even with fewer classes.

## 17. Step-by-Step Safe Refactoring Process

1. **Describe the smell using a concrete change.** E.g., "adding RETURNS requires adding ReturnsText and ReturnsJson, editing nested switches, and duplicating formulas."
2. **Map the two axes of variation.** Which axis is business content, and which is format, transport, data source, or calculation strategy?
3. **Check independence.** Ask whether adding a variant on axis A can leave B untouched; look for counter-evidence in regulations or incompatible pairs.
4. **Define the shared contract.** Choose an intermediate model or interface accurately conveying values, nulls, units, and permissions.
5. **Inventory public/extension surfaces.** Are class constructors, subtypes, protected hooks, JSON schemas, configs, plugins, or service locators used by consumers?
6. **Establish characterization/contract tests.** Test existing combinations, errors, validation order, side effects, and important identities.
7. **Extract one dimension first.** Move SALES/INVENTORY formulas into separate builders while keeping old classes calling them to cut duplication before changing APIs.
8. **Separate the second dimension.** Move TEXT/JSON into shared formatters taking the model; confine selection conditionals to the composition root/coordinator.
9. **Keep adapters when needed.** If old classes are public, have them delegate to composition with compatible behavior; do not delete them immediately.
10. **Trial-add a variant in a controlled way.** In review, simulate adding a kind or format; verify edits no longer multiply.
11. **Run tests and integration checks in the real project.** With I/O, verify errors, transactions, retries, concurrency; for public APIs, test consumers/versions.
12. **Measure benefits and costs.** Does a new kind have fewer edit sites and clearer tests? Did you introduce overly abstract registries/factories or models?

Decision flow:

~~~text
          Adding subclass A forces adding subclass B?
                          |
                          v
             Find two reasons to change
                          |
                +---------+---------+
                |                   |
        Change independently    Paired constraints
                |                   |
                v                   v
          Design shared         Document valid pair matrix,
          data/behavior contract keep specialized parts
                |
                v
            Composition / Strategy
                |
                v
          Facade if legacy API is public
                |
                v
           Contract tests + review
~~~

## 18. Relationship to Other Code Smells

| Code smell | How parallel hierarchies can contribute | Verification and treatment direction |
| --- | --- | --- |
| **Long Method** | Coordinator has nested kind/format switches plus content/format logic | Extract transformations with clear contracts; do not move the whole Long Method into a giant lambda |
| **Large Class** | Parent class holds most policies for every report/format | Check reasons to change; extract collaborators by real responsibility |
| **Duplicate Code** | SALES formulas and JSON logic copied across combinatorial subclasses | Extract only parts sharing a real contract; do not merge independent policies |
| **Feature Envy** | Formatter reads many details of report subclasses to know how to output | Define a meaningful ReportView/DTO at the boundary or move behavior to its owner |
| **Shotgun Surgery** | Adding one kind forces editing renderers, exporters, factories, and tests across hierarchies | Cut cross-mapping with composition and centralized registration |

Parallel hierarchies also connect to **Inappropriate Inheritance** when subtypes exist solely to reuse code or override away base capabilities, and **Inappropriate Intimacy** when classes across two hierarchies rely on casts or protected fields to understand each other. One composition solution will not necessarily fix all those smells; verify root causes at each boundary.

## 19. Common Mistakes When Replacing Inheritance with Composition

**Splitting into two interfaces yet still switching on both dimensions inside.** If **TextFormatter** inspects SALES/INVENTORY and **JsonFormatter** does too, adding a kind still forces editing every formatter; coupling merely moved.

**Stuffing everything into an overly generic ReportView.** An object with dozens of optional fields and report-type flags creates meaningless states. If data structures genuinely differ, design appropriate model groups.

**Creating a separate class for every pure function.** When a calculation needs only entries and has no state or dependencies, a pure function can be simpler and easier to test than a new Strategy class hierarchy.

**Deleting public classes just because `renderReport` remains.** Consumers may use constructors, **instanceof**, subclasses, reflection, or plugins. Determine support scope and keep wrappers/versioning as needed.

**Assuming every pair is compatible.** Sometimes a format is forbidden for a kind or requires different permissions; never treat a Cartesian product as a legal assumption.

**Accidentally changing JSON format.** Key order and names, null/undefined handling, nesting, or formatted values can be part of the contract.

**Changing error order when selecting strategies.** When title, kind, and format are all invalid, an API may promise a specific first error. New lookups and validation must preserve behavior or change intentionally.

**Turning policies into mutable singletons.** If a builder holds `currentReportId` or a formatter holds per-request `currentLocale`, concurrent calls can overwrite each other. Composition requires proper ownership and lifecycles.

**Using a DI container for a small problem with no real dependencies.** Adds configuration layers, debugging friction, and unnecessary registry risks.

**Sneaking in new validation or rounding during refactoring.** Stricter checks may be right yet alter errors and results; separate them from structural changes.

**Measuring success by class count reduced.** The real outcome is less cross-knowledge, safer contract-aligned variant additions, and easier testing—not merely fewer lines.

## 20. Case Study Exercises

### Scenario A — Adding a Report Kind

A system has **SalesText**, **SalesJson**, **InventoryText**, and **InventoryJson**. A new requirement adds **Returns** with the same **label/value** metric structure, exporting to both TEXT and JSON.

**Question:** What are the two axes of variation? In terms of responsibilities, how many places change under composition?

**Hint:** Report content and format. Add a RETURNS builder, declare the kind, and add policy/integration tests; formatters can stay untouched if the shared `ReportView` fits the contract. No need for `ReturnsText` and `ReturnsJson` just to duplicate logic.

### Scenario B — Format with Kind-Specific Rules

A finance system permits only one report kind to export as digitally signed PDF; other reports allow unsigned CSV. The team wants every `kind × format` pair to be automatically available.

**Question:** Which independence assumption is wrong?

**Hint:** The allowed pair set and digital-signature side effects belong to the contract. A capability matrix, security policies, and tests are needed; do not use composition to bypass business constraints.

### Scenario C — Two One-to-One Hierarchies

Every time **PremiumInvoice extends Invoice** is created, the team must also add **PremiumInvoiceSerializer extends InvoiceSerializer**. The serializer casts to the exact subclass to read fields.

**Question:** What signs point to parallel coupling? What experiment should you run?

**Hint:** Subtype pairs are added together and cast to concrete types. Try a shared serialization DTO/contract carrying enough info, or delegation through a narrow interface. Check schemas, identity, and legacy subclass consumers before migrating.

### Scenario D — Public Subclasses Already Used by Plugins

An SDK exports **SalesJsonReport** for plugins to override **render()**. The internal team wants to delete the class after creating a new **renderReport** function.

**Question:** Is this still a compatible refactoring?

**Hint:** Unlikely; plugins rely on the public class/hook. Extension-point contract tests, behavior-preserving wrappers, or versioning/migration are required. A new API function does not automatically replace subtype identity.

### Scenario E — Formatter Holding Global State

**JsonFormatter** is a singleton with a **currentTenantId** field assigned before each async render. Two requests share the same instance.

**Question:** Has composition eliminated the risk?

**Hint:** No. Tenant ID belongs to each request, so it can interleave across `await`. Pass context per call or pick the proper scope, and test interleaving and data boundaries.

### Scenario F — Some Data Types Do Not Share Structure

SalesReport has one metric, InventoryReport has a 100-row table, and ForecastReport has charts and confidence intervals. The team wants to force all of them into **{label, value}**.

**Question:** What is the risk of the shared abstraction?

**Hint:** Data loss, numerous optional fields, and special-case branches in formatters. You may need capability-based `ReportView` types or separate contract groups. Separating axes must rest on real data models.

### Scenario G — No History of Extension

An internal module has only **SingleReport** and **TextFormatter**, with no requests for other formats. A reviewer proposes building Bridge, 12 interfaces, and a plugin registry.

**Question:** Is there evidence justifying that complexity?

**Hint:** Not yet. Keep existing code with clear boundaries if real risks are present; do not build a framework for purely speculative variants.

### Scenario H — Errors After Changing Validation Order

The old API threw **EMPTY_TITLE** before **UNSUPPORTED_KIND**. The new version picks the strategy by kind first and then validates title.

**Question:** Why are happy-path tests insufficient, and what needs fixing?

**Hint:** Callers receive a different exception when multiple conditions fail. Write tests combining empty title and invalid kind, protecting the contract order; never bundle error-policy changes into pure refactoring.

## 21. Checklist Before Applying Object Composition

1. **Symptom:** Does adding a subtype force adding a corresponding subtype in another hierarchy?
2. **Two axes:** Can you name two independent reasons to change, rather than giving two names to one concept?
3. **Real change:** Do commit history, omission bugs, and the roadmap support separating axes?
4. **Combination set:** Are all pairs valid? Which pairs are restricted by security, legal, or policy rules?
5. **Shared model:** Can a `ReportView`/contract express enough information without dozens of optional flags?
6. **Owners:** Which component owns formulas, which owns formatting, and who coordinates?
7. **Smallest solution:** Is a pure function, Strategy object, Bridge, delegation, or leaving as is sufficient?
8. **Public API:** Are constructors, subclasses, protected methods, identity, JSON schemas, or plugins supported?
9. **Results:** Are values, rounding, units, labels, ordering, formats, and nulls preserved?
10. **Errors:** Are validation order, exception types/messages, and failure side effects compatible?
11. **Lifecycle:** Do builders/formatters hold per-request state, caches, I/O, or async conditions?
12. **Tests:** Are there contract tests for all existing pairs, errors, empty inputs, and external compatibility where needed?
13. **Cost:** Did you accidentally create a GodContext, complex factory/registry, or overly wide interface?
14. **Independence:** Can you add a kind without editing formatters, or add a format without editing builders within the contract?
15. **Migration:** If deleting old hierarchies, are facades/adapters, versioning, and sunset criteria in place?

## Key Takeaways

- **Parallel Inheritance Hierarchies are suspected when two hierarchies or combinatorial classes must grow together**, even though they represent two separable reasons to change.
- **Composition connects two collaborators through a meaningful intermediate contract**, letting content and format evolve independently when business rules genuinely allow.
- **Strategy and Bridge are means, not ends.** Pure functions and a small coordinator can be enough; do not build many classes to replace another class tree without clear benefit.
- **Preserving behavior and API compatibility matters more than class count:** check errors, JSON, outputs, state, subtypes, and supported extension points.
- **Pick refactorings based on context, tests, and change evidence.** When pairs carry special constraints, model those constraints explicitly instead of forcing every combination into one mold.
