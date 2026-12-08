# Abstract Factory vs. Bridge: Separating Axes of Variation Between Abstraction and Implementation

## 1. Why Are These Two Patterns Often Confused?

**Abstract Factory** and **Bridge** both keep client code from being tightly coupled to concrete implementation classes. Both commonly appear when a system has multiple variants, uses interfaces, and moves component selection out of business logic. However, **what varies and the goal of separation differ**:

- **Abstract Factory** is a **creational** pattern. It provides an interface for **creating an entire family of related or dependent objects** without requiring the client to specify concrete classes. Central question: *"How do we create the right suite of compatible objects for the chosen variant?"*
- **Bridge** is a **structural** pattern. It **decouples an abstraction from its implementation** so the two can vary relatively independently through object composition. Central question: *"How can multiple types of abstractions use multiple implementations without creating a class for every combination?"*

Here, the word **abstraction** in Bridge means **the high-level role and its functional hierarchy** (e.g., `Report`, `SalesReport`, `InventoryReport`). **Implementation** is **the interface providing how the operations needed by the abstraction are carried out** (e.g., `ReportRenderer`, `HtmlRenderer`, `MarkdownRenderer`). An implementation in Bridge does not have to be a low-level library or a single class; it can be its own separate hierarchy.

Key point to remember right away: **Abstract Factory separates product creation from where products are used; Bridge separates two axes of extension in object structure**. They are not mutually exclusive and can be used together in the same system.

## 2. Shared Context: Reports with Multiple Types and Multiple Formats

Consider a management reporting application with two axes of variation:

1. **Report type (abstraction):** `SalesReport` (sales report), `InventoryReport` (inventory report).
2. **Presentation format (implementation):** export as HTML or Markdown.

In addition, each document format needs a compatible **family of rendering components**: heading, table, and possibly charts.

| Design question | Example | Meaning |
| --- | --- | --- |
| What report domains exist? | Sales, inventory | Different high-level abstractions |
| How can a report be presented? | HTML, Markdown | Different implementations of rendering operations |
| What products does one format need? | `HeadingRenderer`, `TableRenderer`, `ChartRenderer` | Product types belonging to the same family |
| How does a suite stay in the same format? | HTML heading + HTML table + HTML chart | Invariant a concrete factory must uphold |

Without distinguishing these questions, the design can become rigidly combined:

```text
SalesHtmlReport
SalesMarkdownReport
InventoryHtmlReport
InventoryMarkdownReport
```

When adding an `AuditReport` type and PDF format, the number of class combinations risks growing as the product of the two axes. With `N` report types and `M` formats, a design creating a separate class for every pair can require up to **N × M** combination classes. This illustrates potential complexity, not a mandatory formula for every application.

The problem has two layers:

- **Bridge** handles the combination between **report type** and **rendering approach**.
- **Abstract Factory** handles instantiating **the suite of heading, table, and chart renderers** belonging to the same format.

## 3. Bridge: Two Hierarchies Varying Independently

In a Bridge design:

- The **abstraction** side is `Report` along with extensions such as `SalesReport` and `InventoryReport`.
- The **implementation** side is `ReportRenderer` along with implementations `HtmlRenderer` and `MarkdownRenderer`.
- `Report` **holds a reference** to `ReportRenderer` and delegates presentation operations to it.

```mermaid
classDiagram
    class Report {
        <<abstract>>
        #renderer : ReportRenderer
        +generate() String
    }
    class SalesReport
    class InventoryReport
    class ReportRenderer {
        <<interface>>
        +heading(text) String
        +table(rows) String
        +document(parts) String
    }
    class HtmlRenderer
    class MarkdownRenderer

    Report <|-- SalesReport
    Report <|-- InventoryReport
    Report o--> ReportRenderer : holds reference
    ReportRenderer <|.. HtmlRenderer
    ReportRenderer <|.. MarkdownRenderer
```

This way, we can pair `SalesReport` with `HtmlRenderer`, or the very same `SalesReport` with `MarkdownRenderer`. When adding `AuditReport`, it uses the existing `ReportRenderer` interface. When adding a `PdfRenderer` that fulfills the contract completely, existing report types can use it without creating `SalesPdfReport` or `InventoryPdfReport`.

**Limitation of Bridge:** if we add a new method to the `ReportRenderer` interface, such as `renderMap(...)`, all relevant implementations may have to be updated. Bridge decouples **two hierarchies**; it does not mean no change will ever affect existing classes.

### Signs That Favor Bridge

A strong sign is code containing combinations representing the same feature across multiple implementations: `LightDesktopDialog`, `DarkDesktopDialog`, `LightMobileDialog`, `DarkMobileDialog`, or `SalesHtmlReport`, `SalesPdfReport`, `InventoryHtmlReport`, `InventoryPdfReport`. When you see this, ask: **are there two relatively independent axes of variation that we are combining into subclasses pair by pair?**

If yes, Bridge lets each axis grow in its own structure, connecting them via composition.

## 4. Java 17 Bridge Example: Report Type × Format

The example below can run standalone. Two reports share two renderer implementations. Input consists of labels and counts; output is an HTML or Markdown string for easy inspection.

Save as `ReportBridgeDemo.java`:

```java
import java.util.List;
import java.util.Locale;
import java.util.Objects;

public final class ReportBridgeDemo {

    private ReportBridgeDemo() {}

    // Data independent of HTML/Markdown.
    record Metric(String label, int value) {
        Metric {
            if (label == null || label.isBlank()) {
                throw new IllegalArgumentException(
                    "Metric label must not be blank"
                );
            }
            if (value < 0) {
                throw new IllegalArgumentException(
                    "Metric value must not be negative"
                );
            }
        }
    }

    // Implementation side of Bridge.
    interface ReportRenderer {
        String heading(String title);
        String table(List<Metric> metrics);
        String document(String... parts);
    }

    static final class HtmlRenderer implements ReportRenderer {

        private static String escape(String value) {
            return value.replace("&", "&amp;")
                .replace("<", "&lt;")
                .replace(">", "&gt;")
                .replace("\"", "&quot;");
        }

        @Override
        public String heading(String title) {
            return "<h1>" + escape(title) + "</h1>";
        }

        @Override
        public String table(List<Metric> metrics) {
            StringBuilder out = new StringBuilder(
                "<table><thead><tr><th>Label</th>"
                    + "<th>Value</th></tr></thead><tbody>"
            );
            for (Metric metric : metrics) {
                out.append("<tr><td>")
                    .append(escape(metric.label()))
                    .append("</td><td>")
                    .append(metric.value())
                    .append("</td></tr>");
            }
            return out.append("</tbody></table>").toString();
        }

        @Override
        public String document(String... parts) {
            return "<!doctype html>\n"
                + "<html lang=\"en\"><head>"
                + "<meta charset=\"UTF-8\">"
                + "<title>Report</title></head><body>\n"
                + String.join("\n", parts)
                + "\n</body></html>";
        }
    }

    static final class MarkdownRenderer implements ReportRenderer {

        // Minimal example: escapes common Markdown characters.
        private static String escape(String value) {
            return value.replace("\\", "\\\\")
                .replace("*", "\\*")
                .replace("_", "\\_")
                .replace("`", "\\`")
                .replace("[", "\\[")
                .replace("]", "\\]")
                .replace("<", "&lt;")
                .replace(">", "&gt;");
        }

        private static String cell(String value) {
            return escape(value)
                .replace("|", "\\|")
                .replace("\r", " ")
                .replace("\n", " ");
        }

        @Override
        public String heading(String title) {
            return "# " + escape(title);
        }

        @Override
        public String table(List<Metric> metrics) {
            StringBuilder out = new StringBuilder(
                "| Label | Value |\n"
                    + "| --- | ---: |\n"
            );
            for (Metric metric : metrics) {
                out.append("| ")
                    .append(cell(metric.label()))
                    .append(" | ")
                    .append(metric.value())
                    .append(" |\n");
            }
            return out.toString();
        }

        @Override
        public String document(String... parts) {
            return String.join("\n\n", parts) + "\n";
        }
    }

    // Abstraction side of Bridge.
    static abstract class Report {
        protected final ReportRenderer renderer;

        Report(ReportRenderer renderer) {
            this.renderer = Objects.requireNonNull(
                renderer, "renderer"
            );
        }

        abstract String generate();
    }

    static final class SalesReport extends Report {

        SalesReport(ReportRenderer renderer) {
            super(renderer);
        }

        @Override
        String generate() {
            List<Metric> sales = List.of(
                new Metric("January", 42),
                new Metric("February", 55)
            );
            return renderer.document(
                renderer.heading("Sales Report"),
                renderer.table(sales)
            );
        }
    }

    static final class InventoryReport extends Report {

        InventoryReport(ReportRenderer renderer) {
            super(renderer);
        }

        @Override
        String generate() {
            List<Metric> inventory = List.of(
                new Metric("Product A", 12),
                new Metric("Product B", 7)
            );
            return renderer.document(
                renderer.heading("Inventory Report"),
                renderer.table(inventory)
            );
        }
    }

    // Composition root chooses the renderer implementation.
    static ReportRenderer selectRenderer(String rawFormat) {
        if (rawFormat == null || rawFormat.isBlank()) {
            throw new IllegalArgumentException(
                "format must be html or markdown"
            );
        }
        return switch (rawFormat.strip().toLowerCase(Locale.ROOT)) {
            case "html" -> new HtmlRenderer();
            case "markdown" -> new MarkdownRenderer();
            default -> throw new IllegalArgumentException(
                "Unsupported format: " + rawFormat
            );
        };
    }

    public static void main(String[] args) {
        if (args.length > 1) {
            throw new IllegalArgumentException(
                "Usage: java ReportBridgeDemo [html|markdown]"
            );
        }
        ReportRenderer renderer = selectRenderer(
            args.length == 0 ? "html" : args[0]
        );

        for (Report report : List.of(
                new SalesReport(renderer),
                new InventoryReport(renderer))) {
            System.out.println(report.generate());
        }
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 ReportBridgeDemo.java
java ReportBridgeDemo markdown
```

Expected output, abbreviated:

```markdown
# Sales Report

| Label | Value |
| --- | ---: |
| January | 42 |
| February | 55 |

# Inventory Report

| Label | Value |
| --- | ---: |
| Product A | 12 |
| Product B | 7 |
```

Running `java ReportBridgeDemo html` produces two HTML documents as strings. In the example, they are printed consecutively to the terminal for convenience; a real product could write each report to a file or return two independent strings via an API.

### What Actually Changes When Adding Along One Axis?

| New requirement | Where to edit/add | Parts that usually remain unchanged |
| --- | --- | --- |
| Add `AuditReport` | Create a new subclass of `Report` | `HtmlRenderer`, `MarkdownRenderer` |
| Add PDF format | Create `PdfRenderer` implementing `ReportRenderer`; update selector | `SalesReport`, `InventoryReport` |
| Change sales metrics rules | `SalesReport` and related data sources | Renderers |
| Change Markdown table syntax | `MarkdownRenderer` | Report types |

The table above assumes the `ReportRenderer` interface remains expressive enough for all reports. If a format cannot support a mandatory feature, redesign the contract or explicit conversion rules rather than silently returning malformed output.

### Why Is This Bridge?

Because `SalesReport` and `InventoryReport` are **domain abstractions**, while `HtmlRenderer` and `MarkdownRenderer` are **implementations executing presentation operations**. Each `Report` object holds a reference to a `ReportRenderer` passed into its constructor. Both hierarchies expand independently without spawning subclasses per pair.

The `selectRenderer` method is merely **a way to choose the implementation at the composition root**, not something that turns this code into Abstract Factory. It returns a single object type, `ReportRenderer`; there is no product family comprising multiple renderer types created together.

## 5. Abstract Factory: Creating a Product Family for the Same Format

Now revisit a **different problem within the same system**: the HTML exporter needs three compatible components:

- `HeadingRenderer` to output HTML headings.
- `TableRenderer` to output HTML tables.
- `ChartRenderer` to output HTML charts.

The Markdown format also needs three corresponding renderer types. These components are **different product types** and must align on the same format.

```mermaid
classDiagram
    class DocumentFactory {
        <<interface>>
        +createHeading() HeadingRenderer
        +createTable() TableRenderer
        +createChart() ChartRenderer
    }
    class HtmlDocumentFactory
    class MarkdownDocumentFactory
    class HeadingRenderer {
        <<interface>>
        +render(text) String
    }
    class TableRenderer {
        <<interface>>
        +render(rows) String
    }
    class ChartRenderer {
        <<interface>>
        +render(data) String
    }

    DocumentFactory <|.. HtmlDocumentFactory
    DocumentFactory <|.. MarkdownDocumentFactory
    DocumentFactory ..> HeadingRenderer : creates
    DocumentFactory ..> TableRenderer : creates
    DocumentFactory ..> ChartRenderer : creates
```

A minimal contract looks like this:

```java
// Abstract Factory sketch; place in an application with the Metric type.
interface HeadingRenderer {
    String render(String title);
}

interface TableRenderer {
    String render(List<Metric> metrics);
}

interface ChartRenderer {
    String render(List<Metric> metrics);
}

interface DocumentFactory {
    HeadingRenderer createHeading();
    TableRenderer createTable();
    ChartRenderer createChart();
}
```

A concrete factory can implement it as:

```java
// Structural illustration snippet, not a standalone program.
final class HtmlDocumentFactory implements DocumentFactory {
    @Override
    public HeadingRenderer createHeading() {
        return new HtmlHeadingRenderer();
    }

    @Override
    public TableRenderer createTable() {
        return new HtmlTableRenderer();
    }

    @Override
    public ChartRenderer createChart() {
        return new HtmlChartRenderer();
    }
}
```

Here, `HtmlHeadingRenderer`, `HtmlTableRenderer`, and `HtmlChartRenderer` are **three concrete products in the same family**. `MarkdownDocumentFactory` will create three corresponding Markdown concrete products. Clients use `DocumentFactory` to obtain the complete suite.

**Primary goal of Abstract Factory:** keep calling code from directly calling `new HtmlHeadingRenderer()` and deciding the format per product. One properly chosen factory consolidates the decision to create the **entire compatible suite** into one place.

Note that **Abstract Factory does not by itself create two independent hierarchies like Bridge**. It primarily organizes how products are created. Instantiating a concrete factory from configuration via a `switch` is a separate step; the factory interface itself does not dictate how implementations are selected.

### Questions to Help Identify Abstract Factory

- Are there **multiple distinct product types** that must be created together?
- Must the products conform to the same variant, platform, provider, or theme?
- Does the client repeat calls like `new Html...` and `new Markdown...`, risking mixing two families?
- When adding a **new family**, can you add a concrete factory instead of modifying every client?

If most answers are yes, Abstract Factory is a strong candidate.

## 6. Direct Comparison by Goal and Axis of Variation

| Criterion | Abstract Factory | Bridge |
| --- | --- | --- |
| Pattern category | **Creational** | **Structural** |
| Primary problem | Select and create **related products** belonging to one family | Avoid tightly coupling an **abstraction** to a specific **implementation** |
| Central unit of change | **Product family**: HTML/Markdown with heading, table, chart | **Two hierarchies**: report types and rendering approaches |
| Central interface | `DocumentFactory` with multiple `createX()` methods | `ReportRenderer` referenced by `Report` |
| What does the client do? | Asks the factory to create products and uses them via interfaces | Holds or receives an implementation and delegates operations |
| Easy extension | Adding a new **product family** when product types are stable | Adding a new abstraction or new implementation when the contract is stable |
| Costly change | Adding a new product type may require editing **every concrete factory** | Adding a method to the implementation interface may require editing **every implementation** |
| Requires multiple abstraction subclasses? | No | Not strictly required, though separating two axes is the design goal |
| Requires creating multiple distinct product types? | That is the defining intent of the pattern | No; the implementation can be a single object |
| Runtime swapping | Can swap factory or build a new family at configuration time; watch lifecycle of already created products | Can pass or swap the implementation depending on the abstraction's lifecycle design |
| Common risks | Factory creates wrong-family product, overly broad interface | Unclear split between abstraction and implementation, bloated implementation interface |

**The two patterns are not distinguished merely by having interfaces or dependency injection.** Both can use interfaces and constructor injection. Look at **why the interface exists**: is it to *create a product family*, or to *delegate an implementation branch from an abstraction*?

## 7. When Both Patterns Collaborate in the Same System

A reporting system can use both because the two patterns address **two different levels of choice**:

1. **Bridge**: `SalesReport` and `InventoryReport` use an externally supplied `ReportRenderer`.
2. **Abstract Factory**: the `ReportRenderer` implementation uses `DocumentFactory` to create `HeadingRenderer`, `TableRenderer`, and `ChartRenderer` of the same format.

```mermaid
flowchart TD
    CONFIG["Config: html or markdown"] --> SELECT["Select DocumentFactory"]
    SELECT --> HTML["HtmlDocumentFactory"]
    SELECT --> MD["MarkdownDocumentFactory"]
    HTML --> ADAPTER["FactoryBackedReportRenderer"]
    MD --> ADAPTER
    SALES["SalesReport"] -->|Bridge implementation| ADAPTER
    STOCK["InventoryReport"] -->|Bridge implementation| ADAPTER
    ADAPTER --> TITLE["HeadingRenderer"]
    ADAPTER --> TABLE["TableRenderer"]
    ADAPTER --> CHART["ChartRenderer"]
```

An adapter bridging the two patterns can have a conceptual interface like:

```java
// Coordination sketch, based on the interfaces introduced earlier.
// Compiles only after placing the types in the proper package/scope.
final class FactoryBackedReportRenderer implements ReportRenderer {
    private final DocumentFactory family;

    FactoryBackedReportRenderer(DocumentFactory family) {
        this.family = java.util.Objects.requireNonNull(family);
    }

    @Override
    public String heading(String title) {
        return family.createHeading().render(title);
    }

    @Override
    public String table(List<Metric> rows) {
        return family.createTable().render(rows);
    }

    @Override
    public String document(String... parts) {
        // Needs a document-assembly policy matching the actual format.
        return String.join("\n", parts);
    }
}
```

This is a **design sketch**, not a complete document-exporting implementation. For HTML, document structure may need `<html>`/`<body>` tags and context-aware escaping; for PDF, a binary format needs a context and writing mechanism different from plain strings. In practice, you can add a **DocumentAssembler** as an abstract product in the family, or organize the entire document-export process inside the renderer implementation. Avoid joining strings identically across all formats when format contracts differ.

That `FactoryBackedReportRenderer` is a **Bridge-supporting adapter** does not make it an Abstract Factory: this adapter delegates operations to renderers. The Abstract Factory remains `DocumentFactory`, because its job is **creating components belonging to the same family**.

If the implementation is simple and only needs a single renderer with `heading`, `table`, and `document` methods as in section 4, there is no need to add `DocumentFactory`. Combine the two patterns only when the complexity of **related product types** genuinely justifies the extra classes.

## 8. Distinguishing from Single-Axis Designs

Not every application with two configuration values needs Bridge or Abstract Factory:

| Scenario | Reasonable option to consider |
| --- | --- |
| Only changing colors, fonts, and spacing of one screen | A `ThemeConfig` object or data configuration may suffice |
| Only one object type to create based on a parameter | A simple factory or Factory Method may suffice |
| One interchangeable algorithm, no two abstraction/implementation hierarchies | Strategy may express the intent more clearly |
| Multiple abstraction types needing multiple independent implementations | Bridge is a strong candidate |
| Each variant needs a suite of multiple related products | Abstract Factory is a strong candidate |
| Both needs exist at two different structural levels | Combine Bridge and Abstract Factory when worthwhile |

Bridge and Strategy can both **pass an implementation interface into an object**. The difference lies in design intent: Bridge emphasizes **decoupling two hierarchies (abstraction/implementation) so they can extend independently**; Strategy emphasizes **swapping an algorithm/behavior**. In a small codebase, the structure can look identical enough that naming the pattern depends on the problem being solved. There is no need to force a label when a simple interface is already clear.

### Be Careful About "Independent Change"

In Bridge, "independent" means **adding a variant on one side generally does not force editing the other side while the contract still fits**. It does not guarantee every pair combination makes sense or that every implementation provides identical capabilities. For example, `AuditReport` requires a digital signature, yet `MarkdownRenderer` does not support it; in that case you should:

- Determine whether signatures are a mandatory requirement for all reports.
- Intentionally extend the implementation contract or split interfaces by capability.
- Check capabilities before generating a report and handle invalid combinations explicitly.
- Avoid returning `null` or silently dropping mandatory content.

Abstract Factory carries a similar constraint: a concrete factory should not secretly return a product from another family as a "workaround" when one product type is missing.

## 9. Tests That Prove the Two Different Responsibilities

A test suite should protect the exact properties each pattern provides:

### For Bridge

Run the same logic of each `Report` with multiple `ReportRenderer` implementations:

- `SalesReport` exports both HTML and Markdown.
- `InventoryReport` exports both HTML and Markdown.
- Data values do not change when switching renderers.
- Switching from `HtmlRenderer` to `MarkdownRenderer` requires no edits to the business logic of either report class.

A JUnit Jupiter 5 example for `ReportBridgeDemo`:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.stream.Stream;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.MethodSource;

class ReportBridgeDemoTest {
    static Stream<ReportBridgeDemo.ReportRenderer> renderers() {
        return Stream.of(
            new ReportBridgeDemo.HtmlRenderer(),
            new ReportBridgeDemo.MarkdownRenderer()
        );
    }

    @ParameterizedTest
    @MethodSource("renderers")
    void reportsKeepBusinessNumbers(
            ReportBridgeDemo.ReportRenderer renderer) {
        String sales = new ReportBridgeDemo.SalesReport(renderer).generate();
        String inventory =
            new ReportBridgeDemo.InventoryReport(renderer).generate();

        assertTrue(sales.contains("42"));
        assertTrue(sales.contains("55"));
        assertTrue(inventory.contains("12"));
        assertTrue(inventory.contains("7"));
    }
}
```

This is an illustrative test: in a real application, you should also verify syntax and formatted data using a parser or structured comparison rather than just searching for number strings. With richer data, check labels, row counts, and error behavior as well.

### For Abstract Factory

Create contract tests that run against every concrete factory:

- `createHeading()`, `createTable()`, and `createChart()` return non-`null` products capable of rendering per the contract.
- Products created by the same factory share **the same format**, without mixing HTML and Markdown.
- Adding a PDF factory runs the entire contract test suite against the PDF family.
- If a format does not support a mandatory product, the failure is declared and tested explicitly rather than creating a fake product or returning `null` outside the contract.

When a `DocumentFactory` produces stateful products, tests should create a fresh factory and fresh products on each run so state is not shared inadvertently.

## 10. Pattern Selection Workflow When Designing a New Feature

You can use this workflow when analyzing requirements:

1. **List what can vary.** In the reporting system: report types, document formats, rendering component types.
2. **Group related changes.** Report types are a business axis; formats are a presentation axis. Heading/table/chart are product types that must stay consistent within a format.
3. **Check the number of hierarchies.** If every report type would need its own class for every format, consider Bridge to combine two hierarchies instead of creating combination classes.
4. **Check the need for creating product families.** If HTML and Markdown each require multiple distinct renderers and clients must construct matching suites, consider Abstract Factory.
5. **Define stable contracts.** Bridge needs an implementation interface sufficient for the abstractions; Abstract Factory needs a creation interface covering all required product types.
6. **Place configuration decisions at the initialization boundary.** Select the renderer or concrete factory once for an appropriate scope; inject the dependency into the client.
7. **Dry-run two hypothetical changes.** Add a new report type, then add a new format. Record which classes must change. If changes ripple across many clients, revisit abstraction boundaries.
8. **Dry-run an incompatibility case.** For instance, Markdown does not support a mandatory chart. The design must specify how errors are reported or what alternative representation is acceptable.
9. **Write tests for observable behavior and structure.** Run reports with multiple renderers; test that factories produce consistent product suites.

## 11. Design Analysis Exercise

An admin application needs to display:

- Two screen types: `Dashboard` and `Settings`.
- Two platforms: `Desktop` and `Mobile`.
- On each platform, a suite of related widgets: `Button`, `Checkbox`, and `Dialog`.

Currently the project has classes `DesktopDashboard`, `MobileDashboard`, `DesktopSettings`, `MobileSettings`; inside each class are statements like `new DesktopButton()` or `new MobileCheckbox()`.

Answer the following:

1. How many **axes of variation** exist? Which axis corresponds to **abstraction/implementation** in Bridge?
2. Sketch a Bridge diagram containing `Screen`, `Dashboard`, `Settings`, `PlatformRenderer`, `DesktopRenderer`, and `MobileRenderer`.
3. Propose an Abstract Factory creating the full suite of `Button`, `Checkbox`, and `Dialog` for each platform.
4. At application startup, where should the platform be decided so each screen does not read configuration itself?
5. If `TabletRenderer` is added without changing screen types, which components must be added/modified? If `SearchScreen` is added while keeping platforms unchanged, what changes?
6. If `MobileWidgetFactory` lacks a required `Dialog`, how should the contract handle it without mixing a `DesktopDialog` into the Mobile family?
7. Explain when **only Bridge** is needed, when **only Abstract Factory** is needed, and when combining both solves the requirement properly.

**Hint:** Separate *what the screen wants to do* from *how the platform carries out that operation* to identify Bridge; then separate *how widgets belonging to the same platform are created* to identify Abstract Factory. These two questions address different responsibilities.

---

**Key Takeaway:** **Bridge** separates **abstraction and implementation** axes so each side evolves independently via composition. **Abstract Factory** centralizes **creating compatible product families** without clients knowing concrete classes. Choose patterns based on actual axes of change; when a system has both needs, the two patterns can collaborate while keeping their responsibilities distinct.
