# Identifying the High-Level Functional Dimension and the Implementation Technology Dimension

The **Bridge** design pattern is appropriate when a concept in a system has two relatively independent dimensions of variation. One dimension describes **what functionality the system provides**; the other dimension describes **which technology or mechanism realizes that functionality**. Bridge separates the two dimensions into two distinct hierarchies and connects them through composition: the functional part holds a reference to an implementation interface and delegates the appropriate work to it.

The running example throughout this lesson is report exporting. A system has multiple report types such as summary reports and audit reports. Each type has its own content, rules, and business meaning. At the same time, the system can export content as HTML or Markdown. The report type and output format can change independently, making this a strong candidate for Bridge.

## 1. Distinguishing the Two Dimensions of Variation

When reading requirements or source code, ask two questions:

1. **What kind of functionality do users or the business need?** The answer identifies the high-level functional dimension. In the example, this is a summary report or an audit report.
2. **How is that functionality implemented or represented?** The answer identifies the implementation technology dimension. In the example, this is an HTML renderer or a Markdown renderer.

These two dimensions play different roles:

| Dimension | Identifying Question | Examples | Role in Bridge |
|---|---|---|---|
| High-level functionality | Which concept or behavior is the system providing? | Summary report, audit report | Abstraction and refined abstractions |
| Implementation technology | Through which mechanism is that behavior carried out? | HTML rendering, Markdown rendering | Implementor and concrete implementors |

**Abstraction** is the high-level interface or concept that callers work with. It can be an abstract class, an interface, or a concrete object type with a clear responsibility; the word “abstraction” does not necessarily imply declaring the **abstract** keyword. Subclasses extend the abstraction to represent functional variants.

**Implementation** is the part that provides the execution mechanism needed by the abstraction. In Bridge, the abstraction depends only on the implementation contract, not directly on concrete technology classes. Different implementation classes satisfy that same contract.

Do not classify a component solely by its name. For example, the PDF format may be a product feature selected by the user, or it may simply be a way the system exports the same document. Examine responsibilities and reasons to change: if the format changes independently of the business meaning of the report, it fits the implementation dimension in this example.

## 2. Checking Whether the Two Dimensions Are Truly Independent

A pair of variations forms two useful dimensions only when they can vary relatively independently. Check the following signs:

- **There are two distinct groups of choices.** One group describes high-level functionality or concepts; the other describes execution mechanisms.
- **Choices can be combined.** A summary report can be exported as HTML or Markdown; an audit report can also use either renderer.
- **Each group has its own reason to change.** Report content rules change due to business needs; HTML generation changes due to UI or formatting requirements.
- **Adding a variant in one dimension does not force creating new combined classes in the other.** Adding a new report type should not require rewriting each renderer. Adding a new renderer should not require recreating every report type.

The following matrix shows the combinations in the example:

| Report Type | HTML | Markdown |
|---|---|---|
| Summary report | HTML summary | Markdown summary |
| Audit report | HTML audit | Markdown audit |

The matrix does not mean every system must support every combination. If certain combinations are invalid, object creation rules or the business layer can restrict them. What matters is that the two responsibilities can still be modeled and evolved separately.

A useful test is to imagine two independent change requests:

- Should “add a reconciliation report” force us to modify the HTML and Markdown rendering code?
- Should “add a new output format” force us to modify the summary and audit report classes?

If the answer to both is “no,” the two dimensions have a fairly clear boundary. If every change spills over into the other dimension, the current code may be mixing two responsibilities or the two dimensions have not been identified accurately.

## 3. Why Inheritance Alone Easily Causes Class Proliferation

If we merge report type and format into the same class, we might create classes such as:

| Combined Class | Functionality | Technology |
|---|---|---|
| **SummaryHtmlReport** | Summary | HTML |
| **SummaryMarkdownReport** | Summary | Markdown |
| **AuditHtmlReport** | Audit | HTML |
| **AuditMarkdownReport** | Audit | Markdown |

With 3 report types and 4 formats, this naming and inheritance approach can lead to 3 × 4 = 12 combined classes. When adding a format, we must consider adding a class for each report type. When adding a report type, we must create a class for each format. Formatting or content-handling code easily becomes duplicated across combined classes.

Bridge splits them into two class groups: report types belong to the functional hierarchy; renderers belong to the implementation hierarchy. The number of core classes is typically close to the sum of the variants across the two dimensions rather than their product. Each report object is paired with an appropriate renderer at instantiation time.

Bridge does not eliminate all complexity. The system must still decide which combinations are allowed and which objects to instantiate. The benefit is that code describing each dimension does not have to repeat all combinations of the other dimension.

## 4. Bridge Structure and How the Parts Collaborate

In the example:

- **Report** is the abstraction; it holds a **ReportRenderer** and delegates rendering.
- **SummaryReport** and **AuditReport** are refined abstractions providing content for each report type.
- **ReportRenderer** is the implementor defining the rendering contract.
- **HtmlRenderer** and **MarkdownRenderer** are concrete implementors fulfilling the contract for each format.
- The client selects a report type and a renderer and composes them.

~~~mermaid
classDiagram
    class Report {
        -ReportRenderer renderer
        +export() String
        #title() String
        #content() String
    }
    class SummaryReport
    class AuditReport
    class ReportRenderer {
        <<interface>>
        +render(title, content) String
    }
    class HtmlRenderer
    class MarkdownRenderer

    Report <|-- SummaryReport
    Report <|-- AuditReport
    ReportRenderer <|.. HtmlRenderer
    ReportRenderer <|.. MarkdownRenderer
    Report --> ReportRenderer : delegates
~~~

The key link is that **Report** holds a reference to **ReportRenderer**. When **export()** is called, the report retrieves the title and content according to its functional variant, then passes that data to the renderer. **Report** does not need to know whether the renderer generates HTML or Markdown.

## 5. Java Example: Connecting Two Dimensions with Composition

The following snippet illustrates the minimal structure. Both renderers return strings to keep focus on the relationships between classes; a real application can replace their bodies with document generation libraries or corresponding file writers.

~~~java
import java.util.Objects;

interface ReportRenderer {
    String render(String title, String content);
}

final class HtmlRenderer implements ReportRenderer {
    @Override
    public String render(String title, String content) {
        return "<h1>" + escape(title) + "</h1>\n"
                + "<p>" + escape(content) + "</p>";
    }

    private String escape(String value) {
        return value.replace("&", "&amp;")
                .replace("<", "&lt;")
                .replace(">", "&gt;");
    }
}

final class MarkdownRenderer implements ReportRenderer {
    @Override
    public String render(String title, String content) {
        return "# " + title + "\n\n" + content;
    }
}

abstract class Report {
    private final ReportRenderer renderer;

    protected Report(ReportRenderer renderer) {
        this.renderer = Objects.requireNonNull(renderer, "renderer");
    }

    protected abstract String title();

    protected abstract String content();

    public final String export() {
        return renderer.render(title(), content());
    }
}

final class SummaryReport extends Report {
    SummaryReport(ReportRenderer renderer) {
        super(renderer);
    }

    @Override
    protected String title() {
        return "Summary Report";
    }

    @Override
    protected String content() {
        return "Revenue increased by 8% compared to last month.";
    }
}

final class AuditReport extends Report {
    AuditReport(ReportRenderer renderer) {
        super(renderer);
    }

    @Override
    protected String title() {
        return "Audit Report";
    }

    @Override
    protected String content() {
        return "There are 3 transactions requiring review.";
    }
}

public class BridgeDemo {
    public static void main(String[] args) {
        Report summaryHtml = new SummaryReport(new HtmlRenderer());
        Report summaryMarkdown = new SummaryReport(new MarkdownRenderer());
        Report auditHtml = new AuditReport(new HtmlRenderer());

        System.out.println(summaryHtml.export());
        System.out.println(summaryMarkdown.export());
        System.out.println(auditHtml.export());
    }
}
~~~

Points to observe:

1. **SummaryReport** and **AuditReport** only describe content according to functionality. They contain no HTML tags or Markdown syntax.
2. **HtmlRenderer** and **MarkdownRenderer** are only responsible for representing the supplied data. They do not need to check whether the object is a summary report or an audit report.
3. Both hierarchies connect through **ReportRenderer**. The abstraction does not directly instantiate **HtmlRenderer** or **MarkdownRenderer**.
4. The client can pair the same report type with multiple implementations. The two lines **summaryHtml** and **summaryMarkdown** show that the same **SummaryReport** can use two different renderers.

In the example, the renderer is passed via constructor and stored in a **final** field. To use another implementation, the client creates a report object with a different renderer or lets a factory perform the pairing. If business requirements genuinely require changing the renderer on the same running object, a controlled replacement point can be designed; runtime mutability is not a prerequisite for the Bridge pattern to be valid.

For complex documents containing tables, images, tables of contents, or multiple sections, avoid forcing renderers to parse a free-form content string. Define a neutral document model, such as **ReportDocument** containing a title, paragraphs, and item lists. The abstraction builds this model; renderers convert the model into their respective formats. Avoid letting **HtmlRenderer** check **instanceof AuditReport**, because that makes the technology dimension depend on the functional dimension again.

## 6. Identifying and Refactoring Code That Mixes Both Dimensions

Suppose the codebase has **SummaryHtmlReport**, **SummaryMarkdownReport**, **AuditHtmlReport**, and **AuditMarkdownReport**. You can refactor in the following sequence:

1. **Group parts that vary by functionality.** Identify titles, business rules, and data that differ between summary and audit reports. Move them into refined abstractions such as **SummaryReport** and **AuditReport**.
2. **Group parts that vary by technology.** Identify code that builds HTML tags, Markdown syntax, writes files, or calls formatting libraries. Put the shared contract into **ReportRenderer** and the specifics into concrete implementors.
3. **Create the connection point via composition.** Have **Report** accept **ReportRenderer** through its constructor. High-level methods such as **export()** call the renderer through the interface.
4. **Update object creation sites.** The client or a factory decides which report type is paired with which renderer. Do not let report classes select and instantiate a concrete renderer themselves.
5. **Re-verify both dimensions.** Try adding a report type without modifying renderers; try adding a renderer without modifying existing report classes. Validate invalid combinations at the object creation layer if applicable.

After refactoring, dependencies should point in the direction **Report** → **ReportRenderer** (interface). Concrete renderer classes implement the interface; concrete report classes extend **Report**. If **Report** still contains **if/else** branches on renderer names, or if a renderer must distinguish concrete report classes, the boundary has not been cleanly separated.

## 7. Distinguishing Bridge from Adapter and Strategy

These three patterns can all use composition and delegation, yet they solve different problems:

| Pattern | Primary Problem | Typical Structure | Example in the Report Context |
|---|---|---|---|
| Bridge | Two dimensions of variation need to evolve independently | Two hierarchies connected through an implementation abstraction | Pairing report types with renderers |
| Adapter | An existing component has an interface incompatible with what the client needs | Adapter translates calls from the target interface to the adaptee | Wrapping a legacy PDF library so it satisfies **ReportRenderer** |
| Strategy | Need to swap an algorithm or policy to achieve the same goal | Context holds a strategy and delegates the algorithm | Selecting a sorting or scoring algorithm for report data |

**Bridge and Adapter:** Bridge is typically designed to separate two dimensions of variation in the system's structure from the start. Adapter typically arises when an existing class or library must be used whose interface does not match what the client expects. An adapter can be used inside a Bridge: for example, **LegacyPdfAdapter** translates **render(title, content)** calls to a legacy PDF library's API.

**Bridge and Strategy:** Strategy encapsulates interchangeable algorithms for a single task. Bridge organizes two hierarchies with independent reasons to change: the abstraction represents one dimension, and the implementor represents the other. The implementor side of Bridge can share characteristics with Strategy because the abstraction delegates through a replaceable interface. The two patterns are not mutually exclusive; name the pattern based on the primary design problem being solved.

## 8. Signs of an Improperly Separated Design

- **The abstraction depends on a concrete implementation class.** For instance, **Report** calls **new HtmlRenderer()** internally. This forces modifying the abstraction whenever swapping renderers.
- **The renderer knows too much about report types.** If a renderer contains separate branches for **SummaryReport** and **AuditReport**, the two dimensions remain coupled.
- **The two dimensions lack independent reasons to change.** If each report type has only one fixed implementation and no need for extension, adding Bridge may introduce unnecessary classes and interfaces.
- **Using Bridge merely because composition is present.** One object holding a reference to another is not enough to call it Bridge. Two dimensions of variation and abstraction/implementor roles must be clearly identifiable.
- **Leaving too many wiring details to the client.** If every part of the application must know concrete classes and combination rules, consider centralizing those decisions in a factory or composition root.

## 9. Self-Check on Identification

**Scenario A:** A system has reminder notifications and security alerts. Each type can be sent via email, SMS, or push. What are the two dimensions?

**Suggested Answer:** Notification type is the high-level functional dimension; delivery channel is the implementation dimension. You can model **Notification** with notification variants, and a **NotificationSender** interface with concrete senders.

**Scenario B:** An application has a report class and needs to call a legacy PDF library, but that library only exposes **createDocument()** with parameters completely different from **ReportRenderer.render()**. Is this automatically a Bridge?

**Suggested Answer:** No. The immediate problem is an incompatible interface, so Adapter is suited to translate the call. That adapter can be plugged into a Bridge if the system also needs to decouple multiple report types from multiple renderers.

**Scenario C:** A report needs to choose between two data-sorting algorithms, with no multiple report types or other independent implementation dimension. Which pattern should come to mind first?

**Suggested Answer:** Strategy is more suitable because there is only one group of interchangeable algorithms for the same task. There is no clear reason to create two hierarchies as in Bridge.

When identifying Bridge in a real design, write down the names of both dimensions, list several variants for each, and check whether one dimension can be extended without modifying the other. If the answer is yes, define the minimal implementor interface needed by the abstraction, then connect both sides through composition and delegation.
