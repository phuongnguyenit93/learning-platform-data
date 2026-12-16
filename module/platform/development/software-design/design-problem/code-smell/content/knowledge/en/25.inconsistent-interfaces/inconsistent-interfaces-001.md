# Recognizing Classes That Do Similar Work with Different Interfaces (Alternative Classes with Different Interfaces)

> **Chapter:** Inconsistent Interfaces  
> **Focus:** When classes serve the same capability but use inconsistent method names, parameter types, return shapes, or error reporting, callers often must know each implementation and write conversion branches themselves. This lesson guides you through verifying **the shared contract semantics**, identifying maintenance costs, and then choosing **renaming**, **signature alignment**, a **small interface**, an **Adapter**, or keeping separate interfaces when differences carry business meaning. Do not equate design quality with making every method share the same name.

## Learning Objectives

After this lesson, you can:

1. Explain the **Alternative Classes with Different Interfaces** code smell and recognize when two classes are truly **substitutable alternatives** that force callers to know how to invoke each class individually.
2. Distinguish accidental differences in **method name, parameter order, or DTO/result shape** from essential differences in **preconditions, semantics, errors, side effects, execution timing, and access permissions**.
3. Scope refactoring using call sites, change history, tests, the impact of adding a new implementation, and the stability of public contracts.
4. Choose appropriate techniques such as **Rename Method**, **Change Function Declaration**, **Extract Interface**, **Move Method**, **Introduce Parameter Object**, **Adapter**, **composition**, or **Interface Segregation**, instead of mechanically creating inheritance hierarchies or registries.
5. Verify changes with regression tests, contract tests, edge-case inputs, format metadata, substitutability, and per-implementation expected outputs.

## 1. Two Classes with the Same Role but Different Calling Conventions

Suppose an application needs to generate a learner progress report in CSV or JSON format. The system has two classes:

~~~typescript
const csvText = csvWriter.makeCsv(progressRows);

const jsonText = jsonGenerator
  .generateDocument({ learners: progressRows })
  .text;
~~~

Both classes solve the need **"generate progress report content from the same normalized list"**, yet the caller must remember:

- CSV uses the method **makeCsv**, while JSON uses **generateDocument**.
- CSV takes the list directly, while JSON takes an object containing a **learners** field.
- CSV returns a string, while JSON returns an object containing a **text** field.
- To download the file, the caller must also add the corresponding **MIME type** and **extension** itself.

When classes are truly alternatives for **one capability**, these differences can produce repeated **switch/if** statements just to decide which method to call and how to unwrap the result.

However, **two formats are not two byte-for-byte interchangeable bodies**. CSV and JSON require their own schemas, content types, and serialization rules. You should only unify **the contract for using the shared capability**, while preserving meaningful format differences.

### 1.1. Pragmatic Definition

**Alternative Classes with Different Interfaces** is an indicator when:

1. Two or more classes are used as **options** to perform the same job from the consumer's perspective.
2. Those classes expose **unnecessarily different interfaces** for the part of the capability that is actually shared.
3. Clients must understand each concrete implementation to invoke it, decode its result, or inspect its errors, making swapping or adding options costly and error-prone.

A code smell is an **invitation to investigate**, not a syntax error or a design ban.

### 1.2. Another Small Example

~~~typescript
class NormalNameFormatter {
  toText(name: { first: string; last: string }): string {
    return name.first + " " + name.last;
  }
}

class UppercaseNameFormatter {
  format(name: { first: string; last: string }): string {
    return (name.first + " " + name.last).toUpperCase();
  }
}
~~~

If the UI chooses between the two formatters, the difference between **toText** and **format** may be accidental. A simple **format(name): string** contract is enough. There is no need to add **AbstractFormatterFactoryRegistry** or multiple inheritance layers by default.

### 1.3. Cases That Are Not Automatically a Smell

| Situation | Preliminary Assessment | Reason |
| --- | --- | --- |
| **CsvExporter.export** and **JsonExporter.export** return artifacts with format-appropriate metadata. | Usually appropriate. | Same capability, intentionally different body/format. |
| **PaymentGateway.authorize** and **PaymentGateway.capture** have different signatures. | Cannot be merged just because both relate to payment. | Two steps with different preconditions, states, and side effects. |
| **UserRepository.findById** and **AnalyticsRepository.aggregate**. | Not interchangeable alternatives. | Reading a user and aggregating analytics are two different responsibilities. |
| Two vendor SDKs have different APIs. | Inspect the integration boundary. | Do not modify the SDKs; an Adapter may be used if the application needs a shared capability. |
| Two classes both have **run()**, but one sends email and one reconciles a DB. | Same name, different roles. | Do not infer equivalence from method names. |
| Two classes share the same interface, but one silently mutates its input. | Worth investigating. | Matching signatures do not guarantee behavioral equivalence. |

## 2. Verify the **Shared Capability** Before Unifying

Consistent naming only helps if implementations uphold **a clear promise** to the caller.

### 2.1. Six Contract Verification Dimensions

| Aspect | Question to Ask | If Ignored |
| --- | --- | --- |
| **Purpose** | Do both classes solve the same use case? | Merging two responsibilities into an unnatural abstraction. |
| **Preconditions** | Do they accept the same valid inputs, size limits, data, and access permissions? | One implementation rejects inputs the caller assumed were supported. |
| **Postconditions** | Does the result preserve shared data, ordering, and metadata per the contract? | The caller swaps implementations and gets missing or wrong output. |
| **Errors** | Do they return null, Result, throw, Promise rejection, or retry differently? | A timeout is misinterpreted as not found; errors get swallowed. |
| **Side effects** | Does it mutate input, write storage, emit events, send email, or charge money? | Swapping classes alters external behavior. |
| **Lifecycle/timing** | Is it synchronous, async, streaming, timed out, cancellable, or idempotent? | The shared interface does not actually fit runtime or transaction constraints. |

Two implementations are only worth sharing a contract when **callers do not need to know differences beyond those explicitly declared as part of the result or capability**.

### 2.2. Distinguishing Same Job from Same Bytes

For a report exporter:

- **CSV** has a header row and rows following quote/escape rules; convenient for CSV parsers.
- **JSON** has objects/arrays and named fields; suitable for machine consumption.
- Both can preserve the same learners, `completedLessons`, and `requiredLessons`.
- **The bodies certainly differ**, and content type and extension differ as well.

Therefore, the shared contract should be **"produce a progress report artifact"**, not **"return a string in the same format"**.

### 2.3. A Contract Comparison Table

| Condition | Must Be Shared? | Valid Difference? |
| --- | --- | --- |
| Input is a validated progress list | Yes, in this example. | Should not alter input differently per format. |
| Learner order in the report | Yes, per the example contract. | Should not sort only one format implicitly. |
| Completed and required lesson counts | Yes, without dropping `0`. | Syntactic representation differs. |
| Method name at the application boundary | Can be unified. | No need to keep legacy differing names at callers. |
| Text characters of the file | No. | CSV and JSON differ. |
| MIME type, extension | Must be accurate. | Values differ by format. |
| Mutating the input array | Same contract: no mutation. | One exporter must not mutate while the other does not. |
| Empty input | Each must produce valid format output. | CSV has header; JSON has an empty array. |

### 2.4. Substitutability Does Not Mean Every Implementation Is Identical

A **ProgressExporter** can generate CSV or JSON; those differences already live in the **format/contentType** properties. However, if the JSON class only exports up to 1,000 records because it calls an external API while CSV exports 100,000 records, the shared interface must **declare the limit** or split the capability; never silently assume both support the same input domain.

## 3. Observable Signs in the Codebase

### 3.1. Multiple Callers Switching How They Invoke

~~~typescript
if (format === "CSV") {
  body = csvWriter.makeCsv(rows);
} else if (format === "JSON") {
  body = jsonGenerator.generateDocument({ learners: rows }).text;
}
~~~

A single place selecting an implementation at the composition root can be reasonable. But if the controller, batch job, CLI, and background worker all repeat the mapping above, adding a new format can easily miss places and metadata assembly can drift apart.

### 3.2. Same Data, Different Signatures and Parameter Order

~~~typescript
const a = localCatalog.findById(courseId);
const b = remoteCatalog.lookup({ courseCode: courseId });
~~~

If both return **CourseSummary** for the same use case, this is a candidate for investigation. But you must verify **not found**, permissions, network errors, data freshness, and sync/async behavior. Simply renaming the method is not enough.

### 3.3. Conversion Wrappers Copied Across Multiple Places

~~~typescript
function readRemoteCourse(id: string): CourseSummary | null {
  const result = remoteCatalog.lookup({ courseCode: id });
  return result.kind === "FOUND" ? result.course : null;
}
~~~

A wrapper at **a single adapter boundary** may be appropriate, but having each caller write its own risks one place treating **ERROR** as null while another throws. You must understand the error/result contract before unifying.

### 3.4. Stronger Signals Than Similar Class Names

- A real use case **selects class A or B** based on format, provider, or feature flag.
- Tests want to swap a real implementation with a fake for the same capability.
- Adding a new variant requires editing many places just to **adapt input/output**.
- Mapping between two interfaces is not the caller's responsibility.
- API documentation describes two classes as providing the same functionality while giving unnecessarily different calling instructions.

Without an actual substitution use case or shared caller, unifying APIs "just in case" can become **Speculative Generality**.

## 4. Running Example: Exporting CSV and JSON Progress Reports

Suppose a learning platform lets users download progress reports in two formats. Assumptions **specific to this lesson**:

1. Each row has **learnerId**, **completedLessons**, and **requiredLessons**; the input is already validated.
2. Both counts are non-negative safe integers; no percentages or grades are computed.
3. The exporter is **read-only** and does not mutate or reorder the input array.
4. CSV uses the fixed header **learnerId,completedLessons,requiredLessons**, comma delimiter, quoted `learnerId` values, escaped double quotes by doubling them, and LF line endings.
5. JSON is an object **{"learners":[...]}**, preserving input order.
6. The artifact has **format**, **extension**, **contentType**, and **body**; `body` is a text string, and the exporter does not write files or send HTTP responses directly.
7. Each exporter is synchronous and has no side effects beyond producing its return value.

This is not a mandatory data policy or CSV specification for every system. If BOM, CRLF, different quoting, streaming, or role-based data permissions are needed, separate contracts and tests must be added.

### 4.1. Data Types and Pure CSV Helpers

~~~typescript
type ReportFormat = "CSV" | "JSON";

type LearnerProgress = Readonly<{
  learnerId: string;
  completedLessons: number;
  requiredLessons: number;
}>;

type ProgressReportArtifact =
  | Readonly<{
      format: "CSV";
      extension: "csv";
      contentType: "text/csv; charset=utf-8";
      body: string;
    }>
  | Readonly<{
      format: "JSON";
      extension: "json";
      contentType: "application/json";
      body: string;
    }>;

function escapeCsvCell(value: string): string {
  return '"' + value.replace(/"/g, '""') + '"';
}

function buildCsvBody(
  rows: readonly LearnerProgress[]
): string {
  const header = "learnerId,completedLessons,requiredLessons";
  const records = rows.map(row =>
    escapeCsvCell(row.learnerId)
    + "," + row.completedLessons
    + "," + row.requiredLessons
  );
  return [header, ...records].join("\n") + "\n";
}
~~~

**Note:** Quoting/escaping here handles CSV syntax; it does **not** automatically prevent **CSV formula injection** if user data is opened in spreadsheet software. If the application has that consumer, a context-appropriate security policy and dedicated tests are required; sanitization may alter the body and should not be silently folded into an interface refactor.

If `learnerId` contains a newline inside a quoted field, a single CSV record can span multiple physical lines. Do not count records naively using **split("\n")**.

### 4.2. Before Refactoring: Two Classes with the Same Role but Different APIs

~~~typescript
class CsvProgressWriterBefore {
  makeCsv(rows: readonly LearnerProgress[]): string {
    return buildCsvBody(rows);
  }
}

class JsonProgressGeneratorBefore {
  generateDocument(input: Readonly<{
    learners: readonly LearnerProgress[];
  }>): Readonly<{ text: string }> {
    return {
      text: JSON.stringify({ learners: input.learners })
    };
  }
}

function exportProgressBefore(
  format: ReportFormat,
  rows: readonly LearnerProgress[]
): ProgressReportArtifact {
  if (format === "CSV") {
    return {
      format: "CSV",
      extension: "csv",
      contentType: "text/csv; charset=utf-8",
      body: new CsvProgressWriterBefore().makeCsv(rows)
    };
  }
  if (format === "JSON") {
    const result = new JsonProgressGeneratorBefore()
      .generateDocument({ learners: rows });
    return {
      format: "JSON",
      extension: "json",
      contentType: "application/json",
      body: result.text
    };
  }
  throw new Error("Unsupported report format");
}
~~~

| Aspect | CsvProgressWriterBefore | JsonProgressGeneratorBefore |
| --- | --- | --- |
| Capability | Export progress report. | Export progress report. |
| Method | **makeCsv(rows)**. | **generateDocument({learners})**. |
| Effective input | List of `LearnerProgress`. | Same list, wrapped in an object. |
| Method result | `string`. | Object containing `text`. |
| Format metadata | Added by caller. | Added by caller. |
| Side effects | None. | None. |

If there is only **one** caller, the existing code may be small enough. If **multiple places** select CSV/JSON and repeat conversion branches like this, the evidence of a smell is much stronger.

### 4.3. Checklist of Questions Before Unifying

1. Do both classes truly serve **progress reporting**, or does JSON carry extra distinct data?
2. Do inputs share the same validation, ordering, and authorization policies?
3. Do any consumers depend on the **makeCsv/generateDocument** signatures?
4. Is metadata computed at the same boundary?
5. Do CSV/JSON have I/O, streaming, retries, limits, or errors beyond the illustrative version?
6. Is the file format an internal contract or an externally published one?
7. If a new format is added, which callers must change just to know what method to call and how to unwrap the result?

### 4.4. Diagram Before Refactoring

~~~mermaid
flowchart TD
    U["ExportProgressUseCase"] --> F{"format?"}
    F -->|"CSV"| C["CsvProgressWriter.makeCsv(rows)"]
    F -->|"JSON"| J["JsonProgressGenerator.generateDocument({learners})"]
    C --> M1["Caller manually adds CSV metadata"]
    J --> M2["Caller unwraps .text and adds JSON metadata"]
    M1 --> O["ProgressReportArtifact"]
    M2 --> O
~~~

The problem is not the format-selection branch itself. The problem is that the caller knows **how to invoke and convert the output of each concrete class**, and that logic can get duplicated.

## 5. After Refactoring: One Contract at the Capability Level

The hypothesis is confirmed: the two classes are alternatives to **produce a progress report artifact**. We define a small interface:

~~~typescript
interface ProgressExporter {
  export(
    rows: readonly LearnerProgress[]
  ): ProgressReportArtifact;
}
~~~

The interface promises only what the consumer needs. It does not force an exporter to **upload**, **email**, **generatePdf**, or **preview** when there is no use case for those operations.

### 5.1. Two Implementations with the Same Calling Convention

~~~typescript
class CsvProgressExporter implements ProgressExporter {
  export(
    rows: readonly LearnerProgress[]
  ): ProgressReportArtifact {
    return {
      format: "CSV",
      extension: "csv",
      contentType: "text/csv; charset=utf-8",
      body: buildCsvBody(rows)
    };
  }
}

class JsonProgressExporter implements ProgressExporter {
  export(
    rows: readonly LearnerProgress[]
  ): ProgressReportArtifact {
    return {
      format: "JSON",
      extension: "json",
      contentType: "application/json",
      body: JSON.stringify({ learners: rows })
    };
  }
}
~~~

**What is unified:** the single command **export(rows)** and the same artifact shape. **What stays different:** body, content type, and extension per format.

### 5.2. Select the Implementation at a Single Boundary

~~~typescript
const exporters: Readonly<Record<ReportFormat, ProgressExporter>> = {
  CSV: new CsvProgressExporter(),
  JSON: new JsonProgressExporter()
};

function exportProgressAfter(
  format: ReportFormat,
  rows: readonly LearnerProgress[],
  available: Readonly<Record<ReportFormat, ProgressExporter>>
): ProgressReportArtifact {
  if (!Object.prototype.hasOwnProperty.call(available, format)) {
    throw new Error("Unsupported report format");
  }
  return available[format].export(rows);
}
~~~

**Record<ReportFormat, ProgressExporter>** helps TypeScript catch a missing CSV or JSON entry in the map at compile time. However, when `format` arrives from JSON or via a type cast, runtime validation is still required. With plain JavaScript objects, a key like **toString** can resolve to a prototype property; therefore, do not just check **available[format]** casually.

### 5.3. Diagram After Refactoring

~~~mermaid
flowchart TD
    U["ExportProgressUseCase"] --> F["Select implementation at composition root"]
    F --> I["ProgressExporter.export(rows)"]
    I --> C["CsvProgressExporter"]
    I --> J["JsonProgressExporter"]
    C --> A["ProgressReportArtifact"]
    J --> A
    A --> D["Download adapter / HTTP response"]
~~~

The download adapter only needs to handle **contentType, extension, and body**, without knowing the old method names. If the internal JSON or CSV algorithm changes, consumers of the new contract do not necessarily need to change.

### 5.4. No Class Hierarchy Needed If Pure Functions Suffice

In TypeScript, for small transformations, a map from format to **functions with the same signature** can also be reasonable:

~~~typescript
type ExportFunction =
  (rows: readonly LearnerProgress[]) => ProgressReportArtifact;

const csvExport: ExportFunction =
  rows => new CsvProgressExporter().export(rows);
~~~

This example only illustrates the function-contract form. When providers involve I/O, configuration, and lifecycle management, classes with DI can be easier to manage. Still, **having an interface does not mean inheritance is mandatory**.

## 6. Tests Preserving the Shared Contract and Format-Specific Results

If you only test that **export returns a string**, both CSV and JSON can be wrong while tests still pass. You need to test both **what is shared** and **what differs by format**.

### 6.1. Edge-Case Data to Catch Bugs

~~~typescript
const rows: readonly LearnerProgress[] = [
  {
    learnerId: 'LEARNER, "A"\nB',
    completedLessons: 2,
    requiredLessons: 4
  },
  {
    learnerId: "LEARNER-2",
    completedLessons: 0,
    requiredLessons: 0
  }
];
~~~

Commas, double quotes, and newlines verify CSV escaping. **0** catches faulty fallbacks such as **completedLessons || 1**.

### 6.2. Jest/Vitest Regression Tests

~~~typescript
describe("progress exporter interface alignment", () => {
  const rows: readonly LearnerProgress[] = [
    {
      learnerId: 'LEARNER, "A"\nB',
      completedLessons: 2,
      requiredLessons: 4
    },
    {
      learnerId: "LEARNER-2",
      completedLessons: 0,
      requiredLessons: 0
    }
  ];

  const expectedCsv: ProgressReportArtifact = {
    format: "CSV",
    extension: "csv",
    contentType: "text/csv; charset=utf-8",
    body:
      "learnerId,completedLessons,requiredLessons\n"
      + '"LEARNER, ""A""\nB",2,4\n'
      + '"LEARNER-2",0,0\n'
  };

  const expectedJson: ProgressReportArtifact = {
    format: "JSON",
    extension: "json",
    contentType: "application/json",
    body: JSON.stringify({ learners: rows })
  };

  it("preserves CSV content and metadata", () => {
    expect(exportProgressBefore("CSV", rows)).toEqual(expectedCsv);
    expect(exportProgressAfter("CSV", rows, exporters))
      .toEqual(expectedCsv);
  });

  it("preserves JSON content and metadata", () => {
    expect(exportProgressBefore("JSON", rows)).toEqual(expectedJson);
    expect(exportProgressAfter("JSON", rows, exporters))
      .toEqual(expectedJson);
  });

  it("keeps the empty input contract", () => {
    expect(exportProgressAfter("CSV", [], exporters).body)
      .toBe("learnerId,completedLessons,requiredLessons\n");
    expect(exportProgressAfter("JSON", [], exporters).body)
      .toBe('{"learners":[]}');
  });

  it("does not mutate source rows", () => {
    const input = rows.map(row => ({ ...row }));
    const snapshot = input.map(row => ({ ...row }));

    new CsvProgressExporter().export(input);
    new JsonProgressExporter().export(input);

    expect(input).toEqual(snapshot);
  });

  it("rejects unsupported runtime format", () => {
    expect(() => exportProgressAfter(
      "XML" as ReportFormat, rows, exporters
    )).toThrow("Unsupported report format");
    expect(() => exportProgressAfter(
      "toString" as ReportFormat, rows, exporters
    )).toThrow("Unsupported report format");
  });
});
~~~

The tests use **independent expected outputs** so they will not pass merely because both versions share the same bug. Quoted CSV data containing newlines must be verified as real CSV content, not just by splitting lines to count records.

### 6.3. Shared Tests Do Not Replace Format-Specific Tests

~~~typescript
const implementations: readonly ProgressExporter[] = [
  new CsvProgressExporter(),
  new JsonProgressExporter()
];

for (const exporter of implementations) {
  it("returns an artifact without mutating input", () => {
    const input = [
      { learnerId: "L-1", completedLessons: 1, requiredLessons: 2 }
    ];
    const before = input.map(row => ({ ...row }));

    const artifact = exporter.export(input);

    expect(artifact.body.length).toBeGreaterThan(0);
    expect(input).toEqual(before);
  });
}
~~~

This shared contract test protects only part of the promise. You still need tests for CSV escaping, JSON schema, metadata, empty inputs, and format-specific edge-case data.

### 6.4. Runtime Parser at the Input Boundary

~~~typescript
function parseReportFormat(raw: unknown): ReportFormat {
  if (raw === "CSV" || raw === "JSON") return raw;
  throw new Error("Unsupported report format");
}

// After the handler has authenticated the user and validated the data:
const format = parseReportFormat(requestBody.format);
const artifact = exportProgressAfter(format, progressRows, exporters);
~~~

In production code, **requestBody** and **progressRows** must also go through validation, export-permission checks, size limits, and error handling per the HTTP contract. A type assertion **as ReportFormat** provides no runtime validation.

## 7. When Legacy Classes Cannot Be Modified: Purposeful Adapters

A class may belong to an SDK, vendor package, generated code, or a published library. Renaming methods can break compatibility even when internal code wants a unified interface.

### 7.1. Adapter Translating Calls and Result Shapes

~~~typescript
class CsvProgressAdapter implements ProgressExporter {
  constructor(
    private readonly legacy: CsvProgressWriterBefore
  ) {}

  export(
    rows: readonly LearnerProgress[]
  ): ProgressReportArtifact {
    return {
      format: "CSV",
      extension: "csv",
      contentType: "text/csv; charset=utf-8",
      body: this.legacy.makeCsv(rows)
    };
  }
}

class JsonProgressAdapter implements ProgressExporter {
  constructor(
    private readonly legacy: JsonProgressGeneratorBefore
  ) {}

  export(
    rows: readonly LearnerProgress[]
  ): ProgressReportArtifact {
    const result = this.legacy.generateDocument({
      learners: rows
    });
    return {
      format: "JSON",
      extension: "json",
      contentType: "application/json",
      body: result.text
    };
  }
}
~~~

The application calls **ProgressExporter.export(rows)**; the adapter is where **makeCsv** or **generateDocument** is known and the response is transformed. The legacy classes retain their old APIs for supported consumers.

### 7.2. Distinguishing Adapter from Middle Man

**An Adapter is useful** when it genuinely:

- Maintains a stable **domain port/contract** in front of differing APIs.
- Normalizes input/result/error at a boundary with clear ownership.
- Preserves compatibility with external libraries or consumers.
- Enables swapping implementations or using fakes to test use cases.

**A Middle Man becomes harmful** when it is merely a pointless pass-through wrapper that does not unify any contract and forces developers to open three extra files just to understand one call.

### 7.3. Error Normalization Requires Evidence

If adapter A returns **null** when a course does not exist while adapter B throws **NotFound**, you can pick a shared contract if the use case allows it. However, **timeouts, permission errors, and network errors** must never be turned into **NOT_FOUND** just to make two methods look alike.

### 7.4. An Adapter Does Not Automatically Guarantee Substitutability

One exporter might support only 1,000 rows while another supports 100,000 rows; having the same signature is still not enough. The contract may need to declare **limits, streaming, or timeouts**, or split capabilities. Do not assume sharing an interface means every implementation has the same performance and input domain.

## 8. When Only Renaming or Signature Alignment Is Needed

For two internal classes, if they differ **only in method name** and already have a substitution use case:

~~~typescript
class PlainFormatterBefore {
  toText(value: string): string {
    return value.trim();
  }
}

class UppercaseFormatterBefore {
  format(value: string): string {
    return value.trim().toUpperCase();
  }
}
~~~

The minimal fix may be to rename **toText** to **format**, update callers, and test. There is no need to create an interface yet if no consumer requires abstraction.

### 8.1. Rename Method Must Not Be Confused with Changing Semantics

Replacing **toText(value): string** with **format(value): string** can be a pure rename. Replacing **render(options): Promise<Blob>** with **format(value): string** changes input, return type, and timing; it requires a tested migration, not a cosmetic rename.

### 8.2. Move Method When the Real Issue Is Wrong Ownership

If both classes compute **lineTotal = price × quantity** from an `OrderLine` under different method names, determine whether the calculation belongs on **OrderLine** or a proper owner policy. **Move Method/Extract Function** can resolve duplicated rules better than creating a **LineTotalStrategy** just to unify a method name.

### 8.3. Extract Superclass Only When There Is Real Shared Behavior

A base class can make sense when classes share stable state/algorithm structure and a genuine **is-a** relationship. But just because CSV and JSON both need **export** does not justify creating **AbstractReportEngine** with many protected hooks or methods throwing **NotSupported**. A small interface or composition is usually the lower-coupling choice in this example.

### 8.4. An Interface Does Not Have to Be Public

If only one internal use case uses two implementations, the interface can live in that use case's module/port. Do not rush to export it as an SDK contract across multiple packages just to "standardize the whole system". **Contract visibility scope** is also a design decision.

## 9. Cases Where You Should Not Force a Shared Interface

### 9.1. Email and SMS Have Different Capabilities

~~~typescript
email.sendHtml(toEmail, subject, html);
sms.sendText(phoneNumber, text);
~~~

Both classes send notifications, yet email has subject/HTML/attachments while SMS has phone numbers, length limits, opt-in rules, and different delivery states. If a use case genuinely needs a **send notification** capability, you can create a shared contract with normalized input **after confirming semantics**. Do not force SMS to take a subject or obscure differences in delivery.

### 9.2. Authorize and Capture Are Not Equivalent Operations

~~~text
authorizePayment(amount)
capturePayment(authorizationId)
~~~

These two steps have different preconditions and side effects. A single **processPayment(anything)** just to unify names can hide state and payment-capture risks. Keep names aligned with use cases or model them as an explicit workflow.

### 9.3. Repositories in Different Domains

**UserRepository.findById** and **AnalyticsRepository.aggregateSessions** do not need a shared CRUD interface merely because both are repositories. Each API should express the capabilities its domain or query boundary actually requires.

### 9.4. Two Vendors with Different Success Conditions

Shipping provider A reports success when a label is created, whereas provider B reports success only when the parcel is received at the pickup point. Having the same method **shipPackage** does not imply the same **ShipmentReceipt** or lifecycle stage. A good adapter models allowed states and conditions rather than merely normalizing names.

### 9.5. Split Capabilities When Support Differs

~~~typescript
interface InMemoryReportGenerator {
  generate(
    rows: readonly LearnerProgress[]
  ): ProgressReportArtifact;
}

interface StreamingReportGenerator {
  generateStream(
    rows: AsyncIterable<LearnerProgress>
  ): AsyncIterable<Uint8Array>;
}
~~~

These are two distinct capabilities: building a string in memory versus producing a stream. Do not force every implementation to support both through one interface with unimplemented methods.

## 10. Errors, Timing, and Side Effects Are Part of the Interface

An API is not just names and parameters. **Observable behavior on success, on failure, and during execution** is also part of the contract.

### 10.1. Same Data but Different Ways of Reporting "Not Found"

Suppose:

~~~typescript
// Provider A: returns null when not found.
const fromDb: CourseSummary | null =
  await dbCatalog.findById(courseId);

// Provider B: returns a result with a kind tag.
const fromRemote = await remoteCatalog.lookup({
  courseCode: courseId
});
~~~

If both providers genuinely provide the same course-lookup capability, a use-case-level contract could be:

~~~typescript
type CourseLookup =
  | Readonly<{ kind: "FOUND"; course: CourseSummary }>
  | Readonly<{ kind: "NOT_FOUND" }>;

interface CourseCatalog {
  findById(courseId: string): Promise<CourseLookup>;
}
~~~

However, adapter B must only map **a genuine NOT_FOUND** to **kind: "NOT_FOUND"**. **Timeouts**, **authorization errors**, **network errors**, **corrupted payloads**, or **rate limits** must have confirmed error handling rather than being turned into NOT_FOUND to look like A.

### 10.2. Synchronous vs. Asynchronous Is a Real Difference

A local cache immediately returns **Course | null**, while a remote API returns **Promise<Course | null>**. You can standardize on Promise if callers accept async:

~~~typescript
interface AsyncCourseCatalog {
  findById(id: string): Promise<CourseSummary | null>;
}

class LocalCatalogAdapter implements AsyncCourseCatalog {
  constructor(private readonly local: LocalCatalog) {}

  async findById(id: string): Promise<CourseSummary | null> {
    return this.local.findById(id);
  }
}
~~~

This snippet only illustrates the **adapter shape**; **LocalCatalog** must be defined according to the actual system. Switching to Promise also means callers must **await**, errors may surface as rejections, and callback/continuation timing changes. Under heavy load, cancellation, timeouts, and backpressure must be considered.

**Do not force an async API to look sync** via a blocking operation or by pretending remote data is always immediately available.

### 10.3. Input Mutation Can Break Substitutability

~~~typescript
function exportWithUnexpectedSort(rows: LearnerProgress[]): string {
  rows.sort((a, b) => a.learnerId.localeCompare(b.learnerId));
  return buildCsvBody(rows);
}
~~~

If the contract **forbids mutating input and requires preserving the original order**, this exporter fails the contract even if its method name and return type are standardized. **Array.sort** mutates the array in place; another caller holding a reference can observe the order change.

Sorting a copy could be an option **if the contract allowed sorting**, but in this example **implicit sorting is forbidden** because order is part of the preserved output.

### 10.4. Side Effects and Idempotency Cannot Be Erased from the Contract

One payment provider resolves its Promise when **the request is accepted**, while another resolves when **funds are captured**. They are not equivalent merely because both share:

~~~typescript
send(amountVnd: number): Promise<void>
~~~

When storage, notifications, or payments are involved, you must define the **commit point**, **next state**, **retries**, **idempotency**, **authorization**, and **transactions**. A shared interface is only useful if callers know what it commits to.

### 10.5. Identical Return Types Can Still Hide Different Meanings

~~~typescript
interface AmbiguousChecker {
  check(orderId: string): Promise<boolean>;
}
~~~

One implementation returns **true if paid**, while another returns **true if still eligible for refund**. Standardizing the name **check** and boolean return type obscured the meaning. Name the contract after the actual decision, such as **isCaptured** or **canRefund**, with appropriate inputs and conditions.

### 10.6. Do Not Alter Error Paths When Only Trying to Align Method Names

When refactoring, verify:

- Does invalid input throw before or after touching storage?
- Is **NOT_FOUND** kept distinct from **FORBIDDEN** or **UNAVAILABLE**?
- Does one provider throw synchronously when registering a callback while the other rejects a Promise?
- Are there rollbacks, cleanups, **finally** blocks, logging, or metrics before/after errors?
- On retry, could it produce duplicate output, send two emails, or charge twice?

Do not bundle an **error-handling bug fix** into a change labeled "Rename Method" without tests and explicit business intent.

## 11. Designing an Interface That Is Just Sufficient

### 11.1. Start from the Existing Use Case

The report consumer in our example needs to:

1. Choose CSV or JSON.
2. Pass a normalized list of `LearnerProgress`.
3. Receive an artifact with body and metadata for download.

Thus, the **ProgressExporter.export(rows)** interface has a clear purpose. An interface like the following is overly broad when there is no demand for it:

~~~typescript
interface EverythingReportEngine {
  export(rows: readonly LearnerProgress[]): ProgressReportArtifact;
  uploadToCloud(): Promise<void>;
  emailToLearner(): Promise<void>;
  createDashboardChart(): unknown;
  generatePdf(): Uint8Array;
}
~~~

Forcing CSV/JSON implementations to implement unrelated methods easily leads to **NotSupported**, fake **null** values, or no-op logic, making the contract unreliable.

### 11.2. Method Names Must Express Behavior

Names like **run**, **handle**, **process**, and **doWork** poorly describe a use case outside context. **ProgressExporter.export** makes sense because the interface name clarifies the role; **CourseCatalog.findById** clarifies lookup; **PaymentCapture.capture** clarifies a payment state change.

There is no need to turn every method into **execute**. Names must reflect the **shared promise**, not merely match data types.

### 11.3. Avoid Leaking Provider-Internal Types

~~~typescript
interface LeakyReportExporter {
  export(rows: readonly LearnerProgress[]): {
    vendorResponse?: unknown;
    csvBuffer?: Uint8Array;
    jsonDocumentId?: string;
  };
}
~~~

Callers still must know the concrete exporter to read the right field. The interface looks unified in signature, yet **fails to hide differences the application should not depend on**.

A meaningful artifact DTO or separate small capabilities is clearer. If a provider actually returns a **documentId** rather than a body, recognize that as a different capability—**creating a server-stored document**—rather than forcing it into the same in-memory body generation interface.

### 11.4. Place the Interface Where the Capability Is Consumed

For an application service that swaps exporters, it can depend on **ProgressExporter** named by the application/domain package. Vendor adapters implement that contract.

Do not force an external SDK to know about your internal interface; this avoids inverting dependencies from the domain toward frameworks or vendors.

### 11.5. A Fake Helps Test Orchestration

~~~typescript
class FakeProgressExporter implements ProgressExporter {
  calls: LearnerProgress[][] = [];

  export(
    rows: readonly LearnerProgress[]
  ): ProgressReportArtifact {
    this.calls.push(rows.map(row => ({ ...row })));
    return {
      format: "JSON",
      extension: "json",
      contentType: "application/json",
      body: '{"learners":[]}'
    };
  }
}
~~~

A fake can verify that the use case **called export with the right rows**. It must **not** replace tests for real serializers: the dummy body **{"learners":[]}** does not reflect actual output when input rows exist.

**Do not claim an implementation is correct solely by testing against a fake of the interface.** You need contract tests on real implementations and integration tests where files are exported.

## 12. Step-by-Step Migration Process

### Step 1 — List Concrete Classes and Real Consumers

Record which classes are interchangeable, where they are selected, which callers contain mapping branches, which APIs are public or part of an SDK, and which plugins might load implementations dynamically.

**Seeing zero usages in a single repository** does not prove there are no external consumers.

### Step 2 — Write Down the Shared Behavioral Promise

For exporters, specify **input, output, metadata, ordering, escaping, mutation, errors, sync/async, and size limits**. For providers with I/O, specify when an operation counts as succeeded and whether retries are safe.

### Step 3 — Document Differences That Must Be Preserved

CSV differs from JSON in format; local caches differ from remote stores in latency and failure modes; email differs from SMS in content and delivery semantics. Do not force everything into one contract simply because caller code looks similar.

### Step 4 — Put Tests in Place Before Moving Code

Write regression/characterization tests for confirmed current behavior and independent expected outputs from requirements. Include empty inputs, special characters, zero values, errors, and side effects.

### Step 5 — Choose the Change with the Fewest Layers

If only names differ and you own the classes: **Rename Method**. If swapping behind one type is needed: **Extract Interface/port**. If you do not own the API: **Adapter**. If the real difference lies in who owns a decision: **Move Method** first.

### Step 6 — Centralize Implementation Selection

A map **CSV/JSON → ProgressExporter** or a concise switch at the composition root may be enough. The goal is not necessarily to eliminate every switch, but so **consumers do not need to know method details of concrete exporters**.

### Step 7 — Migrate Callers in Batches

Move web controllers, CLIs, batch jobs, and tests to the new contract. If an old facade must remain, have it delegate to the new source so two implementations of the same rule are not maintained in parallel.

### Step 8 — Protect Compatibility

For published APIs, use deprecation, versioning, and policy-compliant migration. While old methods still have supported consumers, do not delete them merely because internal tests pass.

### Step 9 — Review Operational Risks

Check content type, encoding, file extension, schema, timeouts, output limits, retries, idempotency, access permissions, sensitive data, and performance. These differences may be invisible in interface-level unit tests.

### Step 10 — Evaluate Against a Real New Requirement

For example, when a real requirement arrives to add XML: does it require only a new exporter and wiring in one place? Or must many consumers change because they still know each format's return shape? If XML requires streaming, is the current in-memory contract sufficient?

**Do not write an imaginary XML exporter** just to prove the architecture is "extensible" when there is no real use case.

## 13. Choosing a Refactoring Technique by Root Cause

| Verified Signal | Candidate Technique | Expected Benefit | Warning |
| --- | --- | --- | --- |
| Two classes have the same behavior, differ only in method name, and are internally owned. | **Rename Method / Change Function Declaration**. | Clients use the same name/signature with minimal abstraction. | Public API or parameter semantics may be affected. |
| Classes are interchangeable options for a use case. | **Extract Interface / Introduce Port**. | Consumers depend on the shared capability. | Interface becomes too wide, or shared name hides different meanings. |
| Classes belong to an unmodifiable SDK/vendor. | **Adapter**. | Translation at the boundary while preserving the original API. | Swallowing errors, altering timing, or adding pointless wrappers. |
| Similar logic lives outside the data owner. | **Move Method / Extract Function**. | Centralizes meaningful rules. | Placing I/O in the wrong layer or growing a God Object. |
| Multiple classes share a stable algorithm. | **Composition** or selective **Extract Superclass**. | Reuses shared parts. | Base class with flags, hooks, and `NotSupported` methods. |
| Concrete classes are selected at multiple callers. | **Small factory / Record / DI wiring**. | Centralizes implementation selection. | Premature, unnecessary plugin/registry frameworks. |
| Only part of the capability is shared. | **Interface Segregation**. | Avoids forcing classes to implement unsupported operations. | Artificially wide "EverythingInterface". |
| Vendor return shapes and errors differ. | **Normalize DTO/Result in adapter**. | Clients avoid handling raw APIs directly. | Losing error details or altering semantics. |
| Two classes have no substitution use case. | **Keep distinct interfaces** with clear names. | Avoids fake abstractions. | Forcing them together purely over syntactic similarity. |

There is no rule saying **"Alternative Classes → must use inheritance"**. Inheritance is one possible implementation mechanism, not the cause or goal of refactoring.

## 14. Relationship to Other Code Smells

| Code Smell | Overlap with Inconsistent Interfaces | Distinction to Keep in Mind |
| --- | --- | --- |
| **Alternative Classes with Different Interfaces** | Options for the same capability have unintentionally different interfaces. | Focuses on **shared promises and substitutability**, not identical implementations. |
| **Duplicate Code** | Callers copy mapping logic, or classes duplicate the same rule. | Similar-looking code can belong to independent policies. |
| **Shotgun Surgery** | Adding a provider/format forces edits across callers just to change call patterns. | A new integration may legitimately need its own tests and mappings. |
| **Repeated Switches** | Multiple places switch on format to call different methods. | A single switch at the composition root can be reasonable. |
| **Feature Envy** | Callers inspect many internal fields of an exporter/provider to compute values themselves. | Not every adapter method should be moved into a domain object. |
| **Inappropriate Intimacy** | Callers know payload/response internals of each concrete class. | An adapter reading SDK schemas is intentional boundary coupling. |
| **Middle Man** | Wrapping classes with pass-through wrappers that do not reduce dependencies. | An adapter that genuinely adapts contracts has real value. |
| **Speculative Generality** | Creating hierarchies/factories/registries for unrequested variants. | A small port used to swap real implementations can be appropriate. |
| **Large Class** | An `ExportManager` bundles file export, email, auth, upload, and analytics. | A small coordinator class is not automatically a Large Class. |
| **Primitive Obsession** | Format/provider accepts arbitrary strings prone to typos. | Unions/enums and parsers do not automatically unify errors or behavior. |
| **Data Clumps** | Input groups travel together but are passed in different orders across classes. | A meaningless parameter object can make an API harder to understand. |
| **Global Data** | A mutable global registry lets tests or requests alter mappings for each other. | An immutable process-scoped format map can be reasonable. |

A good refactoring can reduce **multiple symptoms at once**: moving duplicated conversions from callers into an adapter reduces Duplicate Code, Repeated Switches, and Inappropriate Intimacy. Yet you do not need three separate abstractions just because three smell names apply.

## 15. Evidence and Metrics for Prioritization

| Evidence / Metric | What It Can Support | What It Does Not Prove Alone |
| --- | --- | --- |
| **Branch sites switching on concrete type** | Finding where callers must know concrete implementations. | That every switch must be removed. |
| **Duplicated mapping wrappers** | Identifying conversions that can be centralized. | That every wrapper is unnecessary. |
| **Churn/co-change when adding a format** | Scope of changes caused by lacking a shared contract. | That changing many files is guaranteed to be a code smell. |
| **Bugs from forgotten metadata/error mapping** | Concrete impact of scattered conversions. | That an interface alone will eliminate bugs. |
| **Cost of building test fakes** | Difficulty of substituting current dependencies. | That having fakes always requires a new interface. |
| **Pre/post-condition differences** | Detecting classes that cannot share a broad contract. | That identical method names guarantee identical semantics. |
| **Count of `NotSupported` methods** | Possible signal that an interface is too broad. | That all capability negotiation is wrong. |
| **Public API usages** | Risk of breaking changes when renaming. | That internal grep finds every external consumer. |
| **Contract/integration test coverage** | Confidence during migration. | That high coverage proves behavior is correct. |
| **Latency/memory/limits per implementation** | Real substitutability in production. | That identical return types mean identical load or performance. |

There is no rigid threshold like **"three differently named methods equals a smell"**. A transaction-loss bug caused by two adapters reporting success differently deserves higher priority than a method naming mismatch with no shared caller.

## 16. Comparison Scenarios

### Scenario A — Two Formatters Differ Only in Name

**PlainFormatter.toText** and **UppercaseFormatter.format** both take a string, return a string, have no side effects, and are selected by the UI.

**Assessment:** You can Rename Method, and Extract Interface only if callers need to swap them through a single type. No multi-level base hierarchy is needed.

### Scenario B — Two Course Data Sources

DB returns **Course | null**, while remote API returns **Promise<Result>** and can time out.

**Assessment:** Share a port only when lookup intent is truly the same. The adapter normalizes NOT_FOUND without swallowing network errors; verify sync/async and consistency semantics.

### Scenario C — Two Classes Share Only the Word "save"

**DraftService.saveDraft** saves a draft; **PaymentService.capture** captures funds.

**Assessment:** Not two implementations of the same capability. A shared **process** method name would easily obscure critical side effects.

### Scenario D — Exporters Already Unified

CSV and JSON both implement **export(rows)** returning artifacts with proper metadata, and implementation selection is centralized in one place.

**Assessment:** Different internal algorithms and outputs are expected; no further refactoring is needed just to make internals look alike.

### Scenario E — Unmodifiable Notification SDK

The SDK uses **push(payload)** while the application needs **send(message)**.

**Assessment:** An adapter can help. You must define whether "send succeeded" means accepted by the provider or received by the user, along with timeouts, retries, and error mapping.

### Scenario F — Interface Forces Every Class to Support Preview

The CSV exporter has no preview, but the base interface requires **preview()**, so it returns null.

**Assessment:** The interface may be too broad. Split **Exportable/Previewable** or model capabilities explicitly; do not imply null means an empty preview.

### Scenario G — Two Exporters Return Different Ordering

Exporter A preserves input order; exporter B automatically **sorts** by `learnerId`.

**Assessment:** Unifying signatures is not enough. If the contract requires preserving order, B violates it; fix the behavior or make intentional differences explicit.

### Scenario H — Metadata Duplicated Across Callers

Web controller, CLI, and job all duplicate the same format → content type/extension mapping.

**Assessment:** Moving proper metadata into **ProgressReportArtifact** and centralizing handling can reduce duplication and errors. Verify HTTP Content-Disposition and encoding at the boundary.

### Scenario I — CSV Contains Untrusted Data

`learnerId` may be interpreted as a formula by spreadsheet software.

**Assessment:** Syntactically valid CSV quoting does not prevent formula injection. A dedicated policy tailored to spreadsheet consumers and security tests are required; an interface refactor does not address this.

### Scenario J — Local Cache and Remote Cache

Local **get(id)** returns synchronously; remote **fetch(id)** returns a Promise.

**Assessment:** You can standardize on Promise if use cases accept async, but you must check errors, latency, cache consistency, and cancellation; do not pretend remote calls are synchronous.

### Scenario K — Published Public API Already in Use

The package exports **JsonGenerator.generateDocument** for partners. Internal code wants to use **ProgressExporter.export**.

**Assessment:** Keep an adapter/shim and deprecation path. Zero internal search usages do not prove no external consumers exist.

### Scenario L — Two Different Units of Measurement

Provider A returns `durationMinutes`, B returns `durationSeconds`, and both methods are named **getDuration**.

**Assessment:** The interfaces match syntactically, but semantics do not. Normalize units and test boundaries; avoid unitless numbers.

### Scenario M — Bloated Abstract Base Class

A team creates `AbstractReportEngine` with 15 hooks and several `NotSupported` methods just so CSV and JSON share **export**.

**Assessment:** Risk of Speculative Generality and Refused Bequest. A small interface with composition is more suitable when there is no stable shared algorithm.

### Scenario N — Rate-Limit Errors

Provider A returns errorCode `RATE_LIMIT`, while B throws `TooManyRequests`.

**Assessment:** An adapter can normalize errors, but must preserve retry timing and distinct error semantics. Do not catch all errors and return `false`.

### Scenario O — Callback API vs. Promise API

Provider A invokes `callback(error, data)`, while B returns a Promise.

**Assessment:** A Promise adapter must guard against double callback invocation, synchronous throws during registration, and timeouts/cancellation if needed. Renaming the method is insufficient.

### Scenario P — Two Exporters with Separate Data Policies

A publicly shared exporter must anonymize learners, while an internal audit exporter retains learner identifiers.

**Assessment:** This is not merely a format difference. Authorization, data minimization, and possibly separate use cases or permission-checked inputs are required; a shared interface cannot replace a data policy.

## 17. Self-Check Exercises

### Exercise 1 — Differing Only in Method Name

Two classes **PlainFormatter.toText(label)** and **TitleCaseFormatter.format(label)** both accept a string, return a string, and have no side effects.

**Question:** If they are interchangeable options, what is the smallest change?

**Hint:** Align the method name such as **format**, then add a small interface only if callers need to swap implementations. Do not build a hierarchy just for renaming.

### Exercise 2 — Shared Promise of an Exporter

A CSV writer returns a string; a JSON generator returns an object containing `text`. Both generate a report from the same list.

**Question:** Should the shared contract be "same body" or "produce a report artifact"?

**Hint:** An artifact contains format, metadata, and body; CSV and JSON bodies differ intentionally.

### Exercise 3 — Two Non-Equivalent Operations

**authorizePayment(amount)** and **capturePayment(authorizationId)** both belong to payments.

**Question:** Should they be combined into **processPayment** with an optional-fields object?

**Hint:** Not merely because they are in the same domain. Keep each step's preconditions and side effects clear; an ambiguous optional object can cause payment bugs.

### Exercise 4 — Not Owning the Legacy API

A public library exposes **makeCsv(rows)**; the use case wants a unified **export(rows)**.

**Question:** Should you change the public API immediately or use an Adapter?

**Hint:** An Adapter is usually helpful for preserving compatibility; consider versioning, consumers, and contract tests.

### Exercise 5 — Invalid Runtime Format

HTTP sends **format: "XML"**, but the handler casts it to **ReportFormat**.

**Question:** Does TypeScript prevent runtime errors?

**Hint:** No; external values must be parsed/validated and errors returned according to the contract.

### Exercise 6 — What Must CSV and JSON Preserve?

CSV has a header, JSON has a `learners` field; the data contains two learners.

**Question:** Which shared invariants should be tested?

**Hint:** Learner set and order, numeric counts, no input mutation, and accurate metadata; body varies by format.

### Exercise 7 — Zero Value Replaced

An adapter writes **completedLessons: source.completed || 1**.

**Question:** Why is this wrong when completed lessons is `0`?

**Hint:** `0` is falsy and becomes `1`. Only use defaults when confirmed by the contract, and distinguish `null`/`undefined` from `0`.

### Exercise 8 — Timeout Turned into Null

A `RemoteCatalog` adapter catches all errors and returns `null` like `DbCatalog`.

**Question:** What is the consequence?

**Hint:** Infrastructure errors get misinterpreted as missing data. Separate `NOT_FOUND` from system errors explicitly.

### Exercise 9 — Overly Broad Interface

Every exporter must implement **export**, **preview**, **upload**, and **sendEmail**, though CSV only needs `export`.

**Question:** What solution should you choose?

**Hint:** Interface Segregation or splitting use cases; avoid forcing `NotSupported` methods.

### Exercise 10 — Is a Plugin Registry Needed?

An application has two exporters, one format-selection site, and no plugin use case.

**Question:** Is a complex dynamic discovery/DI framework needed?

**Hint:** Not without evidence. A `Record` or switch at the composition root is enough.

### Exercise 11 — Same `Promise<void>` with Different Meanings

Two senders share **send(message): Promise<void>**; A resolves when the provider accepts, B resolves when the recipient reads.

**Question:** Are they interchangeable yet?

**Hint:** Not necessarily. Their contracts for completion timing and delivery status differ.

### Exercise 12 — Converting Sync to Promise

One exporter is sync and the other is async. The team standardizes the method to return a Promise.

**Question:** What should be tested before migrating?

**Hint:** `await` usage, rejection/throw timing, timeouts, side effects, cancellation, and invocation order.

### Exercise 13 — Public API with External Consumers

Internal grep finds no references to **makeCsv**, yet the package has published it.

**Question:** Can it be deleted immediately?

**Hint:** No. Verify external consumers, deprecation, semver, and migration plans.

### Exercise 14 — Same Return Type, Different Units

Two methods are both **getDuration(): number**, one returning minutes and one returning seconds.

**Question:** Are the interfaces equivalent yet?

**Hint:** Not yet; normalize units, use meaningful names, and test conversions.

### Exercise 15 — Two Repositories with Different Roles

`UserRepository` finds users; `AnalyticsRepository` aggregates learning sessions.

**Question:** Is this Alternative Classes with Different Interfaces?

**Hint:** Not just because both are repositories; there is no evidence they substitute for each other in a use case.

### Exercise 16 — Reduced Coupling, Wrong Output

Previously adding a format required editing six callers; now it only takes adding a class + wiring, yet one exporter drops the `requiredLessons` field.

**Question:** Is the refactoring complete?

**Hint:** Coupling may be reduced, but the data contract is broken. You need expected-output tests for each implementation.

### Exercise 17 — CSV Formula Injection

`CsvProgressExporter` quotes `learnerId` syntactically correctly, yet users opening the file in a spreadsheet could trigger formulas.

**Question:** Does standardizing the interface solve this?

**Hint:** No. A dedicated untrusted-data handling policy for spreadsheet consumers and separate security tests are needed.

### Exercise 18 — Two Formats with Different Data Visibility Permissions

A public report must anonymize learners, while an internal audit report retains `learnerId`.

**Question:** Should both be merged completely into one interface without mentioning permissions?

**Hint:** Authorization and data minimization are required, possibly splitting use cases or using permission-checked inputs; formats do not replace data policies.

## 18. Diagnostic Note Template for Code Reviews

| Item | What to Record and Verify |
| --- | --- |
| **Classes being compared** | Which modules, SDKs, or teams own Class A/B/C? |
| **Shared capability** | Which use case chooses between them interchangeably? What is the shared promise? |
| **Current interfaces** | Where do method names, parameters, return shapes, errors, sync/async, and side effects differ? |
| **Input domain** | Do they share validation, supported data, size limits, permissions, and preconditions? |
| **Postconditions** | How do outputs preserve data, ordering, units, metadata, and state? |
| **Intentional differences** | Format, provider, capability, lifecycle, transaction, performance, permissions? |
| **Affected callers** | How many places manually switch or convert input/result/error? |
| **Ownership/API** | Can the original classes be edited? What public APIs, plugins, and external consumers exist? |
| **Counter-evidence** | Are these actually two independent responsibilities or two distinct result types? |
| **Minimal solution** | Rename, Extract Interface, Adapter, Move Method, segregate, or keep as-is? |
| **Migration risks** | Unknown input, zero values, null/error, timeouts, side effects, idempotency, content type? |
| **Tests** | Shared contract, per-implementation expected output, integration, compatibility, and sensitive data? |
| **Success criteria** | Callers do not need concrete APIs unnecessarily, outputs are accurate, no bloated base class created. |

## 19. Six Summary Questions for a PR

1. **Is there real substitutability?** Do both classes serve the same use case, or do they merely look similar?
2. **What does a shared contract truly promise?** State preconditions, postconditions, errors, side effects, and lifecycle explicitly.
3. **Which differences must be preserved?** Format, vendor, security, streaming capability, consistency, and operational limits.
4. **What is the fewest-layers solution?** Rename if only names differ; Adapter for external APIs; small interface when callers need substitutability.
5. **Do tests protect both shared and specific behaviors?** Preserving output, metadata, errors, inputs, and public contracts.
6. **Does it reduce coupling rather than just changing appearance?** When a new class is added, do unrelated consumers still have to understand specific methods/responses?

If you cannot answer questions 1–2 yet, **do not rush to standardize the API**. Clarify the meaning of the work before picking a pattern.

## Key Takeaways

- **Alternative Classes with Different Interfaces** matters when classes **genuinely perform the same job from the consumer's perspective**, yet force consumers to learn multiple calling conventions and result conversions unnecessarily.
- **Identical method names do not mean identical contracts.** Preconditions, outputs, units, errors, side effects, async behavior, and operational limits all matter.
- **Unify what is shared, preserve what differs.** CSV and JSON both produce report artifacts, but body, content type, and extension must follow each format.
- **Pick the smallest fitting solution:** Rename Method for naming drift; Extract Interface/port when substitution is needed; Adapter when you do not own the API; capability segregation when classes do not support the same features.
- **Do not merge distinct responsibilities** such as authorize/capture or export/streaming just to eliminate signature differences.
- **Do not hide errors behind generic fallbacks.** A timeout is not `NOT_FOUND`; do not turn `0` into a default; a resolved Promise does not necessarily mean side effects are complete.
- **Protect with dual testing:** shared contract tests for all implementations and per-format/provider expected-result tests. Unit tests do not replace migration/integration checks.
- **Measure success by behavior and maintenance cost**, not merely by the number of interfaces or renamed methods.

When you see two classes "doing roughly the same thing", ask: **"Are they truly alternatives for the same capability?", "Which API differences are accidental and which carry meaning?", "What is the smallest contract that lets callers stay unaware of implementations while preserving exact results?"**. Answering from context, tests, and API ownership lets you fix inconsistent interfaces without introducing forced abstractions or losing critical class guarantees.
