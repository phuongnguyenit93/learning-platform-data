# Applying the Liskov Substitution Principle in the Abstraction Hierarchy

In the **Bridge** design pattern, refined abstractions inherit from a common abstraction to represent functional variants. A client can receive a reference of the abstraction type and use subclasses without knowing the concrete class. For that to remain behaviorally sound, every subclass must obey the contract published by the abstraction. This is precisely where the **Liskov Substitution Principle (LSP)** applies.

LSP requires that an object of a subtype can replace an object of its supertype anywhere a program expects the supertype without breaking the program's behavioral guarantees. In Bridge, that means **MonthlyReport** and **AuditReport** can be passed wherever a **Report** is expected; those classes may produce different content, yet must still preserve the meaning of the operation promised by **Report**.

LSP does not require all subclasses to produce identical outputs. It requires that subclasses be usable under the same contract. For example, an HTML report and a Markdown report have different syntax, yet both must be valid documents according to the report-exporting contract.

## 1. The abstraction contract is the standard for evaluating subclasses

Before creating refined abstractions, define the abstraction's contract. A contract is not just method names and return types. It also includes:

- **Preconditions:** Conditions that the caller must satisfy before invoking an operation.
- **Postconditions:** Outcomes and state that the operation guarantees after succeeding.
- **Invariants:** Conditions that must always hold for the object throughout its valid lifecycle.
- **Error semantics:** Errors that may occur, their meaning, and the object's state after an error.

A subclass obeys LSP when it upholds these commitments:

| Contract element | What the subclass must guarantee |
|---|---|
| Preconditions | Do not require the caller to satisfy stricter conditions than the superclass |
| Postconditions | Do not provide weaker guarantees than the superclass |
| Invariants | Do not break valid state established by the superclass |
| Observable behavior | Do not alter the meaning callers rely on when using the supertype |
| Error handling | Do not produce failure types or failure states inconsistent with the shared contract |

In other words, a subclass may extend capabilities, enrich data, or specialize output, yet must still fulfill everything the abstraction promised.

## 2. LSP in the Bridge structure

Bridge has two separate type hierarchies. On the abstraction side, subclasses inherit from the abstraction. On the implementor side, concrete implementors fulfill the same contract. Composition connects the two dimensions via an abstractly typed reference.

~~~mermaid
classDiagram
    class Report {
        <<Abstraction>>
        -DocumentRenderer renderer
        +export() String
        #title() String
        #paragraphs() List
    }
    class MonthlyReport
    class AuditReport
    class DocumentRenderer {
        <<Implementor>>
        +render(title, paragraphs) String
    }
    class HtmlRenderer
    class MarkdownRenderer

    Report <|-- MonthlyReport
    Report <|-- AuditReport
    DocumentRenderer <|.. HtmlRenderer
    DocumentRenderer <|.. MarkdownRenderer
    Report --> DocumentRenderer : delegates
~~~

In the diagram:

- **Report** defines the document-export capability that every report type must provide.
- **MonthlyReport** and **AuditReport** are refined abstractions. They specialize the title and content while upholding **Report**'s contract.
- **DocumentRenderer** defines the rendering capability the abstraction needs.
- **HtmlRenderer** and **MarkdownRenderer** are implementors that are substitutable for each other under the rendering contract.
- **Report** uses **DocumentRenderer** via composition. It does not need to check concrete classes before calling it.

LSP applies directly to the inheritance relationship on the abstraction side: every subclass of **Report** must be substitutable for **Report**. A similar requirement applies to classes implementing **DocumentRenderer**: every renderer must fulfill the exact semantics the abstraction expects. However, the focus of this lesson is how to preserve LSP within the abstraction hierarchy.

## 3. Java example: substitutable refined abstractions

Suppose the **Report** contract is defined as follows:

- Every valid report has a non-blank title.
- Every report has at least one valid body paragraph.
- Callers can invoke **export()** without checking the report type or supplying subclass-specific conditions.
- **export()** returns a non-empty document rendered via the supplied implementor.
- The report type determines content; the renderer determines output formatting.

The Java code below keeps the export workflow in a **final** method on the abstraction. Subclasses only supply business data through designated extension points.

~~~java
import java.util.List;
import java.util.Objects;

// Implementor: every renderer must produce a document from neutral data.
interface DocumentRenderer {
    String render(String title, List<String> paragraphs);
}

final class HtmlRenderer implements DocumentRenderer {
    @Override
    public String render(String title, List<String> paragraphs) {
        StringBuilder html = new StringBuilder("<article><h1>")
                .append(escape(title))
                .append("</h1>");

        for (String paragraph : paragraphs) {
            html.append("<p>")
                    .append(escape(paragraph))
                    .append("</p>");
        }
        return html.append("</article>").toString();
    }

    private String escape(String value) {
        return value.replace("&", "&amp;")
                .replace("<", "&lt;")
                .replace(">", "&gt;");
    }
}

final class MarkdownRenderer implements DocumentRenderer {
    @Override
    public String render(String title, List<String> paragraphs) {
        StringBuilder markdown = new StringBuilder("# ")
                .append(title)
                .append("\n\n");

        for (String paragraph : paragraphs) {
            markdown.append(paragraph).append("\n\n");
        }
        return markdown.toString();
    }
}

// Abstraction: shared contract for all report types.
abstract class Report {
    private final DocumentRenderer renderer;

    protected Report(DocumentRenderer renderer) {
        this.renderer = Objects.requireNonNull(renderer, "renderer");
    }

    protected abstract String title();

    protected abstract List<String> paragraphs();

    public final String export() {
        String reportTitle = Objects.requireNonNull(title(), "title");
        if (reportTitle.isBlank()) {
            throw new IllegalStateException("Report title must not be blank");
        }

        List<String> body = List.copyOf(
                Objects.requireNonNull(paragraphs(), "paragraphs"));
        if (body.isEmpty()) {
            throw new IllegalStateException("Report must contain paragraphs");
        }
        for (String paragraph : body) {
            if (paragraph.isBlank()) {
                throw new IllegalStateException(
                        "Report paragraphs must not be blank");
            }
        }

        String result = renderer.render(reportTitle, body);
        if (result == null || result.isBlank()) {
            throw new IllegalStateException(
                    "Renderer must return a non-empty document");
        }
        return result;
    }
}

// Refined Abstraction: specializes monthly report data.
final class MonthlyReport extends Report {
    MonthlyReport(DocumentRenderer renderer) {
        super(renderer);
    }

    @Override
    protected String title() {
        return "Monthly Report";
    }

    @Override
    protected List<String> paragraphs() {
        return List.of(
                "Revenue increased 8% compared to last month.",
                "Customer retention rate reached 42%.");
    }
}

// Refined Abstraction: specializes audit report data.
final class AuditReport extends Report {
    AuditReport(DocumentRenderer renderer) {
        super(renderer);
    }

    @Override
    protected String title() {
        return "Audit Report";
    }

    @Override
    protected List<String> paragraphs() {
        return List.of(
                "There are 3 transactions requiring review.",
                "All changes must have an audit trail.");
    }
}

public class AbstractionLspDemo {
    // Client depends only on the abstraction.
    static String publish(Report report) {
        return report.export();
    }

    public static void main(String[] args) {
        Report monthly = new MonthlyReport(new HtmlRenderer());
        Report audit = new AuditReport(new MarkdownRenderer());

        System.out.println(publish(monthly));
        System.out.println(publish(audit));
    }
}
~~~

The **publish()** client accepts only **Report**. It does not need to know whether the object is a monthly report or an audit report, nor whether the renderer is HTML or Markdown. Both refined abstractions substitute for each other in the supertype position because they share compliance with the document-export contract.

The two outputs are not identical: titles and content differ by business domain, and output syntax differs by renderer. Yet both satisfy **Report**'s commitment: having valid content and returning a non-empty document.

In the example, **export()** is declared **final** to keep data validation and delegation sequencing uniform. That is a design choice to protect the contract. If the system needs subclasses to customize the export workflow, the method can be opened up, but every override must still obey the same preconditions, postconditions, and invariants.

## 4. Violating LSP when a subclass adds preconditions

Suppose the **Report.export()** contract permits clients to export any valid report. To illustrate the flaw, suppose a design lets subclasses override **export()**. A subclass then requires the report to be approved prior to export. The snippet below is an illustrative method body only, not a complete class:

~~~java
// Suppose Report.export() is not declared final.
@Override
public String export() {
    if (!approved) {
        throw new IllegalStateException("Report is not approved");
    }
    return super.export();
}
~~~

This illustrates **strengthening preconditions**. Callers could previously call **export()** on a valid **Report** without knowing about approval state. Substituting an **ApprovedOnlyReport** causes the same call to fail due to an added condition that the supertype never stipulated. Clients coding against **Report** no longer get the behavioral guarantee they had before.

How to resolve this depends on business rules:

- If every report must be approved before export, put the approval state and rule into **Report**'s shared contract so all subtypes follow it.
- If only one group of reports has an approval workflow, model the approval step as a separate service or policy that the client invokes before exporting.
- If an object is inherently not yet exportable, do not place it in an abstraction hierarchy that promises every instance is exportable. Use a distinct type such as **ReportDraft** and convert it into an exportable **Report** only once complete.

Do not silently introduce a subclass-specific condition into a method that callers only see through the supertype.

## 5. Violating LSP by weakening postconditions or breaking invariants

A subclass also violates LSP if it fails to uphold the result promised by the abstraction. For example:

- **MonthlyReport** returns an empty string even though **Report.export()** promises a non-empty document.
- **AuditReport** returns **null** to indicate this report type does not yet support exporting.
- A subtype produces invalid content that the renderer cannot process, even though **Report**'s contract promises data passed to the renderer is always valid.
- A subtype switches renderers after each call so the same object no longer maintains its promised stable implementation configuration.

These cases weaken the supertype's postconditions or break its invariants. In the Java example, **Report.export()** checks the title, paragraph list, and rendered result to enforce part of those invariants. Runtime checks do not replace proper design: subclasses still must supply semantically valid business data, and renderers must still honor their contract.

## 6. LSP does not mean subtypes must look identical

A common misconception is that if two subclasses are substitutable for a superclass, they must share the same data, same algorithm, or same output. That is false.

| Allowed differences | Commitment that must hold |
|---|---|
| Different report titles and body content | Title and content are both valid |
| One subtype has extra business information | Superclass shared operations continue to work |
| One renderer produces HTML, another produces Markdown | Both return a valid document per contract |
| Different internal data computation | Output still satisfies the business meaning promised by the abstraction |
| Subtype adds its own dedicated operations | Callers using only the supertype remain unaffected |

LSP focuses on behavioral substitutability, not uniformity of implementation details. An **AuditReport** may add an audit-trail inspection operation, yet when passed to a function accepting **Report**, calling **export()** must still carry the meaning and result defined by the shared contract.

## 7. Checking LSP in the abstraction hierarchy

When adding a new refined abstraction, evaluate it with the same contract test suite that existing subclasses must pass.

| Check | Question to answer | Sign of violation |
|---|---|---|
| Substitutability | Can the subtype be passed to every function accepting the abstraction? | Client must inspect the concrete type |
| Preconditions | Must callers supply extra information or subtype-specific state? | Subtype rejects calls that the superclass allows |
| Postconditions | Does the result meet the shared commitment? | Returns null, empty, or semantically broken output |
| Invariants | Does object state remain valid at all times? | Subtype loses required configuration or state |
| Errors | Are errors and post-error state consistent? | Subtype throws unexpected errors or leaves partial state |
| Implementor independence | Does the subtype work with all valid renderers? | Subtype forces a specific renderer class |

You can write a shared contract assertion:

~~~java
static void assertReportContract(Report report) {
    String document = report.export();
    if (document == null || document.isBlank()) {
        throw new AssertionError("A report must export a document");
    }
}
~~~

Then apply it to each refined abstraction:

~~~java
assertReportContract(new MonthlyReport(new HtmlRenderer()));
assertReportContract(new MonthlyReport(new MarkdownRenderer()));
assertReportContract(new AuditReport(new HtmlRenderer()));
assertReportContract(new AuditReport(new MarkdownRenderer()));
~~~

This is a minimal contract check. In production projects, add checks for content, titles, boundary inputs, and the errors published by the abstraction. Running the same suite across multiple combinations helps uncover subtypes or renderers that only work in one specific configuration.

## 8. Refactoring a refined abstraction that violates LSP

Suppose a subclass of **Report** checks a private approval state inside **export()**, or returns an empty document when data is absent. Refactor in sequence:

1. **Write down the supertype's contract.** Document preconditions, postconditions, invariants, and error semantics of **Report**.
2. **Find added conditions in subclasses.** Identify whether any subtype requires callers to provide special state, rejects valid operations, or changes outputs in ways that violate the shared commitment.
3. **Define the right business boundary.** If approval state is a universal rule, move it into the shared contract. If it is a specialized capability, separate it into a distinct policy or service.
4. **Keep the abstraction coupled only to the implementor contract.** Subtypes must not force **HtmlRenderer** or **MarkdownRenderer**; they must work with **DocumentRenderer**.
5. **Re-run the contract test suite.** Apply the same test cases to every subtype and supported renderer.
6. **Eliminate concrete type checks in clients.** If a client needs `instanceof AuditReport`, examine whether that behavior belongs on the abstraction contract or in a separate capability.

Do not patch LSP violations by adding subtype-detection branches across all clients. That forces callers to know concrete classes and destroys the hierarchy's substitutability benefit.

## 9. LSP on the implementor side and its relationship to composition

Although this lesson focuses on the abstraction hierarchy, the implementor side must also follow the substitution contract. If **DocumentRenderer.render(title, paragraphs)** promises to return a non-empty document for valid data, both **HtmlRenderer** and **MarkdownRenderer** must uphold that promise.

Composition allows swapping renderers without changing report types. However, substitutability at instantiation time only works when implementors are truly behaviorally compatible. A renderer that returns **null**, drops content, or throws on valid data breaks the abstraction's assumptions.

Therefore, Bridge can be tested against two separate contracts:

- Abstraction contract: every refined abstraction can substitute for the general abstraction.
- Implementor contract: every concrete implementor can substitute for the general implementation interface.

These two contracts meet at the delegation call. The abstraction sends valid data and expects the implementor to fulfill the implementor contract's commitments.

## 10. Self-check

**Scenario A:** **Report.export()** promises to return a non-empty document. **AuditReport.export()** returns **null** because the audit report has no data yet. Does the subclass obey LSP?

**Hint:** No. It weakens the postcondition. Decide whether a report without data should still produce a valid document, or whether that object does not yet belong to the exportable report type.

**Scenario B:** **MonthlyReport** adds a **compareWithPreviousMonth()** method, while **AuditReport** does not have that method. Does this automatically violate LSP?

**Hint:** No. Subclasses are allowed to add specialized capabilities. It only causes trouble if callers using the **Report** type are forced to call the specialized method or if **Report**'s shared behavior is altered.

**Scenario C:** A client accepts **Report** yet must check **instanceof AuditReport** before calling **export()**. What is this a sign of?

**Hint:** Either the hierarchy is violating substitutability, or the client depends on a behavior not yet modeled in the abstraction. Re-examine the shared contract and extract a capability if the behavior genuinely applies only to certain reports.

When adding a refined abstraction to Bridge, ask whether a client coding against the abstraction type can continue working without knowing what subclass it holds. If the answer is yes and all behavioral commitments remain intact, the abstraction hierarchy is honoring the spirit of Liskov.
