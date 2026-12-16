# Verifying Collaboration Flow When Swapping Implementation While Keeping Client Operations Unchanged

An important sign that Bridge is organized properly is that the client continues calling the same high-level operation while the underlying execution mechanism can change. The client works with the abstraction; the abstraction prepares data and delegates to the implementor through a stable interface. The selected concrete implementor determines the execution details and concrete output.

This lesson focuses on the collaboration sequence when an operation passes through Bridge objects. We will trace a call from client to abstraction, from abstraction to implementor, then swap the implementation and observe why the client code remains unchanged. The example uses a report export feature with multiple formats.

## 1. Viewing Collaboration Flow from a Runtime Perspective

A class diagram shows which types exist and how they relate. Collaboration flow shows what happens when the program is running: which object receives the call, where data is prepared, which method is delegated, and along which path the result returns.

In Bridge, the roles participating in a flow are typically:

| Role | Responsibility in a Single Call |
|---|---|
| Client | Calls the public operation on the abstraction and uses the result. |
| Abstraction | Enforces high-level policy, prepares necessary data, and delegates the implementation part. |
| Refined Abstraction | Adds or specializes high-level behavior when business requirements differ. |
| Implementor | Provides the contract for underlying operations needed by the abstraction. |
| Concrete Implementor | Executes the contract according to a specific technology or representation. |

The client does not need to know which concrete implementor is held inside the abstraction. The abstraction relies only on the implementor interface, so the call is resolved to the actual object at runtime through polymorphism.

## 2. Example: Exporting Reports in Multiple Formats

Suppose an application has multiple report types such as a sales report and an incident report. Users can export reports as HTML for web display or Markdown for storing in a documentation repository.

The two dimensions of variation are:

- **Abstraction:** report types, such as `SalesReport` and `IncidentReport`. Each type is responsible for providing the title and content according to business logic.
- **Implementor:** report rendering mechanisms, such as `HtmlRenderer` and `MarkdownRenderer`. Each renderer decides how to produce the output string.

`Report` holds a `ReportRenderer` reference. The client only calls `export()`. Internally, `Report` retrieves business data and calls `render(...)` on the configured implementor.

```mermaid
classDiagram
    class Report {
        <<Abstraction>>
        -ReportRenderer renderer
        +export() String
        +changeRenderer(renderer)
        #title() String
        #sections() List
    }
    class SalesReport {
        <<Refined Abstraction>>
    }
    class IncidentReport {
        <<Refined Abstraction>>
    }
    class ReportRenderer {
        <<Implementor>>
        +render(title, sections) String
    }
    class HtmlRenderer {
        <<Concrete Implementor>>
    }
    class MarkdownRenderer {
        <<Concrete Implementor>>
    }
    Report <|-- SalesReport
    Report <|-- IncidentReport
    ReportRenderer <|.. HtmlRenderer
    ReportRenderer <|.. MarkdownRenderer
    Report *--> ReportRenderer : composition
```

## 3. Tracing a Single `export()` Call

Suppose the client holds a `SalesReport` object configured with `HtmlRenderer`. The collaboration sequence unfolds as follows:

1. Client calls `report.export()` through `Report`'s public API.
2. The `SalesReport` object executes the behavior inherited from `Report`. When data is needed, it supplies the business title and content sections.
3. `Report` reads the implementor reference held in the `renderer` field.
4. `Report` calls `renderer.render(title, sections)`. The declared type of the reference is `ReportRenderer`, but the executed method belongs to the attached concrete object.
5. `HtmlRenderer` formats the data into HTML and returns the resulting string to `Report`.
6. `Report` returns the result to the client. The client displays or saves that string as needed.

```mermaid
sequenceDiagram
    actor Client
    participant Report as SalesReport (Report.export)
    participant Renderer as renderer: HtmlRenderer
    Client->>Report: export()
    Report->>Report: title(), sections()
    Report->>Renderer: render(title, sections)
    Note over Report,Renderer: The renderer field is declared as type ReportRenderer
    Renderer-->>Report: HTML string
    Report-->>Client: export result
```

In the diagram, `renderer` represents the object referenced through the interface. The call does not need an `if` branch to select HTML. Java's dynamic dispatch routes the call to `HtmlRenderer.render(...)` because that is the actual object.

## 4. Swapping Implementation While Keeping Client Operations Unchanged

After exporting HTML, the application may need to save the report as Markdown. We replace the object held in `renderer` with a `MarkdownRenderer`. The next call is still `report.export()`; the method signature and abstraction type used by the client do not change.

```mermaid
sequenceDiagram
    actor Client
    participant Report as SalesReport (Report.export)
    participant Markdown as renderer: MarkdownRenderer
    Client->>Report: changeRenderer(new MarkdownRenderer())
    Report->>Report: renderer = new implementation
    Client->>Report: export()
    Report->>Markdown: render(title, sections)
    Markdown-->>Report: Markdown string
    Report-->>Client: export result
```

What changes is the object receiving the `render(...)` call. The client still interacts with the abstraction through `export()`. This is the practical benefit of composition: the abstraction can collaborate with a different implementor while the high-level API remains stable.

Not every system needs to swap the implementation on the same object. If the format is decided when creating the report and never changes during its lifetime, passing the renderer via the constructor is enough. If requirements allow changing formats at runtime, a configuration method such as `changeRenderer` can be provided. This decision belongs to object lifecycle and product requirements.

## 5. Complete Java Example

The following code has two report types and two renderers. The `deliver(Report report)` method represents client code: it only calls `export()` and does not need to know which format the report is rendered in.

```java
import java.util.Arrays;
import java.util.List;
import java.util.Objects;

public class BridgeCollaborationDemo {
    interface ReportRenderer {
        String render(String title, List<String> sections);
    }

    static final class HtmlRenderer implements ReportRenderer {
        @Override
        public String render(String title, List<String> sections) {
            StringBuilder output = new StringBuilder();
            output.append("<article>\n  <h1>")
                  .append(title)
                  .append("</h1>\n  <ul>\n");

            for (String section : sections) {
                output.append("    <li>")
                      .append(section)
                      .append("</li>\n");
            }

            return output.append("  </ul>\n</article>").toString();
        }
    }

    static final class MarkdownRenderer implements ReportRenderer {
        @Override
        public String render(String title, List<String> sections) {
            StringBuilder output = new StringBuilder("# ")
                .append(title).append("\n\n");

            for (String section : sections) {
                output.append("- ").append(section).append("\n");
            }

            return output.toString();
        }
    }

    abstract static class Report {
        private volatile ReportRenderer renderer;

        protected Report(ReportRenderer renderer) {
            this.renderer = Objects.requireNonNull(renderer, "renderer");
        }

        public final String export() {
            // Each export uses a consistent renderer reference.
            ReportRenderer selectedRenderer = renderer;
            return selectedRenderer.render(title(), sections());
        }

        public final void changeRenderer(ReportRenderer renderer) {
            this.renderer = Objects.requireNonNull(renderer, "renderer");
        }

        protected abstract String title();
        protected abstract List<String> sections();
    }

    static final class SalesReport extends Report {
        SalesReport(ReportRenderer renderer) {
            super(renderer);
        }

        @Override
        protected String title() {
            return "Sales Report";
        }

        @Override
        protected List<String> sections() {
            return Arrays.asList(
                "Monthly revenue: 250 million VND",
                "Growth vs previous month: 8%"
            );
        }
    }

    static final class IncidentReport extends Report {
        IncidentReport(ReportRenderer renderer) {
            super(renderer);
        }

        @Override
        protected String title() {
            return "Incident Report";
        }

        @Override
        protected List<String> sections() {
            return Arrays.asList(
                "Downtime: 12 minutes",
                "Root cause: dependent service responded slowly"
            );
        }
    }

    // Client depends only on the Report abstraction.
    static void deliver(Report report) {
        System.out.println(report.export());
    }

    public static void main(String[] args) {
        Report sales = new SalesReport(new HtmlRenderer());

        // First run: same export() operation, result is HTML.
        deliver(sales);

        // Swap implementor, keeping the same object and client API.
        sales.changeRenderer(new MarkdownRenderer());
        deliver(sales);

        // Another refined abstraction also reuses MarkdownRenderer.
        Report incident = new IncidentReport(new MarkdownRenderer());
        deliver(incident);
    }
}
```

Save the code to `BridgeCollaborationDemo.java`, then compile and run with the JDK:

```bash
javac BridgeCollaborationDemo.java
java BridgeCollaborationDemo
```

The output shows that the first call generates HTML content. After swapping the renderer, the exact same `sales` variable is passed to `deliver`, yet `export()` returns Markdown content. `IncidentReport` can also use `MarkdownRenderer` without needing a combined class like `IncidentMarkdownReport`.

In the example, `volatile` ensures threads see the updated renderer reference after configuration changes. Each `export()` call captures the current reference into a local variable so a single invocation uses the same implementor. This does not automatically make a renderer safe when multiple threads call it concurrently; if a concrete renderer has mutable state, appropriate synchronization or separate instances must be designed. In systems that do not need runtime swapping, you can use a `final` field and omit `changeRenderer` for an immutable configuration.

Note: the HTML example only illustrates delegation flow. Real applications must escape input data and apply appropriate security rules before placing content into HTML.

## 6. Assigning the Right Responsibility at Each Step

When reading or designing a collaboration flow, check whether data and behavior live on the right side:

| Step | Should Belong To | What to Avoid |
|---|---|---|
| Receiving a report export request | Client and abstraction API | Client choosing and calling `HtmlRenderer` or `MarkdownRenderer` directly. |
| Determining title, data, business rules | Abstraction and refined abstraction | Renderer having to detect the report type with `instanceof`. |
| Selecting the configured implementor | Composition/configuration of abstraction | Abstraction creating concrete renderers with `new` inside every call. |
| Converting data into output format | Concrete implementor | Abstraction containing many conditional branches for each format. |
| Returning result to caller | Abstraction returning implementor's result to client | Client depending on internal details of the renderer. |

The abstraction can prepare business data before delegating. The implementor is responsible for the technical part described by the contract. If the renderer starts deciding report business policies, the two responsibilities are getting mixed together. If the abstraction handles formatting details itself, the benefit of separating the implementor is diminished.

## 7. How to Verify the Collaboration Flow

You can use the following questions when reviewing or testing a Bridge implementation:

1. **Which abstraction does the client call?** Does client code only need to know the abstraction type or high-level interface?
2. **What data does the abstraction prepare?** Is business data supplied by refined abstractions rather than hardcoded into concrete implementors?
3. **Through which contract is the call delegated?** Does the abstraction call the implementor interface rather than calling concrete classes directly?
4. **Which actual object receives the call?** Can the concrete implementor be replaced with another implementation without modifying the client?
5. **Along which path does the result return?** Does the abstraction preserve the API and return the appropriate result to the client?
6. **What happens when the implementation changes?** Is an in-flight call handled consistently, especially if configuration can change concurrently?

A simple check is to create a fake implementor in a test, record the received arguments, and return a fixed string. Call `export()` through the abstraction and verify that the fake implementor was called exactly once with the expected title and data. Then swap in another implementor and run the same client operation again. If you have to change client code to run the second test, inspect where concrete implementation selection is happening.

## 8. Common Mistakes When Swapping Implementations

- **Client calls concrete implementors directly:** the client must know the format and how to instantiate the renderer. When changing formats, calling code must also change.
- **Abstraction contains branches by concrete class:** conditions like `if (renderer instanceof HtmlRenderer)` make the abstraction aware of implementor details and hard to extend.
- **Changing the contract without updating implementors:** if a required method is added to `ReportRenderer`, implementing classes must be updated to satisfy the new contract.
- **Swapping the implementation mid-operation:** if a single export calls multiple methods on the renderer and the reference can change mid-way, the output may be produced by multiple implementations. Capture the reference once per operation or keep the configuration immutable.
- **Assuming swapping implementations preserves all output characteristics:** the client's API may stay the same while format, metadata, performance, or errors may differ. The contract should document which characteristics the client is allowed to rely on.
- **Sharing stateful renderers without considering concurrency:** composition does not automatically guarantee thread safety. Lifecycle and sharing policies of concrete implementors must be defined.

## 9. Key Takeaways

- A Bridge flow runs from client to abstraction, and then the abstraction delegates through the implementor interface to the attached concrete implementor.
- Results from the implementor return to the abstraction, and the abstraction returns results to the client via a stable high-level operation.
- Swapping concrete implementors changes how execution works; the client still calls the same abstraction API as long as the high-level contract does not change.
- The abstraction holds high-level policies and data; the implementor holds decoupled execution details.
- When allowing runtime swapping of implementations, specify when changes occur, per-call consistency, and safety when multiple threads use it concurrently.
