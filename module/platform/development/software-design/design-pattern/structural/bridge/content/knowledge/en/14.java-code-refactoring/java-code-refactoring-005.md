# Keeping High-Level Behavior in Abstraction and RefinedAbstraction

When refactoring Java code toward Bridge, you must clearly separate which behavior belongs on the **Abstraction** side and which belongs on the **Implementor** side. The Abstraction orchestrates the high-level workflow requested by clients; **RefinedAbstractions** supply variants of that workflow. The Implementor provides the primitive operations needed to execute the workflow on each technology or backend.

A common refactoring mistake is pushing too much responsibility into ConcreteImplementors. When that happens, renderers or drivers start making business decisions such as selecting report content, filtering data, or applying user policies. Another mistake is creating a separate class for every combination of business variant and format, causing class counts to grow rapidly. Bridge keeps the workflow and business variants on the abstraction side, and technical details on the implementation side.

This lesson uses a report-exporting example to define responsibility boundaries, identify code needing refactoring, structure the workflow in Abstraction, extend behavior in RefinedAbstraction, and test combinations between the two dimensions.

## 1. Distinguishing High-Level Behavior from Primitive Operations

Start by asking: what is the client asking the system to accomplish? That is usually high-level behavior. Next ask: what technical operations does the system need to accomplish it? That is what can go into the Implementor.

For a report-exporting feature:

| Behavior or Operation | Appropriate Role | Reason |
|---|---|---|
| Validating that report data is valid | Abstraction | Shared rule before exporting |
| Coordinating the order of preparing content then rendering | Abstraction | Shared workflow used by clients |
| Selecting detailed or summary content | RefinedAbstraction | Two business variants of the report |
| Choosing how headings and sections are represented as HTML | ConcreteImplementor | HTML formatting detail |
| Choosing how headings and sections are represented as Markdown | ConcreteImplementor | Markdown formatting detail |
| Producing output with MIME type and file extension | ConcreteImplementor | Metadata tied to output format |

The Abstraction does not need to know whether HTML uses `h1` tags or Markdown uses `#`. The ConcreteImplementor does not need to know why a report includes only summaries. The two sides communicate via a shared data model and contract.

## 2. Identifying Problems in Code Before Refactoring

Suppose the application initially has four classes:

- DetailedHtmlReport
- SummaryHtmlReport
- DetailedMarkdownReport
- SummaryMarkdownReport

Each class validates data, selects content, formats headings, and builds the output itself. The code may run correctly, but responsibilities are mixed together:

- Validation rules are duplicated across multiple classes.
- Changing the export workflow requires editing multiple classes.
- Adding a new format forces creating new classes for every report style.
- Adding a new report style forces duplicating logic for every format.

With `m` content variants and `n` formats, pairing via combined classes can require roughly `m × n` classes. The problem is not the class count by itself, but forcing two dimensions of change into the same hierarchy.

Another symptom is an exporter class both making business decisions and calling format-specific APIs:

~~~java
class SummaryHtmlReport {
    String export(ReportSource source) {
        // Validate data.
        // Select summary parts.
        // Concatenate HTML strings.
        // Attach HTML file metadata.
        return "...";
    }
}
~~~

If SummaryMarkdownReport performs the same validation and content-selection steps while concatenating Markdown strings, the shared workflow has been duplicated. Refactoring should separate the workflow, content variants, and formatting strategies into distinct roles.

## 3. Dividing Responsibilities After Refactoring

The target design has two dimensions:

- **Abstraction:** ReportExporter holds the report-exporting workflow.
- **RefinedAbstraction:** DetailedReportExporter and SummaryReportExporter decide which content goes into the report.
- **Implementor:** ReportRenderer declares the operation to render a report model.
- **ConcreteImplementor:** HtmlReportRenderer and MarkdownReportRenderer convert the shared model into concrete formats.

Diagram:

~~~mermaid
classDiagram
    class ReportExporter {
        -ReportRenderer renderer
        +export(ReportSource) RenderedReport
        #prepareContent(ReportSource) ReportContent
    }
    class DetailedReportExporter
    class SummaryReportExporter
    class ReportRenderer {
        <<interface>>
        +render(ReportContent) RenderedReport
    }
    class HtmlReportRenderer
    class MarkdownReportRenderer
    ReportExporter *--> ReportRenderer : delegates
    DetailedReportExporter --|> ReportExporter
    SummaryReportExporter --|> ReportExporter
    HtmlReportRenderer ..|> ReportRenderer
    MarkdownReportRenderer ..|> ReportRenderer
~~~

Two relationships must be distinguished:

1. DetailedReportExporter and SummaryReportExporter inherit from ReportExporter to extend the abstraction side.
2. ReportExporter holds a ReportRenderer reference to delegate formatting. This is composition between the two sides of Bridge.

Inheritance is used within the abstraction dimension; composition connects the abstraction to the implementation. No class has to inherit both a report style and a renderer.

## 4. Keeping the Workflow Stable in Abstraction

The Abstraction should own the shared workflow that every report variant must follow. For example:

1. Receive source data.
2. Check shared preconditions.
3. Prepare content according to the report variant.
4. Validate the prepared content model.
5. Call the Implementor to render.
6. Return the result to the client.

In Java, you can use a final method as the workflow entry point and an abstract method as the extension point:

~~~java
abstract class ReportExporter {
    private final ReportRenderer renderer;

    protected ReportExporter(ReportRenderer renderer) {
        this.renderer = Objects.requireNonNull(renderer, "renderer");
    }

    public final RenderedReport export(ReportSource source) {
        Objects.requireNonNull(source, "source");
        validateSource(source);

        ReportContent content = prepareContent(source);
        validateContent(content);

        return Objects.requireNonNull(
                renderer.render(content),
                "renderer result"
        );
    }

    protected abstract ReportContent prepareContent(ReportSource source);

    private void validateSource(ReportSource source) {
        if (source.sections().isEmpty()) {
            throw new IllegalArgumentException(
                    "Report must contain at least one section"
            );
        }
    }

    private void validateContent(ReportContent content) {
        Objects.requireNonNull(content, "content");
        if (content.sections().isEmpty()) {
            throw new IllegalStateException(
                    "Prepared report must contain at least one section"
            );
        }
    }
}
~~~

export() preserves step ordering and is declared final so subclasses cannot accidentally skip validation or omit calling the renderer. prepareContent() is the extension point for RefinedAbstractions. The Abstraction knows how the workflow must proceed, without deciding which fields each report type extracts from the source.

This is an application of the Template Method technique inside the abstraction dimension. Template Method fixes the workflow sequence through inheritance; Bridge is still formed by composition between ReportExporter and ReportRenderer. Both techniques can coexist because they solve different relationships.

## 5. Placing Business Variants in RefinedAbstraction

DetailedReportExporter keeps full detailed content. SummaryReportExporter selects summary content. Both change only how content is prepared:

~~~java
final class DetailedReportExporter extends ReportExporter {
    DetailedReportExporter(ReportRenderer renderer) {
        super(renderer);
    }

    @Override
    protected ReportContent prepareContent(ReportSource source) {
        List<ReportSection> sections = source.sections().stream()
                .map(section -> new ReportSection(
                        section.heading(),
                        section.details()
                ))
                .toList();
        return new ReportContent(source.title(), sections);
    }
}

final class SummaryReportExporter extends ReportExporter {
    SummaryReportExporter(ReportRenderer renderer) {
        super(renderer);
    }

    @Override
    protected ReportContent prepareContent(ReportSource source) {
        List<ReportSection> sections = source.sections().stream()
                .map(section -> new ReportSection(
                        section.heading(),
                        section.summary()
                ))
                .toList();
        return new ReportContent(source.title(), sections);
    }
}
~~~

These classes do not instantiate renderers and do not build HTML or Markdown strings. They only decide the content model the report needs. When adding ComplianceReportExporter, the new class can pick the fields suited to compliance reports without modifying HtmlReportRenderer or MarkdownReportRenderer.

If a variant differs by only a small rule, you can pass a policy or function instead of creating a new subclass. Use RefinedAbstraction when a variant has a distinct name, responsibility, and high-level behavior clear enough to merit representation as an abstraction type.

## 6. Keeping Formatting Details in ConcreteImplementor

The renderer contract accepts only the prepared report model:

~~~java
interface ReportRenderer {
    RenderedReport render(ReportContent content);
}
~~~

HtmlReportRenderer converts the shared model into HTML. MarkdownReportRenderer converts the same model into Markdown. Neither class checks detailed- vs. summary-report policies; they simply format the data they receive.

~~~java
final class HtmlReportRenderer implements ReportRenderer {
    @Override
    public RenderedReport render(ReportContent content) {
        StringBuilder out = new StringBuilder();
        out.append("<!doctype html><html><body><h1>")
                .append(escapeHtml(content.title()))
                .append("</h1>");

        for (ReportSection section : content.sections()) {
            out.append("<section><h2>")
                    .append(escapeHtml(section.heading()))
                    .append("</h2><p>")
                    .append(escapeHtml(section.body()))
                    .append("</p></section>");
        }
        out.append("</body></html>");

        return new RenderedReport(
                out.toString(),
                "text/html; charset=UTF-8",
                ".html"
        );
    }

    private String escapeHtml(String value) {
        return value.replace("&", "&amp;")
                .replace("<", "&lt;")
                .replace(">", "&gt;")
                .replace("\"", "&quot;")
                .replace("'", "&#39;");
    }
}

final class MarkdownReportRenderer implements ReportRenderer {
    @Override
    public RenderedReport render(ReportContent content) {
        StringBuilder out = new StringBuilder();
        out.append("# ").append(content.title()).append("\n\n");

        for (ReportSection section : content.sections()) {
            out.append("## ").append(section.heading()).append("\n\n")
                    .append(section.body()).append("\n\n");
        }

        return new RenderedReport(
                out.toString(),
                "text/markdown; charset=UTF-8",
                ".md"
        );
    }
}
~~~

HtmlReportRenderer handles escaping characters that carry special meaning in HTML. That is the HTML renderer's responsibility because it is tied to the output format. MarkdownReportRenderer produces Markdown syntax and corresponding metadata. If PDF is needed later, we add PdfReportRenderer without changing how RefinedAbstractions select content.

## 7. Complete Java Example After Refactoring

The code below combines the components into a standalone runnable example. The example uses Java 17 because it uses records and Stream.toList().

~~~java
import java.util.List;
import java.util.Objects;

record SourceSection(String heading, String details, String summary) {
    SourceSection {
        Objects.requireNonNull(heading, "heading");
        Objects.requireNonNull(details, "details");
        Objects.requireNonNull(summary, "summary");
    }
}

record ReportSource(String title, List<SourceSection> sections) {
    ReportSource {
        Objects.requireNonNull(title, "title");
        sections = List.copyOf(
                Objects.requireNonNull(sections, "sections")
        );
    }
}

record ReportSection(String heading, String body) {
    ReportSection {
        Objects.requireNonNull(heading, "heading");
        Objects.requireNonNull(body, "body");
    }
}

record ReportContent(String title, List<ReportSection> sections) {
    ReportContent {
        Objects.requireNonNull(title, "title");
        sections = List.copyOf(
                Objects.requireNonNull(sections, "sections")
        );
    }
}

record RenderedReport(
        String content,
        String mediaType,
        String fileExtension
) {
    RenderedReport {
        Objects.requireNonNull(content, "content");
        Objects.requireNonNull(mediaType, "mediaType");
        Objects.requireNonNull(fileExtension, "fileExtension");
    }
}

interface ReportRenderer {
    RenderedReport render(ReportContent content);
}

final class HtmlReportRenderer implements ReportRenderer {
    @Override
    public RenderedReport render(ReportContent content) {
        StringBuilder out = new StringBuilder();
        out.append("<!doctype html><html><body><h1>")
                .append(escapeHtml(content.title()))
                .append("</h1>");

        for (ReportSection section : content.sections()) {
            out.append("<section><h2>")
                    .append(escapeHtml(section.heading()))
                    .append("</h2><p>")
                    .append(escapeHtml(section.body()))
                    .append("</p></section>");
        }
        out.append("</body></html>");

        return new RenderedReport(
                out.toString(),
                "text/html; charset=UTF-8",
                ".html"
        );
    }

    private String escapeHtml(String value) {
        return value.replace("&", "&amp;")
                .replace("<", "&lt;")
                .replace(">", "&gt;")
                .replace("\"", "&quot;")
                .replace("'", "&#39;");
    }
}

final class MarkdownReportRenderer implements ReportRenderer {
    @Override
    public RenderedReport render(ReportContent content) {
        StringBuilder out = new StringBuilder();
        out.append("# ").append(content.title()).append("\n\n");

        for (ReportSection section : content.sections()) {
            out.append("## ").append(section.heading()).append("\n\n")
                    .append(section.body()).append("\n\n");
        }

        return new RenderedReport(
                out.toString(),
                "text/markdown; charset=UTF-8",
                ".md"
        );
    }
}

abstract class ReportExporter {
    private final ReportRenderer renderer;

    protected ReportExporter(ReportRenderer renderer) {
        this.renderer = Objects.requireNonNull(renderer, "renderer");
    }

    public final RenderedReport export(ReportSource source) {
        Objects.requireNonNull(source, "source");
        if (source.sections().isEmpty()) {
            throw new IllegalArgumentException(
                    "Report must contain at least one section"
            );
        }

        ReportContent content = prepareContent(source);
        if (content.sections().isEmpty()) {
            throw new IllegalStateException(
                    "Prepared report must contain at least one section"
            );
        }
        return Objects.requireNonNull(
                renderer.render(content),
                "renderer result"
        );
    }

    protected abstract ReportContent prepareContent(ReportSource source);
}

final class DetailedReportExporter extends ReportExporter {
    DetailedReportExporter(ReportRenderer renderer) {
        super(renderer);
    }

    @Override
    protected ReportContent prepareContent(ReportSource source) {
        List<ReportSection> sections = source.sections().stream()
                .map(section -> new ReportSection(
                        section.heading(),
                        section.details()
                ))
                .toList();
        return new ReportContent(source.title(), sections);
    }
}

final class SummaryReportExporter extends ReportExporter {
    SummaryReportExporter(ReportRenderer renderer) {
        super(renderer);
    }

    @Override
    protected ReportContent prepareContent(ReportSource source) {
        List<ReportSection> sections = source.sections().stream()
                .map(section -> new ReportSection(
                        section.heading(),
                        section.summary()
                ))
                .toList();
        return new ReportContent(source.title(), sections);
    }
}

public class BridgeRefactoringDemo {
    public static void main(String[] args) {
        ReportSource source = new ReportSource(
                "Business Results",
                List.of(
                        new SourceSection(
                                "Revenue",
                                "Revenue this quarter grew 12% compared to last quarter.",
                                "Revenue grew 12%."
                        ),
                        new SourceSection(
                                "Customers",
                                "There were 240 new customers this quarter.",
                                "Added 240 customers."
                        )
                )
        );

        ReportExporter detailedHtml =
                new DetailedReportExporter(new HtmlReportRenderer());
        ReportExporter summaryMarkdown =
                new SummaryReportExporter(new MarkdownReportRenderer());

        RenderedReport html = detailedHtml.export(source);
        RenderedReport markdown = summaryMarkdown.export(source);

        System.out.println(html.mediaType() + " " + html.fileExtension());
        System.out.println(markdown.mediaType() + " " + markdown.fileExtension());
    }
}
~~~

The snippet creates two combinations: a detailed report in HTML format and a summary report in Markdown format. You can create a detailed Markdown report or a summary HTML report simply by swapping the renderer passed to the constructor. No new class is needed per combination.

## 8. Process for Refactoring Combined Code to Bridge

When migrating an existing codebase, proceed in small steps to preserve behavior:

1. **List the dimensions of change.** Note business variants such as detailed/summary reports and technical variants such as HTML/Markdown/PDF.
2. **Identify the shared workflow.** Find steps repeated across all classes: input validation, preparation, renderer invocation, and returning output.
3. **Extract the shared data model.** Create ReportSource, ReportContent, and RenderedReport or equivalent types suited to your domain.
4. **Extract the Implementor.** Create ReportRenderer containing only the formatting operations the abstraction needs.
5. **Move backend details.** Move HTML, Markdown, or PDF assembly code into individual ConcreteImplementors.
6. **Create the Abstraction.** Move the shared workflow into ReportExporter; validate data and delegate rendering at a single point.
7. **Create RefinedAbstractions.** Move each report type's content-selection rules into corresponding subclasses or policies.
8. **Assemble via composition.** Pass the renderer through the constructor at the composition root or factory.
9. **Compare legacy and new behavior.** Using the same input data, compare content, metadata, and errors before removing legacy combined classes.

You do not need to migrate the entire system at once. You can keep legacy facades or factories constructing the new combinations internally, then migrate callers incrementally.

## 9. What Should and Should Not Live in the Abstraction

Abstraction should hold:

- The high-level API used by clients.
- The shared workflow and the step order that must be followed.
- Input validation or normalization meaningful across all variants.
- The reference to the Implementor and the delegation point.
- Invariants that every RefinedAbstraction must preserve.

Abstraction should not hold:

- Concrete class names like HtmlReportRenderer or MarkdownReportRenderer.
- Branches like `if (renderer instanceof HtmlReportRenderer)` to select formatting.
- Details for building HTML tags, escaping Markdown syntax, or configuring PDF libraries.
- Rules that apply to only a single report type.
- Logic to instantiate backends or read backend credentials.

RefinedAbstraction should hold:

- High-level behavioral variants meaningful to clients.
- Data selection or transformation rules belonging to that variant.
- Specialized hooks needed to participate in the shared workflow.

RefinedAbstraction should not:

- Duplicate the superclass's entire export() method.
- Instantiate ConcreteImplementors inside each method.
- Know backend formatting details.
- Call renderer SDKs directly or check concrete renderer classes.

## 10. Testing After Refactoring

After separating the two dimensions, tests should prove that the shared workflow is preserved and variants can combine independently.

| Scope | What to Verify |
|---|---|
| Abstraction | export() always validates data and calls the renderer in the right order |
| RefinedAbstraction | Detailed report uses details; summary report uses summary |
| ConcreteImplementor | HTML renderer produces valid HTML; Markdown renderer produces proper Markdown syntax |
| Composition | Each report variant can be paired with every renderer |
| Compatibility | Outputs and errors for existing callers are preserved as required by migration |

You can use a FakeReportRenderer to test the abstraction without depending on real formats. The fake records the ReportContent it receives; tests verify that DetailedReportExporter and SummaryReportExporter prepared the right data. Afterward, test each renderer separately to verify output formatting.

There should be at least one test per cell in the combination matrix:

| | HTML | Markdown |
|---|---|---|
| Detailed report | Detailed + HTML | Detailed + Markdown |
| Summary report | Summary + HTML | Summary + Markdown |

If PDF is added, simply expand the renderer test column. If a compliance report type is added, expand the RefinedAbstraction test row. The matrix surfaces cases early where a variant works with only one backend due to accidental dependence on specific details.

## 11. Common Refactoring Pitfalls

**Letting ConcreteImplementors decide business content.** A renderer should not pick summaries or filter sections by user role itself. Move content policies back to RefinedAbstraction or the business layer.

**Letting the Abstraction know concrete formats.** `instanceof HtmlReportRenderer` checks undermine substitutability. Call the ReportRenderer contract instead.

**Duplicating the workflow in each RefinedAbstraction.** When subclasses rewrite export() completely, validation steps and result handling quickly diverge. Keep the workflow in the Abstraction's shared method and expose only necessary hooks.

**Creating too many subclasses for minor variations.** Not every option warrants a new RefinedAbstraction. Use a typed parameter or policy when a variation does not form an independent high-level behavior type.

**Putting too much logic into the template method.** The Abstraction should orchestrate the workflow and uphold shared invariants. If this method becomes the place handling every business rule, extract a separate service or policy.

**Skipping post-refactoring output verification.** New code can be structurally right while changing section ordering, metadata, encoding, or error handling. Compare old and new outputs on representative data before migrating callers.

## 12. Refactoring Completion Checklist

Before wrapping up, check:

1. High-level workflow lives in the Abstraction with a single clear entry point.
2. RefinedAbstractions extend only the necessary business behavioral variants.
3. Implementor describes the technical operations the abstraction needs.
4. ConcreteImplementors hold all formatting or backend details.
5. Abstraction does not reference concrete renderer classes and does not use instanceof to choose a backend.
6. RefinedAbstractions do not duplicate the shared workflow or instantiate backends themselves.
7. Both sides are connected via composition and can be extended independently.
8. Required abstraction/implementation combinations are tested.
9. Outputs, metadata, errors, and invariants are compared against pre-refactoring behavior.
10. Factories or the composition root are responsible for assembling combinations.

When high-level behavior is kept inside Abstraction and RefinedAbstraction, each side has a clear reason to change. The Abstraction orchestrates the shared process, subclasses describe business variants, and ConcreteImplementors focus on how to execute on each technology. This structure lets you refactor Java code toward Bridge while preserving application behavior and reducing coupling between dimensions of variation.
