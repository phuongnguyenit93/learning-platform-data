# Prefer Constructor Injection When Composition Is Fixed for the Object Lifecycle

In Bridge, an abstraction holds an implementor to delegate implementation work. If the implementor type is decided at object creation and does not need to change over the lifetime of the abstraction, prefer **constructor injection**. The constructor accepts the implementor contract, validates the dependency, and stores it in a `final` field. Once initialized, the object has an explicit configuration and never passes through a temporary state missing an implementor.

Selecting the concrete implementor should happen in the application's composition root or factory. Business clients continue using the abstraction's API; the abstraction does not instantiate `HtmlRenderer`, `PdfRenderer`, or any concrete class itself. This lesson shows how to wire objects at initialization time, how to replace an implementation by creating a new composition, and when another replacement mechanism is needed.

## 1. Why Does Constructor Injection Fit Bridge?

Suppose an application has report types such as sales reports and incident reports. Users can export reports as HTML or Markdown. The two dimensions of variation are:

- **Abstraction:** the report type and business behavior used by clients, such as `SalesReport` and `IncidentReport`.
- **Implementor:** how report data is rendered, such as `HtmlReportRenderer` and `MarkdownReportRenderer`.

If a report is created to export HTML for its entire lifetime, the implementor can be passed into the constructor and kept fixed. The object structure looks like this:

```mermaid
classDiagram
    class Report {
        <<Abstraction>>
        -ReportRenderer renderer
        +export() RenderedDocument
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
    Report <|-- SalesReport
    Report <|-- IncidentReport
    ReportRenderer <|.. HtmlReportRenderer
    ReportRenderer <|.. MarkdownReportRenderer
    Report *--> ReportRenderer : constructor injection
```

`Report` knows the `ReportRenderer` contract. It does not need to know which concrete class was chosen. The composition relationship is established when the constructor runs and lasts for the lifetime of the report object.

## 2. What Does Constructor Injection Protect?

Consider three ways of attaching an implementor:

```java
// Attach the dependency at object creation.
Report report = new SalesReport(data, new HtmlReportRenderer());

// Attach the dependency after object creation.
SalesReport report = new SalesReport(data);
report.setRenderer(new HtmlReportRenderer());

// Instantiate the dependency inside the abstraction.
class SalesReport {
    private final ReportRenderer renderer = new HtmlReportRenderer();
}
```

The first approach makes it clear immediately at the instantiation call site that a report requires a renderer. The constructor can reject `null`, and the `final` field ensures the reference cannot be reassigned after the object is created. Clients cannot accidentally call `export()` on an unconfigured report.

The second approach creates a window in which the object already exists but has no renderer yet. If a code path forgets to call the setter, the error surfaces later when `export()` is called. A setter also introduces the possibility of changing the implementor at any time, bringing questions about concurrency and consistency per export.

The third approach locks the abstraction to one concrete implementor. To switch to Markdown, the `SalesReport` class must be modified or include conditional branches by format. Implementation selection has been placed on the wrong side of Bridge.

| Dependency attachment approach | Appropriate when | Consequences to consider |
|---|---|---|
| Constructor injection | The implementor is a required dependency fixed for the object lifecycle. | Clear configuration, can use `final` fields, object is valid right after initialization. |
| Setter or replacement method | Replacing the implementor after creation is a genuine lifecycle requirement. | Must manage configuration state, switch timing, and concurrent access. |
| Method parameter | Each operation may need a different implementor. | The dependency belongs to each invocation rather than the abstraction's lifecycle. |
| Factory or provider | Choosing or creating the implementor must be deferred, or depends on each request. | Must clearly define who owns the lifecycle and when the concrete object is created. |

Constructor injection is not a rigid rule for every Bridge. It is a good default when the implementor is a required component and the composition does not change over the object's lifetime.

## 3. Selecting Concrete Implementors in the Composition Root

The composition root is where the application assembles concrete objects. This can be `main`, a factory, dependency injection configuration, or a framework initialization layer. This place is allowed to know both the abstraction and the concrete implementors because its job is to build the composition.

```mermaid
flowchart TD
    CFG[Application configuration] --> ROOT[Composition root / factory]
    ROOT -->|select report type| ABS[SalesReport]
    ROOT -->|pass dependency via constructor| IMPL[HtmlReportRenderer or MarkdownReportRenderer]
    ABS --> API[Report API: export()]
    API --> IMPL
    CLIENT[Business client] --> API
```

The client receives only `Report`, or a specific subclass if it needs specialized behavior. It does not have to locate a renderer itself or import the renderer's package. When switching formats, the composition root creates a different composition using the same business data and a different implementor.

A factory can centralize concrete class selection:

```java
enum ReportFormat {
    HTML,
    MARKDOWN
}

static ReportRenderer rendererFor(ReportFormat format) {
    return switch (format) {
        case HTML -> new HtmlReportRenderer();
        case MARKDOWN -> new MarkdownReportRenderer();
    };
}
```

`Report` does not need a `switch` on format. The factory knows the concrete classes; the abstraction knows only the implementor interface.

## 4. Complete Java Example

The following code uses Java 17. A `Report` object receives a renderer through its constructor, stores the reference in a `final` field, and uses it whenever the client calls `export()`. The same report data can be rendered to HTML or Markdown by creating two independent object compositions.

```java
import java.util.List;
import java.util.Objects;

public class ConstructorInjectionBridgeDemo {
    record ReportData(String title, List<String> sections) {
        ReportData {
            Objects.requireNonNull(title, "title");
            sections = List.copyOf(sections);
        }
    }

    record RenderedDocument(String mediaType, String content) {
        RenderedDocument {
            Objects.requireNonNull(mediaType, "mediaType");
            Objects.requireNonNull(content, "content");
        }
    }

    // Implementor: format-independent rendering contract.
    interface ReportRenderer {
        RenderedDocument render(ReportData data);
    }

    // Concrete Implementor: produces HTML.
    static final class HtmlReportRenderer implements ReportRenderer {
        @Override
        public RenderedDocument render(ReportData data) {
            StringBuilder html = new StringBuilder("<article>\n  <h1>")
                .append(escapeHtml(data.title()))
                .append("</h1>\n  <ul>\n");

            for (String section : data.sections()) {
                html.append("    <li>")
                    .append(escapeHtml(section))
                    .append("</li>\n");
            }

            html.append("  </ul>\n</article>");
            return new RenderedDocument("text/html", html.toString());
        }

        private static String escapeHtml(String value) {
            return value.replace("&", "&amp;")
                .replace("<", "&lt;")
                .replace(">", "&gt;")
                .replace("\"", "&quot;")
                .replace("'", "&#39;");
        }
    }

    // Concrete Implementor: produces Markdown.
    static final class MarkdownReportRenderer implements ReportRenderer {
        @Override
        public RenderedDocument render(ReportData data) {
            StringBuilder markdown = new StringBuilder("# ")
                .append(data.title())
                .append("\n\n");

            for (String section : data.sections()) {
                markdown.append("- ")
                    .append(section)
                    .append("\n");
            }

            return new RenderedDocument("text/markdown", markdown.toString());
        }
    }

    // Abstraction: keeps the implementor fixed for the object lifecycle.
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

    // Refined Abstraction: business data for sales reports.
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

    // Refined Abstraction: business data for incident reports.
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

    enum ReportFormat { HTML, MARKDOWN }

    // Composition root: the single place that needs to know concrete renderers.
    static ReportRenderer rendererFor(ReportFormat format) {
        return switch (format) {
            case HTML -> new HtmlReportRenderer();
            case MARKDOWN -> new MarkdownReportRenderer();
        };
    }

    static Report createSalesReport(ReportData data, ReportFormat format) {
        return new SalesReport(data, rendererFor(format));
    }

    // Client works only with the Abstraction.
    static void deliver(Report report) {
        RenderedDocument document = report.export();
        System.out.println("Content type: " + document.mediaType());
        System.out.println(document.content());
        System.out.println();
    }

    public static void main(String[] args) {
        ReportData salesData = new ReportData(
            "December Sales Report",
            List.of(
                "Revenue: 250 million VND",
                "Growth: 8%"
            )
        );

        // Two objects with the same data but different fixed implementors.
        Report htmlSales = createSalesReport(salesData, ReportFormat.HTML);
        Report markdownSales = createSalesReport(salesData, ReportFormat.MARKDOWN);

        deliver(htmlSales);
        deliver(markdownSales);

        ReportData incidentData = new ReportData(
            "Incident Report",
            List.of(
                "Service outage for 12 minutes",
                "Cause: dependent service responded slowly"
            )
        );
        Report htmlIncident = new IncidentReport(
            incidentData,
            rendererFor(ReportFormat.HTML)
        );
        deliver(htmlIncident);
    }
}
```

Save the code to `ConstructorInjectionBridgeDemo.java`, then compile and run:

```bash
javac ConstructorInjectionBridgeDemo.java
java ConstructorInjectionBridgeDemo
```

The output shows that `htmlSales` returns `text/html`, while `markdownSales` returns `text/markdown`. Both are passed into the same `deliver(Report report)` function. The client only calls `export()`; renderer selection already took place when the factory created the object.

## 5. Tracing the Wiring and Call Flow

For `createSalesReport(salesData, ReportFormat.HTML)`, the sequence is:

1. The client or application layer requests creating a report in HTML format.
2. The composition root calls `rendererFor(HTML)` and creates `HtmlReportRenderer`.
3. The factory passes the renderer and data into the `SalesReport` constructor.
4. The subclass constructor calls `super(renderer)`. `Report` validates that the dependency is non-null and stores the reference in a `final` field.
5. The `SalesReport` object finishes initialization with both business data and implementor attached.
6. When the client calls `export()`, `Report` obtains data from the refined abstraction and delegates `render(data)` to the injected implementor.
7. `HtmlReportRenderer` returns `RenderedDocument`; `Report` returns that result to the client.

```mermaid
sequenceDiagram
    participant Client
    participant Root as CompositionRoot
    participant Report as SalesReport
    participant Renderer as HtmlReportRenderer
    Client->>Root: createSalesReport(data, HTML)
    Root->>Renderer: new HtmlReportRenderer()
    Root->>Report: new SalesReport(data, renderer)
    Report->>Report: validate and store final renderer
    Report-->>Root: Configured Report
    Root-->>Client: Report
    Client->>Report: export()
    Report->>Report: reportData()
    Report->>Renderer: render(data)
    Renderer-->>Report: RenderedDocument
    Report-->>Client: RenderedDocument
```

Concrete implementor selection happens before the business call. Throughout its lifetime, `SalesReport` does not need to check the format or change its renderer reference.

## 6. Replacing an Implementation Under Fixed Configuration

When an implementor is fixed for the object lifecycle, "replacing the implementation" means creating a new composition with another implementor. We can reuse the immutable business data and construct a second report:

```java
Report htmlVersion = new SalesReport(data, new HtmlReportRenderer());
Report markdownVersion = new SalesReport(data, new MarkdownReportRenderer());
```

Both objects represent the same report type and share the same data, yet each has its own implementation configuration. The old object keeps the HTML renderer; the new object holds the Markdown renderer. At no point is an existing object put into a state missing a renderer or having its renderer swapped mid-export.

```mermaid
flowchart LR
    DATA[Immutable ReportData] --> A[SalesReport A]
    DATA --> B[SalesReport B]
    A --> H[HtmlReportRenderer]
    B --> M[MarkdownReportRenderer]
    A --> OUT1[HTML]
    B --> OUT2[Markdown]
```

This approach is useful when:

- The output format is chosen when creating a report or starting a task.
- A queued report must keep its original configuration until processing completes.
- Concurrent tasks require independent implementors or separate lifecycles.
- You want to reproduce a result by storing the data together with the chosen renderer configuration.

You do not necessarily have to create a new `Report` if you only need to invoke a renderer on data. However, when the abstraction has its own state and lifecycle, creating a new composition keeps configuration boundaries clear and easy to test.

## 7. When Should You Not Fix the Implementor in the Constructor?

Constructor injection works well when the dependency is required and stable. Other requirements may call for different wiring styles:

| Practical requirement | Approach to consider | Reason |
|---|---|---|
| Each object always uses one renderer | Constructor injection with a `final` field | The dependency is an invariant part of the object's configuration. |
| Client chooses a different format for each export | Create a report object per format, or pass a collaborator per operation if that matches API semantics | The choice belongs to the export call, not necessarily to the report's lifecycle. |
| The system must swap the renderer of the same live object | Controlled replacement method or a mutable configuration reference | The actual requirement includes reconfiguration during the lifecycle. |
| Concrete implementor is only known while handling a request | Factory/provider or registry | Defers choosing and creating the implementation until the right time. |
| Optional dependency with a valid default | Intentional setter or factory method | Only used when the object is still valid before the optional configuration is attached. |

If the renderer of the same object must be replaced, clarify:

- Are changes allowed while an `export()` operation is running?
- Should concurrent calls use the old or new renderer?
- Does the renderer hold internal state, caches, or resources that must be closed?
- Does state inside the abstraction depend on the old renderer?
- Do configuration changes need to be logged to reproduce results?

A simple setter may suffice for a single-threaded application with controlled changes. In a multithreaded application, ensure every operation uses a consistent implementor and the old implementation's lifecycle does not end while calls are still using it. Do not add complex synchronization mechanisms if the product has no runtime-switching requirement.

## 8. Testing Abstractions Using Constructor Injection

Because the abstraction depends on an interface, tests can pass a fake implementor to verify that data is delegated accurately. There is no need to generate real HTML or Markdown files to test `Report` policies.

Example fake renderer:

```java
static final class RecordingRenderer implements ReportRenderer {
    private ReportData received;

    @Override
    public RenderedDocument render(ReportData data) {
        received = data;
        return new RenderedDocument("text/plain", "rendered: " + data.title());
    }

    ReportData received() {
        return received;
    }
}
```

In a unit test, construct `SalesReport` with `RecordingRenderer`, call `export()`, and assert:

- The fake renderer received the expected `ReportData`.
- The result from the renderer is returned to the client.
- Passing `null` to the constructor is rejected immediately at initialization.
- The client only needs a `Report` reference and does not need to know `RecordingRenderer` or production concrete renderers.

Constructor injection also lets each test create its own composition. Tests do not have to reset shared state via setters before each run, reducing the risk of test-order dependencies.

## 9. Common Wiring Mistakes

- **Instantiating the renderer inside the abstraction:** couples the abstraction to a concrete class and makes implementation replacement difficult.
- **Allowing a required dependency to be omitted:** an object can be constructed yet fail to perform its valid API.
- **Using a setter for an invariant dependency:** increases mutable state and possible execution paths without serving the requirement.
- **Placing concrete class selection inside business clients:** multiple places must know formats and instantiate renderers, duplicating configuration.
- **Confusing a `final` field with complete immutability:** `final` only fixes the reference. If the renderer holds internal state, thread safety and resource lifecycles still need management.
- **Reusing a stateful renderer without considering sharing scope:** two reports might accidentally share caches, buffers, or sessions unsafely.
- **Replacing the renderer while forgetting related state:** if the abstraction stores state tied to the implementation, define how that state is migrated or reinitialized.

## 10. Checklist for Choosing Constructor Injection

Before choosing constructor injection for a Bridge, check:

1. Is the implementor a required dependency for the abstraction to fulfill its API?
2. Can the concrete implementor be chosen at object creation time?
3. Should the abstraction–implementor composition stay fixed for the rest of the object's lifecycle?
4. Can the dependency be stored in a `final` field and reject `null` directly in the constructor?
5. Is concrete class selection placed in the composition root or a factory?
6. Can clients invoke the abstraction API without knowing concrete implementors?
7. If a different format is needed, can a new composition be created from existing business data?
8. If runtime switching is genuinely required, have concurrency, state, and resource lifecycle rules been defined?

If the answers show that the implementor is stable over the object's lifecycle, constructor injection is the simple and controllable choice. If the choice varies per operation or over the lifecycle, model that requirement explicitly before choosing a setter, factory, provider, or method parameter.

## 11. Takeaways

- Prefer constructor injection when the implementor is a required dependency and composition is fixed for the object lifecycle.
- Store the implementor in a `final` field and check for `null` so the object is valid immediately after initialization.
- Select concrete implementors at the composition root or factory; the abstraction depends only on the implementor interface.
- When another format is needed while the object lifecycle remains unchanged, create a new abstraction–implementor composition from the same business data.
- Only use setters or reconfiguration mechanisms when replacing implementations mid-lifecycle is a real requirement.
- `final` fixes the reference; it does not automatically make a stateful renderer thread-safe or ensure it manages resources properly.
