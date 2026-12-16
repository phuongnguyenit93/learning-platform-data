# Comparing Centralized Conditionals vs. Switching to Polymorphism

A reporting export module supports CSV, JSON, and XML. When adding a format, developers have to hunt for `switch` statements in multiple places: picking the serializer, setting the content type, building the filename, and writing audit entries. One proposal is to consolidate all branches into a single `switch`. Another proposal is to create an `Exporter` interface with one implementation per format. Someone even suggests using inheritance with a base class and multiple subclasses.

Neither choice is automatically right just because it carries the name of a design technique. **Centralized conditionals** can be very clear when the set of variants is small and stable. **Polymorphism** can fit when each variant has distinct behavior, is extended independently, or needs separate dependencies. Switching to polymorphism too early can add classes, interfaces, and indirection without lowering the cost of change.

This lesson belongs to the **Scenarios and Practice** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. The module helps identify code smells such as Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery to uncover risks around responsibilities and maintainability; verify with context, tests, and metrics; and choose appropriate refactorings instead of mechanical edits. When encountering type-based conditionals, verify whether it is a sound centralized decision or a sign that behaviors of multiple types are mixed together in one place.

Core focus of this lesson:

> **Not every `if` or `switch` statement is a code smell. Keep centralized conditionals when the variant set is closed, small, and changes together; consider polymorphism when variants have distinct behaviors, evolve independently, or require different dependencies. Base the decision on how the system changes, not on a preference for patterns.**

We will use a document export example to compare both designs, weigh trade-offs in clarity, extensibility, testing, dependencies, and operations, and walk through a safe migration workflow.

## 1. What Problems Do Centralized Conditionals and Polymorphism Solve?

When behavior depends on a type, state, or variant, code needs a mechanism to select how to handle it.

Examples:

- Exporting reports in CSV, JSON, or XML;
- Calculating shipping fees by delivery method;
- Processing payments by provider;
- Determining permissions by account tier;
- Applying policies by customer segment;
- Transitioning states in a state machine.

Two common approaches exist:

1. **Centralized conditional:** one function/module checks a discriminator and selects behavior via `if`, `switch`, or a function map.
2. **Polymorphism:** callers invoke a shared contract; the appropriate implementation handles specific behavior.

### 1.1. What Is a Centralized Conditional?

A function receives a variant kind and uses a conditional to choose behavior:

~~~ts
type ExportFormat = "csv" | "json" | "xml";

function exportDocument(
  format: ExportFormat,
  rows: readonly ExportRow[]
): string {
  switch (format) {
    case "csv":
      return exportCsv(rows);
    case "json":
      return exportJson(rows);
    case "xml":
      return exportXml(rows);
  }
}
~~~

All format-selection decisions sit in one place. Readers can inspect all supported variants inside a single function.

### 1.2. What Is Polymorphism?

Callers depend on a shared contract. Each implementation provides its own behavior:

~~~ts
interface DocumentExporter {
  export(rows: readonly ExportRow[]): string;
}
~~~

One implementation can be a CSV exporter, another a JSON exporter. Callers do not need to know specific algorithms:

~~~ts
function createExport(
  exporter: DocumentExporter,
  rows: readonly ExportRow[]
): string {
  return exporter.export(rows);
}
~~~

Polymorphism here can be implemented with interfaces and composition. Class inheritance is not required.

### 1.3. Do Not Confuse Polymorphism with Creating Many Classes

Polymorphism means multiple implementations can be used through a shared contract. In TypeScript, object literals can also satisfy an interface:

~~~ts
const csvExporter: DocumentExporter = {
  export: exportCsv,
};
~~~

If a small object or function suffices, do not create a class solely to match a pattern's name.

## 2. Example: Document Export System

Suppose an application has these requirements:

- Export report data to CSV, JSON, and XML;
- The same dataset can be exported across formats;
- Format selection is part of the request;
- The current set of formats is controlled within a single codebase;
- All formats run inside the same process;
- No runtime-installed third-party customer plugins are required.

Shared data types:

~~~ts
export type ExportRow = Readonly<{
  orderId: string;
  customerName: string;
  totalVnd: number;
}>;

export type ExportRequest = Readonly<{
  format: "csv" | "json" | "xml";
  rows: readonly ExportRow[];
}>;
~~~

We need to choose how to represent these three serializers. The question is not "is polymorphism better than `switch`?", but **is the variant set closed or open, do behaviors differ significantly, and who owns adding new variants?**

## 3. Option A: Keeping Centralized Conditionals

A direct implementation:

~~~ts
// export-document.ts
import {
  type ExportRequest,
  type ExportRow,
} from "./export-types";

function escapeCsv(value: string): string {
  return '"' + value.replaceAll('"', '""') + '"';
}

function exportCsv(rows: readonly ExportRow[]): string {
  const header = "orderId,customerName,totalVnd";
  const lines = rows.map((row) => [
    escapeCsv(row.orderId),
    escapeCsv(row.customerName),
    String(row.totalVnd),
  ].join(","));

  return [header, ...lines].join("\n");
}

function exportJson(rows: readonly ExportRow[]): string {
  return JSON.stringify(rows);
}

function escapeXml(value: string): string {
  return value
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&apos;");
}

function exportXml(rows: readonly ExportRow[]): string {
  const items = rows.map((row) =>
    "<order>" +
      "<id>" + escapeXml(row.orderId) + "</id>" +
      "<customer>" + escapeXml(row.customerName) + "</customer>" +
      "<totalVnd>" + row.totalVnd + "</totalVnd>" +
    "</order>"
  );

  return "<orders>" + items.join("") + "</orders>";
}

function assertNever(value: never): never {
  throw new Error("Unsupported variant: " + String(value));
}

export function exportDocument(request: ExportRequest): string {
  switch (request.format) {
    case "csv":
      return exportCsv(request.rows);
    case "json":
      return exportJson(request.rows);
    case "xml":
      return exportXml(request.rows);
  }
  return assertNever(request.format);
}
~~~

This example illustrates structure, not production-grade serializers. Production CSV/XML must handle encoding, schemas, namespaces, invalid characters, nulls, and data limits per contract.

### 3.1. Advantages of Centralized Conditionals

- **Easy visibility of variants:** reading one `switch` immediately reveals all supported formats.
- **Explicit control flow:** serializer selection occurs at one point.
- **Fewer concepts:** no interfaces, factories, or registries needed for a few functions.
- **Compiler-assisted exhaustiveness:** union types and exhaustive checks catch newly added unhandled formats.
- **Easy debugging:** breakpoints sit at a single dispatch point.
- **Fits closed variant sets:** the application controls all formats.

### 3.2. Disadvantages of Centralized Conditionals

- Adding a new format requires modifying the dispatch function;
- If the same format is checked across multiple methods, logic can scatter;
- One bloated branch can become a Long Method;
- Multiple distinct behaviors can get lumped into one module;
- If branches need distinct dependencies, the function may take too many dependencies;
- Independent teams may frequently edit the same file.

### 3.3. A `switch` Can Express a Domain Model Well

For small, closed variant sets, a `switch` over a discriminated union often makes domain rules easier to read than a class hierarchy. For instance, an order status with three values and transitions described in one central function can be easier to verify than multiple subclasses.

Do not convert to polymorphism merely to avoid seeing the `switch` keyword.

## 4. Checking Exhaustiveness of Conditionals

A `switch` over a union type can use a helper to guard against unhandled branches:

~~~ts
function assertNever(value: never): never {
  throw new Error("Unsupported variant: " + String(value));
}

export function exportDocument(request: ExportRequest): string {
  switch (request.format) {
    case "csv":
      return exportCsv(request.rows);
    case "json":
      return exportJson(request.rows);
    case "xml":
      return exportXml(request.rows);
    default:
      return assertNever(request.format);
  }
}
~~~

If a new format is added to the union and forgotten in the `switch`, TypeScript reports a compile error at `assertNever` when type checking is properly configured.

### 4.1. Why Does Exhaustiveness Matter?

Without exhaustiveness checks, code can:

- Return `undefined`;
- Fall into an ambiguous `default` branch;
- Pick the wrong serializer;
- Silently ignore a new type;
- Surface bugs only when consumers execute at runtime.

For domains with closed state sets, exhaustiveness is a valuable safeguard.

### 4.2. Unknown Values from Outside

TypeScript unions only guard type-checked code. Data from HTTP, queues, or files is runtime data and may contain unexpected values.

Parse at the boundary:

~~~ts
function parseExportFormat(value: unknown): ExportFormat {
  if (value === "csv" || value === "json" || value === "xml") {
    return value;
  }
  throw new Error("Unsupported export format");
}
~~~

Never blindly cast with a type assertion. Casting only silences the compiler; it does not validate data.

## 5. Option B: Moving Behavior to Polymorphism

If each format has distinct behavior and the set of formats is likely to grow, define a contract:

~~~ts
// document-exporter.ts
import { type ExportRow } from "./export-types";

export interface DocumentExporter {
  readonly format: string;
  export(rows: readonly ExportRow[]): string;
}
~~~

Each implementation owns its own serialization:

~~~ts
// csv-exporter.ts
import {
  type DocumentExporter,
} from "./document-exporter";
import { type ExportRow } from "./export-types";

function escapeCsv(value: string): string {
  return '"' + value.replaceAll('"', '""') + '"';
}

export class CsvExporter implements DocumentExporter {
  readonly format = "csv";

  export(rows: readonly ExportRow[]): string {
    const header = "orderId,customerName,totalVnd";
    const lines = rows.map((row) => [
      escapeCsv(row.orderId),
      escapeCsv(row.customerName),
      String(row.totalVnd),
    ].join(","));

    return [header, ...lines].join("\n");
  }
}
~~~

~~~ts
// json-exporter.ts
import {
  type DocumentExporter,
} from "./document-exporter";
import { type ExportRow } from "./export-types";

export class JsonExporter implements DocumentExporter {
  readonly format = "json";

  export(rows: readonly ExportRow[]): string {
    return JSON.stringify(rows);
  }
}
~~~

~~~ts
// xml-exporter.ts
import {
  type DocumentExporter,
} from "./document-exporter";
import { type ExportRow } from "./export-types";

function escapeXml(value: string): string {
  return value
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&apos;");
}

export class XmlExporter implements DocumentExporter {
  readonly format = "xml";

  export(rows: readonly ExportRow[]): string {
    const items = rows.map((row) =>
      "<order>" +
        "<id>" + escapeXml(row.orderId) + "</id>" +
        "<customer>" + escapeXml(row.customerName) + "</customer>" +
        "<totalVnd>" + row.totalVnd + "</totalVnd>" +
      "</order>"
    );

    return "<orders>" + items.join("") + "</orders>";
  }
}
~~~

Callers work through the shared contract:

~~~ts
export function createExport(
  exporter: DocumentExporter,
  rows: readonly ExportRow[]
): string {
  return exporter.export(rows);
}
~~~

Callers do not need to know whether the exporter is CSV, JSON, or XML. Behavior is distributed across implementations.

### 5.1. Dispatch Still Needs Somewhere to Select an Implementation

Polymorphism does not decide by itself which implementation runs. You still need a composition root, registry, factory, or dependency injection to pick the exporter.

For a closed set of formats in TypeScript, a strongly typed registry works cleanly:

~~~ts
type ExportFormat = "csv" | "json" | "xml";

const exporters: Record<ExportFormat, DocumentExporter> = {
  csv: new CsvExporter(),
  json: new JsonExporter(),
  xml: new XmlExporter(),
};

export function exportDocument(request: ExportRequest): string {
  return exporters[request.format].export(request.rows);
}
~~~

The registry clarifies the mapping between formats and implementations. Adding a format still updates the type and registry, yet the dispatcher no longer edits a `switch` containing algorithms.

### 5.2. Dynamic Registry for Plugins

If the application genuinely allows plugins to register exporters at startup:

~~~ts
class ExporterRegistry {
  private readonly exporters = new Map<string, DocumentExporter>();

  register(exporter: DocumentExporter): void {
    if (this.exporters.has(exporter.format)) {
      throw new Error("Duplicate exporter: " + exporter.format);
    }
    this.exporters.set(exporter.format, exporter);
  }

  get(format: string): DocumentExporter {
    const exporter = this.exporters.get(format);
    if (!exporter) {
      throw new Error("Unsupported export format: " + format);
    }
    return exporter;
  }
}
~~~

A dynamic registry helps when plugins actually load from external modules or packages. In exchange, missing or duplicate registrations only surface at runtime. Validate the registry on startup and test plugin configurations.

### 5.3. Polymorphism Does Not Require Inheritance

You can use:

- Interface + class;
- Interface + object literal;
- Function type + function map;
- Injected Strategy;
- Plugin implementing a contract;
- Adapter around an external library.

Pick the form with the least ceremony that accurately expresses the contract.

## 6. Comparing Both Designs Using the Same Criteria

| Criterion | Centralized Conditional | Polymorphism |
| --- | --- | --- |
| Small, closed variant set | Often fits very well | Can over-abstract |
| Variants with distinct algorithms | `switch` can grow long | Each implementation isolates its own behavior |
| Adding a variant | Edit central branch | Add implementation and register it |
| Open/plugin variant set | Must update central `switch` | Extensible via registry |
| Visibility of all behaviors | High; branches sit side by side | Must navigate across implementations |
| Compile-time exhaustiveness | Strong with discriminated unions | Strong with typed registry; dynamic registry needs runtime validation |
| Per-variant dependencies | `switch` may need many dependencies | Dependencies can be injected per strategy |
| Testing | Table-driven tests on function | Test each implementation + shared contract |
| Debugging | Easy breakpoint at dispatch | Must trace runtime implementation |
| Concept count | Usually low | Interfaces, implementations, registry/factory |
| Change isolation | May edit central function | Can edit isolated implementation |
| Boilerplate | Low for small branches | Increases if classes are trivial |

Neither column wins universally. Choose based on how the variant set evolves and how much behaviors diverge.

## 7. When to Keep Centralized Conditionals

Keep `switch`/`if` when most of these hold:

- The variant set is small and controlled within the same module;
- Variants change together;
- Behavior per branch is short and readable;
- No significant variant-specific dependencies exist;
- Readers benefit from seeing the full decision in one place;
- Table-driven tests are straightforward;
- There is no need to load external implementations;
- New variants are added infrequently;
- Centralization helps protect global invariants.

### 7.1. Closed-State Example

~~~ts
type OrderStatus =
  | "draft"
  | "submitted"
  | "confirmed"
  | "cancelled";

function canCancel(status: OrderStatus): boolean {
  switch (status) {
    case "draft":
    case "submitted":
      return true;
    case "confirmed":
    case "cancelled":
      return false;
  }
}
~~~

When state transitions form a small set managed by one domain owner, a `switch` can be the clearest way to inspect invariants.

### 7.2. One Central Decision Point Can Reduce Duplication

If four modules all duplicate the same `switch` classifying statuses, the right move may be centralizing that decision function in a shared domain module—not necessarily creating a subclass for each status.

### 7.3. Centralized Conditionals Aid Decision Audits

In domains like access control or payment states, centralizing decision logic helps reviewers inspect all cases at once. Scattering rules across many implementations can make audits harder without transparent contracts and registries.

## 8. When to Move to Polymorphism

Consider polymorphism when evidence shows:

- Each variant has substantially different algorithms or workflows;
- Each variant has its own dependencies;
- Variants are developed or released independently;
- Variants are added frequently and the central `switch` becomes a contention point;
- There is a real plugin/extension point;
- A group of type-based behaviors repeats across multiple methods;
- One class contains multiple branches checking the same discriminator;
- Variants have distinct tests and lifecycles;
- Callers only need a shared contract without knowing implementation details.

### 8.1. Multiple Switches on the Same Discriminator

Example:

~~~ts
function contentType(format: ExportFormat): string {
  switch (format) {
    case "csv": return "text/csv";
    case "json": return "application/json";
    case "xml": return "application/xml";
  }
}

function fileExtension(format: ExportFormat): string {
  switch (format) {
    case "csv": return ".csv";
    case "json": return ".json";
    case "xml": return ".xml";
  }
}

function exportRows(format: ExportFormat, rows: readonly ExportRow[]): string {
  switch (format) {
    case "csv": return exportCsv(rows);
    case "json": return exportJson(rows);
    case "xml": return exportXml(rows);
  }
}
~~~

Adding a format forces edits to multiple switches. This can indicate **Shotgun Surgery**: a single business change ripples across multiple locations. You can group related behavior into an exporter contract:

~~~ts
interface DocumentExporter {
  readonly format: ExportFormat;
  readonly contentType: string;
  readonly fileExtension: string;
  export(rows: readonly ExportRow[]): string;
}
~~~

Each implementation keeps metadata and serialization together. Yet turning three switches into a bloated class with many unrelated methods is not automatically better; verify whether metadata genuinely belongs to the same exporter contract.

### 8.2. Per-Variant Dependencies

For instance, a PDF exporter needs a font registry and template renderer; a CSV exporter only needs the row data. If one dispatch function must accept font registries, template engines, CSV configs, XML schemas, and JSON options, dependencies get tangled.

Polymorphism lets each implementation take only the dependencies it needs:

~~~ts
class PdfExporter implements DocumentExporter {
  readonly format = "pdf";

  constructor(
    private readonly fonts: FontRegistry,
    private readonly renderer: PdfRenderer
  ) {}

  export(rows: readonly ExportRow[]): string {
    return this.renderer.render(
      buildPdfDocument(rows, this.fonts)
    );
  }
}
~~~

This illustrates dependency ownership; real type contracts might return bytes/streams rather than strings. If PDF produces binary output while CSV produces text, the interface should represent an appropriate shared output or split capabilities cleanly.

## 9. Signals That a `switch` Is Becoming a Code Smell

A centralized conditional warrants investigation when:

- The `switch` is very long with deeply nested logic;
- The same discriminator appears across multiple classes/modules;
- Each branch brings separate dependencies and side effects;
- Adding a variant forces edits in multiple places;
- Branches have different lifecycles and owners;
- Different methods repeat the exact same classification;
- A branch is rarely tested due to heavy setup;
- Adding a type touches many files without a clear contract.

### 9.1. Switch Statement Smell Is Not a Hard Rule

A 3-branch `switch` with one line per branch can be great design. A polymorphic hierarchy of 15 empty subclasses and a giant factory can be much harder to maintain.

### 9.2. Repeated Switches on the Same Type Are a Stronger Signal

If adding a variant forces updates to:

- Serializer;
- Content type;
- File extension;
- Permissions;
- Audit label;
- Retry policy;

check whether those behaviors share ownership and can sit behind one contract. If some behaviors are unrelated, do not lump everything together merely because they inspect the same discriminator.

### 9.3. Multi-Attribute Conditionals May Need a Decision Model

Example:

~~~ts
if (customerTier === "gold" &&
    region === "local" &&
    paymentMethod === "bank" &&
    orderType === "subscription") {
  // ...
}
~~~

When combinations multiply, the right tool may be a rule engine, decision table, state model, or policy composition. Creating a subclass per combination causes class explosion.

## 10. Polymorphism Does Not Automatically Simplify Code

Polymorphism carries costs:

- More files, classes, and interfaces;
- Dispatch and registration;
- Dependency injection;
- Harder to view all behavior in one place;
- Runtime misconfiguration risks;
- Contracts must be stable enough;
- Tests must verify each implementation;
- May introduce lifecycle, versioning, and plugin security concerns.

### 10.1. Class Explosion

With 4 formats, 3 locales, and 2 output destinations, creating a class for every combination yields 24 classes:

~~~text
CsvVietnamLocalExporter
CsvVietnamCloudExporter
CsvEnglishLocalExporter
CsvEnglishCloudExporter
...
~~~

Instead of subclassing every combination, consider composition:

- Serializer owns format;
- Translator owns locale;
- Destination owns storage/delivery;
- Orchestrator coordinates them.

Never build combinatorial types when behavior can be composed from independent capabilities.

### 10.2. Inheritance Can Create Tight Coupling

A base class with many hook methods can force subclasses to depend on call order or protected state. Adding a hook can break or require updating many subclasses.

Composition is usually easier to swap:

~~~ts
class ExportWorkflow {
  constructor(
    private readonly exporter: DocumentExporter,
    private readonly destination: ExportDestination
  ) {}

  async execute(rows: readonly ExportRow[]): Promise<void> {
    const content = this.exporter.export(rows);
    await this.destination.write(content);
  }
}
~~~

Exporters and destinations can change independently without creating a hierarchy for each combination.

### 10.3. Do Not Create Single-Implementation Interfaces Just for SOLID

An interface has value when it establishes a needed boundary, enables substitutability, or shields consumers from implementation details. If an interface merely mirrors a single method with no real need for abstraction, calling the function/module directly can be clearer.

### 10.4. Polymorphism and Liskov Substitution

When using subtypes, every implementation must honor the shared contract:

- Preconditions no stronger than callers can satisfy;
- Compatible postconditions;
- Invariants preserved;
- Consistent error semantics;
- No surprising side effects;
- Clear resource/lifecycle management.

If the CSV exporter returns a string while the PDF exporter writes directly to disk, they may not share a sound abstraction. Fix the contract to express the right output capability, or separate workflows.

## 11. Middle Ground: Function Maps or Discriminated Unions

Between a `switch` and a class hierarchy lie lighter options.

### 11.1. Record Mapping to Functions

~~~ts
type ExportFormat = "csv" | "json" | "xml";

type ExporterFunction = (
  rows: readonly ExportRow[]
) => string;

const exportFunctions: Record<ExportFormat, ExporterFunction> = {
  csv: exportCsv,
  json: exportJson,
  xml: exportXml,
};

export function exportDocument(
  format: ExportFormat,
  rows: readonly ExportRow[]
): string {
  return exportFunctions[format](rows);
}
~~~

This dispatches through a function table. It trims `switch` boilerplate while preserving a closed variant set and type exhaustiveness. It can be simpler than Strategy classes when each behavior is just a pure function.

### 11.2. Discriminated Unions with Variant-Specific Data

If each variant carries different data:

~~~ts
type ExportRequest =
  | { format: "csv"; rows: readonly ExportRow[]; delimiter: "," | ";" }
  | { format: "json"; rows: readonly ExportRow[]; pretty: boolean }
  | { format: "xml"; rows: readonly ExportRow[]; rootName: string };
~~~

A `switch` clarifies which inputs each variant requires and leverages compiler narrowing. This is often the best fit when variants are closed data shapes with concise behavior.

### 11.3. Strategy Objects When Behavior Needs State/Dependencies

If a serializer needs its own configuration, cache, template, or client, an object strategy fits better than a function table. Do not choose classes before knowing whether behavior requires state or lifecycle.

## 12. Testing Both Designs

Do not judge `switch` versus polymorphism by structure alone. Verify identical behavior and contracts.

### 12.1. Testing Centralized Conditionals with Table-Driven Tests

~~~ts
import { describe, expect, it } from "vitest";
import { exportDocument } from "./export-document";
import { type ExportRequest } from "./export-types";

const rows = [
  {
    orderId: "ord-1",
    customerName: "An",
    totalVnd: 120_000,
  },
];

describe("exportDocument", () => {
  it.each([
    ["csv", "orderId,customerName,totalVnd"],
    ["json", '[{"orderId":"ord-1","customerName":"An","totalVnd":120000}]'],
    ["xml", "<orders>"],
  ] as const)(
    "exports format %s",
    (format, expectedPart) => {
      const request = {
        format,
        rows,
      } as ExportRequest;

      expect(exportDocument(request)).toContain(expectedPart);
    }
  );
});
~~~

This snippet is illustrative; in practice, avoid type assertions when properly typed per-variant fixtures can be used. For CSV/XML, also test escaping, encoding, and schemas; checking only a prefix is insufficient for a full contract.

### 12.2. Contract Tests for All Polymorphic Implementations

When multiple exporters exist, run the same contract suite against each implementation:

~~~ts
import { describe, expect, it } from "vitest";
import { type DocumentExporter } from "./document-exporter";

function documentExporterContract(
  name: string,
  create: () => DocumentExporter
): void {
  describe(name, () => {
    it("handles empty list", () => {
      const exporter = create();
      expect(typeof exporter.export([])).toBe("string");
    });

    it("does not mutate input", () => {
      const exporter = create();
      const rows = Object.freeze([
        Object.freeze({
          orderId: "ord-1",
          customerName: "An",
          totalVnd: 120_000,
        }),
      ]);
      const before = JSON.stringify(rows);

      exporter.export(rows);

      expect(JSON.stringify(rows)).toBe(before);
    });
  });
}

documentExporterContract("CSV", () => new CsvExporter());
documentExporterContract("JSON", () => new JsonExporter());
documentExporterContract("XML", () => new XmlExporter());
~~~

Shared contracts should include only genuinely shared invariants. Never force every exporter to return the same format or content type when that is precisely where they differ.

### 12.3. Testing the Registry

~~~ts
it("registers exporters for all supported formats", () => {
  expect(Object.keys(exporters).sort()).toEqual([
    "csv",
    "json",
    "xml",
  ]);
});
~~~

With a typed registry using `Record<ExportFormat, ...>`, the compiler also checks keys. Runtime tests remain helpful when registries are populated dynamically from plugins or configuration.

### 12.4. Do Not Test Unnecessary Implementation Details

Do not test that a `switch` hits a specific line or a factory instantiates a specific class if consumers only care about the output contract. Test public behavior, and test interactions only when they are part of the contract.

### 12.5. Tests Not Executed

The Vitest snippets in this lesson are illustrative examples and have not been executed in this repository. They show how to structure tests and must be adapted to actual modules, Vitest versions, type configs, and implementations.

## 13. Migrating Safely from `switch` to Polymorphism

You do not need to rewrite the whole module at once. You can migrate incrementally while keeping observable behavior intact.

### Step 1 — List the Discriminator and All Dispatch Sites

Find every place inspecting the same type:

- Serialization;
- Content type;
- File extension;
- Validation;
- Logging/audit;
- Permissions;
- Retries/timeouts.

Distinguish behavior belonging to format exporters from behavior belonging to the shared workflow.

### Step 2 — Write Characterization Tests

Record current outputs and side effects per variant, including:

- Normal inputs;
- Empty inputs;
- Special characters;
- Boundary values;
- Invalid inputs;
- Error behavior.

### Step 3 — Define a Small Contract

For example, `DocumentExporter` covers only data exporting capability. Do not place database, HTTP responses, or notifications into the interface if exporters do not own them.

### Step 4 — Extract Each Branch into an Implementation

Migrate CSV first, run tests, then JSON and XML. Preserve original semantics and error behavior initially.

### Step 5 — Build the Registry/Composition Root

Register implementations in one place. With dynamic plugins, validate duplicate/missing registrations at startup.

### Step 6 — Migrate Callers

Switch each caller to the shared contract. During transition, keep adapters so legacy callers do not all have to change at once.

### Step 7 — Remove the Old `switch` Once No Callers Remain

Code search and type checking confirm no legacy dispatch paths remain. Do not maintain two decision sources long term.

### Step 8 — Re-Measure Costs

Compare edit sites when adding a variant, complexity, dependencies, tests, and review time. Do not compare line counts alone.

## 14. Moving Back from Polymorphism to Centralized Conditionals

Refactoring is not a one-way street. If multiple strategies become nearly identical, differing only in a small value, the hierarchy may be over-engineered.

Signals:

- Multiple classes override only a single constant;
- A base class contains nearly all behavior;
- A factory contains large branching solely to instantiate classes;
- No plugins or independent variation exist;
- Strategies always release together;
- Readers must open many files to understand one short rule.

You can migrate back to:

- Discriminated unions;
- One function with an exhaustive `switch`;
- A function table;
- Typed data configuration.

Example:

~~~ts
type ShippingZone = "local" | "remote";

function baseShippingFee(zone: ShippingZone): number {
  switch (zone) {
    case "local": return 15_000;
    case "remote": return 45_000;
  }
}
~~~

If two strategies merely return two constants with no distinct behavior, a function communicates intent better than two classes.

## 15. Design Pitfalls When Using Conditionals

### 15.1. `switch` Duplicated Across Multiple Places

Each location interpreting formats, statuses, or types independently invites drift. Centralize the decision or group related behavior behind an appropriate contract.

### 15.2. `default` Branch Swallowing New Variants

~~~ts
switch (format) {
  case "csv": return exportCsv(rows);
  case "json": return exportJson(rows);
  default: return "";
}
~~~

If XML is added, code still compiles and silently returns an empty string. Use exhaustiveness checks or explicit errors.

### 15.3. Multi-Dimensional Nested Conditionals

When logic depends on format, role, region, and tenant, combinations explode. Avoid deeply nested switches inside switches. Identify decision tables, policy composition, or independent axes of variation.

### 15.4. Unchecked `string` Types

Accepting an arbitrary `string` and switching on its value without boundary parsing lets unknown values leak into business logic. Validate before dispatching.

## 16. Pitfalls When Switching to Polymorphism

### 16.1. One Class per Tiny Branch

If each class contains a single `return` statement, the abstraction likely does not pay for itself. A function table may suffice.

### 16.2. The Factory Remains One Giant `switch`

~~~ts
function createExporter(format: string): DocumentExporter {
  switch (format) {
    case "csv": return new CsvExporter();
    case "json": return new JsonExporter();
    case "xml": return new XmlExporter();
    default: throw new Error("Unsupported");
  }
}
~~~

A factory containing a `switch` is not automatically wrong. It can serve as a clean composition point. If adding a variant only requires updating the registry/factory instead of editing behavior across many places, the goal may already be met. There is no need to eliminate every `switch` at all costs.

### 16.3. Overly Broad Interfaces

An interface with many methods forces implementations to supply unrelated methods, resulting in empty stubs or thrown exceptions. Split capabilities into cohesive contracts, or keep conditionals if behaviors are not genuinely interchangeable.

### 16.4. Leaking Concrete Types to Callers

If callers frequently check `instanceof CsvExporter`, polymorphism is not working properly. Callers are coupling back to concrete implementations. Move needed behavior into the contract, or keep a central decision point if consumers genuinely need to distinguish types.

### 16.5. Base Classes with Confusing State and Hooks

Subclasses depending on hook execution order or protected fields become tightly coupled. Composition with strategies is usually clearer than deep inheritance.

### 16.6. Dynamic Registries Without Validation

Plugins may register duplicate keys, omit formats, or load untrusted implementations. Validate at startup, restrict allowed plugins, and fail fast on configuration errors.

### 16.7. Polymorphism Loses Compile-Time Exhaustiveness

A dynamic registry lets plugins add variants without the compiler knowing the complete set. In return, the system must validate runtime registrations, contract versions, and plugin compatibility.

## 17. Evaluating with Metrics and Evidence

No single metric determines whether `switch` or polymorphism is better. Track evidence tied to cost of change:

| Evidence | What to Look At | Limitation |
| --- | --- | --- |
| Number of sites checking the same discriminator | How many places must change for a new variant? | A single centralized factory `switch` may be fine |
| Files changed when adding a variant | Is there Shotgun Surgery? | Features may intentionally touch multiple layers |
| Dispatch complexity | Are conditionals nested or duplicated? | Small switches have low complexity |
| Implementation count | Is there class explosion? | Many implementations may mirror real domain diversity |
| Per-variant dependencies | Are there distinct, differing dependencies? | Dependencies can also be injected into functions/modules |
| Test setup | Does testing one variant require setting up many collaborators? | Integration tests naturally need more dependencies |
| Exhaustiveness | Do compiler/runtime checks catch missing variants? | Dynamic plugins require runtime validation |
| Change coupling / co-change | Do variants change independently or together? | Correlation does not prove ownership |
| Review/debug time | Where do readers locate behavior? | Depends on experience and tooling |
| Runtime/operational cost | Added registries, plugins, services, or I/O? | Do not guess; use benchmarks/operational evidence |

### 17.1. A Pragmatic Heuristic

Lean toward centralized conditionals if:

- Few variants;
- Closed variant set;
- Short behavior;
- Variants change together;
- No distinct per-variant dependencies;
- Exhaustiveness is a key safeguard.

Lean toward polymorphism if:

- Many variants with independent behavior;
- Variants are added frequently;
- Distinct dependencies or lifecycles exist;
- Multiple methods repeat the same dispatch;
- Plugins or extensibility are real requirements.

If only a few pure functions differ with no state needed, consider a function table before a class hierarchy.

## 18. Practice Scenarios

### Scenario A — Three Fixed Formats, Five Lines Each

An internal app exports CSV, JSON, and XML; formats are controlled by the product owner and rarely change.

**Hint:** Keep an exhaustive `switch` or function table. Interfaces and classes add ceremony without clear payoff.

### Scenario B — Ten Exporters Provided by Third-Party Plugins

Each plugin brings its own library, config, credentials, and release schedule.

**Hint:** A polymorphic contract and registry/plugin loader fits well. Validate registration, versions, security, isolation, and failure handling.

### Scenario C — Five Switches on the Same Payment Provider Type

Adding a provider requires editing authorize, refund, error mapping, webhook parser, and retry policy across multiple files.

**Hint:** Check for Shotgun Surgery. Consider grouping provider behaviors behind an adapter/strategy contract while keeping shared payment orchestration in the application layer.

### Scenario D — One `switch` Checking Order Status

Statuses `draft`, `submitted`, `confirmed`, `cancelled` have short transitions managed together by the domain owner.

**Hint:** An exhaustive `switch` can express state transitions more clearly than multiple subclasses. Use the State pattern only when states have substantial independent behavior/lifecycles and conditionals become unwieldy.

### Scenario E — Each Strategy Returns Only a Number

Two classes `LocalFeeStrategy` and `RemoteFeeStrategy` each have one method returning a constant.

**Hint:** A function or lookup table is simpler. No hierarchy is needed when there is no independent behavior.

### Scenario F — PDF Exporter Needs a Font Registry

CSV and JSON need no fonts, whereas PDF requires a font registry and renderer.

**Hint:** Polymorphism lets each implementation own its dependencies. Ensure the contract models binary/stream output appropriately instead of forcing everything to return strings.

### Scenario G — One Long `switch`, Same Dependencies Across Branches

A function handles 12 formats, each branch calling a pure serializer with no distinct metadata or dependencies.

**Hint:** A function table may suffice. Creating 12 classes is unnecessary.

### Scenario H — A Short `switch` Repeated Across Seven Methods

Every method independently picks formatting, file extension, and content type.

**Hint:** Centralize metadata/behavior per format or create an exporter contract. The problem is repeated dispatch and Shotgun Surgery, not the length of a single `switch`.

### Scenario I — Adding an Enum Value Causes Compiler Errors

A discriminated union is extended and exhaustive switches report compile errors.

**Hint:** This is likely a helpful safeguard. Do not switch to a dynamic registry just to avoid updating call sites that need to understand the new variant.

### Scenario J — Plugin Registers the Wrong Key

A dynamic registry starts successfully, yet requests for a format find no exporter.

**Hint:** Validate the registry at startup, check duplicate/missing keys, and expose health checks; do not wait for the first production request to fail.

### Scenario K — Many Subclasses Inherit a Large Base Class

A base exporter holds state, cache, templates, and multiple hooks. Subclasses override some methods while relying on hook ordering.

**Hint:** Consider splitting capabilities and using composition. Keep contracts small; avoid deep inheritance and protected state.

### Scenario L — Two Types Look Identical Today, Roadmap Splits Ownership

Two exporters currently share serialization logic, yet soon will have separate schemas and release cadences.

**Hint:** Keeping two separate implementations can be justified if the roadmap and ownership are real evidence. Do not merge solely due to current code similarity.

### Scenario M — `switch` Combines Format and Permissions

One `switch` both selects the serializer and checks user roles.

**Hint:** Permissions and serialization are two separate responsibilities. Separate authorization policy from exporters; do not bundle all conditionals into one hierarchy.

### Scenario N — Rules Vary by Tenant

Each tenant has its own export policy and needs runtime configuration.

**Hint:** You may need a per-tenant strategy/policy registry or versioned configuration. Define fallbacks, isolation, and auditing before implementing.

## 19. Decision Workflow in Code Review

~~~mermaid
flowchart TD
    A["Spot multiple if/switch on one type"] --> B["List variants and dispatch sites"]
    B --> C["Determine if variant set is closed or open"]
    C --> D["Compare branch behavior and dependencies"]
    D --> E["Check if changes share owner/timing"]
    E --> F{"Few variants, closed, short behavior?"}
    F -- "Yes" --> G["Keep switch/union or function table"]
    F -- "No" --> H{"Variants have independent behavior/dependencies?"}
    H -- "Yes" --> I["Consider Strategy/polymorphism"]
    H -- "No" --> J["Look for decision table or split axes"]
    G --> K["Write exhaustiveness/behavior tests"]
    I --> L["Define contract and registry"]
    J --> K
    L --> M["Contract tests for all implementations"]
    K --> N["Measure change surface and review cost"]
    M --> N
~~~

### Step 1 — Identify the Discriminator

Locate the field/enum/state driving the branch. Determine the data source and where values are validated.

### Step 2 — List All Dispatch Sites

Search the codebase for related `switch`/`if` statements. Group them by actual behavior: serialization, permissions, retries, auditing, lifecycle.

### Step 3 — Evaluate the Variant Set

Is the variant set closed? Who is permitted to add variants? Are there plugins or external consumers? Can the compiler know the complete set?

### Step 4 — Compare Behavior and Dependencies

Do branches have distinct algorithms or just different scalar values? Do they have different dependencies/lifecycles? Do multiple methods repeat the same classification?

### Step 5 — Compare Costs

Estimate concepts, files, registrations, tests, runtime dependencies, operations, and migration effort.

### Step 6 — Pick the Smallest Abstraction That Meets the Need

`switch`, function table, Strategy composition, or plugin contract. Do not build a hierarchy just because you can.

### Step 7 — Protect Behavior and Re-Measure

Write tests for all variants, verify exhaustiveness/registry, migrate incrementally, and check how many places must change when adding a variant.

## 20. Checklist: Centralized Conditionals vs. Polymorphism

- [ ] Discriminator identified and input validated at boundaries.
- [ ] All branches and sites checking the same discriminator listed.
- [ ] Closed variant set distinguished from open/plugin set.
- [ ] Branch behaviors checked for short logic vs. distinct algorithms/workflows.
- [ ] Per-variant dependencies and lifecycles inspected.
- [ ] Checked whether variants share an owner and change together.
- [ ] Checked that switches have exhaustiveness or explicit unknown-value handling.
- [ ] Checked whether repeated switches cause Shotgun Surgery.
- [ ] Function table considered before creating a class hierarchy.
- [ ] Evaluated cost of interfaces, classes, registries, factories, and dependency injection.
- [ ] Checked whether polymorphism causes class explosion or inheritance coupling.
- [ ] Defined a compact contract with consistent semantics.
- [ ] Behavior tests written for all variants and shared contract tests where appropriate.
- [ ] Runtime registry/plugin registration checked if using dynamic extensions.
- [ ] Chosen based on how the system changes, not pattern preference.
- [ ] Planned small migration steps preserving behavior during refactoring.
- [ ] Documented rationale for keeping `switch` or moving to polymorphism.
- [ ] Re-measured change surface, testability, and review cost after the change.

### Key Takeaways

**Both centralized conditionals and polymorphism are valid tools.** An exhaustive `switch` is typically simpler when variants are closed, few, change together, and benefit from seeing the full decision in one place. Polymorphism fits when each variant has its own behavior, dependencies, or lifecycle, is extended independently, or when a single discriminator forces edits in many places. Between the two sit function tables and discriminated unions, which often suffice for small, pure behaviors. Polymorphism also carries costs: interfaces, implementations, registries, indirection, and runtime checks. Verify with callers, ownership, tests, dependencies, and change history. **Choose the structure that makes the next change safest and easiest to understand—not a pattern aimed at erasing every conditional statement.**
