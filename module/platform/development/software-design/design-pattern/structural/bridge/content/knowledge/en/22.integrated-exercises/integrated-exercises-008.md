# Self-Assessment Criteria Through One Request to Add an Abstraction and One Request to Add an Implementation

One way to check whether a Bridge design truly separates two dimensions of variation is to introduce two independent change requests: **adding a new abstraction type** and **adding a new concrete implementor**. If each request extends only its corresponding side while the other side continues working through the shared contract, the Bridge boundary is meaningful. If one change forces modifying a slew of classes on the other dimension, revisit the contract or class responsibilities.

This hands-on exercise uses a report export system. The abstraction side describes report types and content generation rules. The implementation side decides how content is rendered into output. We will evaluate two separate changes:

1. Adding InventoryReport to export stock reports using existing renderers.
2. Adding JsonReportRenderer to export JSON using existing report types.

These two requests form two symmetric tests for Bridge. The lesson provides the baseline structure, how to carry out each change, scoring criteria, and signs that the design has slipped back into tight coupling.

## 1. Baseline structure for self-assessment

Suppose the system already has InvoiceReport and AuditReport types, along with two export formats: PDF and HTML. The Bridge structure can be described as follows:

~~~mermaid
classDiagram
    class Report {
        <<Abstraction>>
        -ReportRenderer renderer
        #createData() ReportData
        +export() String
    }
    class InvoiceReport {
        <<Refined Abstraction>>
    }
    class AuditReport {
        <<Refined Abstraction>>
    }
    class ReportRenderer {
        <<Implementor>>
        +render(data) String
    }
    class PdfReportRenderer {
        <<Concrete Implementor>>
    }
    class HtmlReportRenderer {
        <<Concrete Implementor>>
    }
    Report <|-- InvoiceReport
    Report <|-- AuditReport
    Report --> ReportRenderer : composition
    ReportRenderer <|.. PdfReportRenderer
    ReportRenderer <|.. HtmlReportRenderer
~~~

Role of each component:

- Report is the **Abstraction**. It holds a ReportRenderer reference, orchestrates the export operation, and asks subclasses to create report data.
- InvoiceReport and AuditReport are **Refined Abstractions**. They hold the data and rules specific to each report type.
- ReportRenderer is the **Implementor**. It defines the shared contract for rendering data into output.
- PdfReportRenderer and HtmlReportRenderer are **Concrete Implementors**. They fulfill the contract in their specific format.
- ReportData is the neutral data passed across the boundary. It depends on neither concrete report classes nor rendering libraries.

Minimal baseline code can use Java 17:

~~~java
import java.util.List;
import java.util.Objects;

record ReportData(String title, List<String> lines) {
    ReportData {
        Objects.requireNonNull(title);
        lines = List.copyOf(lines);
    }
}

interface ReportRenderer {
    String render(ReportData data);
}

abstract class Report {
    private final ReportRenderer renderer;

    protected Report(ReportRenderer renderer) {
        this.renderer = Objects.requireNonNull(renderer);
    }

    protected abstract ReportData createData();

    public final String export() {
        return renderer.render(createData());
    }
}
~~~

InvoiceReport, AuditReport, PdfReportRenderer, and HtmlReportRenderer implement both sides according to this contract. The example may use string-based mock renderers to keep focus on the Bridge structure; in a real application, renderers call PDF or HTML generation libraries.

An example of an existing report class:

~~~java
final class InvoiceReport extends Report {
    private final String invoiceNumber;
    private final String customer;
    private final long total;

    InvoiceReport(ReportRenderer renderer, String invoiceNumber,
                  String customer, long total) {
        super(renderer);
        this.invoiceNumber = Objects.requireNonNull(invoiceNumber);
        this.customer = Objects.requireNonNull(customer);
        this.total = total;
    }

    @Override
    protected ReportData createData() {
        return new ReportData("Invoice " + invoiceNumber, List.of(
                "Customer: " + customer,
                "Total amount: " + total + " VND"));
    }
}
~~~

The key point is that InvoiceReport accepts only ReportRenderer. It does not need to know whether the concrete renderer is PDF or HTML.

## 2. Change request A: adding a new Abstraction

The product team submits a request:

> We need to export an inventory report. The report must show the selected warehouse, total item count, and number of items below the safety threshold. The inventory report must be exportable in the currently supported formats.

This is a change on the abstraction side because it adds a new type of business content. It does not add a new output representation.

### 2.1. Analyzing the request

Before editing code, determine:

| Question | Expected answer |
|---|---|
| Which axis does the new variant belong to? | Abstraction — report type |
| What is its specific data? | Warehouse code, total item count, items below threshold |
| Does the implementor contract need to change? | No, ReportRenderer.render(ReportData) is sufficient |
| Do existing PDF renderers need modification? | No |
| Do existing HTML renderers need modification? | No |
| What needs to be tested? | ReportData creation rules and pairing with existing renderers |

Ask yourself: when adding InventoryReport, does any renderer need to know the class name InventoryReport? The answer must be no. Renderers receive only ReportData with a neutral title and list of lines.

### 2.2. Adding the Refined Abstraction

The new class extends Report, holds its own data, and implements createData():

~~~java
final class InventoryReport extends Report {
    private final String warehouseCode;
    private final int itemCount;
    private final int belowSafetyThreshold;

    InventoryReport(ReportRenderer renderer, String warehouseCode,
                    int itemCount, int belowSafetyThreshold) {
        super(renderer);
        this.warehouseCode = Objects.requireNonNull(warehouseCode);
        if (warehouseCode.isBlank()
                || itemCount < 0
                || belowSafetyThreshold < 0
                || belowSafetyThreshold > itemCount) {
            throw new IllegalArgumentException("Invalid inventory report data");
        }
        this.itemCount = itemCount;
        this.belowSafetyThreshold = belowSafetyThreshold;
    }

    @Override
    protected ReportData createData() {
        return new ReportData("Inventory Report " + warehouseCode, List.of(
                "Total items: " + itemCount,
                "Items below safety threshold: " + belowSafetyThreshold));
    }
}
~~~

There is no need to add renderInventoryPdf() or renderInventoryHtml() to the interface. Nor is there any need to create InventoryPdfReport or InventoryHtmlReport. Renderer selection continues to happen at instantiation time:

~~~java
ReportRenderer pdf = new PdfReportRenderer();
ReportRenderer html = new HtmlReportRenderer();

Report inventoryAsPdf =
        new InventoryReport(pdf, "WH-01", 850, 24);
Report inventoryAsHtml =
        new InventoryReport(html, "WH-01", 850, 24);

String pdfOutput = inventoryAsPdf.export();
String htmlOutput = inventoryAsHtml.export();
~~~

Two instances of the same InventoryReport type use two different implementors. The report class contains no `if` branches to choose formats.

### 2.3. Testing the request to add an Abstraction

A unit test can pass a fake renderer to verify the data produced by InventoryReport:

~~~java
final class RecordingRenderer implements ReportRenderer {
    private ReportData received;

    @Override
    public String render(ReportData data) {
        received = data;
        return "captured";
    }

    ReportData received() {
        return received;
    }
}

@Test
void inventoryReportCreatesExpectedData() {
    RecordingRenderer renderer = new RecordingRenderer();
    Report report = new InventoryReport(renderer, "WH-01", 850, 24);

    assertEquals("captured", report.export());
    assertEquals("Inventory Report WH-01", renderer.received().title());
    assertTrue(renderer.received().lines()
            .contains("Items below safety threshold: 24"));
}
~~~

Next, run targeted integration tests to confirm the inventory report works with PDF and HTML renderers. Unit tests with a fake focus on abstraction responsibilities; integration tests verify both sides collaborate properly.

### 2.4. Passing criteria for change A

| Criterion | Met when |
|---|---|
| Right axis | InventoryReport is the new refined abstraction |
| Right data | Inventory fields and validation rules live inside the report class |
| Right dependency | Constructor accepts ReportRenderer, not PdfReportRenderer or HtmlReportRenderer |
| Contract preserved | No need to add Inventory-specific methods to ReportRenderer |
| Backends untouched | Existing PDF and HTML continue working without knowing the new class |
| Testing | Unit tests cover data creation and pairing tests cover existing renderers |

If adding a report type forces modifying every renderer, check whether the contract accepts concrete report types or contains `instanceof` branches. That is a sign the implementation side knows too much about the abstraction.

## 3. Change request B: adding a new Concrete Implementor

The operations team submits the second request:

> Several external systems need to receive reports in JSON format. Add a JSON renderer so existing report types can export JSON without rewriting each report's content-generation logic.

This is a change on the implementation side because it adds a new output representation. It does not add a new business report type.

### 3.1. Analyzing the request

| Question | Expected answer |
|---|---|
| Which axis does the new variant belong to? | Implementation — export format |
| What is the new behavior? | Convert ReportData into JSON |
| Does the implementor contract need to change? | No, if ReportData already holds sufficient data |
| Does InvoiceReport need modification? | No |
| Does AuditReport need modification? | No |
| What needs to be tested? | JSON renderer contract and selected pairings with existing abstractions |

Key test: JsonReportRenderer must not check whether data came from an invoice or an audit. It processes only the title and lines in ReportData.

### 3.2. Adding the Concrete Implementor

The JSON class implements ReportRenderer. The example below builds an object with two fields, title and lines, and escapes special characters so the output is valid JSON:

~~~java
final class JsonReportRenderer implements ReportRenderer {
    @Override
    public String render(ReportData data) {
        Objects.requireNonNull(data);
        StringBuilder json = new StringBuilder();
        json.append("{\"title\":\"")
                .append(escape(data.title()))
                .append("\",\"lines\":[");

        for (int i = 0; i < data.lines().size(); i++) {
            if (i > 0) {
                json.append(',');
            }
            json.append('"')
                    .append(escape(data.lines().get(i)))
                    .append('"');
        }

        return json.append("]}").toString();
    }

    private String escape(String value) {
        StringBuilder escaped = new StringBuilder();
        for (int i = 0; i < value.length(); i++) {
            char ch = value.charAt(i);
            switch (ch) {
                case '"' -> escaped.append("\\\"");
                case '\\' -> escaped.append("\\\\");
                case '\b' -> escaped.append("\\b");
                case '\f' -> escaped.append("\\f");
                case '\n' -> escaped.append("\\n");
                case '\r' -> escaped.append("\\r");
                case '\t' -> escaped.append("\\t");
                default -> {
                    if (ch < 0x20) {
                        escaped.append(String.format("\\u%04x", (int) ch));
                    } else {
                        escaped.append(ch);
                    }
                }
            }
        }
        return escaped.toString();
    }
}
~~~

In a production project, use a proven JSON library instead of writing a general-purpose serializer manually. The snippet above illustrates only a minimal contract with strings and a list of strings. It does not replace libraries handling numbers, booleans, nested objects, null, schemas, or full Unicode policies.

### 3.3. Using the new renderer with existing abstractions

There is no need to modify InvoiceReport or AuditReport. Simply inject the new renderer when creating objects:

~~~java
ReportRenderer json = new JsonReportRenderer();

Report invoiceAsJson =
        new InvoiceReport(json, "INV-2026-018", "Tran Binh", 1_800_000L);
Report auditAsJson =
        new AuditReport(json, "2026-Q4", 148);

String invoiceJson = invoiceAsJson.export();
String auditJson = auditAsJson.export();
~~~

This is the symmetric test to change A. Previously, a new abstraction used old renderers. This time, a new renderer uses old abstractions. Both changes are wired through the same contract.

### 3.4. Testing the request to add an Implementor

ReportRenderer contract tests should run on JsonReportRenderer. JSON-specific checks can verify:

- Title and each line appear in the proper fields.
- Double quotes, backslashes, and newline characters are escaped.
- An empty list produces an empty JSON array.
- Input data is not mutated.
- Invalid data is rejected per contract.

JSON-focused test example:

~~~java
@Test
void jsonRendererEscapesSpecialCharacters() {
    ReportRenderer renderer = new JsonReportRenderer();
    ReportData data = new ReportData(
            "Report \"test\"",
            List.of("First line", "Path C:\\reports"));

    String json = renderer.render(data);

    assertTrue(json.contains("\\\"test\\\""));
    assertTrue(json.contains("C:\\\\reports"));
}
~~~

In a real application, parse the output with a JSON library and inspect the data structure rather than relying solely on `contains`. Substring checks are helpful for short examples, yet do not prove the entire output is valid JSON.

### 3.5. Passing criteria for change B

| Criterion | Met when |
|---|---|
| Right axis | JsonReportRenderer is the new concrete implementor |
| Right contract | Class implements ReportRenderer without adding dependencies on concrete reports |
| Right responsibility | Converts ReportData to JSON without computing business data itself |
| Abstractions untouched | InvoiceReport and AuditReport require no modifications |
| No combined classes | Does not generate InvoiceJsonReport or AuditJsonReport |
| Testing | Includes contract tests and integration tests for key report types |

If adding JSON support forces modifying every report class, check whether the abstraction is generating JSON itself or inspecting concrete renderers. Data formatting must belong to the implementor.

## 4. Comparing the two change requests

The two requests should lead to two distinct sets of changes:

| Item | Adding InventoryReport | Adding JsonReportRenderer |
|---|---|---|
| Extended axis | Abstraction | Implementation |
| New component | Refined Abstraction | Concrete Implementor |
| Shared contract | Unchanged | Unchanged |
| Existing classes on opposite side | Existing renderers unchanged | Existing reports unchanged |
| Specific data | Warehouse code, item count, safety threshold | JSON representation structure |
| Primary tests | Report data and business rules | Renderer contract and valid JSON |
| Sample pairing | Inventory + PDF/HTML | Invoice/Audit + JSON |

Matrix after both changes:

| Abstraction / Implementor | PDF | HTML | JSON |
|---|---|---|---|
| InvoiceReport | Yes | Yes | Yes |
| AuditReport | Yes | Yes | Yes |
| InventoryReport | Yes | Yes | Yes |

Three report types and three renderers yield nine combinable pairs. We added only one refined abstraction and one concrete implementor, without creating nine combined classes.

## 5. Self-assessment rubric

Score each criterion from 0 to 3:

- **0 — Fail:** fails to identify responsibilities or the change breaks the structure.
- **1 — Partial:** identifies the idea correctly yet retains concrete dependencies or lacks tests.
- **2 — Pass:** sound design with appropriate tests, with a few points left to clarify.
- **3 — Strong:** clear boundaries, independent changes, and tests proving the contract and combinability.

| Criterion | Score 0–3 | Required evidence |
|---|---:|---|
| Identifying both axes |  | Clearly states business variation and execution variation |
| Adding abstraction on the right side |  | Adds only refined abstraction and needed business data |
| Adding implementor on the right side |  | Adds only concrete implementor adhering to contract |
| Neutral contract |  | No concrete report class names or backend APIs in shared contract |
| Wiring via composition |  | Constructor accepts the implementor interface |
| No combined classes |  | No classes such as InventoryPdfReport or InvoiceJsonReport |
| Testing each side |  | Abstraction unit tests and implementor contract tests |
| Testing collaboration |  | Integration tests for key pairs |
| Handling capabilities |  | Unsupported combinations modeled and rejected with clear errors |
| Extensibility |  | Each new request does not force modifying the other side |

The maximum total score is 30. Reference thresholds:

| Total score | Evaluation |
|---:|---|
| 0–14 | Needs boundary redesign and re-running both change tests |
| 15–21 | Recognizes Bridge yet retains cross-dependencies or lacks tests |
| 22–26 | Meets requirements; finish remaining weak spots |
| 27–30 | Clear boundaries with strong evidence of independent extensibility |

Do not use the total score to mask severe flaws. If the implementor contract depends directly on InventoryReport, or reports must check `instanceof JsonReportRenderer`, the design fails the Bridge goal even if scores in other categories are high.

## 6. Code inspection checklist after each request

After completing a change, review:

1. The new class sits on the right side: a new business type is a refined abstraction; a new execution mechanism is a concrete implementor.
2. Abstraction depends only on the implementor interface or abstract type.
3. Concrete implementor depends only on the contract and neutral data.
4. No `instanceof` or `switch` on report type inside renderers.
5. No `instanceof` or `switch` on renderer inside report classes.
6. No report-specific methods added to the implementor if the shared contract is already sufficient.
7. No output formatting logic added to refined abstractions.
8. No business rules added to concrete implementors.
9. Factory or composition root is responsible only for selecting and wiring objects.
10. Tests prove the new variant works with at least one existing partner on the other dimension.

One point to consider is capabilities. If a renderer cannot represent a certain report type, do not silently return empty output. Model the set of valid combinations, check at the factory, or use a meaningful capability contract. Rejected combinations must produce clear error messages and be tested separately.

## 7. Signs of an inadequate design

### Adding an abstraction forces modifying all renderers

Bad example:

~~~java
interface ReportRenderer {
    String renderInvoice(InvoiceReport report);
    String renderAudit(AuditReport report);
    String renderInventory(InventoryReport report);
}
~~~

Every new report type changes the interface and forces every renderer to implement another method. The contract now depends on the abstraction tree. Switch to neutral data such as ReportData if that shared model is expressive enough.

### Adding an implementor forces modifying all reports

Bad example:

~~~java
abstract class Report {
    public String export() {
        if (renderer instanceof JsonReportRenderer) {
            return exportJson();
        }
        return exportDefault();
    }
}
~~~

Abstraction knows concrete implementors and holds formatting logic itself. Have it call `renderer.render(createData())` instead.

### Creating one class per pair

Bad example:

~~~java
final class InventoryPdfReport { /* ... */ }
final class InventoryHtmlReport { /* ... */ }
final class InvoiceJsonReport { /* ... */ }
~~~

These classes fuse the two axes back into a single class name. Create InventoryReport and inject the needed renderer.

### Contract too generic or too specific

`render(Object value)` is too generic because every renderer has to cast and guess the data. `renderInventoryPdf(...)` is too specific because it mixes both axes. A good contract describes the exact shared data the abstraction needs to hand over.

## 8. Self-practice exercise: evaluating two new changes

Carry out the following two requests yourself before checking the hints:

**Request C — add abstraction:** add UsageReport to show periodic service usage, including service name, call count, and total volume. The report must be exportable via PDF, HTML, and JSON.

**Request D — add implementation:** add CsvReportRenderer so data analytics systems can read reports as CSV. The renderer must handle delimiters, double quotes, and newlines inside data fields.

For each request, submit:

- New class name and Bridge role.
- New data fields or configuration.
- Which contracts remain unchanged.
- List of files/classes to modify and why.
- Unit tests, contract tests, and integration tests to add.
- An example pairing with an existing variant.

### Self-check hints

- UsageReport is a refined abstraction. It builds ReportData from usage metrics; PDF, HTML, and JSON renderers need no modifications.
- CsvReportRenderer is a concrete implementor. It accepts ReportData; InvoiceReport, AuditReport, InventoryReport, and UsageReport need no modifications.
- CSV must escape values according to format rules: fields containing delimiters, double quotes, or newlines must be enclosed in double quotes; double quotes inside a field are doubled.
- If ReportData cannot yet express a requirement genuinely shared across all renderers, consider an intentional contract change and update contract tests. Do not add fields serving only one backend to every abstraction if they can reside in implementor configuration.

## 9. Completion standards for the exercise

A solution passes when it proves both directions of extension:

**When adding an abstraction:** InventoryReport or UsageReport adds only data and business rules on the abstraction side. Existing renderers receive neutral data and work without knowing the new class name.

**When adding an implementation:** JsonReportRenderer or CsvReportRenderer adds only a new way to fulfill the contract. Existing reports use the new renderer through their constructor without changing business code.

The deliverable should be code demonstrating two separate hierarchies, composition connecting them, a neutral contract, and tests proving the two sides combine cleanly. If a new requirement on one axis forces modifying multiple classes on the other axis, track down concrete dependencies, conditional branches, or misplaced data responsibilities.

Self-assessing Bridge is not just counting classes created, but running the two change tests. A new abstraction must work with existing implementors; a new implementor must work with existing abstractions. When both tests pass with tests as evidence, the design achieves the goal of separating two independent dimensions of variation.
