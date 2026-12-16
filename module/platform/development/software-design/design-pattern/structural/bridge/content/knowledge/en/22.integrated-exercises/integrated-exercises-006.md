# Exercise on Choosing Bridge, Adapter, or Strategy and Explaining by Design Intent

This exercise requires analyzing a system with multiple points of variation, choosing the right pattern, and explaining the decision using **design intent**. Seeing an interface, composition, or runtime object swapping alone is not enough to conclude whether a structure is Bridge or Strategy. Adapter solves a different problem altogether: making an existing API compatible with the contract a client expects.

You will analyze a report export platform, classify each requirement, design the boundaries, and combine all three patterns in a single Java flow.

## Practice objectives

After this exercise, you will be able to:

- Identify two independent dimensions of variation to decide whether Bridge is needed.
- Identify incompatible APIs that need to be converted using Adapter.
- Identify multiple interchangeable algorithms or policies for the same task to use Strategy.
- Explain why swapping dependencies at runtime does not by itself determine the design pattern.
- Combine Bridge, Adapter, and Strategy while keeping each pattern focused on one clear responsibility.
- Test behavior and supported combinations without relying on external libraries.

## Context: report export platform

An enterprise application generates multiple report types and lets users download them in multiple formats. Currently, the application has two report types:

- `SalesReport`: summarizes revenue and order count.
- `AuditReport`: lists audit events in chronological order.

The application needs to support multiple formats:

- Markdown for viewing in a document management system.
- HTML for displaying in a browser.
- PDF in the next phase.

In addition, the organization already has a legacy HTML library. This library takes `String heading` and `String[] rows`, then returns an HTML string. Its API is incompatible with the interface the application wants to use.

Finally, after generating the file, the application can compress the data using one of two policies: no compression or GZIP. The compression policy is configured per download request.

```mermaid
flowchart TD
    Client[Client requests report download]
    Client --> Report[Report type]
    Report --> Document[Neutral ReportDocument]
    Document --> Format[Output format]
    Format --> Bytes[Byte array]
    Bytes --> Compression[Compression policy]
    Compression --> Download[Downloaded file]
    Legacy[Legacy HTML library] -. incompatible API .-> Format
```

Different requirements drive change:

1. The business team may add new report types without wanting to modify every exporter.
2. The platform team may add new formats without wanting to modify the business logic of individual reports.
3. The application must use the legacy HTML library while it cannot yet be replaced.
4. The operations team wants to swap compression algorithms without modifying report generation or rendering logic.

## Part A — Classify on your own before viewing the solution

For each requirement, choose Bridge, Adapter, Strategy, or simple composition. State the design problem, participating components, and reasons for ruling out the other options.

| Scenario | Question to answer |
|---|---|
| A. Both `SalesReport` and `AuditReport` can be exported to Markdown, HTML, or PDF. | What are the two independent dimensions of variation? |
| B. The legacy HTML library accepts `String[]`, while the application requires `ReportExporter.render(ReportDocument)`. | What mismatch between the two APIs needs to be resolved? |
| C. The output file can be kept uncompressed or compressed with GZIP. | Which interchangeable implementations perform the same task? |
| D. A small application has only `SalesReport` and a single `MarkdownExporter`, with no plans for additional variants. | Is a full Bridge hierarchy needed right now? |
| E. A user selects HTML instead of Markdown when downloading a report. | Is runtime selection alone enough to call this Strategy? |

Before reading the solution, write one sentence for each scenario following the template: "Choose ... because the problem to solve is ...; ... is unsuitable because ...".

## Part B — Defining boundaries and roles

An appropriate design for this system can use all three patterns:

| Component | Role | Responsibility |
|---|---|---|
| `ReportView` | Bridge Abstraction | Provides the `generate()` flow and holds `ReportExporter`. |
| `SalesReport`, `AuditReport` | Refined Abstraction | Produces report content according to business rules. |
| `ReportExporter` | Bridge Implementor contract | Defines the operation to render a neutral document. |
| `MarkdownExporter`, `PdfExporter` | Concrete Implementor | Converts the document into the corresponding format. |
| `LegacyHtmlExporterAdapter` | Adapter and Concrete Implementor | Translates `ReportDocument` to the legacy HTML library's API. |
| `CompressionStrategy` | Strategy contract | Defines how to transform a byte array after rendering. |
| `NoCompression`, `GzipCompression` | Concrete Strategy | Implements different compression policies. |
| `ReportDownloadService` | Strategy Context | Delegates compression to the provided strategy. |

```mermaid
classDiagram
    class ReportView {
        <<abstract>>
        -ReportExporter exporter
        +generate() byte[]
        #createDocument() ReportDocument
    }
    class SalesReport
    class AuditReport
    class ReportExporter {
        <<interface>>
        +render(document) byte[]
    }
    class MarkdownExporter
    class LegacyHtmlExporterAdapter
    class LegacyHtmlEngine
    class CompressionStrategy {
        <<interface>>
        +compress(input) byte[]
    }
    class NoCompression
    class GzipCompression
    class ReportDownloadService
    ReportView <|-- SalesReport
    ReportView <|-- AuditReport
    ReportView --> ReportExporter : composition
    ReportExporter <|.. MarkdownExporter
    ReportExporter <|.. LegacyHtmlExporterAdapter
    LegacyHtmlExporterAdapter --> LegacyHtmlEngine : adapts API
    ReportDownloadService --> CompressionStrategy : delegates
    CompressionStrategy <|.. NoCompression
    CompressionStrategy <|.. GzipCompression
```

Bridge sits between the report-type hierarchy and the exporter hierarchy. Adapter sits at the boundary of one implementation to convert a legacy API. Strategy sits after rendering to select how data is compressed. There is no need to turn Adapter or Strategy into part of the report hierarchy.

## Part C — Implementing the Java contracts

### 1. Data model and Implementor contract

`ReportDocument` is neutral data. It contains no HTML tags, Markdown markers, or rendering library types.

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Objects;

final class ReportDocument {
    private final String title;
    private final List<String> rows;

    ReportDocument(String title, List<String> rows) {
        this.title = Objects.requireNonNull(title, "title");
        Objects.requireNonNull(rows, "rows");
        this.rows = Collections.unmodifiableList(
                new ArrayList<String>(rows));
    }

    String getTitle() {
        return title;
    }

    List<String> getRows() {
        return rows;
    }
}

interface ReportExporter {
    byte[] render(ReportDocument document);
}
```

The contract describes only document rendering. It does not accept `SalesReport` or `AuditReport`, because concrete exporters do not need to know which report type produced the content.

### 2. New Concrete Implementor

The Markdown exporter implements the contract directly:

```java
import java.nio.charset.StandardCharsets;

class MarkdownExporter implements ReportExporter {
    @Override
    public byte[] render(ReportDocument document) {
        StringBuilder output = new StringBuilder();
        output.append("# ").append(document.getTitle());
        for (String row : document.getRows()) {
            output.append("\n- ").append(row);
        }
        return output.toString().getBytes(StandardCharsets.UTF_8);
    }
}
```

Later, if a PDF library has a suitable API, `PdfExporter` can implement `ReportExporter` directly. If its API does not fit, we can place an Adapter in between.

### 3. Adapter for the legacy HTML library

Suppose the third-party library provides the following API and we cannot modify it:

```java
class LegacyHtmlEngine {
    String renderPage(String heading, String[] rows) {
        StringBuilder html = new StringBuilder("<h1>");
        html.append(heading).append("</h1><ul>");
        for (String row : rows) {
            html.append("<li>").append(row).append("</li>");
        }
        return html.append("</ul>").toString();
    }
}
```

The legacy API does not accept `ReportDocument` and does not return `byte[]`. The Adapter converts both the data and the return type:

```java
import java.nio.charset.StandardCharsets;
import java.util.Objects;

class LegacyHtmlExporterAdapter implements ReportExporter {
    private final LegacyHtmlEngine engine;

    LegacyHtmlExporterAdapter(LegacyHtmlEngine engine) {
        this.engine = Objects.requireNonNull(engine, "engine");
    }

    @Override
    public byte[] render(ReportDocument document) {
        String[] rows = document.getRows().toArray(new String[0]);
        String html = engine.renderPage(document.getTitle(), rows);
        return html.getBytes(StandardCharsets.UTF_8);
    }
}
```

The Adapter does not invent a new report format nor decide which report type is generated. It only makes the legacy API satisfy the contract Bridge needs. In a real application, verify that the legacy library properly escapes HTML; the example above only illustrates signature and type adaptation.

### 4. Bridge Abstraction and Refined Abstractions

`ReportView` holds `ReportExporter` via composition. Each report type constructs a `ReportDocument` according to its own rules, and the abstraction delegates rendering:

```java
abstract class ReportView {
    private final ReportExporter exporter;

    protected ReportView(ReportExporter exporter) {
        this.exporter = Objects.requireNonNull(exporter, "exporter");
    }

    public final byte[] generate() {
        return exporter.render(createDocument());
    }

    protected abstract ReportDocument createDocument();
}
```

```java
import java.util.Arrays;

class SalesReport extends ReportView {
    private final long revenue;
    private final int orderCount;

    SalesReport(ReportExporter exporter, long revenue, int orderCount) {
        super(exporter);
        if (revenue < 0 || orderCount < 0) {
            throw new IllegalArgumentException("values must be non-negative");
        }
        this.revenue = revenue;
        this.orderCount = orderCount;
    }

    @Override
    protected ReportDocument createDocument() {
        return new ReportDocument("Sales summary", Arrays.asList(
                "Revenue: " + revenue,
                "Orders: " + orderCount));
    }
}
```

```java
class AuditReport extends ReportView {
    private final List<String> events;

    AuditReport(ReportExporter exporter, List<String> events) {
        super(exporter);
        this.events = Collections.unmodifiableList(
                new ArrayList<String>(events));
    }

    @Override
    protected ReportDocument createDocument() {
        return new ReportDocument("Audit log", events);
    }
}
```

Now `SalesReport` can use the Markdown exporter or the HTML adapter. `AuditReport` can use both as well. When `InventoryReport` is added, existing exporters do not need to know the new class name.

### 5. Strategy for compression policy

Compression is a separate task: take a byte array and return a processed byte array. Algorithms can be swapped for this same task:

```java
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.util.zip.GZIPOutputStream;

interface CompressionStrategy {
    byte[] compress(byte[] input) throws IOException;
}

class NoCompression implements CompressionStrategy {
    @Override
    public byte[] compress(byte[] input) {
        return input;
    }
}

class GzipCompression implements CompressionStrategy {
    @Override
    public byte[] compress(byte[] input) throws IOException {
        ByteArrayOutputStream output = new ByteArrayOutputStream();
        try (GZIPOutputStream gzip = new GZIPOutputStream(output)) {
            gzip.write(input);
        }
        return output.toByteArray();
    }
}
```

The Context uses the Strategy after the report has been rendered:

```java
class ReportDownloadService {
    private final ReportView report;
    private final CompressionStrategy compression;

    ReportDownloadService(ReportView report,
                          CompressionStrategy compression) {
        this.report = Objects.requireNonNull(report, "report");
        this.compression = Objects.requireNonNull(compression, "compression");
    }

    byte[] download() throws IOException {
        byte[] rendered = report.generate();
        return compression.compress(rendered);
    }
}
```

`ReportDownloadService` does not need to know how GZIP works. It only requires the compression policy to fulfill the `CompressionStrategy` contract. Choosing GZIP or no compression does not alter the two dimensions of variation in Bridge.

## Part D — Wiring all three patterns in the composition root

The composition root constructs concrete objects and connects them. It is the appropriate place to select report type, exporter, and compression strategy from configuration or a request:

```java
ReportExporter htmlExporter =
        new LegacyHtmlExporterAdapter(new LegacyHtmlEngine());

ReportView report = new SalesReport(htmlExporter, 125000, 320);

CompressionStrategy compression = new GzipCompression();

ReportDownloadService downloadService =
        new ReportDownloadService(report, compression);

byte[] downloadableFile = downloadService.download();
```

In this configuration:

- Bridge connects `SalesReport` to a `ReportExporter`.
- Adapter lets `LegacyHtmlEngine` be used even though its API differs from the `ReportExporter` contract.
- Strategy decides whether the byte array is compressed with GZIP or kept as-is.

To switch to Markdown, simply supply `new MarkdownExporter()` to the report. To switch to `NoCompression`, simply swap the strategy at the composition root. To add `AuditReport`, no exporters need modification. Each change occurs along its proper axis of responsibility.

## Part E — Explaining the solution for each scenario

| Scenario | Choice | Explanation by design intent |
|---|---|---|
| A. Multiple report types and multiple formats | **Bridge** | Two dimensions of variation must extend independently. Abstraction holds Implementor via composition to avoid classes per pair. |
| B. Incompatible legacy HTML library API | **Adapter** | Needs to convert `ReportDocument` to `String`/`String[]` and convert the `String` result to `byte[]`. |
| C. Uncompressed or GZIP | **Strategy** | Multiple interchangeable algorithms perform the same task of transforming a byte array. |
| D. One report and one fixed exporter | **Simple composition** | No two dimensions of variation need decoupling yet. An interface may still be used to aid testing or isolate a dependency, but a full Bridge hierarchy is unnecessary. |
| E. Choosing HTML at runtime | **Insufficient evidence to call it Strategy** | If format is an implementation dimension independent of report type, that is implementor selection in Bridge. Selection timing does not determine the pattern name. |

### Why is scenario E easily confused?

A system can choose `HtmlExporter` or `MarkdownExporter` at runtime. A Strategy can also be chosen at runtime. To tell them apart, ask:

- If a new report type is added, should it work with existing exporters without modifying them?
- If a new exporter is added, should existing report types use it without modifying business logic?

If both answers are yes, that indicates two independent dimensions of variation where Bridge fits. If only a single behavior needs multiple interchangeable algorithms, Strategy is usually a better fit.

## Part F — Extension exercises

Perform the following changes yourself without modifying unrelated classes:

1. Add `InventoryReport` listing item codes and stock quantities. Use both `MarkdownExporter` and `LegacyHtmlExporterAdapter`.
2. Add `PdfExporter` implementing `ReportExporter` directly using a mock PDF library or one available in your environment.
3. Add `BrotliCompression` or another mock strategy. Do not modify `ReportDownloadService`.
4. Add a second legacy HTML engine with a different API. Write a dedicated Adapter to adapt it to `ReportExporter`; do not add `instanceof` branches to `ReportView`.
5. Define allowed report-type and exporter pairs. If a report containing sensitive data must not be exported to a public format, block that pair at the factory or composition root instead of having renderers inspect report class names.

After each change, note which files had to change and why. If adding an exporter forces you to modify every report class, the Bridge boundary has not been preserved. If adding a compression algorithm forces modifying `ReportView`, Strategy has been placed in the wrong spot. If the legacy library forces business classes to call the legacy API directly, Adapter has not isolated the incompatibility.

## Testing and evaluation criteria

### Required tests

- **Bridge:** use a fake `ReportExporter` to verify `SalesReport` and `AuditReport` create the right `ReportDocument` and delegate the right data.
- **Implementor contract:** run contract tests on `MarkdownExporter`, `LegacyHtmlExporterAdapter`, and `PdfExporter` once added; verify all implementations adhere to the same output semantics.
- **Adapter:** use a fake `LegacyHtmlEngine` to verify title, row order, and result encoding are converted properly.
- **Strategy:** verify `NoCompression` preserves the byte array and `GzipCompression` produces output that decompresses back to the original content.
- **Composition root:** verify configuration constructs valid report/exporter/compression combinations and rejects invalid combinations.

### Suggested grading rubric

| Criterion | Points | Evidence of meeting criterion |
|---|---:|---|
| Correctly identifying Bridge | 25 | Clearly explains both dimensions of variation and Abstraction/Implementor roles. |
| Correctly identifying Adapter | 20 | Identifies the incompatible legacy API and the data/types requiring conversion. |
| Correctly identifying Strategy | 20 | Identifies interchangeable algorithms performing the same compression task. |
| Boundaries and dependencies | 15 | Reports do not know concrete exporters; compression service does not know GZIP details. |
| Extensibility | 10 | Adds reports/exporters/strategies without modifying unrelated sides. |
| Testing | 10 | Includes tests for contracts, adapter, strategy, and valid combinations. |

### Self-assessment questions

1. If `LegacyHtmlEngine` were replaced by a library with the exact `ReportExporter` interface, would Adapter still be necessary? Why?
2. If the application had only one report type yet three compression algorithms, which part could still use Strategy and which part would not yet need Bridge?
3. If adding `AuditReport` forced `MarkdownExporter` to check `instanceof AuditReport`, which boundary is broken?
4. If `ReportDownloadService` used `if (compressionType == GZIP)` to compress inline, where was the Strategy responsibility misplaced?
5. Can Bridge and Strategy be combined within the same object? Specify which two interfaces represent which two responsibilities.

## Design conclusion

Choose the pattern based on the problem to solve:

- Use **Bridge** when two dimensions of variation such as report type and output format must evolve independently.
- Use **Adapter** when an existing API does not match the contract the rest of the application expects.
- Use **Strategy** when a single task has multiple interchangeable algorithms or policies.
- Use **simple composition** when you only need to inject a collaborator and do not yet have two independent dimensions of variation.

A system can combine these patterns. What matters is that every interface and intermediary class protects a concrete reason to change. Being able to explain the design intent and point out where a new variant can be added without modifying unrelated parts is better evidence than merely recognizing pattern names.
