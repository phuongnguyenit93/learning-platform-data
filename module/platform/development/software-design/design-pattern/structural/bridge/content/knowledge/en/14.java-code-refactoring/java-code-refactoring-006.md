# Migrating Constructors, Factories, and Call Sites to the New Wiring

When refactoring an existing system to Bridge, the important change is not just creating an implementor interface. Constructors, factories, and object instantiation sites must also be migrated so the abstraction receives its implementation via composition. If a report class still instantiates **CsvExporter** inside its constructor or an old factory still creates a class per report/format combination, the old coupling remains.

In the **SOFTWARE_DESIGN_DESIGN_PATTERN_STRUCTURAL_BRIDGE** module, the goal of this refactoring is to move backend selection to the composition root, pass the backend through constructors, and have call sites use the shared abstraction API. This lesson uses a report-exporting system as an example and walks sequentially from legacy code to the new wiring.

## Identifying Scattered Wiring Points

Suppose the system has two report types: sales and inventory. Each report can be exported as CSV or HTML. Legacy code typically exhibits these symptoms:

- Constructors accept **ExportFormat** and store format configuration inside the business class.
- The **export()** method contains a **switch** to instantiate concrete writers directly.
- Factories contain nested branches by report type and format.
- Clients pass the format each time a report is created or instantiate writers themselves.

Condensed example of the legacy design:

~~~java
import java.util.List;

enum ExportFormat {
    CSV, HTML
}

final class SalesReport {
    private final ExportFormat format;

    SalesReport(ExportFormat format) {
        this.format = format;
    }

    String export() {
        List<List<String>> rows = loadSalesRows();
        return switch (format) {
            case CSV -> new CsvWriter().write(rows);
            case HTML -> new HtmlWriter().write(rows);
        };
    }

    private List<List<String>> loadSalesRows() {
        return List.of(
                List.of("01/2026", "120000000"),
                List.of("02/2026", "135000000"));
    }
}
~~~

**SalesReport** both fetches business data and chooses and instantiates the writer. When JSON is added, this class has to change. If **InventoryReport** has a similar **switch**, the same formatting decision is duplicated in multiple places.

An old factory might even instantiate a class per combination:

~~~java
static Report create(ReportKind kind, ExportFormat format) {
    return switch (kind) {
        case SALES -> switch (format) {
            case CSV -> new SalesCsvReport();
            case HTML -> new SalesHtmlReport();
        };
        case INVENTORY -> switch (format) {
            case CSV -> new InventoryCsvReport();
            case HTML -> new InventoryHtmlReport();
        };
    };
}
~~~

This factory encodes the Cartesian product between report type and format. Adding either a report type or a format requires updating the combinatorial branches. Refactoring to Bridge splits the two dimensions into two hierarchies and replaces the combinatorial factory with single-responsibility factories.

## Defining the Target Structure Before Editing Call Sites

After refactoring, the desired structure is:

| Component | Responsibility After Refactoring |
|---|---|
| **Report** | Abstraction holding **Exporter** via composition and orchestrating the export flow. |
| **SalesReport**, **InventoryReport** | Refined abstractions creating data according to business rules. |
| **Exporter** | Implementor defining the rendering contract. |
| **CsvExporter**, **HtmlExporter** | Concrete implementors formatting data. |
| **ExporterFactory** | Selects and creates a backend from configuration. |
| **ReportFactory** | Creates a report type and accepts the chosen backend. |
| Composition root | Reads configuration, invokes factories, and wires the objects. |

Dependency diagram after refactoring:

~~~mermaid
classDiagram
    class Report {
        -Exporter exporter
        +export() String
        #collectData() ReportData
    }
    class SalesReport
    class InventoryReport
    class Exporter {
        <<interface>>
        +export(data) String
    }
    class CsvExporter
    class HtmlExporter
    class ExporterFactory
    class ReportFactory
    Report <|-- SalesReport
    Report <|-- InventoryReport
    Report o--> Exporter : composition
    Exporter <|.. CsvExporter
    Exporter <|.. HtmlExporter
    ExporterFactory ..> Exporter : creates
    ReportFactory ..> Report : creates
~~~

Factories know concrete implementors because they are responsible for creating backends. The Abstraction knows only **Exporter**. The composition root is where both sides are connected.

## Step 1: Extract the Intermediate Data Model

Before changing constructors, separate report data from output formatting. The intermediate model holds only the content to export:

~~~java
import java.util.List;
import java.util.Objects;

record ReportData(
        String title,
        List<String> columns,
        List<List<String>> rows) {

    ReportData {
        title = Objects.requireNonNull(title);
        columns = List.copyOf(Objects.requireNonNull(columns));
        rows = Objects.requireNonNull(rows).stream()
                .map(List::copyOf)
                .toList();
    }
}
~~~

**ReportData** knows nothing about CSV or HTML. Business classes only need to produce **ReportData**; the backend is responsible for turning it into output. Using immutable copies prevents an exporter from accidentally mutating data shared by the report.

## Step 2: Create the Implementor Contract and Move Formatting Logic Out

Define the interface:

~~~java
interface Exporter {
    String export(ReportData data);
}
~~~

Then move CSV and HTML logic out to concrete implementors. CSV example:

~~~java
import java.util.List;

final class CsvExporter implements Exporter {
    @Override
    public String export(ReportData data) {
        StringBuilder out = new StringBuilder();
        out.append(escape(data.title())).append('\n');
        out.append(String.join(",", data.columns().stream()
                .map(CsvExporter::escape)
                .toList())).append('\n');

        for (List<String> row : data.rows()) {
            out.append(String.join(",", row.stream()
                    .map(CsvExporter::escape)
                    .toList())).append('\n');
        }
        return out.toString();
    }

    private static String escape(String value) {
        String escaped = value.replace("\"", "\"\"");
        if (escaped.contains(",") || escaped.contains("\"")
                || escaped.contains("\n") || escaped.contains("\r")) {
            return "\"" + escaped + "\"";
        }
        return escaped;
    }
}
~~~

And HTML:

~~~java
import java.util.List;

final class HtmlExporter implements Exporter {
    @Override
    public String export(ReportData data) {
        StringBuilder out = new StringBuilder("<h1>");
        out.append(escape(data.title())).append("</h1><table><thead><tr>");
        for (String column : data.columns()) {
            out.append("<th>").append(escape(column)).append("</th>");
        }
        out.append("</tr></thead><tbody>");
        for (List<String> row : data.rows()) {
            out.append("<tr>");
            for (String value : row) {
                out.append("<td>").append(escape(value)).append("</td>");
            }
            out.append("</tr>");
        }
        return out.append("</tbody></table>").toString();
    }

    private static String escape(String value) {
        return value.replace("&", "&amp;")
                .replace("<", "&lt;")
                .replace(">", "&gt;")
                .replace("\"", "&quot;")
                .replace("'", "&#39;");
    }
}
~~~

Concrete implementors do not query report data and do not check report types. They operate only on the shared data model. In a real application, verify CSV formatting against your usage conventions and use an appropriate library if HTML or other formats have complex structure.

## Step 3: Change the Abstraction Constructor to Accept the Interface

This is the core wiring change. The legacy constructor accepted format configuration:

~~~java
SalesReport(ExportFormat format) {
    this.format = format;
}
~~~

The new constructor accepts an **Exporter**. The field is kept **private final**, because each report instance uses the backend selected at wiring time:

~~~java
import java.util.Objects;

abstract class Report {
    private final Exporter exporter;

    protected Report(Exporter exporter) {
        this.exporter = Objects.requireNonNull(exporter);
    }

    protected abstract ReportData collectData();

    public final String export() {
        return exporter.export(collectData());
    }
}
~~~

The constructor no longer knows **ExportFormat** and does not instantiate **CsvExporter** or **HtmlExporter** itself. It merely ensures the dependency is provided and retains it via composition.

Refined abstractions pass the dependency up to the base constructor and are responsible solely for building data:

~~~java
import java.util.List;

final class SalesReport extends Report {
    SalesReport(Exporter exporter) {
        super(exporter);
    }

    @Override
    protected ReportData collectData() {
        return new ReportData(
                "Sales report",
                List.of("Month", "Revenue"),
                List.of(
                        List.of("01/2026", "120000000"),
                        List.of("02/2026", "135000000")));
    }
}

final class InventoryReport extends Report {
    InventoryReport(Exporter exporter) {
        super(exporter);
    }

    @Override
    protected ReportData collectData() {
        return new ReportData(
                "Inventory report",
                List.of("SKU", "Quantity"),
                List.of(
                        List.of("SP-01", "35"),
                        List.of("SP-02", "18")));
    }
}
~~~

If a shared rule is needed during export, put it inside **Report.export()**. Do not recreate **Exporter** inside each subclass, because then each refined abstraction would decide the backend again and Bridge would lose independent substitutability.

## Step 4: Separate the Backend Factory from the Report Factory

The backend-selection factory handles formatting only. The enum can reside in **ExportFormat.java**:

~~~java
enum ExportFormat {
    CSV, HTML
}
~~~

The factory receives a configuration string, normalizes casing, validates the value, and returns the **Exporter** interface:

~~~java
import java.util.Locale;

final class ExporterFactory {
    private ExporterFactory() {
    }

    static Exporter create(String configuredFormat) {
        if (configuredFormat == null || configuredFormat.isBlank()) {
            throw new IllegalArgumentException(
                    "Export format must be CSV or HTML.");
        }

        final ExportFormat format;
        try {
            format = ExportFormat.valueOf(
                    configuredFormat.trim().toUpperCase(Locale.ROOT));
        } catch (IllegalArgumentException ex) {
            throw new IllegalArgumentException(
                    "Unsupported export format: " + configuredFormat, ex);
        }

        return switch (format) {
            case CSV -> new CsvExporter();
            case HTML -> new HtmlExporter();
        };
    }
}
~~~

The report factory handles only the business type and receives the chosen **Exporter**:

~~~java
import java.util.Objects;

enum ReportKind {
    SALES, INVENTORY
}

final class ReportFactory {
    private ReportFactory() {
    }

    static Report create(ReportKind kind, Exporter exporter) {
        Objects.requireNonNull(kind);
        Objects.requireNonNull(exporter);

        return switch (kind) {
            case SALES -> new SalesReport(exporter);
            case INVENTORY -> new InventoryReport(exporter);
        };
    }
}
~~~

The two factories have distinct responsibilities:

- **ExporterFactory** turns a format configuration into a concrete implementor.
- **ReportFactory** turns a report kind into a refined abstraction and injects the provided implementor.

**ReportFactory** no longer needs to know how many formats exist. **ExporterFactory** does not need to know how many report types exist. Adding a new report type updates only the report factory; adding a new format updates only the backend factory and its corresponding implementor.

## Step 5: Move Call Sites to the Composition Root

The legacy call site might instantiate a report with a format:

~~~java
Report report = ReportFactory.create(
        ReportKind.SALES,
        ExportFormat.CSV);
System.out.println(report.export());
~~~

The new call site selects the backend once, then passes the same interface into the abstractions that need it:

~~~java
import java.util.List;

public class ReportApplication {
    public static void main(String[] args) {
        String configuredFormat =
                System.getProperty("report.format", "CSV");

        Exporter exporter = ExporterFactory.create(configuredFormat);

        List<Report> reports = List.of(
                ReportFactory.create(ReportKind.SALES, exporter),
                ReportFactory.create(ReportKind.INVENTORY, exporter));

        for (Report report : reports) {
            System.out.println(report.export());
        }
    }
}
~~~

The composition root is the only place in this example that knows about configuration and concrete factories. The rest of the application can receive **Report** via constructor or service API and call **export()** without knowing which format is in use.

If one report needs a different format from the others, call **ExporterFactory.create(...)** separately for each configuration and pass the respective backend. If all reports in a request should share the same format, create one exporter and share it as shown. Whether sharing is appropriate depends on whether the concrete implementor is stateful; if an exporter holds per-export buffers or state, create separate instances or design explicit thread-safety.

## Step 6: Tracing Instantiation and Invocation After Refactoring

~~~mermaid
sequenceDiagram
    participant C as Client / Composition Root
    participant EF as ExporterFactory
    participant RF as ReportFactory
    participant R as Report
    participant E as Exporter
    C->>EF: create("CSV")
    EF-->>C: CsvExporter via Exporter
    C->>RF: create(SALES, exporter)
    RF-->>C: SalesReport via Report
    C->>R: export()
    R->>R: collectData()
    R->>E: export(reportData)
    Note over E: Runtime class is CsvExporter
    E-->>R: CSV string
    R-->>C: result
~~~

Factories run only during wiring. When the client calls **export()**, **Report** uses the injected dependency. Dynamic dispatch selects **CsvExporter.export(...)** or **HtmlExporter.export(...)** based on the runtime object.

## Migrating Existing Factories and Call Sites in Batches

In a real project, you do not have to replace every call site in a single commit. You can break the refactoring into small steps, keeping the application compilable at every step:

1. **Capture legacy behavior.** Add characterization tests for current CSV/HTML output, including titles, columns, row order, escaping, and configuration errors.
2. **Extract ReportData.** Have business classes return intermediate data while temporarily keeping the legacy export path if needed to narrow change scope.
3. **Create Exporter.** Move formatting logic into CsvExporter and HtmlExporter; verify new output matches characterization tests.
4. **Update constructors.** Replace the ExportFormat parameter with Exporter; update subclasses to call super(exporter).
5. **Split factories.** Create ExporterFactory and update ReportFactory to accept the dependency. Remove format switches from report classes.
6. **Migrate call sites.** Find every place instantiating SalesReport, InventoryReport, and calling ReportFactory.create; move backend selection to the composition root.
7. **Remove legacy paths.** Once no callers use the legacy constructors or factories, remove legacy overloads, per-format combined classes, and unused enums/branches.
8. **Run regression tests.** Verify every report type against every supported backend and test invalid configuration.

If API compatibility must be kept for external modules during transition, you can mark legacy constructors or factories deprecated and forward through a temporary adapter at the system boundary. Set a clear removal deadline. Do not keep a convenience constructor inside the abstraction that directly calls **new CsvExporter()**, as that reintroduces concrete coupling right inside the base class.

## Finding and Classifying Call Sites Before Editing

Search for instantiation and format-selection sites in the repository:

~~~bash
rg -n "SalesReport|InventoryReport|ReportFactory|ExportFormat|CsvWriter|HtmlWriter" src
~~~

Classify the matches:

| Pattern Found | How to Migrate |
|---|---|
| **new SalesReport(ExportFormat.CSV)** | Create **Exporter** at the composition root and pass it to the constructor. |
| **new InventoryReport(ExportFormat.HTML)** | Obtain **HtmlExporter** via **ExporterFactory** and inject it. |
| **ReportFactory.create(kind, format)** | Switch to selecting the exporter separately, then call **ReportFactory.create(kind, exporter)**. |
| **new CsvWriter()** inside a business class | Move logic to **CsvExporter**; the business class produces **ReportData** only. |
| **switch (format)** across multiple services | Consolidate mapping into **ExporterFactory** or dependency injection configuration. |

After making edits, search for those patterns again. References to concrete exporters should be concentrated in factories and the composition root; report classes should depend only on **Exporter**.

## Testing Constructors, Factories, and Wiring

Constructor tests confirm the abstraction rejects null dependencies:

~~~java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class ReportConstructionTest {
    @Test
    void constructorRejectsNullExporter() {
        assertThrows(
                NullPointerException.class,
                () -> new SalesReport(null));
    }
}
~~~

Factory tests confirm configuration maps properly and errors are reported early:

~~~java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class ExporterFactoryTest {
    @Test
    void createsBackendFromConfig() {
        assertInstanceOf(CsvExporter.class, ExporterFactory.create("csv"));
        assertInstanceOf(HtmlExporter.class, ExporterFactory.create(" HTML "));
    }

    @Test
    void rejectsUnsupportedFormat() {
        assertThrows(
                IllegalArgumentException.class,
                () -> ExporterFactory.create("JSON"));
    }
}
~~~

Wiring tests can use a fake to verify the report sends the right data to the implementor:

~~~java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

final class RecordingExporter implements Exporter {
    ReportData received;

    @Override
    public String export(ReportData data) {
        received = data;
        return "recorded";
    }
}

class ReportWiringTest {
    @Test
    void reportForwardsBusinessDataToExporter() {
        RecordingExporter exporter = new RecordingExporter();
        Report report = new SalesReport(exporter);

        assertEquals("recorded", report.export());
        assertNotNull(exporter.received);
        assertEquals("Sales report", exporter.received.title());
    }
}
~~~

In addition to these small tests, keep characterization tests to compare pre- and post-refactoring output. Type-safe wiring can still produce wrong output if data, escaping, or row ordering was altered.

## Common Pitfalls When Migrating Constructors and Factories

| Pitfall | Consequence | Fix |
|---|---|---|
| Changing the constructor while keeping **new CsvExporter()** in the base class | Abstraction remains locked to one backend. | Accept **Exporter** from outside and store it in a **final** field. |
| Adding the interface without migrating call sites | Clients still create and choose concrete classes in scattered places. | Move backend selection to the composition root or container. |
| Report factory still contains nested switches by format | Combinatorial coupling remains encoded in one factory. | Separate **ExporterFactory** from **ReportFactory**. |
| Keeping legacy overloads indefinitely | Two wiring mechanisms coexist and callers keep using the old path. | Deprecate during transition and remove once migration finishes. |
| Creating a new exporter on every export() call | Repeated object creation and configuration overhead; hard to manage state. | Create backends at the composition root or factory per defined lifecycle. |
| Sharing a stateful exporter without verifying thread safety | Concurrent exports can interfere with one another. | Use separate instances or guarantee a thread-safe implementation. |
| Failing to re-check concrete references after refactoring | Legacy coupling can linger in services or controllers. | Search the entire repository and audit remaining call sites. |

## Refactoring Completion Checklist

Before wrapping up, confirm:

1. The abstraction constructor accepts the implementor interface and checks for null dependencies.
2. Refined abstractions build business data only and do not instantiate backends.
3. Concrete implementors do not depend on concrete report classes.
4. The backend-selection factory is separate from the abstraction-creation factory.
5. The composition root reads configuration and wires objects together.
6. Business call sites use the shared abstraction API without backend-specific branches.
7. Legacy constructors, factories, or combined classes have been removed once no callers remain.
8. Characterization, contract, and wiring tests verify pre- and post-refactoring behavior.

Refactoring is complete only when instantiation and usage paths also respect the Bridge boundary. Constructors accept abstraction dependencies via interfaces, factories create the appropriate concrete implementor, and the composition root wires both dimensions together. Once in place, you can add backends or report types without modifying all existing call sites.

The examples use **record**, **switch expressions**, and **Stream.toList()**, so JDK 17 or later is required. You can place the types in the same package in separate files such as **ReportData.java**, **ExportFormat.java**, **ReportKind.java**, **Exporter.java**, **CsvExporter.java**, **HtmlExporter.java**, **Report.java**, **SalesReport.java**, **InventoryReport.java**, **ExporterFactory.java**, **ReportFactory.java**, and **ReportApplication.java**. Imports in each code block belong to that respective file; when combining blocks into a single file, gather imports at the top and declare each import only once. Place JUnit test classes in a separate test source root.
