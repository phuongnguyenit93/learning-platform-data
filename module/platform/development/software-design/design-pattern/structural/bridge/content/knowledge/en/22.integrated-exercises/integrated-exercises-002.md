# Exercise on Drawing Class Diagrams, Contracts, and Combination Matrices Before Writing Code

A good Bridge design starts by identifying dimensions of change, not by creating interfaces on intuition. Before writing Java, describe the problem, name the two axes of variation, draw the relationship between abstraction and implementor, define the contract both sides understand, and list the combinations to support.

This lesson is an integrated practice exercise for the **SOFTWARE_DESIGN_DESIGN_PATTERN_STRUCTURAL_BRIDGE** module. We will design a reporting system with multiple content types and multiple output formats. The first part asks learners to complete the design artifacts; the second part presents a sample solution for comparison. The goal is to prove that new report types or formats can be added without creating a class per pair.

## Problem context

An internal application needs to export sales reports and inventory reports. Users can choose CSV, JSON, or HTML formats. Each report has its own data retrieval rules. Each format has its own rendering rules. Any report type must be usable with any supported format.

Functional requirements:

1. Support at least two report types: sales and inventory.
2. Support at least three formats: CSV, JSON, and HTML.
3. Each report type produces data according to its own business semantics.
4. Each format renders the same data model according to its own rules.
5. Clients can call a common API to export any report.
6. Do not create separate classes for each report/format combination.
7. When adding a format, existing business data generation code must not be modified.
8. When adding a report type, existing renderers must not be modified if the data contract still satisfies them.

Non-functional requirements and assumptions:

- The renderer's input data is a structured intermediate model.
- The example uses strings for cell values to focus on Bridge; a real application may use dedicated numeric, date, and currency types.
- One export call produces one complete result. The exercise does not yet require streaming or file writing.
- Renderers do not query the database themselves.
- Refined abstractions do not choose the format themselves.

## Step 1: identify the two dimensions of variation

Write answers to two questions before naming classes:

**What does the first dimension vary?**

The report type varies business data and rules. A sales report has month and revenue; an inventory report has item code and quantity. This is the abstraction dimension.

**What does the second dimension vary?**

The format varies how the same data is represented. CSV uses rows and delimiters; JSON uses objects and arrays; HTML uses tables and markup. This is the implementor dimension.

| Dimension | Design question | Initial variants |
|---|---|---|
| Abstraction | Which type of business content does the user want to export? | Sales report, inventory report |
| Implementor | In which format is that content represented? | CSV, JSON, HTML |

If these two dimensions can be extended independently, Bridge is a suitable candidate. The current number of combinations is 2 × 3 = 6. If inheritance were used for each pair, we might have to create six combined classes up front and keep growing the class count as variants are added.

## Step 2: identify roles and class names

Before drawing diagrams, assign the right roles:

| Pattern role | Name in exercise | Responsibility |
|---|---|---|
| Abstraction | **Report** | Holds a **ReportRenderer** reference and orchestrates the export operation. |
| Refined Abstraction | **SalesReport** | Builds sales report data. |
| Refined Abstraction | **InventoryReport** | Builds inventory report data. |
| Implementor | **ReportRenderer** | Defines the contract for rendering report data. |
| Concrete Implementor | **CsvRenderer** | Produces CSV output. |
| Concrete Implementor | **JsonRenderer** | Produces JSON output. |
| Concrete Implementor | **HtmlRenderer** | Produces HTML output. |
| Common data model | **ReportData** | Transfers business data to the renderer in a stable structure. |

Do not name interfaces **IReport** or **IOutput** just because an interface is needed. Names should describe the capability the abstraction needs, such as **ReportRenderer**. Likewise, refined abstractions should carry business names without embedding the format in the name.

## Step 3: draw the class diagram before writing code

The diagram needs to show two hierarchies and the composition relationship between them:

~~~mermaid
classDiagram
    class Report {
        -ReportRenderer renderer
        +generate() String
        #createData() ReportData
    }
    class SalesReport {
        +createData() ReportData
    }
    class InventoryReport {
        +createData() ReportData
    }
    class ReportRenderer {
        <<interface>>
        +render(data) String
    }
    class CsvRenderer
    class JsonRenderer
    class HtmlRenderer
    class ReportData {
        +type String
        +title String
        +columns List
        +rows List
    }
    Report <|-- SalesReport
    Report <|-- InventoryReport
    Report o--> ReportRenderer : composition
    ReportRenderer <|.. CsvRenderer
    ReportRenderer <|.. JsonRenderer
    ReportRenderer <|.. HtmlRenderer
    SalesReport ..> ReportData : creates
    InventoryReport ..> ReportData : creates
    ReportRenderer ..> ReportData : renders
~~~

Read the diagram along three relationships:

- Vertical inheritance: **SalesReport** and **InventoryReport** are refined abstractions of **Report**.
- Horizontal composition: **Report** holds a **ReportRenderer**. This is the decoupling point between the two dimensions.
- Interface implementation: concrete renderers implement the same contract and are interchangeable.

Each **Report** object is paired with a renderer at assembly time. There is no inheritance relationship between **SalesReport** and **CsvRenderer**; the two classes belong to different dimensions.

## Step 4: write the implementor contract in the domain's language

The contract should accept a common data model instead of receiving **SalesReport** or **InventoryReport** directly. If a renderer accepts concrete business classes, the implementor dimension depends back on the refined abstraction and the two axes are no longer independent.

A minimal contract:

~~~java
interface ReportRenderer {
    String render(ReportData data);
}
~~~

This contract has one operation because all renderers in the exercise take the same kind of data and return a string. If the application needs to write files or send data to a remote service, the return type can be changed to an artifact or receipt, provided errors, resource ownership, and completion semantics are clearly defined.

Intermediate model:

~~~java
import java.util.List;
import java.util.Objects;

record ReportData(
        String type,
        String title,
        List<String> columns,
        List<List<String>> rows) {

    ReportData {
        type = Objects.requireNonNull(type);
        title = Objects.requireNonNull(title);
        columns = List.copyOf(Objects.requireNonNull(columns));
        rows = Objects.requireNonNull(rows).stream()
                .map(List::copyOf)
                .toList();
        for (List<String> row : rows) {
            if (row.size() != columns.size()) {
                throw new IllegalArgumentException(
                        "Each row must have the same number of cells as columns");
            }
        }
    }
}
~~~

This model defines a minimal common structure: report type, title, column list, and data rows. Copying lists prevents callers from mutating the structure after creation. Validating cell counts per row ensures renderers do not have to handle malformed models themselves.

Before accepting the contract, answer:

1. Does the renderer have enough information to produce the format without querying back into the abstraction?
2. Does the data preserve business meaning and column/row ordering?
3. Does the model contain sensitive information that a renderer or recipient must not see?
4. When adding a new report type, do we need to add a specific field to **ReportData**, or only provide values within the current structure?
5. When adding a new renderer, do we need to change the contract, or is the current data already sufficient?

If a format needs specific metadata, consider extending the model deliberately or creating a secondary capability. Avoid adding fields meant only for a single renderer if they make the intermediate model format-dependent.

## Step 5: define the abstraction contract

The abstraction holds the implementor via composition and controls the export flow:

~~~java
import java.util.Objects;

abstract class Report {
    private final ReportRenderer renderer;

    protected Report(ReportRenderer renderer) {
        this.renderer = Objects.requireNonNull(renderer);
    }

    protected abstract ReportData createData();

    public final String generate() {
        return renderer.render(createData());
    }
}
~~~

The contract of **Report** can be expressed by these conditions:

- The constructor requires a valid renderer.
- **createData()** returns data matching the report type.
- **generate()** invokes the injected renderer exactly once per call.
- **generate()** returns the renderer's result or propagates errors per contract.
- Report does not instantiate concrete renderers itself and does not inspect renderer class names.

The two refined abstractions only build business data:

~~~java
import java.util.List;

final class SalesReport extends Report {
    SalesReport(ReportRenderer renderer) {
        super(renderer);
    }

    @Override
    protected ReportData createData() {
        return new ReportData(
                "sales",
                "Sales Report",
                List.of("Month", "Revenue"),
                List.of(
                        List.of("01/2026", "120000000"),
                        List.of("02/2026", "135000000")));
    }
}

final class InventoryReport extends Report {
    InventoryReport(ReportRenderer renderer) {
        super(renderer);
    }

    @Override
    protected ReportData createData() {
        return new ReportData(
                "inventory",
                "Inventory Report",
                List.of("Item Code", "Quantity"),
                List.of(
                        List.of("SP-01", "35"),
                        List.of("SP-02", "18")));
    }
}
~~~

These classes do not know whether the data will be converted into CSV, JSON, or HTML. That is evidence that the abstraction dimension does not depend on concrete implementors.

## Step 6: build the combination matrix before writing renderers

The matrix is a key artifact to prove the two dimensions are genuinely independent. List each refined abstraction as rows and each concrete implementor as columns:

| Report type | CsvRenderer | JsonRenderer | HtmlRenderer |
|---|---|---|---|
| SalesReport | S1 | S2 | S3 |
| InventoryReport | I1 | I2 | I3 |

Each cell must have an answer to three questions:

- Can they be paired at the type and contract level?
- Is the expected output meaningful?
- What needs to be tested to prove that combination works?

Detailed verification matrix:

| Code | Combination | Expected result | Minimum checks |
|---|---|---|---|
| S1 | SalesReport + CsvRenderer | Title, month/revenue columns, and two CSV rows. | Header, row count, value escaping. |
| S2 | SalesReport + JsonRenderer | JSON with type sales, title, columns, and rows. | Valid JSON parsing; fields and data order are correct. |
| S3 | SalesReport + HtmlRenderer | HTML table with sales title. | Contains thead, tbody, and escaped content. |
| I1 | InventoryReport + CsvRenderer | CSV with item code and quantity. | Correct header and two rows. |
| I2 | InventoryReport + JsonRenderer | JSON with type inventory and stock data. | Valid JSON parsing; type field is correct. |
| I3 | InventoryReport + HtmlRenderer | HTML table with item code and quantity columns. | Table structure and escaped content. |

**Matrix completion criterion:** all six cells must be explained before writing code. If a cell is invalid, the business reason or contract limitation must be stated explicitly. Do not leave a cell blank simply because you have not thought of how to test it yet.

## Step 7: determine wiring location and variant selection

The composition root knows the concrete classes and pairs a report with a renderer. Ordinary clients only receive **Report**:

~~~java
import java.util.List;

public class ReportBridgeDemo {
    public static void main(String[] args) {
        List<ReportRenderer> renderers = List.of(
                new CsvRenderer(),
                new JsonRenderer(),
                new HtmlRenderer());

        for (ReportRenderer renderer : renderers) {
            List<Report> reports = List.of(
                    new SalesReport(renderer),
                    new InventoryReport(renderer));

            for (Report report : reports) {
                System.out.println(report.generate());
            }
        }
    }
}
~~~

The loop produces six combinations from two report types and three renderers. Each report uses the same **generate()** API. Dynamic dispatch selects the right refined abstraction when calling **createData()**, and then the renderer interface forwards the data to the concrete implementor.

In a real application, selection may come from configuration, a request, or a factory. Regardless of the mechanism, the decision to pair the two dimensions should be centralized at the composition root or assembly layer; do not place a switch on format inside individual report classes.

## Step 8: implement renderers after the contract stabilizes

The renderers all implement **ReportRenderer**. Skeleton example:

~~~java
final class CsvRenderer implements ReportRenderer {
    @Override
    public String render(ReportData data) {
        // Render title, columns, and rows as CSV.
        throw new UnsupportedOperationException("Implement CSV encoding");
    }
}

final class JsonRenderer implements ReportRenderer {
    @Override
    public String render(ReportData data) {
        // Render type, title, columns, and rows as valid JSON.
        throw new UnsupportedOperationException("Implement JSON encoding");
    }
}

final class HtmlRenderer implements ReportRenderer {
    @Override
    public String render(ReportData data) {
        // Render data as an HTML table; escape cell content.
        throw new UnsupportedOperationException("Implement HTML encoding");
    }
}
~~~

The method bodies above are starting points for the hands-on exercise, not runnable implementations. When completing them:

- CSV must escape delimiters, quotes, and newline characters according to CSV conventions.
- JSON must properly encode quotes, backslashes, and control characters. In real applications, prefer a JSON library.
- HTML must escape text data before placing it into markup; never concatenate untrusted content directly into HTML.
- Every renderer must preserve the exact column and row order from **ReportData**.
- Renderers must not alter business data to fit a format.

## Step 9: test across the matrix, not just individual classes

Testing a renderer in isolation does not prove Bridge is wired properly. Pairs in the matrix and shared contracts must be verified.

A fake renderer that records data sent to it:

~~~java
final class RecordingRenderer implements ReportRenderer {
    private ReportData received;

    @Override
    public String render(ReportData data) {
        received = data;
        return "rendered:" + data.type();
    }

    ReportData received() {
        return received;
    }
}
~~~

Testing abstraction and implementor:

~~~java
import org.junit.jupiter.api.Test;
import java.util.List;
import static org.junit.jupiter.api.Assertions.*;

class ReportBridgeContractTest {
    @Test
    void salesReportSendsCorrectDataToRenderer() {
        RecordingRenderer renderer = new RecordingRenderer();
        Report report = new SalesReport(renderer);

        assertEquals("rendered:sales", report.generate());
        assertNotNull(renderer.received());
        assertEquals("sales", renderer.received().type());
        assertEquals(
                List.of("Month", "Revenue"),
                renderer.received().columns());
    }

    @Test
    void inventoryReportSendsCorrectDataToRenderer() {
        RecordingRenderer renderer = new RecordingRenderer();
        Report report = new InventoryReport(renderer);

        assertEquals("rendered:inventory", report.generate());
        assertEquals("inventory", renderer.received().type());
        assertEquals(
                List.of("Item Code", "Quantity"),
                renderer.received().columns());
    }
}
~~~

To test the full matrix, instantiate each report with each real renderer and verify the output is non-empty and properly formatted. Format tests should parse JSON with a parser, verify HTML structure with an appropriate parser, and verify CSV with a parser instead of just searching for a substring.

The test matrix can reuse the same combination codes:

| Test group | Pairs to run | Key assertions |
|---|---|---|
| Abstraction contract | S1–S3, I1–I3 with fake renderer | Data type and columns are correct. |
| CSV contract | S1, I1 | Header, row count, escaping, and order. |
| JSON contract | S2, I2 | Parses cleanly, type/title/columns/rows are correct. |
| HTML contract | S3, I3 | Table structure, escaping, and content. |
| Wiring | All six pairs at composition root | Each pair uses the right renderer and right report type. |

## Step 10: prove independent extensibility

After the initial six combinations work, test two new changes:

**Add a report type:** create **CustomerReport** extending **Report** and returning **ReportData** with type customer. Do not modify **CsvRenderer**, **JsonRenderer**, or **HtmlRenderer** if the intermediate model is already sufficient.

**Add a format:** create **PdfRenderer** implementing **ReportRenderer**. Do not modify **SalesReport** or **InventoryReport**. Only the composition root or factory needs to register the new choice.

Matrix after extension:

| Report type | CSV | JSON | HTML | PDF |
|---|---|---|---|---|
| SalesReport | S1 | S2 | S3 | S4 |
| InventoryReport | I1 | I2 | I3 | I4 |
| CustomerReport | C1 | C2 | C3 | C4 |

The number of combinations grows from 6 to 12, yet the number of new classes grows by only one refined abstraction and one concrete implementor. There is no need to create 12 combined classes.

## Common design mistakes in this exercise

| Design | Why is it wrong or weak? | How to adjust |
|---|---|---|
| **SalesCsvReport**, **SalesJsonReport**, **InventoryCsvReport** | Encodes the Cartesian product into an inheritance hierarchy; class count grows along two dimensions. | Separate **Report** and **ReportRenderer** via composition. |
| **SalesReport** directly calls **new CsvRenderer()** | Abstraction is locked to one concrete implementor. | Accept the interface via constructor. |
| **CsvRenderer.render(SalesReport)** | Implementor depends on refined abstraction; cannot be reused for other reports. | Accept neutral **ReportData**. |
| A **ReportManager** class with nested switches by type and format | Both dimensions remain coupled inside orchestration logic. | Create two hierarchies and assemble them at the composition root. |
| **ReportData** has fields specific to CSV only | Intermediate model depends on a format. | Keep the model neutral or define intentional extensions. |
| Testing only individual renderers with synthetic data | Does not test the flow from abstraction through implementor. | Run the abstraction/implementor matrix and contract tests. |
| Using the same interface with inconsistent result semantics | Implementors cannot be substituted safely. | Clarify output, error, and data ordering contracts. |

## Distinguishing from Strategy and Adapter in the solution

A renderer may look like Strategy because the client chooses a formatting algorithm. However, in this exercise, the primary goal is separating two dimensions: business report type and output mechanism. There is a refined abstraction hierarchy alongside an implementor family, and the combination matrix shows both dimensions evolving independently. That is the intent of Bridge.

If the application had only one report type and needed to choose among multiple rendering algorithms for the same operation, Strategy might be a simpler model. There is no need to create a second abstraction hierarchy if there is no independent business dimension of variation.

Adapter is only needed when an existing export library or API does not match the **ReportRenderer** contract. In that case, an adapter converts the external library's signature or data model into **ReportRenderer**. **CsvRenderer** is not automatically an Adapter; it is a concrete implementor because it directly implements the contract defined by the Bridge.

## Self-assessment rubric

| Criterion | Met when |
|---|---|
| Variation identification | States both dimensions and explains why they are independent. |
| Class diagram | Shows two hierarchies, composition, and proper dependency direction. |
| Implementor contract | Accepts intermediate model, does not depend on concrete report classes. |
| Data model | Preserves necessary semantics, ordering, and invariants. |
| Combination matrix | Lists all six pairs with expected output/tests for each pair. |
| Wiring | Selects concrete implementors at composition root or factory. |
| Extension | Adds a report type or renderer without modifying the other dimension. |
| Testing | Includes contract tests and output tests for each format. |
| Pattern distinction | Explains when this is Bridge, Strategy, or needs Adapter. |

## Checklist before writing code in a real project

1. Have the problem requirements and assumptions been clearly written down?
2. Have two independent axes of change been identified?
3. Have the roles of abstraction, refined abstraction, implementor, and concrete implementor been named?
4. Does the diagram show composition instead of pairwise combined classes?
5. Does the implementor interface describe the right shared capability and semantics?
6. Is the intermediate data model format-neutral?
7. Does the matrix list all supported combinations?
8. Does every cell in the matrix have an expected result and test approach?
9. Is the composition root responsible for selecting and wiring the variants?
10. Has the impact of adding a new abstraction or implementor been described?

The examples use **record**, **List.of**, and **Stream.toList()**, so JDK 16 or newer is required; JDK 17 is a suitable choice for new projects. Types in the same package can be placed in separate files such as **ReportData.java**, **ReportRenderer.java**, **Report.java**, **SalesReport.java**, **InventoryReport.java**, **CsvRenderer.java**, **JsonRenderer.java**, **HtmlRenderer.java**, and **ReportBridgeDemo.java**. Imports in each code block belong to their respective file; when combining multiple blocks into one file, consolidate imports at the top and declare each once. Place JUnit tests in a separate test source root and add JUnit 5 to the test classpath.

A Bridge design is truly convincing only when the diagram, contract, and matrix together prove that both dimensions can be combined independently. Complete those three artifacts before writing concrete renderers. Once the matrix is thoroughly verified, code is simply the implementation of a design with clear boundaries and correctness criteria.
