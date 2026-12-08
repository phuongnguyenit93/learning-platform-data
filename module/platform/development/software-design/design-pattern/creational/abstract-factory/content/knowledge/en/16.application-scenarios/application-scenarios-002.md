# Text, Table, and Chart Renderers for Different Document Formats

## 1. Context: Exporting the Same Report to Multiple Formats

A reporting system may have to export **the same data** into multiple document types: HTML for viewing in a browser, Markdown for storing in a documentation repository, or PDF for printing and sending to customers. Every report contains three types of content:

- **Text:** headings, introductions, remarks, notes.
- **Table:** column headers and data rows, such as monthly order counts.
- **Chart:** labels and values showing trends or distributions.

A key requirement is that **components within the same document must follow the same output format**. An HTML report needs HTML paragraphs, an HTML table, and a chart renderable in HTML; a Markdown report needs text, tables, and a chart representation suited to Markdown's capabilities.

If every place that generates a report wrote:

```java
if ("html".equals(format)) {
    // Build HTML paragraph
    // Build HTML table
    // Build HTML chart
} else if ("markdown".equals(format)) {
    // Build Markdown paragraph
    // Build Markdown table
    // Build Markdown-readable chart
}
```

then format selection becomes mixed with report aggregation logic. Adding PDF or adjusting chart export would trigger changes across many parts of the application.

This is a suitable application scenario for **Abstract Factory**: one factory represents **an entire family of compatible renderers** for a format. Report-building code simply asks the factory to create renderers for text, tables, and charts.

## 2. Identifying the Product Families

We choose two formats to demonstrate with standalone Java code using no external libraries:

1. **HTML:** text is placed in `<p>` elements, tables use `<table>`, and charts use bars laid out with HTML/CSS.
2. **Markdown:** text uses Markdown syntax, tables use `|` pipes, and charts are represented with character bars inside a code block. This is readable in any Markdown viewer supporting fenced code blocks.

Because basic Markdown **has no standard chart syntax**, the Markdown renderer suite deliberately chooses a character-based chart. In a real product, this could be replaced with images, referenced SVGs, or an extended syntax such as Mermaid if the display platform supports it.

| Product Type | HTML Family | Markdown Family |
| --- | --- | --- |
| Text | `HtmlTextRenderer` → `<p>...` | `MarkdownTextRenderer` → Markdown paragraph |
| Table | `HtmlTableRenderer` → `<table>...` | `MarkdownTableRenderer` → `|`-delimited table |
| Chart | `HtmlChartRenderer` → HTML/CSS bars | `MarkdownChartRenderer` → character chart |
| Factory | `HtmlRendererFactory` | `MarkdownRendererFactory` |

The three corresponding **abstract products** are:

- `TextRenderer` takes text and returns rendered content.
- `TableRenderer` takes column headers and data rows.
- `ChartRenderer` takes label–value pairs of a numeric series.

**Abstract factory** `RendererFactory` declares three renderer-creation methods. It also has a method to assemble rendered sections into a complete document in that format; this assembly step must also belong to the format mechanism to avoid mixing, such as placing Markdown directly inside a `<body>` tag.

```mermaid
classDiagram
    class RendererFactory {
      <<interface>>
      +createTextRenderer() TextRenderer
      +createTableRenderer() TableRenderer
      +createChartRenderer() ChartRenderer
      +assemble(title, sections) String
    }
    class HtmlRendererFactory
    class MarkdownRendererFactory
    class TextRenderer {
      <<interface>>
      +render(text) String
    }
    class TableRenderer {
      <<interface>>
      +render(headers, rows) String
    }
    class ChartRenderer {
      <<interface>>
      +render(values) String
    }
    class ReportService {
      -factory RendererFactory
      +generate(report) String
    }
    RendererFactory <|.. HtmlRendererFactory
    RendererFactory <|.. MarkdownRendererFactory
    ReportService --> RendererFactory
    RendererFactory ..> TextRenderer : creates
    RendererFactory ..> TableRenderer : creates
    RendererFactory ..> ChartRenderer : creates
```

**Responsibility boundaries:**

- `ReportService` decides **which sections a report needs** and their order.
- `RendererFactory` decides **which format's renderer suite to create** and **how to assemble them into a document**.
- Each renderer decides **how to represent one content type**.
- The application startup point (*composition root*) decides whether to use `HtmlRendererFactory` or `MarkdownRendererFactory`.

Report data (title, table, metrics) remains plain data without carrying HTML tags or Markdown syntax.

## 3. Standalone Java 17 Example

Create a file `ReportRendererDemo.java` with the following code. The example uses functional interfaces for the three abstract product types; the two concrete factories provide **three dedicated implementations** for HTML and Markdown. Renderers return strings for easy inspection; in a real system, they could write to streams, build a DOM, or produce PDF library objects.

```java
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;

public final class ReportRendererDemo {

    // Abstract products: input is data, output is a document section.
    @FunctionalInterface
    interface TextRenderer {
        String render(String text);
    }

    @FunctionalInterface
    interface TableRenderer {
        String render(List<String> headers, List<List<String>> rows);
    }

    @FunctionalInterface
    interface ChartRenderer {
        String render(Map<String, Integer> values);
    }

    // Abstract factory: creates the full renderer suite and assembles the document.
    interface RendererFactory {
        TextRenderer createTextRenderer();
        TableRenderer createTableRenderer();
        ChartRenderer createChartRenderer();
        String assemble(String title, List<String> sections);
    }

    // Data independent of output format.
    record Report(
        String title,
        String introduction,
        List<String> headers,
        List<List<String>> rows,
        Map<String, Integer> chartValues
    ) {}

    // Client does not need to know concrete renderer names.
    static final class ReportService {
        private final RendererFactory factory;

        ReportService(RendererFactory factory) {
            this.factory = factory;
        }

        String generate(Report report) {
            TextRenderer text = factory.createTextRenderer();
            TableRenderer table = factory.createTableRenderer();
            ChartRenderer chart = factory.createChartRenderer();

            List<String> sections = List.of(
                text.render(report.introduction()),
                table.render(report.headers(), report.rows()),
                chart.render(report.chartValues())
            );

            return factory.assemble(report.title(), sections);
        }
    }

    // Shared helpers to prevent data errors in the example.
    static void checkTable(List<String> headers, List<List<String>> rows) {
        if (headers.isEmpty()) {
            throw new IllegalArgumentException("Table must have at least one column");
        }
        for (List<String> row : rows) {
            if (row.size() != headers.size()) {
                throw new IllegalArgumentException("Cell count must equal column count");
            }
        }
    }

    static int chartMaximum(Map<String, Integer> values) {
        int max = 0;
        for (Integer value : values.values()) {
            if (value == null || value < 0) {
                throw new IllegalArgumentException(
                    "Chart values must be non-negative integers");
            }
            max = Math.max(max, value);
        }
        return Math.max(1, max); // Avoid division by 0 if chart is empty/all 0.
    }

    // Escape data when placing into HTML content.
    static String html(String value) {
        return value.replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
            .replace("\"", "&quot;");
    }

    // Escape common Markdown characters in paragraphs.
    static String markdown(String value) {
        return value.replace("\\", "\\\\")
            .replace("*", "\\*")
            .replace("_", "\\_")
            .replace("`", "\\`")
            .replace("#", "\\#")
            .replace("[", "\\[")
            .replace("]", "\\]")
            .replace("<", "&lt;")
            .replace(">", "&gt;");
    }

    // Table cells must also escape column separators and strip line breaks.
    static String markdownCell(String value) {
        return markdown(value)
            .replace("|", "\\|")
            .replace("\r", " ")
            .replace("\n", " ");
    }

    // HTML product family.
    static final class HtmlRendererFactory implements RendererFactory {

        @Override
        public TextRenderer createTextRenderer() {
            return value -> "<p>" + html(value) + "</p>";
        }

        @Override
        public TableRenderer createTableRenderer() {
            return (headers, rows) -> {
                checkTable(headers, rows);
                StringBuilder out = new StringBuilder("<table border=\"1\">\n");
                out.append("<thead><tr>");
                for (String header : headers) {
                    out.append("<th>").append(html(header)).append("</th>");
                }
                out.append("</tr></thead>\n<tbody>\n");
                for (List<String> row : rows) {
                    out.append("<tr>");
                    for (String cell : row) {
                        out.append("<td>").append(html(cell)).append("</td>");
                    }
                    out.append("</tr>\n");
                }
                return out.append("</tbody></table>").toString();
            };
        }

        @Override
        public ChartRenderer createChartRenderer() {
            return values -> {
                int max = chartMaximum(values);
                StringBuilder out =
                    new StringBuilder("<section><h2>Order Count Chart</h2>\n");
                for (Map.Entry<String, Integer> entry : values.entrySet()) {
                    int width = (int) Math.round(
                        entry.getValue() * 100.0 / max
                    );
                    out.append("<div><span>")
                        .append(html(entry.getKey()))
                        .append(": ")
                        .append(entry.getValue())
                        .append("</span><div style=\"background:steelblue;")
                        .append("height:12px;width:")
                        .append(width)
                        .append("%\"></div></div>\n");
                }
                return out.append("</section>").toString();
            };
        }

        @Override
        public String assemble(String title, List<String> sections) {
            return "<!doctype html>\n<html lang=\"en\">\n<head>"
                + "<meta charset=\"UTF-8\"><title>"
                + html(title)
                + "</title></head>\n<body>\n<h1>"
                + html(title)
                + "</h1>\n"
                + String.join("\n", sections)
                + "\n</body></html>\n";
        }
    }

    // Markdown product family.
    static final class MarkdownRendererFactory implements RendererFactory {

        @Override
        public TextRenderer createTextRenderer() {
            return ReportRendererDemo::markdown;
        }

        @Override
        public TableRenderer createTableRenderer() {
            return (headers, rows) -> {
                checkTable(headers, rows);
                StringBuilder out = new StringBuilder();
                out.append("| ")
                    .append(String.join(" | ",
                        headers.stream().map(ReportRendererDemo::markdownCell)
                            .toList()))
                    .append(" |\n");
                out.append("|")
                    .append(" --- |".repeat(headers.size()))
                    .append("\n");
                for (List<String> row : rows) {
                    out.append("| ")
                        .append(String.join(" | ",
                            row.stream().map(ReportRendererDemo::markdownCell)
                                .toList()))
                        .append(" |\n");
                }
                return out.toString();
            };
        }

        @Override
        public ChartRenderer createChartRenderer() {
            return values -> {
                int max = chartMaximum(values);
                StringBuilder out = new StringBuilder(
                    "## Order Count Chart\n\n```text\n"
                );
                for (Map.Entry<String, Integer> entry : values.entrySet()) {
                    int count = entry.getValue() == 0
                        ? 0
                        : Math.max(1, (int) Math.round(
                            entry.getValue() * 20.0 / max));
                    String label = entry.getKey()
                        .replace("\r", " ")
                        .replace("\n", " ")
                        .replace("`", "'");
                    out.append(label)
                        .append(" | ")
                        .append("#".repeat(count))
                        .append(" (")
                        .append(entry.getValue())
                        .append(")\n");
                }
                return out.append("```\n").toString();
            };
        }

        @Override
        public String assemble(String title, List<String> sections) {
            return "# " + markdown(title) + "\n\n"
                + String.join("\n\n", sections) + "\n";
        }
    }

    // Composition root: the single place where the renderer family is chosen.
    public static void main(String[] args) {
        if (args.length > 1) {
            throw new IllegalArgumentException(
                "Usage: java ReportRendererDemo [html|markdown]");
        }
        String format = args.length == 0
            ? "html" : args[0].toLowerCase(Locale.ROOT);

        RendererFactory factory = switch (format) {
            case "html" -> new HtmlRendererFactory();
            case "markdown" -> new MarkdownRendererFactory();
            default -> throw new IllegalArgumentException(
                "Unsupported format: " + format);
        };

        Map<String, Integer> chart = new LinkedHashMap<>();
        chart.put("Month 1", 12);
        chart.put("Month 2", 20);
        chart.put("Month 3", 16);

        Report report = new Report(
            "Sales Report",
            "Order count in the first three months of the year.",
            List.of("Month", "Orders"),
            List.of(
                List.of("Month 1", "12"),
                List.of("Month 2", "20"),
                List.of("Month 3", "16")
            ),
            chart
        );

        System.out.print(new ReportService(factory).generate(report));
    }
}
```

**Note on the example:** the product interfaces are implemented using lambdas created by the concrete factories. This is still a family of concrete renderers: each factory provides all three behaviors corresponding to its format. When renderer logic grows large, the lambdas should be promoted to `HtmlTextRenderer`, `HtmlTableRenderer`, `HtmlChartRenderer` (and the corresponding Markdown set) so each class has clearer responsibilities.

### Running and Observing the Output

Compile:

```bash
javac -encoding UTF-8 ReportRendererDemo.java
```

Export HTML:

```bash
java ReportRendererDemo html > report.html
```

Open `report.html` in a browser. The document will have a title, an introductory paragraph, a three-month table, and HTML/CSS chart bars. The key part of the output is:

```html
<p>Order count in the first three months of the year.</p>
<table border="1">
  <thead><tr><th>Month</th><th>Orders</th></tr></thead>
  <!-- Data rows -->
</table>
<section>
  <h2>Order Count Chart</h2>
  <!-- Chart bars -->
</section>
```

The snippet above is an **abbreviated illustration**; the program emits all rows, tags, and styling attributes.

Export Markdown:

```bash
java ReportRendererDemo markdown > report.md
```

The Markdown content will look similar to:

````markdown
# Sales Report

Order count in the first three months of the year.

| Month | Orders |
| --- | --- |
| Month 1 | 12 |
| Month 2 | 20 |
| Month 3 | 16 |

## Order Count Chart

```text
Month 1 | ############ (12)
Month 2 | #################### (20)
Month 3 | ################ (16)
```
````

The Markdown chart uses up to 20 `#` characters for the largest value. The actual value is always printed beside it, so rounding bar lengths does not lose numeric data. The HTML format uses bars whose width is calculated as a percentage of the maximum value.

## 4. Why Is This Abstract Factory and Not Just an if/switch?

The `switch (format)` inside `main` itself is not a problem: an application **must have one place** that turns a configuration request into a concrete object. The value of Abstract Factory lies in the fact that `ReportService`:

1. Does not call `new Html...` or `new Markdown...` for each component.
2. Does not check `format` when rendering each paragraph, table, or chart.
3. Receives exactly one `RendererFactory` and creates the entire product kit through a shared contract.
4. Can be tested with a mock factory without generating actual HTML or Markdown files.

As a result, when adding a new format, changes are mainly confined to **the new renderer family and the factory selection point**, while the order and logic of report content remain intact.

```mermaid
flowchart LR
    DATA["Report: shared data"] --> SERVICE["ReportService"]
    CONFIG["format=html or markdown"] --> SELECT["Select RendererFactory"]
    SELECT -->|HTML| HTML["HtmlRendererFactory"]
    SELECT -->|Markdown| MD["MarkdownRendererFactory"]
    HTML --> SERVICE
    MD --> SERVICE
    SERVICE --> TXT["TextRenderer"]
    SERVICE --> TABLE["TableRenderer"]
    SERVICE --> CHART["ChartRenderer"]
    TXT --> RESULT["Same-format document"]
    TABLE --> RESULT
    CHART --> RESULT
```

A subtle point: **Abstract Factory structurally guarantees choosing the right renderer suite, but does not automatically guarantee every output is valid**. HTML/Markdown quality still depends on each concrete renderer, data escaping, formatting rules, and test suites.

## 5. Extending to PDF, DOCX, or Other Formats

Suppose the application needs to add `PdfRendererFactory`. Design-wise, the new factory must provide:

- `PdfTextRenderer`: uses a PDF library API to write paragraphs with fonts, alignment, and page breaks.
- `PdfTableRenderer`: builds tables, column widths, headers, and page breaks.
- `PdfChartRenderer`: draws vector charts or inserts chart images into the document.
- A mechanism to assemble content into a PDF document with a clear lifecycle.

**Important difference:** PDF is a binary format and cannot be accurately represented by a single Markdown or HTML string. To support PDF in a real product, the example's `String render(...)` contract should be redesigned into a storage-independent contract, for example:

```java
interface DocumentContext {
    // Holds resources and state of the document being generated.
}

interface TextRenderer {
    void render(String text, DocumentContext context);
}

interface TableRenderer {
    void render(
        List<String> headers,
        List<List<String>> rows,
        DocumentContext context
    );
}

interface ChartRenderer {
    void render(Map<String, Integer> values, DocumentContext context);
}

interface RendererFactory {
    DocumentContext openDocument(String title);
    TextRenderer createTextRenderer();
    TableRenderer createTableRenderer();
    ChartRenderer createChartRenderer();
    byte[] finishDocument(DocumentContext context);
}
```

This is an **architectural sketch**, not a complete PDF API or a standalone runnable program. In a real implementation, you must add resource management (closing streams/documents), Unicode fonts, page sizes, pagination, images, and I/O error handling. Depending on the library, the factory may need to create renderers bound to the same document context to avoid mixing documents.

Design lesson: **do not force disparate formats into an ill-fitting return type**. The Abstract Factory pattern keeps the idea of "creating components belonging to a family"; the concrete rendering contract must accurately reflect how the system outputs data.

## 6. Consistency and Practical Risks

### 6.1. Do not mix renderers from different families

The snippet below illustrates an inconsistent configuration:

```java
// Anti-example: output content mixes two formats.
TextRenderer text = new HtmlRendererFactory().createTextRenderer();
TableRenderer table =
    new MarkdownRendererFactory().createTableRenderer();
```

If both outputs are assembled into an HTML document, the Markdown table may appear only as raw text; if assembled into Markdown, HTML tags may render differently across viewers. Pass **one** concrete factory for the entire report export session to preserve the product family.

### 6.2. Escape data by format and by context

User data may contain `&`, `<`, `|`, or characters with markup meaning. The example uses `html()` and `markdownCell()` to avoid breaking basic HTML and Markdown table structures.

In a real system, escaping must match **specific contexts**: HTML elements, HTML attributes, URLs, CSS, JavaScript strings, Markdown blocks, or chart data each have different rules. For instance, insert dynamic values only into **text content** and use validated numbers for bar widths; do not place arbitrary user strings directly inside `style` or an HTML string.

### 6.3. Ensure data integrity and display order

Tables must have the same number of cells on every row. Order-count charts must block negative values if the business rules disallow them. Data series order also matters: the example uses `LinkedHashMap` to preserve month order; if chronological sorting is required, perform it in the data preparation layer rather than letting each renderer pick a different order.

### 6.4. Resource management and large documents

String concatenation fits small examples. When generating thousands of rows or high-resolution images, consider streaming writes, pagination, memory limits, fonts, and resource closing mechanisms. Avoid letting independent renderers write to separate files and stitching them manually if the format requires shared document state.

## 7. Testing by Renderer Family

A test plan may include:

| Scenario | Expectation |
| --- | --- |
| Export HTML | Contains `<p>`, `<table>`, HTML chart bars, and closing document tags |
| Export Markdown | Contains paragraphs, valid table syntax, and a character chart in fenced code |
| Same dataset across both formats | Counts, labels, and data order remain unchanged |
| Table cell containing `|` | Markdown table preserves valid structure |
| Text containing `<` or `&` | HTML output does not break tag structure |
| Row with mismatched cell count | Fails fast before emitting a malformed document |
| Chart with negative value | Reports an error as it violates the example's invariant |
| Chart with all zeros | No division by zero; bar length equals 0 |
| Unsupported format requested | Clear error at the factory selection point |
| Add new concrete factory | `ReportService` needs no edits if shared contracts stay unchanged |

**Testing factory substitutability:** you can create a `FakeRendererFactory` returning deterministic strings such as `TEXT`, `TABLE`, `CHART`. Then assert that `ReportService` invokes the right three renderers in order regardless of how HTML or Markdown is generated.

This is a direct benefit of dependency injection: testing report aggregation behavior independently of file-export details.

## 8. When Does This Pattern Fit or Become Overkill?

Abstract Factory is especially useful when:

- There are **multiple formats** all requiring **multiple related component types** (text, tables, charts, annotations...).
- **Compatibility** between renderers and the document assembler must be preserved.
- Report generation business code should stay independent of HTML/PDF/DOCX export libraries or output variants.
- A new format must be added without changing report-generating clients.

Abstract Factory may be unnecessary if the application only exports a single text string in one format or has only **one** renderer. A `ReportExporter` interface with `HtmlExporter` and `MarkdownExporter` implementations can be simpler and easier to maintain when separating three product types is unnecessary. If the most frequent change is **adding component types** (e.g., pivot tables, maps, video), Abstract Factory will require adding methods and updating every concrete factory. Weigh the system's scope and rate of change.

## 9. Practice Exercise

An analytics platform needs to export executive reports in two formats: **Web Dashboard** and **PDF**. Each report contains a description section, a KPI table, and a trend chart.

1. List the three abstract products and two concrete product families.
2. Identify which class should receive `RendererFactory` to build the report and which class selects the variant from configuration.
3. If `CsvRendererFactory` is added, how should the chart be represented when CSV does not directly support graphics? Is this still the same reasonable renderer contract?
4. If every PDF renderer requires the same `PdfDocumentContext`, indicate where document lifecycle and closing should be managed.
5. Design a test verifying that the renderer suite does not alter numeric figures between HTML and PDF.

**Hint:** CSV is a case that warrants revisiting product requirements: you might export the data table serving as the chart's source rather than generating graphics. When a format cannot represent a requested product type, explicitly define a fallback policy, report unsupported capability, or split the contract instead of pretending all formats share identical capabilities.

---

**Takeaway:** in this scenario, **document format is the variation axis**, while **text, table, and chart are product types within a family**. Abstract Factory lets the report builder use a compatible suite of renderers, centralizes format selection, and keeps business data decoupled from presentation details.
