# Bridge and Template Method: Coordinating Behavior via Composition and Inheritance

Bridge and Template Method can be used in the same design because they solve two problems at two different boundaries. **Bridge uses composition to connect two independent dimensions of variation; Template Method uses inheritance to fix the sequence of an algorithm and allow subclasses to vary certain steps.** When coordinated properly, a system can extend business types and execution mechanisms separately while reusing a shared workflow inside an implementation family.

This article uses a report export system. Report types (invoice, audit) form the abstraction dimension. Export formats (PDF, HTML) form the implementation dimension. Bridge connects the two dimensions through ReportRenderer. Inside the renderer family, Template Method defines the common rendering sequence: validate data, begin document, write title, write body, and end document. Concrete renderers implement each step according to their format.

## 1. The Two Patterns Answer Two Different Questions

Before combining the two patterns, separate each pattern's goal clearly:

| Pattern | Design Question | Core Mechanism | Outcome |
|---|---|---|---|
| Bridge | How can abstraction types and implementation mechanisms vary independently? | Composition and delegation through an implementor | Each report type can be paired with each renderer without creating a class per pair |
| Template Method | How do we keep an algorithm's sequence intact while allowing certain steps to vary? | Inheritance and hook methods | Renderers share a common workflow, while concrete step details are decided by subclasses |

Bridge organizes two axes of change at the structural level. Template Method organizes varying steps inside an algorithm. Therefore, Template Method does not replace Bridge when a system has two independent dimensions; nor does Bridge by itself define a shared sequence of steps for renderers.

## 2. Identifying Two Dimensions for the Report Export Example

Suppose the application has the following report types:

- InvoiceReport: invoice report containing invoice number, customer, and total amount.
- AuditReport: audit report containing the audit period and list of events.

The application needs to export reports in multiple formats:

- PdfReportRenderer: generates a PDF document.
- HtmlReportRenderer: generates an HTML document.

The report type determines the data and business content. The renderer determines how that data is converted into an output format. An invoice can be exported as PDF or HTML; an audit report can also be exported in either format.

```mermaid
classDiagram
    class Report {
        <<Abstraction>>
        -ReportRenderer renderer
        #createData() ReportData
        +export()
    }
    class InvoiceReport {
        <<Refined Abstraction>>
    }
    class AuditReport {
        <<Refined Abstraction>>
    }
    class ReportRenderer {
        <<Implementor>>
        +render(data)
    }
    class AbstractReportRenderer {
        <<Template Method base>>
        +render(data) final
        #beginDocument()*
        #writeTitle(title)*
        #writeBody(lines)*
        #endDocument()*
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
    ReportRenderer <|.. AbstractReportRenderer
    AbstractReportRenderer <|-- PdfReportRenderer
    AbstractReportRenderer <|-- HtmlReportRenderer
```

The diagram contains two distinct structures:

- **Bridge:** Report holds a ReportRenderer reference. InvoiceReport and AuditReport are refined abstractions; PdfReportRenderer and HtmlReportRenderer are concrete implementors.
- **Template Method:** AbstractReportRenderer.render(...) preserves a fixed processing sequence. The methods beginDocument, writeTitle, writeBody, and endDocument are steps implemented by concrete renderer classes.

Notably, the renderer only receives neutral ReportData. It does not need to know whether the data came from InvoiceReport or AuditReport. Similarly, the report only knows the ReportRenderer contract; it does not need to know whether the renderer uses a PDF library or generates HTML.

## 3. Template Method Lives Inside the ConcreteImplementor Family

A clean way to coordinate them is to place Template Method inside a base class for the renderer family. The ReportRenderer interface is Bridge's implementor contract. AbstractReportRenderer implements that contract with a fixed render(...) method, then invokes hooks declared as protected abstract.

```java
interface ReportRenderer {
    void render(ReportData data);
}

abstract class AbstractReportRenderer implements ReportRenderer {
    @Override
    public final void render(ReportData data) {
        validate(data);
        beginDocument();
        try {
            writeTitle(data.getTitle());
            writeBody(data.getLines());
        } finally {
            endDocument();
        }
    }

    protected void validate(ReportData data) {
        if (data == null) {
            throw new IllegalArgumentException("Report data is required");
        }
    }

    protected abstract void beginDocument();
    protected abstract void writeTitle(String title);
    protected abstract void writeBody(java.util.List<String> lines);
    protected abstract void endDocument();
}
```

The render(...) method is the Template Method because it defines the overall algorithm and calls the variable steps. The final keyword prevents subclasses from overriding that sequence. Subclasses only supply the implementation of each step.

After beginDocument() succeeds, the finally block ensures endDocument() is called even if writing the title or body throws an error. For renderers managing real resources, use try-with-resources inside the concrete renderer or a closing mechanism with proper exception handling so the original error is not lost if the closing step also fails.

validate(...) is a hook with a default implementation and can be overridden if a renderer requires extra checks. The beginDocument, writeTitle, writeBody, and endDocument methods are abstract hooks, forcing concrete renderers to define them. In real systems, only expose hooks that subclasses actually need to customize.

## 4. Java Example Combining Bridge and Template Method

The following code places the types inside a single BridgeTemplateMethodDemo class so it can be compiled and run as a standalone example. The example uses System.out to simulate output generation; real renderer classes can call PDF or HTML libraries without changing the abstraction side.

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.Objects;

public class BridgeTemplateMethodDemo {

    // Neutral data produced by the abstraction side.
    static final class ReportData {
        private final String title;
        private final List<String> lines;

        ReportData(String title, List<String> lines) {
            this.title = Objects.requireNonNull(title);
            this.lines = Collections.unmodifiableList(
                    new ArrayList<>(Objects.requireNonNull(lines)));
        }

        String getTitle() {
            return title;
        }

        List<String> getLines() {
            return lines;
        }
    }

    // Bridge Implementor.
    interface ReportRenderer {
        void render(ReportData data);
    }

    // Template Method used inside the renderer family.
    static abstract class AbstractReportRenderer implements ReportRenderer {
        @Override
        public final void render(ReportData data) {
            validate(data);
            beginDocument();
            try {
                writeTitle(data.getTitle());
                writeBody(data.getLines());
            } finally {
                endDocument();
            }
        }

        protected void validate(ReportData data) {
            Objects.requireNonNull(data, "data must not be null");
            if (data.getTitle().isEmpty()) {
                throw new IllegalArgumentException("Report title must not be empty");
            }
        }

        protected abstract void beginDocument();
        protected abstract void writeTitle(String title);
        protected abstract void writeBody(List<String> lines);
        protected abstract void endDocument();
    }

    // First Concrete Implementor: PDF generation steps.
    static final class PdfReportRenderer extends AbstractReportRenderer {
        @Override
        protected void beginDocument() {
            System.out.println("PDF: open document");
        }

        @Override
        protected void writeTitle(String title) {
            System.out.println("PDF: set title: " + title);
        }

        @Override
        protected void writeBody(List<String> lines) {
            for (String line : lines) {
                System.out.println("PDF: write line: " + line);
            }
        }

        @Override
        protected void endDocument() {
            System.out.println("PDF: finalize and close document");
        }
    }

    // Second Concrete Implementor: HTML generation steps.
    static final class HtmlReportRenderer extends AbstractReportRenderer {
        @Override
        protected void beginDocument() {
            System.out.println("HTML: <html><body>");
        }

        @Override
        protected void writeTitle(String title) {
            System.out.println("HTML: <h1>" + escape(title) + "</h1>");
        }

        @Override
        protected void writeBody(List<String> lines) {
            for (String line : lines) {
                System.out.println("HTML: <p>" + escape(line) + "</p>");
            }
        }

        @Override
        protected void endDocument() {
            System.out.println("HTML: </body></html>");
        }

        private String escape(String value) {
            return value.replace("&", "&amp;")
                    .replace("<", "&lt;")
                    .replace(">", "&gt;");
        }
    }

    // Bridge Abstraction: holds the renderer via composition.
    static abstract class Report {
        private final ReportRenderer renderer;

        protected Report(ReportRenderer renderer) {
            this.renderer = Objects.requireNonNull(renderer);
        }

        protected abstract ReportData createData();

        public final void export() {
            renderer.render(createData());
        }
    }

    // Refined Abstraction: invoice data.
    static final class InvoiceReport extends Report {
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
            return new ReportData("Invoice " + invoiceNumber, Arrays.asList(
                    "Customer: " + customer,
                    "Total: " + total + " VND"));
        }
    }

    // Refined Abstraction: audit report data.
    static final class AuditReport extends Report {
        private final String period;
        private final int eventCount;

        AuditReport(ReportRenderer renderer, String period, int eventCount) {
            super(renderer);
            this.period = Objects.requireNonNull(period);
            this.eventCount = eventCount;
        }

        @Override
        protected ReportData createData() {
            return new ReportData("Audit report " + period, Arrays.asList(
                    "Period: " + period,
                    "Event count: " + eventCount));
        }
    }

    public static void main(String[] args) {
        ReportRenderer pdf = new PdfReportRenderer();
        ReportRenderer html = new HtmlReportRenderer();

        Report invoiceAsPdf = new InvoiceReport(
                pdf, "INV-001", "Nguyen An", 2_500_000L);
        Report invoiceAsHtml = new InvoiceReport(
                html, "INV-001", "Nguyen An", 2_500_000L);
        Report auditAsPdf = new AuditReport(pdf, "2026-Q4", 148);

        invoiceAsPdf.export();
        invoiceAsHtml.export();
        auditAsPdf.export();
    }
}
```

In the example, InvoiceReport and AuditReport build ReportData according to business rules. They do not know whether the data will be written as PDF or HTML. PdfReportRenderer and HtmlReportRenderer receive the same data type and carry out each step according to their respective formats.

AbstractReportRenderer.render(...) always executes the steps in the same order. A renderer cannot accidentally skip validation or closing the document by overriding render(...); it only customizes the hooks. As a result, Template Method keeps the shared workflow stable while Bridge allows choosing the renderer independently of the report type.

## 5. Tracing the Call Flow of Both Patterns

When the client calls invoiceAsPdf.export(), execution crosses two boundaries:

```mermaid
sequenceDiagram
    participant Client
    participant Invoice as InvoiceReport
    participant Bridge as ReportRenderer
    participant Base as AbstractReportRenderer
    participant PDF as PdfReportRenderer
    Client->>Invoice: export()
    Invoice->>Invoice: createData()
    Invoice->>Bridge: render(reportData)
    Bridge->>Base: render(reportData)
    Note over Base: Template Method keeps sequence fixed
    Base->>Base: validate(data)
    Base->>PDF: beginDocument()
    Base->>PDF: writeTitle(title)
    Base->>PDF: writeBody(lines)
    Base->>PDF: endDocument()
```

Bridge appears at the renderer.render(...) call: the abstraction delegates the rendering work to the injected implementor. Template Method appears inside render(...): the base class controls the invocation order of the steps and the subclass supplies the implementation.

If you switch InvoiceReport from PDF to HTML, only the renderer object wired in the constructor changes. If you add AuditReport, you add a refined abstraction. If you add CsvReportRenderer, you add a concrete implementor. Each change on one axis does not require creating combination classes for every value on the other axis.

## 6. Combination Matrix and Extensibility Benefits

With two report types and two renderers, the valid combinations are:

| Abstraction | PDF renderer | HTML renderer |
|---|---|---|
| InvoiceReport | InvoiceReport(pdf) | InvoiceReport(html) |
| AuditReport | AuditReport(pdf) | AuditReport(html) |

If a third report type is added, such as InventoryReport, you add one refined abstraction class. The two existing renderers continue to accept ReportData and require no modification. If CsvReportRenderer is added, you add one concrete implementor class extending AbstractReportRenderer; existing report types can use it immediately if the ReportData model is expressive enough.

The number of classes needed is close to the sum of variants across both axes plus base classes, rather than one class per pair. Template Method also avoids duplicating the common rendering sequence in each renderer. However, it is only appropriate when the sequence of steps is truly stable and renderers can follow the same overall algorithm.

## 7. When Should Bridge and Template Method Be Combined?

Combining the two patterns is useful when two conditions hold simultaneously:

1. There are two dimensions of variation that need to evolve independently, such as report types and output formats. This is the reason to use Bridge.
2. Implementations share a common processing sequence, but certain steps require different implementations. This is the reason to use Template Method inside the implementation family.

Suitable scenarios include:

- Multiple report types needing export to PDF, HTML, or CSV; every renderer needs to open a document, write a title, write a body, and finalize.
- Multiple message types needing delivery over multiple transports; each transport needs to prepare, transform the payload, send, and handle the response in a stable sequence.
- Multiple data types needing persistence across different backends; backends need to validate the request, open a session, write data, and close the session, while each step uses a different API.

Do not use Template Method if the implementations do not share a meaningful common sequence. In that case, an implementor interface with dedicated methods can be clearer. Similarly, Bridge is unnecessary if there is only one axis of variation and no need to decouple two dimensions.

## 8. Considerations When Using Inheritance Inside Bridge

Bridge uses composition between abstraction and implementor, but that does not prohibit inheritance within one side. In the example, concrete renderers extend AbstractReportRenderer to reuse the Template Method algorithm. These two relationships serve different goals.

Keep the following principles in mind:

- Report must not inherit from PdfReportRenderer or HtmlReportRenderer; it only holds ReportRenderer.
- AbstractReportRenderer must not check instanceof InvoiceReport or AuditReport; it only handles ReportData.
- Refined abstractions should not call renderer hooks such as beginDocument() directly; they only use the render(...) contract.
- Template Method hooks should have protected visibility if intended only for subclasses; do not expose them as part of the client API.
- Put only genuinely shared logic in the base class. If every renderer has to override nearly all steps with completely different algorithms, Template Method may be forcing an artificial abstraction.
- Keep the data exchanged between the two sides neutral, strongly typed, and free of back-references to concrete abstractions.

Another risk is that the Template Method base class can grow too large with many hooks, configuration flags, and conditional branches. If that happens, consider extracting certain steps into separate collaborators or strategies. The goal is to reuse a genuinely common sequence, not to force every implementation into a mold that no longer fits.

## 9. Comparison with Using a Single Pattern

| Scenario | Suitable Structure | Why |
|---|---|---|
| One report type with multiple renderers, or multiple types and renderers, with no shared rendering workflow among renderers | Bridge with ReportRenderer interface | Need to decouple two dimensions; each renderer implements its own algorithm |
| Multiple renderers sharing the same sequence, but the application only has one abstraction type | Template Method | Only need to reuse one algorithm via inheritance |
| Multiple report types and multiple renderers, where renderers share a stable sequence | Bridge combined with Template Method | Composition decouples the two axes; inheritance shares the workflow within the renderer family |
| Renderers have completely different algorithms and share only a few minor operations | Bridge with independent concrete implementors | Should not create a Template Method just to share a few lines of code |
| A legacy renderer API does not match ReportRenderer | Bridge in the core structure, optionally adding an Adapter at the SDK boundary | Adapter translates the legacy API into the implementor contract |

## 10. Common Mistakes When Combining

**Confusing Template Method with Bridge.** A base class with multiple abstract methods is still just an inheritance hierarchy. If abstraction types are tied directly to the renderer hierarchy, the two axes have not been decoupled using composition.

**Letting Template Method depend on concrete report types.** If AbstractReportRenderer checks instanceof InvoiceReport, the renderer knows abstraction details. Pass a neutral data model such as ReportData instead.

**Introducing the renderer into a subclass via inheritance.** If InvoicePdfReport inherits from PdfReportRenderer, report type and format are coupled back into one class. Have InvoiceReport hold ReportRenderer via its constructor.

**Allowing subclasses to override the entire algorithm.** If render(...) no longer maintains a stable sequence, Template Method can no longer protect the workflow. Keep the orchestration method final and expose only the necessary hooks.

**Creating too many hooks.** Every new hook increases the number of extension points and constraints on subclasses. Only put steps in the base class that have shared meaning and can be described by a clear contract.

**Sharing inappropriate state across renderers.** The base class should not store per-render state if a renderer instance is used concurrently for multiple reports. Prefer local data inside render(...) or a dedicated context object per invocation.

## 11. Design and Testing Process

When deciding to combine Bridge with Template Method, you can follow this sequence:

1. Identify the two independent dimensions of variation and name the abstraction and implementor.
2. Declare the implementor interface with the neutral operations required by the abstraction.
3. Build the abstraction holding the implementor via composition and delegating through the interface.
4. Determine whether the concrete implementor family actually shares a common algorithmic sequence.
5. If so, create a Template Method base class with a final orchestration method and minimal hooks.
6. Create concrete implementors that implement the hooks without depending on specific refined abstractions.
7. Test each refined abstraction with multiple implementors and each implementor with multiple refined abstractions.
8. Test the order of Template Method steps, including validation and resource cleanup on error.

Tests should prove two separate things. First, a report's renderer can be replaced without modifying the report class. Second, every renderer follows the shared rendering sequence while producing its own format. If you only test the final output without verifying these boundaries, you may miss cross-dependencies or a subclass accidentally altering the algorithm's sequence.

Bridge and Template Method work well together when composition and inheritance are used within their proper scopes: Bridge connects two independent dimensions of variation; Template Method reuses a stable workflow inside an implementation family. This structure lets business types and execution mechanisms scale separately while keeping the processing sequence consistent without creating classes for every combination.
