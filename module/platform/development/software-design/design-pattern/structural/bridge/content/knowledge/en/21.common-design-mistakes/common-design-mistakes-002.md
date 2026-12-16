# Splitting the Two Dimensions Wrongly So Each Abstraction Depends on Its Own Concrete Implementation

A design may already declare an `Implementor` interface and still fail to separate the two dimensions of Bridge. A common mistake is letting each refined abstraction choose or instantiate a fixed concrete implementation on its own. When that happens, `SalesReport` always uses the HTML renderer and `IncidentReport` always uses the PDF renderer; changing the output format for a report type requires modifying the report class or creating an additional combination class.

Bridge only works when the abstraction depends on the **Implementor contract**, while the concrete implementation is wired in from the outside. Each refined abstraction can work with multiple compatible concrete implementors; each concrete implementor can serve multiple refined abstractions. This lesson points out the signs of one-to-one hardwiring, how to measure its impact, and how to refactor toward composition with constructor injection.

## 1. Identify the Two Dimensions of Variation Before Writing Classes

Consider a report exporting system. The business requires multiple report types:

- `SalesReport`: revenue report.
- `IncidentReport`: incident report.

The system also needs multiple ways to represent results:

- `HtmlReportRenderer`: produces HTML for the web UI.
- `MarkdownReportRenderer`: produces Markdown for documentation repositories.
- `PdfReportRenderer`: produces PDF for distribution or archiving.

These are two dimensions of change with separate reasons:

| Dimension | Responsibility | Variants |
|---|---|---|
| Abstraction | Business content and rules of the report | Sales, Incident, Inventory, Customer... |
| Implementor | How report data is converted into output | HTML, Markdown, PDF... |

A request to add a new report type should extend the Abstraction dimension. A request to add a new output format should extend the Implementor dimension. If each report class hardcodes a renderer, the two dimensions become coupled again even though an interface exists in the code.

## 2. Warning Sign: Each Refined Abstraction Picks Its Own Concrete Renderer

A design might look like this:

```java
interface ReportRenderer {
    String render(ReportData data);
}

abstract class Report {
    private final ReportRenderer renderer;

    protected Report(ReportRenderer renderer) {
        this.renderer = renderer;
    }

    public final String export(ReportData data) {
        return renderer.render(data);
    }
}

final class SalesReport extends Report {
    SalesReport() {
        super(new HtmlReportRenderer()); // Hardwires a concrete class.
    }
}

final class IncidentReport extends Report {
    IncidentReport() {
        super(new PdfReportRenderer()); // Each abstraction chooses its own implementation.
    }
}
```

Here, the base class holds an interface type, yet the refined abstractions still instantiate concrete renderers inside their constructors. A one-to-one relationship has been encoded into the subclasses:

- `SalesReport` is always paired with HTML.
- `IncidentReport` is always paired with PDF.
- `MarkdownReportRenderer` cannot be paired with either report class without editing code or creating new classes.

This is not yet a useful separation of two dimensions. The interface appears in only part of the structure, while the critical wiring point still depends on concrete classes.

Another hardwiring variant is declaring a constructor that takes a concrete type:

```java
final class SalesReport extends Report {
    SalesReport(HtmlReportRenderer renderer) {
        super(renderer);
    }
}
```

Even though the renderer is passed from outside, `SalesReport` still accepts only an HTML renderer. The constructor parameter should have type `ReportRenderer` if every renderer adheres to the same contract and is genuinely compatible with the report.

## 3. Why Hardwiring Couples the Two Dimensions

When each abstraction chooses a concrete implementation, a change on the Implementor dimension can force edits to classes on the Abstraction dimension. Adding Markdown does not just mean adding a renderer; the team also has to decide which reports support Markdown, create combination classes, or modify each refined abstraction's constructor.

```mermaid
flowchart TD
    A[SalesReport] --> H[HtmlReportRenderer]
    B[IncidentReport] --> P[PdfReportRenderer]
    C[InventoryReport] --> H2[HtmlReportRenderer]
    NEW[Add Markdown] --> CHANGE[Modify report classes or create new paired classes]
    CHANGE --> A
    CHANGE --> B
    CHANGE --> C
```

Common symptoms:

- Concrete renderers are instantiated with `new` inside refined abstractions.
- Each abstraction's constructor accepts a concrete renderer type.
- A report class has a name or logic tied to a format, such as `SalesHtmlReport`.
- Adding a new format forces modifications across multiple report classes.
- Clients must select a specific combination class instead of combining two variants via configuration.
- A factory contains repetitive branches for each report–format pair.

## 4. The Right Structure: Every Abstraction Accepts the Same Implementor Contract

In Bridge, the `Report` class holds a `ReportRenderer`. Subclasses only supply business data and forward the dependency through the constructor. The composition root or factory decides which concrete renderer gets attached.

```mermaid
classDiagram
    class Report {
        <<Abstraction>>
        -ReportRenderer renderer
        +export() RenderedDocument
        #reportData() ReportData
    }
    class SalesReport {
        <<Refined Abstraction>>
    }
    class IncidentReport {
        <<Refined Abstraction>>
    }
    class ReportRenderer {
        <<Implementor>>
        +render(data) RenderedDocument
    }
    class HtmlReportRenderer {
        <<Concrete Implementor>>
    }
    class MarkdownReportRenderer {
        <<Concrete Implementor>>
    }
    class PdfReportRenderer {
        <<Concrete Implementor>>
    }
    Report <|-- SalesReport
    Report <|-- IncidentReport
    ReportRenderer <|.. HtmlReportRenderer
    ReportRenderer <|.. MarkdownReportRenderer
    ReportRenderer <|.. PdfReportRenderer
    Report o--> ReportRenderer : constructor injection
```

Key differences:

1. The field in `Report` has type `ReportRenderer`, not a concrete renderer.
2. The constructors of `SalesReport` and `IncidentReport` accept `ReportRenderer`.
3. Subclasses do not instantiate renderers with `new`.
4. The composition root selects the concrete class and passes it in at construction time.
5. Clients work with `Report` and do not need to know the concrete renderer.

## 5. Complete Java Example After Refactoring

The following example uses Java 17. Two refined abstractions can combine with HTML, Markdown, or PDF renderers. The PDF output is represented as illustrative text so the example has no external PDF library dependencies; in a real application, the concrete renderer can call a PDF library or generation service.

```java
import java.util.List;
import java.util.Objects;
import java.util.StringJoiner;

public class CorrectBridgeWiringDemo {
    record ReportData(String title, List<String> sections) {
        ReportData {
            Objects.requireNonNull(title, "title");
            sections = List.copyOf(sections);
        }
    }

    record RenderedDocument(String format, String content) {
        RenderedDocument {
            Objects.requireNonNull(format, "format");
            Objects.requireNonNull(content, "content");
        }
    }

    // Implementor: shared contract used by all refined abstractions.
    interface ReportRenderer {
        RenderedDocument render(ReportData data);
    }

    // Concrete Implementor 1.
    static final class HtmlReportRenderer implements ReportRenderer {
        @Override
        public RenderedDocument render(ReportData data) {
            StringBuilder html = new StringBuilder("<article><h1>")
                .append(escape(data.title()))
                .append("</h1><ul>");

            for (String section : data.sections()) {
                html.append("<li>").append(escape(section)).append("</li>");
            }

            html.append("</ul></article>");
            return new RenderedDocument("HTML", html.toString());
        }

        private static String escape(String value) {
            return value.replace("&", "&amp;")
                .replace("<", "&lt;")
                .replace(">", "&gt;")
                .replace("\"", "&quot;")
                .replace("'", "&#39;");
        }
    }

    // Concrete Implementor 2.
    static final class MarkdownReportRenderer implements ReportRenderer {
        @Override
        public RenderedDocument render(ReportData data) {
            StringBuilder markdown = new StringBuilder("# ")
                .append(data.title()).append("\n\n");

            for (String section : data.sections()) {
                markdown.append("- ").append(section).append('\n');
            }

            return new RenderedDocument("Markdown", markdown.toString());
        }
    }

    // Concrete Implementor 3: simulates intermediate content for PDF.
    static final class PdfReportRenderer implements ReportRenderer {
        @Override
        public RenderedDocument render(ReportData data) {
            StringJoiner lines = new StringJoiner(" | ");
            lines.add("TITLE=" + data.title());
            for (String section : data.sections()) {
                lines.add("PARAGRAPH=" + section);
            }
            return new RenderedDocument("PDF-DATA", lines.toString());
        }
    }

    // Abstraction: knows only the interface, not concrete renderers.
    abstract static class Report {
        private final ReportRenderer renderer;

        protected Report(ReportRenderer renderer) {
            this.renderer = Objects.requireNonNull(renderer, "renderer");
        }

        public final RenderedDocument export() {
            return renderer.render(reportData());
        }

        protected abstract ReportData reportData();
    }

    // Refined Abstraction: constructor accepts the shared interface.
    static final class SalesReport extends Report {
        private final ReportData data;

        SalesReport(ReportData data, ReportRenderer renderer) {
            super(renderer);
            this.data = Objects.requireNonNull(data, "data");
        }

        @Override
        protected ReportData reportData() {
            return data;
        }
    }

    // Second Refined Abstraction: also accepts the same shared interface.
    static final class IncidentReport extends Report {
        private final ReportData data;

        IncidentReport(ReportData data, ReportRenderer renderer) {
            super(renderer);
            this.data = Objects.requireNonNull(data, "data");
        }

        @Override
        protected ReportData reportData() {
            return data;
        }
    }

    enum ReportKind { SALES, INCIDENT }
    enum OutputFormat { HTML, MARKDOWN, PDF }

    // Composition root: the only place mapping choices to concrete classes.
    static ReportRenderer rendererFor(OutputFormat format) {
        return switch (format) {
            case HTML -> new HtmlReportRenderer();
            case MARKDOWN -> new MarkdownReportRenderer();
            case PDF -> new PdfReportRenderer();
        };
    }

    static Report createReport(
        ReportKind kind, ReportData data, ReportRenderer renderer
    ) {
        return switch (kind) {
            case SALES -> new SalesReport(data, renderer);
            case INCIDENT -> new IncidentReport(data, renderer);
        };
    }

    static void deliver(Report report) {
        RenderedDocument document = report.export();
        System.out.println("Format: " + document.format());
        System.out.println(document.content());
        System.out.println();
    }

    public static void main(String[] args) {
        ReportData salesData = new ReportData(
            "Sales report",
            List.of("Revenue: 250 million", "Growth: 8%")
        );
        ReportData incidentData = new ReportData(
            "Incident report",
            List.of("Outage: 12 minutes", "Service restored")
        );

        // Cross-combination: same report type with different renderers.
        Report salesHtml = createReport(
            ReportKind.SALES, salesData, rendererFor(OutputFormat.HTML)
        );
        Report salesMarkdown = createReport(
            ReportKind.SALES, salesData, rendererFor(OutputFormat.MARKDOWN)
        );

        // Cross-combination: same renderer serving another report type.
        Report incidentHtml = createReport(
            ReportKind.INCIDENT, incidentData, rendererFor(OutputFormat.HTML)
        );
        Report incidentPdf = createReport(
            ReportKind.INCIDENT, incidentData, rendererFor(OutputFormat.PDF)
        );

        deliver(salesHtml);
        deliver(salesMarkdown);
        deliver(incidentHtml);
        deliver(incidentPdf);
    }
}
```

Save the code to `CorrectBridgeWiringDemo.java`, then compile and run:

```bash
javac CorrectBridgeWiringDemo.java
java CorrectBridgeWiringDemo
```

The output demonstrates four different combinations. `SalesReport` can use HTML or Markdown; `IncidentReport` can use HTML or PDF. There is no need to create `SalesHtmlReport`, `SalesMarkdownReport`, `IncidentHtmlReport`, or `IncidentPdfReport`.

## 6. Matrix Comparison Before and After Refactoring

With two report types and three formats, the possible combinations are:

| Abstraction | HTML | Markdown | PDF |
|---|---|---|---|
| `SalesReport` | `SalesReport + HtmlReportRenderer` | `SalesReport + MarkdownReportRenderer` | `SalesReport + PdfReportRenderer` |
| `IncidentReport` | `IncidentReport + HtmlReportRenderer` | `IncidentReport + MarkdownReportRenderer` | `IncidentReport + PdfReportRenderer` |

If the design hardwires one renderer per abstraction, many cells in the table cannot be created without modifying classes or adding combination classes. With Bridge, each cell is an object composition assembled from two independent components.

```mermaid
flowchart LR
    subgraph A[Abstraction Dimension]
        S[SalesReport]
        I[IncidentReport]
    end
    subgraph B[Implementor Dimension]
        H[HtmlReportRenderer]
        M[MarkdownReportRenderer]
        P[PdfReportRenderer]
    end
    S --> H
    S --> M
    S --> P
    I --> H
    I --> M
    I --> P
```

Not every cell has to be valid in every product. For example, a report type might contain charts that a simple plain-text renderer does not support. If there is a genuine capability constraint, model the contract or factory validation explicitly. Do not hardcode a fixed pair simply because cross-combination is not currently requested.

## 7. Put Wiring in the Right Place

Choosing the concrete implementation should have a clear owner. Usually that is the composition root, a factory, or dependency injection configuration.

| Location | What to Do | What to Avoid |
|---|---|---|
| Business client | Request a report type and call `export()`. | Instantiating renderers directly or knowing format details unnecessarily. |
| Refined Abstraction | Supply data, state, and rules specific to the report type. | Calling `new HtmlReportRenderer()` or taking a `PdfReportRenderer` parameter. |
| Base Abstraction | Hold `ReportRenderer` and delegate. | Branching on `instanceof` or concrete class names. |
| Composition root / factory | Select the concrete renderer and pass it to the constructor. | Putting report business policies into the factory. |
| Concrete Implementor | Convert `ReportData` into a specific format. | Checking the report type by class name to decide business content. |

If the application uses a dependency injection framework, binding configuration can live in a configuration module. That is still wiring outside the abstraction. The key point is that refined abstractions do not lock themselves to a concrete renderer.

## 8. Step-by-Step Refactoring from Hardwiring to Bridge

When existing code ties each report class to a single renderer, refactor in sequence:

1. **Separate business data from formatting.** Identify the shared data the renderer needs to receive, such as `ReportData`.
2. **Define the Implementor interface.** Declare the primitive operation such as `render(ReportData)` with neutral input/output types.
3. **Have concrete renderers implement the interface.** Move HTML, Markdown, or PDF logic into the respective renderer classes.
4. **Lift composition up to the Abstraction.** `Report` holds a `ReportRenderer` field and delegates inside `export()`.
5. **Update every refined abstraction's constructor.** Accept `ReportRenderer`, check for `null`, and pass it to the superclass constructor.
6. **Remove concrete renderer instantiation from subclasses.** Do not leave `new HtmlReportRenderer()` inside `SalesReport` or `IncidentReport`.
7. **Set up wiring at the composition root.** Select the renderer from configuration or request parameters and pass it to the abstraction.
8. **Exercise cross-combinations.** Test the same abstraction with multiple renderers, and the same renderer with multiple abstractions.
9. **Run regression tests.** Verify that business content and rendered output remain correct after moving responsibilities.

## 9. Testing to Detect Remaining Concrete Dependencies

A simple test can use a fake renderer to verify every refined abstraction accepts an implementor through the shared contract:

```java
final class RecordingRenderer implements ReportRenderer {
    private ReportData received;

    @Override
    public RenderedDocument render(ReportData data) {
        received = data;
        return new RenderedDocument("TEST", "recorded");
    }

    ReportData received() {
        return received;
    }
}
```

Create `SalesReport` and `IncidentReport` with `RecordingRenderer`, call `export()`, and verify the expected data reaches the renderer. If a refined abstraction's constructor cannot accept the fake renderer because it only accepts `HtmlReportRenderer`, concrete coupling is still present.

Also check:

- The same refined abstraction can work with at least two concrete renderers.
- The same concrete renderer can serve at least two refined abstractions.
- There are no `if`/`switch` branches on concrete renderers inside the Abstraction.
- There are no dedicated combination classes representing a single format–report pair.
- Adding a new renderer does not require editing existing report classes, aside from necessary wiring or registry entries.

## 10. When Is a Fixed Pair Still Reasonable?

Not every constraint between an abstraction and an implementation is a bug. Sometimes an abstraction type genuinely works only with a subset of implementors. For example, a report containing interactive charts needs a renderer capable of handling scripts; a monochrome print renderer may not support it.

Distinguish between:

- **Genuine technical constraint:** the contract or capabilities cannot satisfy the abstraction's requirements. Model this via capability interfaces, factory validation, or specialized data types.
- **Hardwiring out of convenience:** the subclass instantiates a concrete renderer because there is currently only one option. This is avoidable coupling that injection eliminates.
- **Product policy:** a report type must always be exported through a specific channel due to security policy. Express selection policies in configuration or a factory so business classes do not depend on concrete renderers.

If combinations are restricted by product requirements, the factory can allow only valid pairs. Even then, the abstraction can still depend on the shared interface while the factory validates combinations. There is no need to put concrete class names into refined abstractions.

## 11. Mistakes to Avoid After Refactoring

- **Changing the field type without changing instantiation:** the field has type `ReportRenderer`, yet the subclass still runs `new HtmlReportRenderer()`; the variation axis remains locked.
- **Constructor takes an interface, but subclass parameter type stays concrete:** `SalesReport(HtmlReportRenderer renderer)` continues to restrict combinations.
- **Putting format switches inside each abstraction:** each report class picks HTML/PDF; selection logic is duplicated and coupling persists.
- **Passing business types into the renderer:** the renderer must know `SalesReport` or `IncidentReport`, making the implementor dimension depend on the abstraction dimension.
- **Using one giant renderer for all formats:** reduces class count while packing multiple reasons to change into one concrete class.
- **Putting all business logic in the factory:** the factory should only assemble objects and validate configuration; content rules belong in the abstraction.
- **Ignoring real compatibility constraints:** not every renderer can support every content type; model capabilities if the common contract is insufficient.

## 12. Checklist to Verify the Two Dimensions Are Properly Separated

1. Does the Abstraction hold a field of the Implementor interface type?
2. Do the refined abstractions accept that interface through their constructors?
3. Does any subclass instantiate or require a specific concrete implementation?
4. Can the renderer be swapped without modifying report classes?
5. Can a new report type be added without modifying existing renderers?
6. Can the same renderer serve multiple report types?
7. Does concrete implementation wiring live in the composition root or factory?
8. Are compatibility constraints explicitly expressed via capabilities or validation?
9. Do clients avoid depending on concrete renderers?
10. Does the test suite cover important cross-combinations?

## 13. Key Takeaways

- Having an Implementor interface while each refined abstraction still creates its own concrete implementation means the two dimensions are not properly separated.
- Refined abstraction constructors should accept the shared interface whenever concrete implementors fulfill the contract.
- The Abstraction holds the implementor via composition; the composition root or factory chooses the concrete class.
- Test the design by cross-combining: one abstraction using multiple implementors and one implementor serving multiple abstractions.
- Genuine compatibility constraints should be modeled explicitly; do not use concrete coupling simply because only one choice exists today.
- Refactoring succeeds when a change on one dimension does not force edits to classes on the other dimension as long as the shared contract still meets the requirements.
