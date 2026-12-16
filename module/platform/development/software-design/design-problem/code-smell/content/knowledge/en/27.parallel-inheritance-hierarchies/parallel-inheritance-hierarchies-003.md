# Distinguishing Meaningful Correspondence from Coupling Caused by Responsibility Splitting

A reporting application has **SalesReport** and **InventoryReport** classes, paired with **SalesReportFormatter** and **InventoryReportFormatter**, and then **SalesReportValidator** and **InventoryReportValidator**. When adding **FinanceReport**, the development team must also create **FinanceReportFormatter** and **FinanceReportValidator**, edit two factories that pick the matching classes, and update many tests. Do these classes really need to appear together, or is it just because responsibilities are being split along the same type name?

This situation is a candidate for **Parallel Inheritance Hierarchies**: changes in one hierarchy often force creating or editing another hierarchy with corresponding branches, increasing coupling and maintenance costs. Some branches may merely duplicate a shared algorithm or forward calls, whereas other pairs genuinely express a **published contract**.

Yet **two class trees sharing similar names are not enough to prove a code smell**. A plugin system may intentionally require every report kind to register a tested handler. A regulatory compliance format may need its own validator or exporter. What must be distinguished is **correspondence driven by business obligations and contracts** versus **correspondence imposed by how classes, factories, and algorithms were divided**.

This lesson belongs to the **Parallel Inheritance Hierarchies** chapter of the Code Smell module. We will investigate using change matrices, edit history, dependency graphs, and contract tests; then choose how to reorganize via **projection, shared renderers, composition, Strategy, or registries** where appropriate. The goal is not to erase every class with a matching suffix, but to ensure each change only pulls in responsibilities that have a real reason to move.

## Learning Objectives

After this lesson, you can:

1. Recognize Parallel Inheritance Hierarchies through **subtype pairs**, multiple synchronized factories, and classes forced to be created together.
2. Articulate **meaningful correspondence** when kind–handler pairs have independent contracts, consumers, and lifecycles.
3. Analyze **architecturally induced co-change** when a new kind forces creating formatters/validators even though their logic is identical.
4. Distinguish axes of variation: report data, invariant checking, presentation, file format, and file destination.
5. Formulate refactoring options using **discriminated data types, validation functions, projections, and renderers** without pulling responsibilities into the wrong layer.
6. Test before–after outputs, subtype pairing errors, compatibility, formatting, and side effects so changes rest on solid evidence.

## 1. When Is It Parallel Inheritance Hierarchies?

Observe three groups of classes:

~~~text
Report                    ReportFormatter          ReportValidator
├── SalesReport            ├── SalesFormatter       ├── SalesValidator
├── InventoryReport        ├── InventoryFormatter   ├── InventoryValidator
└── FinanceReport          └── FinanceFormatter     └── FinanceValidator
~~~

If a developer receives a request to "add FinanceReport" and the team's automatic reply is "remember to add three classes and update three factories," there is a sign that the hierarchies are **locked together by type**.

What needs checking is not **the repeated names**, but **why the responsibilities must travel together**:

- FinanceReport has new data so it needs its own **data contract**: possibly reasonable.
- FinanceReport must have a dedicated presentation policy due to audit standards: possibly reasonable.
- FinanceReport requires FinanceCsvFormatter even though all formatters use the exact same CSV encoding rule: suspicious.
- FinanceReport must have FinanceValidator solely to call **requireNonNegative** like the other types: suspicious.
- FinanceReport has its own plugin parser because of a partner's public schema: possibly reasonable.
- FinanceReport drags in multiple factories solely because they use **instanceof** to match class names: suspicious.

### 1.1. Potential Consequences

| Signal | Risk to verify | Why not conclusive yet? |
| --- | --- | --- |
| Adding subtype A always requires adding subtype B. | Two hierarchies may be formally tied together. | B might be a required capability of A by contract. |
| Factories pair classes by name or instanceof. | Runtime mismatch, missing registry branch. | The registry may be a tested extension point. |
| Subclasses share the same algorithm. | Duplicate Code, fixing one bug in many places. | Two policies might only coincidentally match today. |
| Class B mostly delegates to the same helper. | Middle Man or valueless wrapper. | A thin wrapper might still preserve a public contract. |
| Adding an output format spawns classes per kind. | Kind × format axes multiply. | Each combination might truly follow different standards. |
| Test setup needs the exact class pair. | Increased coupling and test difficulty. | A meaningful paired contract also needs tests. |
| Many commits edit every branch at once. | Co-change from responsibility splitting. | One business requirement may legitimately touch multiple layers. |

**There is no threshold such as "two corresponding hierarchies equals a smell."** You must examine rule ownership, contracts, and change history.

### 1.2. It Does Not Require the `extends` Keyword

Even without class inheritance, these pairs can still exhibit parallelism:

~~~text
ReportKind         FormatterKind       ValidatorKind
SALES              SALES               SALES
INVENTORY          INVENTORY           INVENTORY
FINANCE            FINANCE             FINANCE
~~~

A chain of **switches / registries / class factories** can also create coupling if all must be updated to add a kind. Conversely, having many classes inheriting proper contracts without causing parallel change pressure is not a good example of the smell.

### 1.3. Relation to Inappropriate Inheritance

**Inappropriate Inheritance** asks: does a subtype genuinely satisfy its base contract, or did it inherit merely to reuse code? **Parallel Inheritance Hierarchies** asks: why must a set of subtypes across **multiple trees** be generated and modified in pairs?

The two issues can appear together, yet they are not identical. A hierarchy with valid subtypes can still be rigidly coupled to another hierarchy in a way that drives up change costs.

## 2. What Is Meaningful Correspondence?

A **ReportType → Handler** relationship can be a sound model when the handler is genuinely part of an **extension protocol**.

For example, a platform letting external partners register report types:

- Partners publish **kind** and **schema version**.
- The handler validates external data against that schema.
- The handler converts valid data into a committed projection or standard format.
- The platform checks for **no duplicate kinds** and no missing handlers.
- Each plugin has its own contract tests and release lifecycle.

Here, adding a report type naturally requires a handler that understands the new schema. This is **correspondence with real obligation**, not merely matching class suffixes.

### 2.1. Correspondence Imposed by Responsibility Splitting

On the other hand, suppose every report exports a two-column CSV by the same standard. Both **SalesCsvFormatter** and **InventoryCsvFormatter** reimplement:

~~~typescript
function escapeCsvCell(value: string): string {
  return /[",\r\n]/.test(value)
    ? '"' + value.replace(/"/g, '""') + '"'
    : value;
}
~~~

When adding FinanceReport, the actual requirement only needs picking the **FINANCE metric rows**; there is no business reason to copy the **CSV escaping** algorithm into a new class.

The "one formatter subclass per report" structure is making CSV export **depend unnecessarily on the report-kind axis**.

### 2.2. Diagnostic Questionnaire

| Question | Meaningful one-to-one | Coupling from poor splitting |
| --- | --- | --- |
| Does the handler have **distinct invariants or algorithms**? | Yes, documented and tested. | Just copies/helpers or forwarding. |
| Can each kind use **one shared renderer**? | No, because real schemas differ. | Yes, just pass different data/rows. |
| Do consumers depend on a stable **plugin contract**? | Yes. | No, the factory just picks classes by name. |
| When fixing CSV escaping, which classes must change? | One shared format owner. | Every XxxFormatter must change. |
| Without creating the matching handler, what does the business lack? | No parser/semantics for the new kind. | Only a pairing error in the current factory. |
| Does the kind–handler pair have tests for missing/duplicate/schema mismatch? | Protected by contract. | Possibly relies only on instanceof or convention. |

## 3. Example Before Refactoring: Three Tightly Coupled Hierarchies

Assume the application has two report types:

- **SALES**: total revenue in VND and order count.
- **INVENTORY**: SKU code and available stock units.
- Report IDs and SKUs are non-blank strings.
- Money, order counts, and stock counts are **non-negative safe integers**.
- Each exported report produces **a two-column table** of metric name and value.
- Encoding the table to CSV follows **one shared contract**, independent of report kind.
- File writing, HTTP responses, and permission checks belong at the **application/infrastructure boundary**.

This is a teaching example. A business with negative refunds, decimals, or multiple currencies will need different domain invariants; do not copy the non-negative integer rule blindly to every system.

### 3.1. Report Data Hierarchy

~~~typescript
abstract class ReportBase {
  protected constructor(
    readonly reportId: string
  ) {}
}

class SalesReport extends ReportBase {
  constructor(
    reportId: string,
    readonly totalRevenueVnd: number,
    readonly orderCount: number
  ) {
    super(reportId);
  }
}

class InventoryReport extends ReportBase {
  constructor(
    reportId: string,
    readonly sku: string,
    readonly availableUnits: number
  ) {
    super(reportId);
  }
}
~~~

Two report kinds having different data is understandable. The question is **must we create a matching set of types for every operation on them?**

### 3.2. Formatter Hierarchy Duplicating CSV Policy

~~~typescript
interface ReportFormatter {
  format(report: ReportBase): string;
}

class SalesReportFormatter implements ReportFormatter {
  format(report: ReportBase): string {
    if (!(report instanceof SalesReport)) {
      throw new Error("FORMATTER_REPORT_MISMATCH");
    }

    return (
      "Chỉ số,Giá trị\r\n" +
      "Doanh thu (VND)," + report.totalRevenueVnd + "\r\n" +
      "Số đơn," + report.orderCount
    );
  }
}

class InventoryReportFormatter implements ReportFormatter {
  format(report: ReportBase): string {
    if (!(report instanceof InventoryReport)) {
      throw new Error("FORMATTER_REPORT_MISMATCH");
    }

    return (
      "Chỉ số,Giá trị\r\n" +
      "SKU," + report.sku + "\r\n" +
      "Tồn kho," + report.availableUnits
    );
  }
}
~~~

Each Formatter mixes **two reasons to change**:

1. Which data is presented for each report?
2. How is a table encoded into CSV?

The legacy code also has an illustrative bug: when an SKU contains **a comma or quote**, the CSV cell is not escaped, potentially breaking the file structure. Fixing this bug should be recorded as a **bug fix** if it changes output for data that was previously accepted.

### 3.3. Validator Hierarchy Also Paired by Kind

~~~typescript
interface ReportValidator {
  validate(report: ReportBase): void;
}

class SalesReportValidator implements ReportValidator {
  validate(report: ReportBase): void {
    if (!(report instanceof SalesReport)) {
      throw new Error("VALIDATOR_REPORT_MISMATCH");
    }

    if (
      !Number.isSafeInteger(report.totalRevenueVnd) ||
      report.totalRevenueVnd < 0
    ) {
      throw new Error("INVALID_REVENUE");
    }

    if (
      !Number.isSafeInteger(report.orderCount) ||
      report.orderCount < 0
    ) {
      throw new Error("INVALID_ORDER_COUNT");
    }
  }
}

class InventoryReportValidator implements ReportValidator {
  validate(report: ReportBase): void {
    if (!(report instanceof InventoryReport)) {
      throw new Error("VALIDATOR_REPORT_MISMATCH");
    }

    if (
      typeof report.sku !== "string" ||
      report.sku.trim() === ""
    ) {
      throw new Error("INVALID_SKU");
    }

    if (
      !Number.isSafeInteger(report.availableUnits) ||
      report.availableUnits < 0
    ) {
      throw new Error("INVALID_AVAILABLE_UNITS");
    }
  }
}
~~~

If these validators only check the **invariants needed to create a valid report**, they can be moved to domain factories/modules instead of creating a parallel Validator tree. However, if a validator enforces **external schemas, compliance rules, or an independent policy**, it may have its own owner and should not be mechanically deleted.

### 3.4. Factories Must Pair in Multiple Places

~~~typescript
function formatterFor(report: ReportBase): ReportFormatter {
  if (report instanceof SalesReport) {
    return new SalesReportFormatter();
  }

  if (report instanceof InventoryReport) {
    return new InventoryReportFormatter();
  }

  throw new Error("UNKNOWN_REPORT_KIND");
}

function validatorFor(report: ReportBase): ReportValidator {
  if (report instanceof SalesReport) {
    return new SalesReportValidator();
  }

  if (report instanceof InventoryReport) {
    return new InventoryReportValidator();
  }

  throw new Error("UNKNOWN_REPORT_KIND");
}

function exportReportBefore(report: ReportBase): string {
  validatorFor(report).validate(report);
  return formatterFor(report).format(report);
}
~~~

The system has **two places classifying reports**, two separate groups of **instanceof** checks, and two class trees that must evolve together. If `formatterFor` mistakenly returns `InventoryReportFormatter` for `SalesReport`, runtime throws **FORMATTER_REPORT_MISMATCH** even though the report holds valid data.

### 3.5. Dependency Diagram and Risk Hotspots

~~~mermaid
flowchart TD
  SR["SalesReport"] -. "paired by name" .-> SF["SalesReportFormatter"]
  SR -. "paired by name" .-> SV["SalesReportValidator"]
  IR["InventoryReport"] -. "paired by name" .-> IF["InventoryReportFormatter"]
  IR -. "paired by name" .-> IV["InventoryReportValidator"]
  FF["formatterFor"] --> SF
  FF --> IF
  VF["validatorFor"] --> SV
  VF --> IV
~~~

The flaw is not whether the diagram looks neat or messy. Risk is verified via **runtime mismatches**, **sites needing edits when adding a kind**, **duplicated CSV logic**, and **missing boundaries between invariants and formatting**.

## 4. Using a Change Matrix to Identify Real Responsibilities

One change can legitimately require editing multiple layers. For example, a new tax report needs a schema, access permissions, and a digital signature; those are multiple real obligations. Thus we must separate **changes sharing a requirement** from **changes forced by the architecture**.

| Hypothetical change | Component with a reason to change | Component that should not automatically change |
| --- | --- | --- |
| Add FINANCE report. | FINANCE data type, validation, and metric projection. | Shared CSV escaping algorithm. |
| Fix CSV quoting. | CSV renderer and formatting tests. | Revenue, stock invariants, and entities. |
| Add JSON export. | JSON renderer or output adapter. | New formatter per report if a shared table suffices. |
| Change revenue calculation. | Owner of SALES rules. | InventoryValidator and CSV serializer. |
| Add locale for headers. | Presenter/i18n policy. | Storage gateway and domain objects. |
| Change export storage location. | Application/infrastructure adapter. | Report subtypes. |
| A compliance schema with its own signature. | Confirmed specialized handler/adapter. | Unrelated formats. |

Try comparing **three scenarios**: adding a report kind, adding a format, changing a shared policy. A good structure usually lets you pinpoint **a clear owner for each change**, without pulling in every file merely because it shares a suffix.

## 5. Do Not Move All Logic into the Base Class to Erase Parallelism

An overcorrection is putting everything onto **ReportBase**: validation, report table, `renderCsv`, `renderJson`, file writing, authorization, and API calls. Parallel classes may disappear, yet `ReportBase` becomes a **Large Class** with too many reasons to change.

Responsibilities in the example should be separated:

- **Domain/factory:** invariants and valid data.
- **Projection/presenter:** selecting meaningful rows/columns.
- **Renderer:** encoding data into CSV/JSON.
- **Application service:** orchestrating an export request.
- **Infrastructure adapter:** writing files or returning HTTP.
- **Dedicated policies:** access control, publishing, or compliance when contracts exist.

There is no requirement to use a class for every responsibility. A named pure function can fit better than an inheritance tree created just to hold helpers.
## 6. Representing Valid Data Without a Validator Hierarchy

First, we express the two report kinds using discriminated data types together with invariant-validating factories.

~~~typescript
type SalesReportData = Readonly<{
  kind: "SALES";
  reportId: string;
  totalRevenueVnd: number;
  orderCount: number;
}>;

type InventoryReportData = Readonly<{
  kind: "INVENTORY";
  reportId: string;
  sku: string;
  availableUnits: number;
}>;

type ReportData = SalesReportData | InventoryReportData;
~~~

Advantages:

- No report object where all fields of SALES and INVENTORY are optional.
- **kind** expresses a named type choice.
- TypeScript can **narrow types** when handling a branch.
- A function taking only `SalesReportData` does not need to cast to `SalesReport`.
- Conditions for constructing a valid report can live alongside the data's owner.

A discriminated union is an **illustrative choice**, not a mandatory option. If external plugins are registered dynamically, a compile-time fixed TypeScript union may not fit.

### 6.1. Guards Shared Because They Share Semantics

~~~typescript
function requireNonBlank(
  value: unknown,
  code: string
): string {
  if (typeof value !== "string" || value.trim() === "") {
    throw new Error(code);
  }

  return value;
}

function requireNonNegativeSafeInteger(
  value: unknown,
  code: string
): number {
  if (!Number.isSafeInteger(value)) {
    throw new RangeError(code);
  }

  const number = value as number;

  if (number < 0) {
    throw new RangeError(code);
  }

  return number;
}
~~~

These guards centralize **identical technical checks**; do not centralize all business policies simply because policies also compare numbers.

If revenue allows negatives to reflect refunds while inventory disallows negatives, they **no longer share the same invariant** even though both are numbers. In that case, appropriate separate validation must be used.

### 6.2. Factory for SALES

~~~typescript
function createSalesReport(
  reportId: string,
  totalRevenueVnd: number,
  orderCount: number
): SalesReportData {
  return Object.freeze({
    kind: "SALES" as const,
    reportId: requireNonBlank(
      reportId,
      "INVALID_REPORT_ID"
    ),
    totalRevenueVnd: requireNonNegativeSafeInteger(
      totalRevenueVnd,
      "INVALID_REVENUE"
    ),
    orderCount: requireNonNegativeSafeInteger(
      orderCount,
      "INVALID_ORDER_COUNT"
    )
  });
}
~~~

### 6.3. Factory for INVENTORY

~~~typescript
function createInventoryReport(
  reportId: string,
  sku: string,
  availableUnits: number
): InventoryReportData {
  return Object.freeze({
    kind: "INVENTORY" as const,
    reportId: requireNonBlank(
      reportId,
      "INVALID_REPORT_ID"
    ),
    sku: requireNonBlank(sku, "INVALID_SKU"),
    availableUnits: requireNonNegativeSafeInteger(
      availableUnits,
      "INVALID_AVAILABLE_UNITS"
    )
  });
}
~~~

Factories allow rejecting invalid data **at the point of creating a valid snapshot**. We do not have to build a `SalesValidator` subclass just to call it after the report already exists.

**Important note:** if the product allows an **incomplete draft report** and checks it upon publishing, moving all validation into the constructor can break the lifecycle. In that case, distinguish **DraftReport/ReadyReport** or keep an appropriately scoped publish policy. Structural refactoring must not silently alter error timing.

### 6.4. TypeScript and Runtime Are Not Identical

- **Readonly** forbids certain assignments at typecheck time; it is not an absolute runtime barrier.
- **Object.freeze** in the example only protects a flat object of primitive values; it does not deep-freeze nested objects or arrays.
- JSON containing **kind: "SALES"** and a string revenue can still be cast **as ReportData**, without making it valid.
- HTTP/DB/plugin boundaries need a **parser accepting `unknown`**, checking `kind` and required fields before calling factories.
- Factories do not automatically confirm that a report is publishable or that the user has permission to export.

## 7. Separating Each Kind's Projection from the CSV Algorithm

Next step: distinguish **selecting presentation data** from **encoding a data table into a file**.

A report kind needs to decide which rows belong in it, yet each kind does not necessarily need to handle commas, quotes, and line breaks itself.

### 7.1. Shared Table Contract

~~~typescript
type ReportTable = Readonly<{
  columns: ReadonlyArray<string>;
  rows: ReadonlyArray<ReadonlyArray<string>>;
}>;
~~~

**ReportTable** is a **presentation/export-layer projection**, not a report entity. It describes columns and rows independently of how the file is saved.

There is no requirement that every report type reduce to `ReportTable`. If FINANCE has a nested XML schema, digital signature, or format not representable as a table, keeping **a dedicated projection with the right contract** can make more sense.

### 7.2. One Place Deciding Rows Per Kind

~~~typescript
function assertNever(value: never): never {
  throw new Error("UNKNOWN_REPORT_KIND: " + String(value));
}

function toReportTable(report: ReportData): ReportTable {
  switch (report.kind) {
    case "SALES":
      return {
        columns: ["Chỉ số", "Giá trị"],
        rows: [
          ["Doanh thu (VND)", String(report.totalRevenueVnd)],
          ["Số đơn", String(report.orderCount)]
        ]
      };

    case "INVENTORY":
      return {
        columns: ["Chỉ số", "Giá trị"],
        rows: [
          ["SKU", report.sku],
          ["Tồn kho", String(report.availableUnits)]
        ]
      };

    default:
      return assertNever(report);
  }
}
~~~

**toReportTable** still has a switch because SALES content differs from INVENTORY. This is a classification **with a clear responsibility**; there is no need to eliminate every switch to avoid a code smell.

When adding FINANCE to the union, if you forget to update the switch, TypeScript can flag an error at **assertNever** provided typechecking runs properly. Still, TypeScript will not catch malformed JSON records if they were type-cast; runtime boundaries still require checking.

### 7.3. Shared CSV Renderer

~~~typescript
function escapeCsvCell(value: string): string {
  if (/[",\r\n]/.test(value)) {
    return '"' + value.replace(/"/g, '""') + '"';
  }

  return value;
}

function renderCsv(table: ReportTable): string {
  const allRows: ReadonlyArray<ReadonlyArray<string>> = [
    table.columns,
    ...table.rows
  ];

  return allRows
    .map(row => row.map(escapeCsvCell).join(","))
    .join("\r\n");
}

function exportReport(report: ReportData): string {
  return renderCsv(toReportTable(report));
}
~~~

The renderer knows **how to encode CSV**, without knowing SALES or INVENTORY. When escaping rules change, there is **one owner to edit** instead of an algorithm duplicated across multiple formatter subclasses.

~~~typescript
const sales = createSalesReport(
  "R-SALES-1",
  300_000,
  4
);

const inventory = createInventoryReport(
  "R-INV-1",
  'SKU,"42"',
  7
);

console.log(exportReport(sales));
console.log(exportReport(inventory));
~~~

Example inventory output:

~~~csv
Chỉ số,Giá trị
SKU,"SKU,""42"""
Tồn kho,7
~~~

The SKU value containing commas and quotes is properly escaped **according to CSV structure**. In the renderer's runtime string, rows are separated by **CRLF**; the example block displays ordinary line breaks for readability.

**Warning on untrusted data:** CSV comma/quote escaping does not stop spreadsheet tools from interpreting values beginning with formula prefixes like **=**, **+**, **-**, **@**. If user input can enter spreadsheets, a **formula injection** mitigation policy matching the export requirements is needed; do not treat this renderer as a complete security solution.

### 7.4. Invariants of ReportTable

The renderer in the example assumes **ReportTable was constructed inside the application** with valid column/row counts. If `ReportTable` can come from external sources, you must validate column count per row, value types, content length, and resource limits per contract.

Those checks belong at the **renderer boundary**, not as a mandatory reason to create **SalesCsvFormatter** and **InventoryCsvFormatter**.

## 8. Architecture Diagram After Separating Responsibilities

~~~mermaid
flowchart TD
  SALES["SalesReportData"] --> PROJ["Report → ReportTable"]
  INV["InventoryReportData"] --> PROJ
  PROJ --> TABLE["ReportTable"]
  TABLE --> CSV["CSV Renderer"]
  TABLE --> JSON["JSON Renderer if needed"]
  CSV --> APP["Export Use Case"]
  JSON --> APP
  APP --> STORAGE["Storage / HTTP Adapter"]
~~~

This diagram separates these axes:

- **Data types and invariants:** SALES and INVENTORY.
- **Display content:** picking rows/columns from the report.
- **File format:** CSV or JSON when the shared contract can express it.
- **Side effects:** writing files, downloading, saving to storage.

**Some changes still legitimately touch multiple parts.** Adding a new report with new data needs a new type, validation, and projection. The goal is to prevent that from dragging along **an identical copy of the CSV renderer** merely because the system was split into suffix-matched class trees.

## 9. When Real Plugins Exist: One-to-One Correspondence Is the Contract

A system may accept report types from **external partners** at runtime. Such types are not present in the union at build time, so a handler registration mechanism is needed.

An illustrative contract:

~~~typescript
interface ReportPlugin {
  readonly kind: string;

  // The plugin must validate raw before building the projection.
  projectFromUnknown(raw: unknown): ReportTable;
}
~~~

Even when a plugin has its own parser, it can still return `ReportTable` to reuse the CSV renderer. That is **combining meaningful correspondence with shared algorithms**.

### 9.1. Registry with Explicit Errors

~~~typescript
class ReportPluginRegistry {
  private readonly plugins = new Map<string, ReportPlugin>();

  register(plugin: ReportPlugin): void {
    const kind = requireNonBlank(
      plugin.kind,
      "INVALID_PLUGIN_KIND"
    );

    if (this.plugins.has(kind)) {
      throw new Error("DUPLICATE_REPORT_PLUGIN");
    }

    this.plugins.set(kind, plugin);
  }

  project(kind: string, raw: unknown): ReportTable {
    const plugin = this.plugins.get(kind);

    if (plugin === undefined) {
      throw new Error("UNKNOWN_REPORT_PLUGIN");
    }

    return plugin.projectFromUnknown(raw);
  }
}
~~~

**kind → plugin** here is a testable contract: no duplicate keys, missing handlers fail clearly, data is validated by the plugin's parser against its schema.

A production system also needs to check **plugin versions, trust sources, resource limits, permissions, registration lifecycle**, and output contracts. TypeScript cannot guarantee dynamic plugins obey runtime obligations.

### 9.2. Why Not Delete This Mechanism Just Because Names Match?

Each plugin:

- Can be developed and released independently.
- Implements a parser/mapper for a **dedicated data contract**.
- Has contract tests for schema and output.
- Has real consumers or data sources.
- Is verified by the registry for meaningful one-to-one binding.

Adding **PartnerYReport** genuinely needs a handler knowing PartnerY's schema. It is not just a class generated to satisfy a name-matching factory.

### 9.3. Valid Correspondence Can Still Grow New Smells

Suppose every plugin is forced to create **PartnerYFormatter, PartnerYValidator, PartnerYExporter, PartnerYLogger**, all merely forwarding with no distinct policies. Even if **Report → Handler** is a valid contract, those extra trees can be harmful **Parallel Inheritance Hierarchies**.

Do not use the label "plugin architecture" to exempt a design from diagnosis.

### 9.4. Do Not Use a Dynamic Registry for Two Fixed Types Just for OCP

A registry introduces runtime state, registration order, missing/duplicate errors, and configuration tests. For a small, closed list of report kinds, a **union + exhaustive switch** can be simpler. Choose based on real extension needs, not because a pattern sounds modern.

## 10. Two Axes of Change: Report Kind and Format

Suppose there are three kinds **SALES, INVENTORY, FINANCE** and two formats **CSV, JSON**. A design creating a subclass for every pair produces:

~~~text
SalesCsvExporter          SalesJsonExporter
InventoryCsvExporter      InventoryJsonExporter
FinanceCsvExporter        FinanceJsonExporter
~~~

If the two axes are independent, there are at most:

\[
3 \times 2 = 6
\]

combinations. If a shared projection fits each kind, there can be **three data projections** alongside **two renderers**; the valuable gain is that **adding a format does not force adding an exporter for every report kind**.

### 10.1. When the Two Axes Are Not Independent

If FINANCE requires digital signatures, formal XML formatting, and special retention, it may not be allowed to export as ordinary CSV. Do not force every report into one shared projection just to reduce class count.

A **capability matrix** or policy can explicitly declare permitted combinations, rather than letting callers arbitrarily pair any renderer.

### 10.2. When There Are Even More Axes

Adding two storage backend options to a model with three kinds and two formats gives up to:

\[
3 \times 2 \times 2 = 12
\]

theoretical combinations. This does not mean you need 12 classes or 12 identical integration tests. Analyze which parts are **independent axes** and which are **interaction rules**, then test accordingly.

### 10.3. Composition Is Not a Class-Counting Game

You can select `ReportProjector`, `FileRenderer`, and `StorageAdapter` via composition. Yet if a pure CSV function suffices, there is no need to add a **CsvRendererFactory**, a **RegistryOfRenderers**, and multiple wrappers.

A good design may have more classes than a bad one while having **cleaner responsibility dependencies**. Do not judge by file count alone.
## 11. Visitor, Strategy, or Switch: Choose by the Axis of Variation

Many sources recommend **Visitor** to process different data kinds while avoiding multiple **instanceof** checks. Visitor can work well when **the number of data kinds is stable**, while **new operations are added frequently**.

For example:

~~~text
SalesReport.accept(visitor)
InventoryReport.accept(visitor)

CsvVisitor.visitSales(...)
CsvVisitor.visitInventory(...)
JsonVisitor.visitSales(...)
JsonVisitor.visitInventory(...)
~~~

If `FinanceReport` is added, the `Visitor` interface and every existing visitor usually must support `FinanceReport`. That is a trade-off: **easy to add new operations**, potentially **harder to add new data variants**.

Do not treat Visitor as an automatic way to erase Parallel Inheritance Hierarchies. If new report kinds are added often, a large set of visitors can **make co-change heavier**.

### 11.1. Comparison by Extension Point

| Option | When adding a report kind | When adding an operation/format |
| --- | --- | --- |
| **Union + switch on kind** | Update union and meaningful switches; compiler helps check missing branches. | Write a new function for the operation, with a switch if needed. |
| **Visitor** | May have to update visitor contract and every visitor. | Add a visitor when the set of kinds is stable. |
| **Plugin registry** | Register new handler with runtime contract. | May need to extend plugin interface or add separate capabilities. |
| **Projection + renderer** | Add projection if data differs. | Add renderer if the shared projection contract suffices. |
| **One class per kind–format pair** | Add one class per format. | Add one class per kind. |

No single option fits every project. Look at **which axis changes most often**, published contracts, and degree of independence between components.

### 11.2. Strategy Helps When Behavior Actually Differs

A **ReportProjectionStrategy** can make sense if each kind has a large presentation algorithm, needs different dependencies, or is developed by an independent team. Yet creating two classes solely to return a two-row array while sharing validation and rendering can be **Premature Generalization**.

Ask: **"Is Strategy hiding a genuine behavioral variation, or just replacing a small switch with a hard-to-follow registry?"**

### 11.3. Exhaustiveness Is a Benefit, Not a Limitation

In **toReportTable**, a short, clearly named switch makes kind changes visible. If a new kind is added to the union and the projection is forgotten, **assertNever** can fail typechecking.

In a dynamic plugin registry, the compiler cannot know all kinds, so **registration and runtime error tests** are needed. Do not claim runtime plugins are always safer than switches simply because they follow the Open/Closed Principle.

## 12. Test Matrix for the Example

Tests must verify **behavior against specification**, not merely that a new class was instantiated.

| Case | Input | Expected | Protects |
| --- | --- | --- | --- |
| Valid SALES | revenue 300,000, 4 orders | Correct revenue and order count rows | SALES data projection |
| Valid INVENTORY | SKU-1, 7 units | Correct SKU and stock rows | INVENTORY projection |
| SALES with negative revenue | -1 | INVALID_REVENUE | Domain invariant |
| SALES with fractional orderCount | 1.5 | INVALID_ORDER_COUNT | Safe integer |
| INVENTORY with blank SKU | " " | INVALID_SKU | Required ID |
| INVENTORY with negative units | -1 | INVALID_AVAILABLE_UNITS | Stock count invariant |
| SKU with comma and quotes | SKU,"42" | One valid escaped CSV cell | CSV renderer |
| Cell with CR/LF | Multiline string | Properly quoted string | CSV renderer |
| Unknown plugin kind | Unregistered FINANCE | UNKNOWN_REPORT_PLUGIN | Missing registry entry |
| Duplicate plugin kind | SALES registered twice | DUPLICATE_REPORT_PLUGIN | No silent overwrite |
| External data wrong schema | revenue is a string | Parser rejects | Runtime boundary |

**Expected values must come from the specification**; do not build expected values by calling the implementation under test.

### 12.1. Factory and Projection Tests

~~~typescript
describe("report data contracts", () => {
  it("projects a sales report", () => {
    const report = createSalesReport(
      "R-SALES-1",
      300_000,
      4
    );

    expect(toReportTable(report)).toEqual({
      columns: ["Chỉ số", "Giá trị"],
      rows: [
        ["Doanh thu (VND)", "300000"],
        ["Số đơn", "4"]
      ]
    });
  });

  it("projects an inventory report", () => {
    const report = createInventoryReport(
      "R-INV-1",
      "SKU-1",
      7
    );

    expect(toReportTable(report)).toEqual({
      columns: ["Chỉ số", "Giá trị"],
      rows: [
        ["SKU", "SKU-1"],
        ["Tồn kho", "7"]
      ]
    });
  });

  it("rejects an invalid revenue", () => {
    expect(() => createSalesReport(
      "R-SALES-2",
      -1,
      4
    )).toThrow("INVALID_REVENUE");
  });

  it("rejects a blank SKU", () => {
    expect(() => createInventoryReport(
      "R-INV-2",
      " ",
      7
    )).toThrow("INVALID_SKU");
  });
});
~~~

Syntax follows Jest/Vitest. An expanded suite should check **NaN, Infinity, non-integers, values exceeding Number.MAX_SAFE_INTEGER**, empty reportIds, and negative numbers according to confirmed contracts.

### 12.2. Report-Type-Independent CSV Tests

~~~typescript
describe("CSV renderer contract", () => {
  it("preserves columns and row order", () => {
    const table: ReportTable = {
      columns: ["Chỉ số", "Giá trị"],
      rows: [
        ["Doanh thu (VND)", "300000"],
        ["Số đơn", "4"]
      ]
    };

    expect(renderCsv(table)).toBe(
      "Chỉ số,Giá trị\r\n" +
      "Doanh thu (VND),300000\r\n" +
      "Số đơn,4"
    );
  });

  it("escapes delimiter, quotes and newlines", () => {
    const table: ReportTable = {
      columns: ["Field", "Value"],
      rows: [
        ["SKU", 'SKU,"42"'],
        ["Note", "Dòng 1\nDòng 2"]
      ]
    };

    expect(renderCsv(table)).toBe(
      "Field,Value\r\n" +
      'SKU,"SKU,""42"""\r\n' +
      'Note,"Dòng 1\nDòng 2"'
    );
  });
});
~~~

**The renderer needs no knowledge of SalesReport or InventoryReport.** When a new kind is added, CSV tests still pass if the table contract is unchanged. This is evidence of a **separated axis of variation**.

### 12.3. Full Function-Level Pipeline Test

~~~typescript
it("exports both report kinds through one renderer", () => {
  const sales = createSalesReport("S-1", 300_000, 4);
  const inventory = createInventoryReport(
    "I-1",
    "SKU-1",
    7
  );

  expect(exportReport(sales)).toContain(
    "Doanh thu (VND),300000"
  );

  expect(exportReport(inventory)).toContain(
    "Tồn kho,7"
  );
});
~~~

This is a pipeline **smoke test**. It does not replace exact-output, escaping, or error-state tests. Likewise, testing "the factory returns the right class" does not verify the report is rendered per its obligation.

## 13. Before–After Tests and Intentional Behavioral Changes

For behavior-preserving refactorings, we compare **valid cases supported by both systems**.

For example:

~~~typescript
it("preserves known sales output", () => {
  const legacy = new SalesReport(
    "S-1",
    300_000,
    4
  );

  const modern = createSalesReport(
    "S-1",
    300_000,
    4
  );

  expect(exportReport(modern)).toBe(
    exportReportBefore(legacy)
  );
});
~~~

This test is meaningful for inputs without special CSV characters. It does not prove equivalence for every input.

### 13.1. Do Not Hide Legacy Bugs Under Generic "Refactoring"

In the old version, an SKU containing commas or quotes could produce broken CSV. The new renderer escapes properly. That is likely a **bug fix**. Comparing byte-for-byte across all before–after outputs would fail on special cases.

Separate:

- **Structural refactoring:** preserves output for inputs within the already-correct contract.
- **CSV bug fix:** add special-character tests and the new expected output.
- **Policy change:** if adding spreadsheet formula-injection escaping, document the impact on data.
- **Validation timing change:** if factories reject invalid data at creation instead of export, align on the contract.

Bundling all of these into one commit without notes can mask breaking changes.

### 13.2. Should Legacy Formatter Tests Be Kept?

During migration, characterization tests for legacy formatters help cross-check. After callers have migrated, keep only tests still protecting **public contracts** or critical behavior; there is no need to maintain dozens of tests merely checking that a wrapper calls the same helper.

## 14. Testing Registries When Correspondence Is a Real Contract

When choosing a plugin architecture, runtime pairing errors are the responsibility of the registry and plugin contract.

~~~typescript
describe("ReportPluginRegistry", () => {
  const samplePlugin: ReportPlugin = {
    kind: "SALES",
    projectFromUnknown: raw => {
      if (typeof raw !== "object" || raw === null) {
        throw new Error("INVALID_PLUGIN_INPUT");
      }

      return {
        columns: ["Key", "Value"],
        rows: [["Kind", "SALES"]]
      };
    }
  };

  it("rejects duplicate kinds", () => {
    const registry = new ReportPluginRegistry();

    registry.register(samplePlugin);

    expect(() => registry.register(samplePlugin))
      .toThrow("DUPLICATE_REPORT_PLUGIN");
  });

  it("rejects an unknown kind", () => {
    const registry = new ReportPluginRegistry();

    expect(() => registry.project("UNKNOWN", {}))
      .toThrow("UNKNOWN_REPORT_PLUGIN");
  });

  it("uses the registered handler", () => {
    const registry = new ReportPluginRegistry();
    registry.register(samplePlugin);

    expect(registry.project("SALES", {})).toEqual({
      columns: ["Key", "Value"],
      rows: [["Kind", "SALES"]]
    });
  });
});
~~~

**Note on the example:** `samplePlugin` only illustrates checking object type; it **does not fully validate the SALES report schema**. A production plugin must check every required field before building the projection. Do not use this minimal test to claim plugin data is safe.

### 14.1. Contract Tests for Every Plugin

A plugin platform can supply a shared test suite:

- **kind** is valid and unique.
- Schema-compliant data is accepted.
- Schema-violating data is rejected with a meaningful error.
- Projection satisfies the shared contract or committed dedicated schema.
- No sensitive data is written into errors/logs.
- Does not falsely report success on I/O errors.
- Versioning/migration exists if the plugin is externally used.

If a registry exists with matching keys yet handlers skip validation and return bad data, the correspondence is merely a **configuration convention**, not a safe contract.

## 15. Finding Responsibility-Splitting Dependencies in a Real Codebase

A good review goes beyond UML diagrams. You can use the following evidence sources within the code you are authorized to inspect.

### 15.1. Change History

Look for commits adding **SalesReport** along with **SalesFormatter**, **SalesValidator**, and factory cases. Read the **diff content**, not just the count of changed files.

For example:

- If every escaping fix copies the same diff into four formatters, that signals **a shared policy is scattered**.
- If every tax-reporting edit touches only `FinancePolicy` without touching Sales/Inventory, the hierarchy may be **isolating valid differences**.
- If adding a kind always touches two factories solely to add an **instanceof** line, that is a structural effect.
- If adding a plugin requires a dedicated schema parser and compatibility tests, co-change may be a contractual obligation.

Do not read repositories outside your assigned scope. These questions describe a methodology for learners conducting code reviews on authorized projects.

### 15.2. Instantiation Sites and Type Casts

Observe:

- Must `new XxxFormatter` always be created alongside `XxxReport`?
- Do factories pick classes by naming conventions or a validated registry?
- Are there paths creating mismatched reports and handlers?
- Are **as**, **any**, or **instanceof** used to patch mismatched types?
- Can one subtype be processed by multiple valid handlers?

These questions help separate **meaningful pairs** from **pairing unexpressed in contracts**.

### 15.3. Lifecycle and Owners

If `ReportType` is a domain entity while `Formatter` is owned by the UI team, the two systems have **different reasons to change**. Forcing a new formatter class every time the domain adds a subtype can be cross-layer coupling.

If two modules are plugins released on the same version, one-to-one can be a **release interface**. Confirm scope, consumers, and support obligations.

### 15.4. Try Two Hypothetical Changes

Predict which files must be edited if:

1. Only **CSV quoting is fixed** while report data stays unchanged.
2. Only **FINANCE kind is added** while CSV format stays unchanged.

If both scenarios force edits across the entire Formatter hierarchy, that signals the split does not reflect the **axes of variation**.

## 16. Metrics Inform Evaluation, Not Replace Diagnosis

| Metric | How to read it | Limitation |
| --- | --- | --- |
| Number of paired hierarchies | Suggests parallel structure. | Does not prove pairs are meaningless. |
| Classes created when adding a kind | Measures extension cost. | A new feature may legitimately need multiple capabilities. |
| Factories requiring updates | Suggests scattered classification. | A shared registry also needs registration on extension. |
| Report–handler mismatch bugs | Shows runtime mispairing risk. | Does not immediately dictate union vs. plugin. |
| Places sharing the same CSV logic | Suggests Duplicate Code. | Formatting policies may differ by contract. |
| Simultaneous churn across classes | May indicate Shotgun Surgery. | A real business release requires multiple edits. |
| Difficulty writing contract tests | Class may lack distinct responsibility. | Reused tests are good, not always a smell. |
| Logic volume inside each handler | One-line handlers may be redundant. | A one-line wrapper may still guard a public API. |
| Cross-imports between domain/presentation | Detects wrong-layer coupling. | Intentional dependencies can still be acceptable. |

Do not set a rule like "if n classes across two trees, refactor." Use metrics to **formulate hypotheses**, then verify with contracts, tests, and reasons to change.

## 17. When Should Parallel Hierarchies Be Kept?

There are situations where you should **keep as is or make only light adjustments**:

1. Each kind has a **distinct legal schema** that cannot be reduced to a shared representation.
2. Handlers have **sufficiently different behaviors**, are developed independently, and have clear tests and owners.
3. Kind–handler correspondence is a published plugin **extension contract**.
4. Public/SDK contracts have many consumers that cannot migrate immediately while refactoring benefits are insufficient.
5. New kinds are rarely added, existing classes are easy to follow, no pairing bugs exist, and maintenance costs are low.
6. The proposed shared mechanism would create **a more complex abstraction**, with more casts/runtime checks than the existing design.

Not every place where classes can be reduced should be reduced. **The change cost of the new design** must also be weighed.

### 17.1. Do Not Confuse Current Stability with Absolute Safety

Zero recorded mismatch bugs does not prove a design is risk-free. If a report kind is rarely generated, the path may never have been exercised. Check relevant tests and runtime configuration before concluding.

### 17.2. Do Not Keep Them Because "There Will Be Many Plugins Someday" Without Evidence

Conversely, creating dozens of abstract handlers with registries and lifecycles just in case of future extensions can become **Speculative Generality**. Match abstraction depth to current or committed needs.

## 18. Responsibility Boundaries Matter More Than Diagram Shape

A practical test is identifying **why each class changes**:

| Component | Legitimate reason to change |
| --- | --- |
| **SalesReportData/Factory** | Changes to SALES invariants and data structure. |
| **InventoryReportData/Factory** | Changes to INVENTORY invariants and data structure. |
| **ReportTable projection** | Changes to how metrics are expressed as rows/columns. |
| **CSV Renderer** | Changes to CSV standards, quoting, charset, or output format. |
| **JSON Renderer** | Changes to the committed JSON schema. |
| **Storage Adapter** | Changes to file storage, timeouts, permissions, and retries. |
| **Plugin Registry** | Changes to handler registration/matching mechanism per contract. |
| **Publish Policy** | Changes to permission conditions, reporting periods, or publishing duties. |

**Clear reasons to change** distinguish two classes created together for a new feature from two classes coupled by poor splitting.

### 18.1. Avoid Moving Everything into ReportBase

If `ReportBase` imports **CSV library, HttpClient, UserSession, Repository** just so subclasses can share them, the system may shrink hierarchies while creating **Large Class**, **Feature Envy**, or **Misplaced Behavior**.

### 18.2. Avoid Wrapping Everything in One Manager

A **ReportManager** with methods **createSales, createInventory, formatCsv, formatJson, save, publish, authorize, audit** can make responsibilities harder to locate. Separating by **boundary** does not mean needing a class for every method.

### 18.3. Avoid Over-Splitting

An `IRowValueStringifier` interface, three factories for one `String(value)` call, and layers of forwarding can be **Middle Man/Premature Generalization**. If a pure function suffices to express the contract, use it.
## 19. Safe Refactoring Roadmap

### Step 1 — Map Hierarchies and Pairing Points

List **Report**, **Formatter**, **Validator**, **Exporter**, factories, and registries. For each class, identify **consumers** and observable responsibilities.

Do not automatically flag every shared suffix as a problem; ask of each class **what contract it protects**.

### Step 2 — Separate Reasons to Change

Build a matrix for typical scenarios:

- Adding a report kind using the same CSV.
- Adding a new format for existing reports.
- Editing validation because a business rule changed.
- Fixing a CSV quoting bug.
- Changing a partner schema or plugin version.

Mark components edited **for business reasons** versus components dragged along **due to structure**.

### Step 3 — Write Output and Contract Tests Before Changing

Protect per-kind data, columns/rows, escaping, invalid-input errors, pairing errors, permission checks, and I/O paths. Use characterization tests if the legacy system lacks documentation, distinguishing legacy bugs from accepted contracts.

### Step 4 — Extract Shared Algorithms to the Right Owner

For example: **escapeCsvCell/renderCsv** belongs in the export renderer. Neither let every `FormatterSubclass` implement the same formula nor move the renderer into `ReportBase` when CSV is a presentation responsibility.

### Step 5 — Move Validation to the Right Place

If a condition is an invariant for **a record to exist**, use a factory/constructor or domain parser. If it is **publish eligibility**, put it in a policy. If it is an **external JSON schema**, keep it in an adapter.

Do not move validation mechanically in ways that break the draft/report lifecycle.

### Step 6 — Choose the Type and Extension Model

- **Fixed set of kinds in the codebase**: consider a union and exhaustive switch.
- **Many independent runtime plugins**: consider a contract-backed registry.
- **Subtypes sharing a real behavioral contract** and common template: inheritance may still be right.
- **Independent kind/format/storage axes**: composition and separate renderers by responsibility.
- **Algorithms that genuinely differ greatly per kind**: dedicated Strategies/handlers can add value.

### Step 7 — Migrate Callers in Small Steps

You can add the new projection and migrate one report kind first, compare outputs, and then migrate the remaining kinds. During compatibility windows, keep adapters for legacy public APIs if needed.

Do not delete old classes before verifying all consumers, dependency injection, and external plugins.

### Step 8 — Evaluate the Dependency Graph Afterward

Check whether the domain now imports formatting/HTTP/database libraries, whether new dependency cycles appeared, whether a Manager class swallowed all policies, and whether forwarding-only wrappers were added.

### Step 9 — Test Integration and Legacy Data

Old report records may be serialized with **class names, type discriminators, or schema versions**. Appropriate parsers/migrations are needed. Verify file export, download, permissions, write errors, and idempotency at real boundaries.

### Step 10 — Re-Measure Two Change Scenarios

Simulate:

- **Adding FINANCE:** must you write a new CSV serializer? If not, that is the desired reduction in coupling.
- **Fixing CSV escaping:** must you edit SALES/INVENTORY factories/validators? If not, shared responsibilities are properly consolidated.

Do not declare completion merely because class count dropped. Success means **cleaner dependency mechanics, protected behavior, and predictable change costs**.

## 20. Compatibility and Migration Risks

### 20.1. Public APIs and External Plugins

If an SDK publishes **abstract ReportBase**, **ReportFormatter**, or **ReportValidator**, deleting them can break external consumer compilation. Zero internal codebase references do not prove there are no external plugins or scripts.

You may need to:

- Keep old interfaces as time-bound **compatibility adapters**.
- Publish a new API or major version.
- Migrate plugins on an agreed schedule.
- Run contract tests for still-supported consumers.
- Document deprecation timelines and support scope.

### 20.2. Serialization and Schemas

If stored data contains class names or type discriminators, migrating to the `ReportData` union needs **mappers** and **runtime validation**, not merely changing a type alias.

A record from an older system may lack a new field or use different units. Do not invent business-meaningless default values just to make the parser "run."

### 20.3. Validation Timing

The old code might allow creating a `Report` object with invalid fields and reject only on export. The new code rejects immediately in the factory. That is a **change in error timing**, sometimes breaking if users need to save drafts.

Confirm: may incomplete reports exist in the domain? If so, represent **DraftReport** separately from **ReadyReport** instead of treating all draft data as invalid.

### 20.4. Side Effects and Concurrency

Data-type refactoring does not automatically handle:

- Two concurrent requests creating the same report.
- An export being sent twice due to retries.
- A file written successfully while DB status update fails.
- A plugin failing midway through data transfer.
- An unauthorized user calling the storage adapter directly.

Those issues belong to transaction/idempotency/authorization and integration boundaries. When doing structural refactoring, protect current behavior and treat consistency improvements as **separate changes** when needed.

### 20.5. Changing CSV Formatting Is a Contract Change

The old version in the example did not escape SKUs. The new one escapes properly. Even though fixing a bug is positive, do not claim before–after outputs match **byte-for-byte**. For data containing special characters, the new output differs.

Refactoring notes should record two separate items: **reorganizing responsibilities** and **fixing CSV compliance**, with separate expected tests for each.

## 21. Common Mistakes

### 21.1. Concluding "One-to-One Equals Wrong"

**Command/CommandHandler** or **Message/MessageSerializer** pairs can be real extension contracts. Similar names alone do not prove structural coupling.

### 21.2. Moving Everything into the Base Class

Putting validation, pricing, CSV, JSON, HTTP, and persistence into `ReportBase` can create **Large Class** and **Misplaced Behavior**. Avoid solving one smell by gathering responsibilities in the wrong place.

### 21.3. Replacing Every Hierarchy with One Giant Switch

A simple switch may fit two fixed kinds, yet when the system has runtime plugins, forcing core edits for every new kind can break extension contracts. Choose based on real independent evolution needs.

### 21.4. Handlers Only Forward Yet Are Kept for "Following the Pattern"

If every `XxxReportHandler` merely calls `commonRenderer` with the same parameters, having no separate policy or public contract, it may be a **Middle Man**. Do not keep a class just to make a diagram look symmetrical.

### 21.5. Merging Syntactically Similar Code with Different Semantics

Two policies sharing a formula today may not share an owner. An audit-standard report and a marketing report may need to change independently. Merging by textual similarity can increase coupling.

### 21.6. Building a Registry Without Checks

If two plugins use the same `kind` and the later one silently overwrites the earlier one, correspondence becomes a hard-to-spot config dependency. Test duplicate keys, missing handlers, malformed schemas, and versions.

### 21.7. Confusing Valid Data with Permission to Publish

A factory only checks that revenue is non-negative; it does not ensure the user is authorized to export, the report is approved, or the period is closed. Place eligibility policies at the proper boundary.

### 21.8. Using Type Assertions to Bypass Validation

~~~typescript
// Performs no runtime validation:
const unsafeReport = raw as SalesReportData;
~~~

If `raw` comes from unverified JSON, **as** will not stop revenue from being a string or `orderCount` from being `null`. Parsers/validators are required at the boundary.

### 21.9. Forcing Every Data Type Through a Two-Column ReportTable

A report needing digital signatures or nested schemas may not fit a two-column table without losing meaning. A **meaningful** dedicated handler can be better than a forced shared abstraction.

### 21.10. Judging by Class Count or Unmeasured Performance

Removing 20 classes does not prove latency improved. The main costs are usually sprawling edits, mispairings, and hard testing. If performance optimization is required, benchmark realistic workloads.

## 22. Case Study Exercises

### Exercise A — Formatter and Validator with Matching Suffixes

The system has **SalesReport/SalesFormatter/SalesValidator** and **InventoryReport/InventoryFormatter/InventoryValidator**. Validators only check non-negative integers; Formatters copy the same CSV escaping.

**Analysis direction:** Strong evidence of correspondence from class splitting. Consider moving invariants to domain/factories and using per-kind projection + shared CSV renderer. Test SALES/INVENTORY outputs and escaping separately.

### Exercise B — A Plugin with Its Own Schema

A partner publishes **PartnerReport** with its own JSON schema, and **PartnerReportHandler** parses data and returns checked output. The registry prevents missing/duplicate handlers.

**Analysis direction:** The kind–handler pair may be a **meaningful plugin contract**. Do not delete just for similar names; inspect whether code has distinct logic and whether the extension point has real consumers.

### Exercise C — Fixing a CSV Bug Across Eight Classes

Data containing quotes breaks CSV. The team copies the same patch into eight `XxxCsvFormatter` classes.

**Analysis direction:** Signal that a shared formatting algorithm is scattered. A shared CSV renderer with contract tests will cut synchronized edits. Do not merge genuinely different content projections.

### Exercise D — Mandatory Tax Reporting Standard

FINANCE must generate digitally signed XML per audit rules and cannot become CSV. A reviewer wants to force it through a two-column `ReportTable`.

**Analysis direction:** A dedicated handler/exporter can be completely justified. Verify schema, permissions, signatures, and tests. Do not delete obligations just for a uniform abstraction.

### Exercise E — Adding One Kind, Forgetting Two Factories

A developer adds `FinanceReport` and `FinanceFormatter` yet forgets `validatorFor`. Formatter tests pass; production throws `UNKNOWN_REPORT_KIND`.

**Analysis direction:** Factory coordination risk exists. For fixed kinds, an exhaustive union can catch missing branches. For dynamic plugins, registration contracts must check missing/duplicate handlers at startup or use time.

### Exercise F — Visitor and Many Operations

There are three fixed Report kinds yet 20 new operations added monthly. The team wants to replace everything with switches scattered across use cases.

**Analysis direction:** Visitor or operation-centered designs can help because the kind set is stable. Do not call every visitor hierarchy a smell merely because adding a kind updates multiple places.

### Exercise G — Visitor When New Kinds Arrive Weekly

There are ten visitors and the system adds report kinds weekly; every time, all ten visitors must be edited, even ones needing no differences.

**Analysis direction:** Sign of change cost along the extension axis. Review registries/plugins, shared projections, and separating operations that truly need per-kind support.

### Exercise H — Two Axes: Data and Format

There are four report kinds and three formats. The team builds 12 exporters with nearly identical serialization algorithms.

**Analysis direction:** Evaluate whether kind and format axes are independent. If so, use projection + renderer to avoid the cross-product. Forbidden combinations should be expressed via a policy/capability matrix.

### Exercise I — One-to-One Classes Existing Solely to Forward

Each `XxxHandler` has one method calling `GenericHandler.handle(report)`, changing no data and having no public contract or policy.

**Analysis direction:** Possibly Middle Man; remove wrappers after verifying callers, DI, and boundaries. Do not create a new delegation chain just for the sake of composition.

### Exercise J — Validation Timing Altered

The system allowed saving `DraftSalesReport` without revenue. Refactoring forces `createSalesReport` to require revenue, breaking the draft-editing screen.

**Analysis direction:** Business lifecycle was changed. Distinguish Draft and Ready or preserve publish validation. Splitting hierarchies must not silently change draft-saving conditions.

### Exercise K — CSV Escaped Properly in Code Yet Dangerous in Spreadsheets

A user-entered field starting with **=** is escaped per CSV standard; spreadsheet software may still evaluate it as a formula.

**Analysis direction:** Structural CSV escaping differs from preventing formula injection. Add neutralization policies per consumer/threat model and test them; do not invent comma-escaping tweaks as a security fix.

### Exercise L — External Plugins Not Migrated Yet

The team deletes `ReportBase`/`ReportFormatter` when moving to a union; internal builds pass, yet partner-published plugins fail to compile.

**Analysis direction:** This is a compatibility issue. Contract versioning, adapters/deprecation, and staged migration plans are needed—not just checking internal references.

### Exercise M — Similar Names, Two Valid Responsibilities

**SalesReportValidator** checks sales-metric rules, while **SalesExportSchemaValidator** validates files against an international partner's standard.

**Analysis direction:** Two checkpoints with different owners may be needed. Do not merge simply because both contain Sales/Validator; test each contract and data boundary.

### Exercise N — Putting Everything into One ExportManager

After deleting Formatters, the team moves validation, projection, CSV, JSON, storage, authorization, and retries into a thousand-line `ExportManager`.

**Analysis direction:** Traded Parallel Hierarchies for Large Class. Separate by reason to change and boundary, using pure functions or proper policies instead of one shared manager.

### Exercise O — Legitimate Multi-File Change

A new compliance report needs an entity, custom schema, permissions, signature, and new retention period. The team edits five modules with separate tests.

**Analysis direction:** Do not automatically label this Shotgun Surgery. A new feature can carry **multiple real obligations**. Check that each edit sits in the right owner, avoiding edits made solely for formal pairing.

## 23. Code Review Checklist

When encountering hierarchies with matching branches, check:

- **Correspondence:** which classes/registries must appear together when adding a kind?
- **Obligations:** does each branch have verified distinct behavior and consumers?
- **Axes of change:** are data kind, validation, presentation, format, plugins, and storage independent?
- **Co-change:** do simultaneous edits share a business cause or merely stem from factories?
- **Pairing:** are there runtime mismatches, missing/duplicate registries, or unsafe casts?
- **Contracts:** does a plugin handler have its own schema/version/tests, or is it just a forwarding class?
- **Shared algorithms:** which CSV escaping and validation rules genuinely share semantics?
- **Boundaries:** does the domain know about locale, CSV, HTTP, repositories, or external SDKs?
- **Options:** which extension axis fits union/switch, projection, composition, Strategy, Visitor, or registry?
- **Compatibility:** do public APIs, plugins, DI, serialized data, and schemas need migration?
- **Tests:** are independent expected values, bad inputs, special data, missing handlers, and side effects protected?
- **Outcome:** does adding a kind or fixing a format still force updating unrelated components?

A well-grounded pull request comment might read:

> **Signal:** every Report subtype drags along a suffix-matched Formatter/Validator; two factories pair via instanceof.  
> **Evidence:** Formatters duplicate the same CSV algorithm; Validators mainly enforce data invariants. Fixing CSV quoting requires editing multiple classes.  
> **Hypothesis:** part of the correspondence comes from responsibility splitting rather than per-kind contracts.  
> **Proposal:** validation/factories at the data owner; per-kind data projection; one tested CSV renderer; keep specialized handlers for genuinely different schemas or public plugins.  
> **Verification:** compare valid SALES/INVENTORY outputs, test bad inputs, commas/quotes/newlines, check registry if kept; verify legacy API consumers.  
> **Criteria:** CSV fixes affect only the renderer, adding a new report adds only genuinely needed obligations, and formal factory mismatches are gone.

## Conclusion

**Parallel Inheritance Hierarchies** are suspicious when hierarchies **must grow in parallel** because of class/factory splitting, causing a small change to pull in many subclasses, duplicated algorithms, and mismatch risks. However, **one-to-one correspondence is not inherently wrong**: report–handler pairs for plugins with distinct schemas, consumers, and contracts can be the right design.

To tell them apart, identify **axes of variation**, each pair's obligations, sources of co-change, and responsibility boundaries. When report content and file format are independent, **named projection + shared renderer** can reduce coupling. When real runtime extensibility is needed, a contract-backed registry or Strategy can fit. For stable kind sets, unions and exhaustive switches can be simpler.

**The goal of refactoring is not to make every same-suffix class pair vanish, but to keep meaningful correspondences, eliminate coupling caused by how responsibilities were split, and ensure every change is verified at the right owner.**
