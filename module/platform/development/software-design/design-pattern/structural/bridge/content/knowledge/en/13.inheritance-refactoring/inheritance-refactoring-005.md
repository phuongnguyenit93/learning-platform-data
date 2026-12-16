# Establishing Invariants and Required Behavior Before Moving Code

Refactoring a system from inheritance to Bridge can change many classes at once. Before moving code, you must record **observable behavior**, **domain invariants**, and **supported combinations**. These form the baseline to determine whether the refactoring has preserved the program's meaning.

For example, a reporting application has two dimensions of variation: report type (`SummaryReport`, `AuditReport`) and export format (`Markdown`, `HTML`). The legacy system has combined classes such as `SummaryMarkdownReport`, `SummaryHtmlReport`, `AuditMarkdownReport`, and `AuditHtmlReport`. Each class both generates report content and formats the output. When splitting the two dimensions with Bridge, the goal is to preserve report content and business rules while moving formatting to the implementor.

## Why Record Behavior Before Refactoring?

Existing code may contain undocumented rules: item ordering, handling of empty data, rounding rules, event sorting, or error reporting. If you merely look at class names and move methods into an interface, you can unintentionally alter these rules.

Before editing, distinguish three kinds of information:

- **Observable behavior:** what clients or users actually receive, such as report content, item order, heading format, and public errors.
- **Business invariants:** what must always hold regardless of implementation, such as audit reports preserving event order, total revenue remaining unchanged by export format, or input data not being mutated in place.
- **Modifiable implementation details:** legacy class names, temporary string construction, export libraries, or inheritance structure. Keep them only if they are part of the public contract.

A successful refactoring preserves the first two groups and can replace the third.

## Identifying Two Dimensions of Variation in the Legacy System

Suppose the current structure consists of the following classes:

| Legacy Class | Report Type | Format |
|---|---|---|
| `SummaryMarkdownReport` | Summary | Markdown |
| `SummaryHtmlReport` | Summary | HTML |
| `AuditMarkdownReport` | Audit | Markdown |
| `AuditHtmlReport` | Audit | HTML |

Combined classes typically repeat two pieces of logic:

1. Creating business-meaningful content for each report type.
2. Converting that content into Markdown or HTML format.

These two parts change independently. When adding `InventoryReport`, the new business content must work with existing formats. When adding the `PlainText` format, existing report types must be exportable to that format without rewriting business rules.

```mermaid
classDiagram
    class SummaryMarkdownReport
    class SummaryHtmlReport
    class AuditMarkdownReport
    class AuditHtmlReport
    class ReportBase
    ReportBase <|-- SummaryMarkdownReport
    ReportBase <|-- SummaryHtmlReport
    ReportBase <|-- AuditMarkdownReport
    ReportBase <|-- AuditHtmlReport
```

With `m` report types and `n` formats, pairing via subclasses can require up to `m × n` classes. More important than class count is that a change in one dimension often forces modifying many classes in the other dimension.

## Listing Invariants Before Moving Code

Do not start by creating interfaces. First, determine what must stay the same. For the reporting example, the following invariants can be recorded:

| ID | Invariant or Behavior to Preserve | How to Verify |
|---|---|---|
| R1 | `SummaryReport` always has the title "Summary Report". | Compare the title in the neutral content. |
| R2 | Summary items appear in the order of revenue followed by order count. | Compare the item list by position. |
| R3 | `AuditReport` preserves the event order supplied by the data source. | Compare the event sequence before and after refactoring. |
| R4 | Formatters do not alter business values or reorder items. | Use the same `ReportDocument` for both exporters. |
| R5 | Input data is not mutated by the export process. | Pass an input copy and verify after the call. |
| R6 | Clients can still request report generation via the public `generate()` API. | Test at the client level. |
| R7 | Which report type and format pairs are supported must be preserved. | Cross-check the compatibility matrix. |

This list should reflect actual requirements. Do not turn every incidental detail into an invariant. For example, local variable names or internal call ordering do not need to be preserved if clients cannot observe them and they carry no business meaning.

## Capturing Current Output with Characterization Tests

When a system lacks thorough tests, create tests describing current behavior before refactoring. These tests are commonly called *characterization tests*. They record what the program currently does, even if the code is not yet ideally designed.

For example, if `SummaryMarkdownReport.generate()` currently returns:

```text
# Summary Report
- Revenue: 125 million VND
- Order count: 320
```

save the output or its meaningful parts. For audit reports, record event order and timestamp representation. For HTML, verify that content is properly escaped so data containing `<` or `&` does not become unintended markup.

Example JUnit 5 test before refactoring:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class SummaryMarkdownReportCharacterizationTest {
    @Test
    void keepsCurrentTitleAndSectionOrder() {
        SummaryMarkdownReport report =
                new SummaryMarkdownReport(125, 320);

        String expected = String.join("\n",
                "# Summary Report",
                "- Revenue: 125 million VND",
                "- Order count: 320");

        assertEquals(expected, report.generate());
    }
}
```

If output contains timestamps, random IDs, or environment data, fix the clock, data source, and configuration in tests. If the format has insignificant whitespace or line breaks, you can compare normalized structures; however, do not normalize so aggressively that you mask differences users actually observe.

## Defining the Compatibility Matrix

Before splitting classes, record which pairs are genuinely valid. In this example, both report types support both formats:

| Report Type / Exporter | Markdown | HTML |
|---|:---:|:---:|
| `SummaryReport` | Valid | Valid |
| `AuditReport` | Valid | Valid |

The matrix helps avoid a common refactoring mistake: building a technical structure that pairs everything while inadvertently allowing an unsupported business combination. If a report type has security rules or a mandatory format, mark invalid pairs and validate them at the factory or composition root.

The matrix also serves as the basis for determining which classes need testing after migration. You do not necessarily need to test every data scenario if contract tests and domain tests are already in place; however, every supported pair must be verified at least once at the integration level.

## Choosing the Boundary Between Abstraction and Implementor

Only after knowing what must be preserved do we determine what belongs to each side:

- `Report` is the Abstraction. It holds `ReportExporter`, exposes the `generate()` API, and coordinates content creation before delegating export.
- `SummaryReport` and `AuditReport` are Refined Abstractions. They produce report content according to business rules.
- `ReportExporter` is the Implementor contract. It accepts a neutral content model and converts it to the output format.
- `MarkdownExporter` and `HtmlExporter` are Concrete Implementors. They are responsible for the syntax and escaping rules of each format.

The neutral model `ReportDocument` serves as the data boundary between both sides. It holds the title and section list in the exact order created by the report type. The exporter does not need to know whether content came from `SummaryReport` or `AuditReport`.

```mermaid
classDiagram
    class Report {
        <<abstract>>
        -ReportExporter exporter
        +generate() String
        #createDocument() ReportDocument
    }
    class SummaryReport {
        #createDocument() ReportDocument
    }
    class AuditReport {
        #createDocument() ReportDocument
    }
    class ReportDocument {
        -String title
        -List~String~ sections
    }
    class ReportExporter {
        <<interface>>
        +export(document) String
    }
    class MarkdownExporter
    class HtmlExporter
    Report <|-- SummaryReport
    Report <|-- AuditReport
    Report *-- ReportExporter : composition
    Report --> ReportDocument : creates
    ReportExporter <|.. MarkdownExporter
    ReportExporter <|.. HtmlExporter
```

The `ReportExporter` contract accepts only `ReportDocument`. It does not accept `Report`, `SummaryReport`, or `AuditReport`, because doing so would make the implementation side depend back on the abstraction hierarchy.

## Refactored Java Example

The code below shows the target structure. `ReportDocument` holds neutral content and protects the section list from external modification.

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Objects;

// Neutral data shared across the Implementor contract.
final class ReportDocument {
    private final String title;
    private final List<String> sections;

    ReportDocument(String title, List<String> sections) {
        this.title = Objects.requireNonNull(title, "title");
        Objects.requireNonNull(sections, "sections");
        this.sections = Collections.unmodifiableList(
                new ArrayList<String>(sections));
    }

    String title() {
        return title;
    }

    List<String> sections() {
        return sections;
    }
}

// Implementor contract: converts neutral content to an output format.
interface ReportExporter {
    String export(ReportDocument document);
}

// Concrete Implementor A.
class MarkdownExporter implements ReportExporter {
    @Override
    public String export(ReportDocument document) {
        StringBuilder output = new StringBuilder();
        output.append("# ").append(document.title());
        for (String section : document.sections()) {
            output.append("\n- ").append(section);
        }
        return output.toString();
    }
}

// Concrete Implementor B.
class HtmlExporter implements ReportExporter {
    @Override
    public String export(ReportDocument document) {
        StringBuilder output = new StringBuilder();
        output.append("<h1>")
                .append(escapeHtml(document.title()))
                .append("</h1><ul>");
        for (String section : document.sections()) {
            output.append("<li>")
                    .append(escapeHtml(section))
                    .append("</li>");
        }
        output.append("</ul>");
        return output.toString();
    }

    private String escapeHtml(String value) {
        return value.replace("&", "&amp;")
                .replace("<", "&lt;")
                .replace(">", "&gt;")
                .replace("\"", "&quot;")
                .replace("'", "&#39;");
    }
}

// Abstraction: public API and shared flow.
abstract class Report {
    private final ReportExporter exporter;

    protected Report(ReportExporter exporter) {
        this.exporter = Objects.requireNonNull(exporter, "exporter");
    }

    public final String generate() {
        ReportDocument document = createDocument();
        return exporter.export(document);
    }

    protected abstract ReportDocument createDocument();
}

// Refined Abstraction A: preserves summary report business rules.
class SummaryReport extends Report {
    private final int revenueMillions;
    private final int orderCount;

    SummaryReport(ReportExporter exporter,
                  int revenueMillions, int orderCount) {
        super(exporter);
        if (revenueMillions < 0 || orderCount < 0) {
            throw new IllegalArgumentException("values must not be negative");
        }
        this.revenueMillions = revenueMillions;
        this.orderCount = orderCount;
    }

    @Override
    protected ReportDocument createDocument() {
        List<String> sections = new ArrayList<String>();
        sections.add("Revenue: " + revenueMillions + " million VND");
        sections.add("Order count: " + orderCount);
        return new ReportDocument("Summary Report", sections);
    }
}

// Refined Abstraction B: preserves input audit event order.
class AuditReport extends Report {
    private final List<String> events;

    AuditReport(ReportExporter exporter, List<String> events) {
        super(exporter);
        Objects.requireNonNull(events, "events");
        this.events = Collections.unmodifiableList(
                new ArrayList<String>(events));
    }

    @Override
    protected ReportDocument createDocument() {
        return new ReportDocument("Audit Log", events);
    }
}

public class BridgeRefactoringDemo {
    public static void main(String[] args) {
        Report summaryMarkdown =
                new SummaryReport(new MarkdownExporter(), 125, 320);
        Report summaryHtml =
                new SummaryReport(new HtmlExporter(), 125, 320);

        List<String> events = new ArrayList<String>();
        events.add("09:00 - User logged in");
        events.add("09:15 - User updated profile");

        Report auditMarkdown =
                new AuditReport(new MarkdownExporter(), events);
        Report auditHtml = new AuditReport(new HtmlExporter(), events);

        System.out.println(summaryMarkdown.generate());
        System.out.println(summaryHtml.generate());
        System.out.println(auditMarkdown.generate());
        System.out.println(auditHtml.generate());
    }
}
```

In this example, each refined abstraction only creates a `ReportDocument`; the exporter simply turns that document into an output string. Section order is preserved in `ReportDocument`, and the list is copied and wrapped as unmodifiable. `HtmlExporter` escapes data before placing it into markup. These rules preserve the invariants recorded before refactoring.

## Comparing Behavior Before and After Migration

After creating the new structure, re-run the characterization tests on the corresponding pairs:

| Behavior | Before Refactoring | After Refactoring | What to Verify |
|---|---|---|---|
| Report generation API | `generate()` on combined class | `generate()` on `Report` | Clients can still invoke the same public API. |
| Summary content | Logic inside each Summary-format class | `SummaryReport.createDocument()` | Title, values, and section order are unchanged. |
| Audit content | Logic inside each Audit-format class | `AuditReport.createDocument()` | Events keep exact order and content. |
| Markdown | Formatting code duplicated across report classes | `MarkdownExporter` | Title and list preserve exact structure. |
| HTML | HTML code duplicated across report classes | `HtmlExporter` | Content is escaped and item order is preserved. |
| Supported pairs | Existing combined classes | Composition root constructs pairs | No valid pair lost and no forbidden pair allowed. |

You do not necessarily have to keep old class names or internal structure. What must be preserved are the results and contracts clients rely on. If the old public API is used in many places, a forwarding facade or adapter can be kept for a transition period to migrate callers gradually.

## Safe Refactoring Sequence

A sequence that can be executed in small, easily verifiable steps:

1. **Run and record current state.** Collect sample outputs, edge cases, and public errors from each combined class.
2. **Write characterization tests.** Fix inputs and assert observable results. Ensure these tests run through the API currently used by clients.
3. **Build the compatibility matrix.** List report types, formats, and allowed pairs. Document reasons for invalid pairs.
4. **Extract neutral data.** Create `ReportDocument` to represent report content without Markdown or HTML details.
5. **Extract the Implementor contract.** Create `ReportExporter` with an operation accepting `ReportDocument`. Clearly define output semantics and error reporting.
6. **Migrate each format.** Extract Markdown logic into `MarkdownExporter` and HTML logic into `HtmlExporter`. Re-run characterization tests after each migration.
7. **Migrate each report type.** Move content creation logic into `SummaryReport` and `AuditReport`. Preserve business invariants.
8. **Wire at the composition root.** Create pairs via constructor injection or a factory. Clients accept `Report` instead of legacy combined classes where the API allows.
9. **Compare all valid pairs.** Run tests for every supported cell in the matrix and all recorded edge cases.
10. **Remove legacy classes after callers migrate.** Delete combined classes only when no code uses them and behavior has been verified.

Do not delete the entire old system and rewrite it in one shot. Migrating one axis at a time and testing after each step helps pinpoint exactly which change broke behavior.

## Common Deviations During Refactoring

- **Moving business logic into the exporter.** Then `MarkdownExporter` must know how to calculate revenue or filter audit events. Keep this logic in refined abstractions or an appropriate domain service.
- **Letting the exporter accept concrete report classes.** `export(SummaryReport report)` makes the implementor aware of the abstraction hierarchy and forces it to change when a new report type is added.
- **Changing item order when moving to the neutral model.** `ReportDocument` must preserve the order required by business rules; do not use a structure that does not guarantee ordering if order is part of the contract.
- **Losing escaping rules.** HTML formatting needs proper handling of special characters; passing raw strings into HTML can cause rendering bugs or markup injection risks.
- **Skipping edge cases.** Empty data, negative numbers, large lists, or special characters can reveal differences that ordinary examples do not show.
- **Still creating every pair class after refactoring.** If `SummaryMarkdownReport` and `SummaryHtmlReport` are still needed just to pair the two dimensions, Bridge has not been applied properly.
- **Deleting legacy APIs too early.** Callers may still depend on old classes or methods. Migrate callers and verify before removing them.

## When to Extend the Contract Instead of Only Adding a Refined Abstraction?

If a new report type can represent its content using the existing `ReportDocument`, only a refined abstraction needs to be added. If a new format requires underlying information that `ReportDocument` cannot yet represent, determine whether that information is genuinely shared data or merely an exporter-specific detail.

For example, if the HTML format needs language metadata and Markdown can also use that metadata, `ReportDocument` can be extended intentionally. If an exporter needs specific configuration such as compression level or encryption, pass that configuration through the exporter's constructor or a separate configuration type rather than adding unrelated fields to every report.

When modifying the `ReportExporter` interface, review all concrete implementors. Adding an abstract method can break compilation of existing classes. A `default` method should only be used if the default behavior makes sense and is valid for every implementor allowed to connect.

## Final Checks Before Accepting the Refactoring

Answer the following questions with evidence from tests or output comparisons:

- Can clients still invoke the public API they require?
- Does every recorded business invariant still hold?
- Do report types still generate content with the same values and order?
- Do exporters preserve formatting and escaping semantics?
- Do all valid pairs in the matrix work?
- Are invalid pairs blocked at the wiring point?
- Does any concrete implementor depend on `SummaryReport`, `AuditReport`, or clients?
- Are any legacy combined classes still used by callers before deletion?

Bridge does not automatically guarantee that refactoring preserves behavior. Recording invariants, outputs, and the compatibility matrix before moving code provides the foundation to prove it. When business rules sit on the abstraction side, formatting operations sit on the implementor side, and pairs are wired explicitly, both dimensions can continue to grow without losing behaviors the system relies on.
