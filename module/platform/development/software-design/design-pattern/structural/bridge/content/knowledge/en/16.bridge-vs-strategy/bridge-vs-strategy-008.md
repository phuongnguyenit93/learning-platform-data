# Evaluating Ambiguous Designs Using Change Requirements and Actual Responsibilities

When reading a Java design where a class holds a reference to an interface and delegates work, it may look like either Bridge or Strategy. Class names such as `Renderer`, `Processor`, `Engine`, or `Handler` are not enough to classify it. Both patterns can use composition; what decides it is **which reasons for change the system needs to separate and what each object is actually responsible for**.

Bridge fits when two dimensions of variation need to evolve independently: the high-level API and how primitive operations are performed. Strategy fits when a Context needs to choose among multiple algorithms or policies to complete the same task. One interface can act as an Implementor in one design, yet act as a Strategy in another. The role comes from the overall structure and intent, not from the interface name.

This lesson presents a way to evaluate ambiguous designs using real change requirements, map responsibilities, compare two ways of organizing the same problem, and choose a structure with appropriate cost.

## 1. Start from change requirements, not pattern names

When a design looks like both Bridge and Strategy, ask the user or development team what changes they expect to make. The following questions usually clarify the problem:

- Are there multiple high-level API types with distinct behaviors that need to coexist?
- Are there multiple platforms, devices, or backends providing the primitive operations?
- When adding a high-level API type, do existing backends need to be modified?
- When adding a backend, do all high-level API types need to be recreated?
- Or is there only one task, while the algorithm performing that task can vary?

Two requirements that sound close can lead to different designs:

| Actual requirement | Appropriate interpretation |
|---|---|
| An application has full, summary, and audit document views; each view can be exported via HTML, Markdown, or PDF | Two independent dimensions: high-level API variants and export platforms. Consider Bridge |
| A document export service has one API; callers simply choose an HTML or Markdown formatting algorithm for prepared content | A family of interchangeable algorithms in the same Context. Consider Strategy |
| An application has multiple document types, multiple export backends, and each document type has its own summarization policy | May need Bridge for the document/backend dimensions and Strategy for the summarization policy |
| Only one way to export documents and one fixed backend | May only need a simple class and dependency injection; Bridge or Strategy may not be needed |

Do not add a design pattern merely because a class diagram looks familiar. First prove there is a change problem that the structure solves.

## 2. Mapping actual responsibilities

After gathering requirements, describe responsibilities using concrete verbs. For example, in a document export system:

| Responsibility | Question the class must answer | Potentially appropriate location |
|---|---|---|
| Coordinate the export workflow | When to validate, prepare, render, and return the result? | Abstraction or Context |
| Select full or summary content | Which data goes into the document? | RefinedAbstraction or dedicated policy |
| Represent headings and paragraphs as HTML | What HTML syntax needs to be generated? | ConcreteImplementor if part of a Bridge |
| Choose a formatting algorithm for fixed content | Which formatting rules apply? | ConcreteStrategy if part of a Strategy |
| Create and configure the backend | Which library, endpoint, or client to use? | Composition root or factory |
| Validate business data | Is the data valid for the feature? | Business layer or Abstraction, depending on rule scope |

A class should not take on a responsibility simply because it can call a method. For instance, an HTML renderer can generate a table of contents, but deciding whether an audit report needs a table of contents is a content policy. If that decision varies by report type, keep it on the abstraction side or in the business layer.

Likewise, a `Context` does not automatically become an `Abstraction` simply because it coordinates. Check whether it has a hierarchy of high-level variants that need to evolve independently from the delegated interface.

## 3. One interface can be interpreted in two ways

Suppose the code has an interface:

~~~java
interface DocumentRenderer {
    String render(DocumentContent content);
}
~~~

Here, `DocumentContent` is a shared data type already prepared by the application before formatting.

And a class holds a reference:

~~~java
final class DocumentExportService {
    private final DocumentRenderer renderer;

    DocumentExportService(DocumentRenderer renderer) {
        this.renderer = java.util.Objects.requireNonNull(
                renderer, "renderer"
        );
    }

    String export(DocumentContent content) {
        return renderer.render(content);
    }
}
~~~

Looking at just these two snippets, we cannot conclude whether `DocumentRenderer` is an Implementor or a Strategy. If the system only has one `DocumentExportService` and the renderers are interchangeable formatting algorithms, `DocumentRenderer` is playing the Strategy role.

If the system has multiple high-level API variants such as `FullDocumentView`, `SummaryDocumentView`, and `AuditDocumentView`, and these variants must combine independently with HTML, Markdown, and PDF platforms, the renderer interface can be an Implementor in Bridge. In that case, a genuine abstraction hierarchy is needed—not merely renaming `DocumentExportService` to `Abstraction`.

**The same interface signature can appear in multiple patterns. Its role is determined by the reasons for change and the relationships among the surrounding classes.**

## 4. Signs that a design needs Bridge

Look for two separate groups of change:

**First group: high-level API variants.** For example, a document system has full, summary, and audit views. Each view can apply different business rules to select content. Clients use the corresponding high-level APIs.

**Second group: underlying execution variants.** The same selected content can be represented as HTML, Markdown, or PDF. Each backend uses its own library and processing logic.

If both groups need to expand independently, Bridge produces:

- `DocumentView` as the Abstraction.
- `FullDocumentView`, `SummaryDocumentView`, and `AuditDocumentView` as RefinedAbstractions.
- `DocumentRenderer` as the Implementor.
- `HtmlDocumentRenderer`, `MarkdownDocumentRenderer`, and `PdfDocumentRenderer` as ConcreteImplementors.

The combination matrix illustrates the benefit:

| High-level API variant | HTML | Markdown | PDF |
|---|---|---|---|
| Full | Full + HTML | Full + Markdown | Full + PDF |
| Summary | Summary + HTML | Summary + Markdown | Summary + PDF |
| Audit | Audit + HTML | Audit + Markdown | Audit + PDF |

When adding a view mode, we extend the Abstraction side. When adding a format, we extend the Implementor side. There is no need to create a separate class for each cell in the matrix.

## 5. Bridge example: two dimensions with independent responsibilities

In this example, `DocumentView` coordinates the workflow. Subclasses select the content. `DocumentRenderer` provides primitive formatting operations; each renderer implements those operations in its own format.

The example uses `record` and `List.copyOf`, so it requires Java 16 or later.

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

record Document(String title, List<SourceSection> sections) {
    Document {
        Objects.requireNonNull(title, "title");
        sections = List.copyOf(
                Objects.requireNonNull(sections, "sections")
        );
    }
}

record RenderResult(String content, String mediaType) {
    RenderResult {
        Objects.requireNonNull(content, "content");
        Objects.requireNonNull(mediaType, "mediaType");
    }
}

// Implementor: primitive operations needed by DocumentView.
interface DocumentRenderer {
    void beginDocument(String title);
    void writeHeading(String heading);
    void writeParagraph(String paragraph);
    RenderResult finishDocument();
}

// Abstraction: owns the workflow and delegates formatting operations.
abstract class DocumentView {
    private final DocumentRenderer renderer;

    protected DocumentView(DocumentRenderer renderer) {
        this.renderer = Objects.requireNonNull(renderer, "renderer");
    }

    public final RenderResult render(Document document) {
        Objects.requireNonNull(document, "document");
        if (document.sections().isEmpty()) {
            throw new IllegalArgumentException(
                    "document must contain at least one section"
            );
        }

        renderer.beginDocument(document.title());
        renderSections(document.sections());
        return Objects.requireNonNull(
                renderer.finishDocument(),
                "render result"
        );
    }

    protected abstract void renderSections(List<SourceSection> sections);

    protected final void heading(String value) {
        renderer.writeHeading(value);
    }

    protected final void paragraph(String value) {
        renderer.writeParagraph(value);
    }
}

// RefinedAbstraction: selects detailed content.
final class FullDocumentView extends DocumentView {
    FullDocumentView(DocumentRenderer renderer) {
        super(renderer);
    }

    @Override
    protected void renderSections(List<SourceSection> sections) {
        for (SourceSection section : sections) {
            heading(section.heading());
            paragraph(section.details());
        }
    }
}

// RefinedAbstraction: selects summary content.
final class SummaryDocumentView extends DocumentView {
    SummaryDocumentView(DocumentRenderer renderer) {
        super(renderer);
    }

    @Override
    protected void renderSections(List<SourceSection> sections) {
        for (SourceSection section : sections) {
            heading(section.heading());
            paragraph(section.summary());
        }
    }
}

// ConcreteImplementor: renders operations as HTML.
final class HtmlDocumentRenderer implements DocumentRenderer {
    private final StringBuilder output = new StringBuilder();

    @Override
    public void beginDocument(String title) {
        output.setLength(0);
        output.append("<!doctype html><html><body><h1>")
                .append(escape(title))
                .append("</h1>");
    }

    @Override
    public void writeHeading(String heading) {
        output.append("<h2>").append(escape(heading)).append("</h2>");
    }

    @Override
    public void writeParagraph(String paragraph) {
        output.append("<p>").append(escape(paragraph)).append("</p>");
    }

    @Override
    public RenderResult finishDocument() {
        output.append("</body></html>");
        return new RenderResult(
                output.toString(),
                "text/html; charset=UTF-8"
        );
    }

    private String escape(String value) {
        return value.replace("&", "&amp;")
                .replace("<", "&lt;")
                .replace(">", "&gt;")
                .replace("\"", "&quot;")
                .replace("'", "&#39;");
    }
}

// ConcreteImplementor: renders the same operations as Markdown.
final class MarkdownDocumentRenderer implements DocumentRenderer {
    private final StringBuilder output = new StringBuilder();

    @Override
    public void beginDocument(String title) {
        output.setLength(0);
        output.append("# ").append(title).append("\n\n");
    }

    @Override
    public void writeHeading(String heading) {
        output.append("## ").append(heading).append("\n\n");
    }

    @Override
    public void writeParagraph(String paragraph) {
        output.append(paragraph).append("\n\n");
    }

    @Override
    public RenderResult finishDocument() {
        return new RenderResult(
                output.toString(),
                "text/markdown; charset=UTF-8"
        );
    }
}

public class BridgeDecisionExample {
    public static void main(String[] args) {
        Document document = new Document(
                "Software Design",
                List.of(
                        new SourceSection(
                                "Bridge",
                                "Bridge separates high-level API from primitive operations.",
                                "Bridge separates two dimensions of variation."
                        ),
                        new SourceSection(
                                "Strategy",
                                "Strategy encapsulates a family of interchangeable algorithms.",
                                "Strategy swaps algorithms."
                        )
                )
        );

        DocumentView fullHtml =
                new FullDocumentView(new HtmlDocumentRenderer());
        DocumentView summaryMarkdown =
                new SummaryDocumentView(new MarkdownDocumentRenderer());

        RenderResult html = fullHtml.render(document);
        RenderResult markdown = summaryMarkdown.render(document);

        System.out.println(html.mediaType());
        System.out.println(markdown.mediaType());
    }
}
~~~

Responsibilities are divided by reason to change:

- `FullDocumentView` and `SummaryDocumentView` change when content selection rules change.
- `HtmlDocumentRenderer` and `MarkdownDocumentRenderer` change when format representation changes.
- `DocumentView.render()` preserves the shared sequence: validate, begin document, traverse content, and finish.
- `DocumentRenderer` does not decide which sections are chosen; it only provides formatting operations.

If `PdfDocumentRenderer` is added, neither view class needs to change. If `AuditDocumentView` is added, neither the HTML nor Markdown renderer needs to change. That is concrete evidence that the two dimensions can evolve independently.

The example uses stateful renderers via `StringBuilder`; therefore, each illustrative renderer instance should only be used for one render at a time. In a multi-threaded application, instantiate per task or design renderers without shared mutable state.

## 6. Signs that a design only needs Strategy

Now change the requirement: the application has only one document export API. The content has already been prepared; the caller simply wants to pick the output formatting method. There are no `DocumentView` types with distinct high-level behaviors needing to evolve independently.

In that case, a Context and a Strategy family can express the problem more directly:

The following snippet reuses `RenderResult` and the `List` and `Objects` imports declared in the Bridge example.

~~~java
record PreparedDocument(String title, List<String> paragraphs) {
    PreparedDocument {
        Objects.requireNonNull(title, "title");
        paragraphs = List.copyOf(paragraphs);
    }
}

interface FormattingStrategy {
    RenderResult format(PreparedDocument document);
}

final class HtmlFormattingStrategy implements FormattingStrategy {
    @Override
    public RenderResult format(PreparedDocument document) {
        StringBuilder out = new StringBuilder("<html><body><h1>");
        out.append(escape(document.title())).append("</h1>");
        for (String paragraph : document.paragraphs()) {
            out.append("<p>").append(escape(paragraph)).append("</p>");
        }
        out.append("</body></html>");
        return new RenderResult(
                out.toString(),
                "text/html; charset=UTF-8"
        );
    }

    private String escape(String value) {
        return value.replace("&", "&amp;")
                .replace("<", "&lt;")
                .replace(">", "&gt;")
                .replace("\"", "&quot;")
                .replace("'", "&#39;");
    }
}

final class MarkdownFormattingStrategy implements FormattingStrategy {
    @Override
    public RenderResult format(PreparedDocument document) {
        StringBuilder out = new StringBuilder();
        out.append("# ").append(document.title()).append("\n\n");
        for (String paragraph : document.paragraphs()) {
            out.append(paragraph).append("\n\n");
        }
        return new RenderResult(
                out.toString(),
                "text/markdown; charset=UTF-8"
        );
    }
}

final class DocumentExportContext {
    private final FormattingStrategy strategy;

    DocumentExportContext(FormattingStrategy strategy) {
        this.strategy = Objects.requireNonNull(strategy, "strategy");
    }

    public RenderResult export(PreparedDocument document) {
        return strategy.format(
                Objects.requireNonNull(document, "document")
        );
    }
}
~~~

Here:

- `DocumentExportContext` is the Context.
- `FormattingStrategy` is the Strategy.
- `HtmlFormattingStrategy` and `MarkdownFormattingStrategy` are ConcreteStrategies.

The Context only needs a suitable formatting algorithm for the prepared content. There is no `DocumentExportContext` hierarchy that needs to combine independently with formatters. Adding a new algorithm only requires adding a ConcreteStrategy.

If multiple document types with distinct high-level workflows later emerge and each needs to combine with multiple export platforms, the requirements have changed. At that point, re-evaluate the structure and consider migrating to Bridge. There is no need to anticipate every future possibility when only one algorithm dimension currently exists.

## 7. Comparing the same requirement under hypothetical changes

Use concrete changes to test the design:

| Requested change | In the Bridge design | In the Strategy design |
|---|---|---|
| Add a summary content type | Add `SummaryDocumentView` | May only need to prepare different data before calling Context |
| Add PDF format | Add `PdfDocumentRenderer` | Add `PdfFormattingStrategy` |
| Change validation and coordination workflow of one view type | Modify the relevant Abstraction or RefinedAbstraction | No corresponding Context hierarchy in the basic structure |
| Swap formatting algorithm while keeping content unchanged | Swap the ConcreteImplementor wired into the view | Swap the ConcreteStrategy |
| Add a primitive device or backend | Add a ConcreteImplementor if the contract fits | Not necessarily related to Strategy |
| Multiple high-level variants and multiple backends both need to expand | Bridge clearly expresses both dimensions | A single Strategy does not fully represent two hierarchies |

A useful way to evaluate is to write down two sentences:

1. "When adding a high-level variant, which classes do I want to change?"
2. "When adding a backend, which classes do I want to change?"

If the answers to these two questions point to two distinct groups of code and the combinations between them are meaningful, Bridge has a clear justification. If there is only one Context and one selected algorithm, Strategy is usually enough.

## 8. Verifying responsibilities with a change map

Create a table before choosing a pattern:

| Component | Actual reason to change | Example change | Should it know concrete classes on the other side? |
|---|---|---|---|
| Abstraction | High-level API or workflow changes | Add audit view mode | Should not know HTML/PDF renderers |
| RefinedAbstraction | Business rules of a variant change | Select additional audit fields | Should not know the backend |
| Implementor | Primitive operations contract changes | Add an operation required by all renderers | Should not depend on a single ConcreteImplementor |
| ConcreteImplementor | Technology or platform changes | Swap PDF generation library | Should not decide reporting policy |
| Context | How an algorithm is used changes | Change when a policy is applied | Only needs to know Strategy |
| ConcreteStrategy | Algorithm or policy changes | Change discount calculation method | Should not require modifying Context if contract is unchanged |

If one class has too many reasons to change, it may be carrying responsibilities of multiple roles. If two classes change together for every requirement, they may not truly be two independent dimensions, and splitting them into a Bridge adds complexity without benefit.

## 9. Questions to verify the design with the development team

In a review session, use concrete questions instead of asking generally "is this Bridge?":

**About high-level variants**

- Does the client need APIs that differ in behavior, or merely pass a configuration parameter to the same API?
- Does each variant have its own rules, invariants, or workflow?
- When adding a high-level variant, can existing backends be reused intact?

**About implementation or algorithm**

- Does the delegated interface describe primitive operations or a calculation policy?
- Do ConcreteImplementors represent different technologies or environments?
- Are ConcreteStrategies simply alternative ways to solve the same problem?

**About combinations**

- Can every high-level variant combine with every implementation?
- Are there invalid combinations due to business or technical constraints?
- If not all combinations are valid, where does compatibility checking belong?

**About cost**

- Are there enough variants or independent change plans to justify two hierarchies?
- Can this be solved with a small interface, a factory, or a simple Strategy?
- Does adding classes, interfaces, and tests make the design easier for the maintaining team to understand?

These questions help validate the design against real requirements while catching cases where Bridge is applied prematurely or Strategy is used to hide a missing dimension of variation.

## 10. When Bridge and Strategy appear together

A system can have both kinds of change. For example, `DocumentView` uses Bridge to combine content variants with renderers. `SummaryDocumentView` specifically can use a Strategy to choose how content is condensed:

- Bridge keeps view types independent from rendering backends.
- Strategy encapsulates the algorithm for creating summaries, such as summarizing by sentence count or by priority level.

The two interfaces have different responsibilities:

| Interface | Question it answers |
|---|---|
| `DocumentRenderer` | Which primitive operations must be called to represent a document on the backend? |
| `SummaryPolicy` | Which content is selected to produce a summary? |

`HtmlDocumentRenderer` can be replaced with `PdfDocumentRenderer` without changing `SummaryPolicy`. `SummaryPolicy` can also be replaced without modifying renderers. If one cannot be swapped independently without impacting the other, check whether the two responsibilities have been mixed.

## 11. Common false conclusions

**"If there is an interface and composition, it is Strategy."** Composition is a mechanism used by many patterns. Check whether the interface represents an algorithm or an implementation dimension of a high-level API.

**"If there is an abstract class, it is Bridge."** A single abstract class does not prove there are two dimensions of variation. There must be a meaningful abstraction hierarchy and an independently connected implementation contract.

**"Every backend is a Strategy."** A backend can be a ConcreteImplementor if it performs primitive operations for multiple abstraction variants. The word "backend" by itself does not determine the role.

**"Bridge is always better than Strategy because it extends along multiple dimensions."** Bridge adds interfaces, classes, and wiring points. If the requirement only has one family of algorithms, Strategy is cleaner and expresses the problem more accurately.

**"Every combination must be supported."** Bridge enables independent combination, yet the system can still have compatibility constraints. Express and validate invalid combinations at a factory or composition root.

**"You can decide the pattern from class names alone."** `Renderer` can be a Strategy in a simple Context or an Implementor in a Bridge. Evaluate change requirements and actual responsibilities.

## 12. Decision workflow

When classifying an ambiguous design, follow this sequence:

1. List known change requirements and likely changes within the product scope.
2. Group changes by reason: high-level API, business workflow, algorithm/policy, technology/backend, configuration, or lifecycle.
3. Assign each responsibility to the class executing it; record which classes know details of other classes.
4. Check whether there are two genuinely independent dimensions of variation that need to be combined.
5. If there is only one family of interchangeable algorithms in the same Context, choose Strategy.
6. If there are Abstraction variants and ConcreteImplementors that need to expand separately, choose Bridge.
7. If both problems exist at different levels, combine the two patterns while keeping their contracts separate.
8. If there is no real variation, keep the design simple and only extract an interface when it creates a valuable dependency boundary.
9. Test representative changes: adding a high-level variant, adding a backend, and swapping an algorithm.

## 13. Design review checklist

Before accepting a design as Bridge or Strategy, confirm:

- Change requirements are described with concrete examples, not just pattern names.
- Responsibilities of Abstraction/Context and Implementor/Strategy are clearly distinguished.
- You can point to which classes will change when adding a high-level variant, a backend, or an algorithm.
- Bridge is chosen only when two dimensions need to evolve independently and have real combinations.
- Strategy is chosen only when the problem is replacing an algorithm or policy within the same Context.
- The contract does not force an incompatible implementation to pretend to support a feature.
- The Abstraction does not inspect concrete ConcreteImplementor classes.
- The Context does not need to know ConcreteStrategy classes beyond the contract.
- The factory or composition root validates invalid combinations.
- Tests prove the independent changes the design is meant to support.

A design conclusion should explain **why each group of classes exists and which group is allowed to change when a new requirement arrives**. When that answer is clear, naming the structure Bridge or Strategy becomes straightforward. If it is not yet clear, return to the requirements and actual responsibilities before adding classes or interfaces.
