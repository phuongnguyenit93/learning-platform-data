# Estimating Class Counts and Coordination Code When Moving to Two Separate Hierarchies

## Learning Objectives

After this lesson, you will be able to:

- Identify two dimensions of variation in a design and count the variants in each dimension.
- Estimate class counts when representing every combination via inheritance versus separating into two hierarchies with Bridge.
- Distinguish classes to write from combinations to configure and test.
- Estimate the coordination code needed to pair abstractions with implementations.
- Recognize when Bridge reduces change cost and when the pattern's overhead outweighs its benefits.

## Start by Counting the Two Dimensions of Variation

Bridge is useful when part of a system has two relatively independent axes of change. For example, a reporting system may vary by report type and export format:

- Report type dimension: sales report, inventory report, audit report.
- Format dimension: PDF, CSV, HTML, Markdown.

Let:

- `M` be the number of concrete variants in the abstraction dimension, such as the number of report types.
- `N` be the number of concrete variants in the implementation dimension, such as the number of exporters.
- `K` be the number of combinations actually permitted by business rules.

If every report type can be used with every format, the number of combinations is:

\[
K = M \times N
\]

If there are constraints—for instance, audit reports may only be exported as PDF or CSV—then `K` is smaller than `M × N`. Determining `K` is important: the number of classes and amount of coordination code required depend on the combinations the system must actually support, not just the variants listed.

## Estimating When Using a Combined Inheritance Hierarchy

A direct design approach is to create one class for each pair of report type and format. With `M` report types and `N` formats, if all pairs are valid, the number of combined classes to create is:

\[
C_{\text{ke-thua}} = M \times N
\]

In the example with 3 report types and 4 formats, we need 12 classes:

| Report Type | PDF | CSV | HTML | Markdown |
|---|---|---|---|---|
| Sales | SalesPdfReport | SalesCsvReport | SalesHtmlReport | SalesMarkdownReport |
| Inventory | InventoryPdfReport | InventoryCsvReport | InventoryHtmlReport | InventoryMarkdownReport |
| Audit | AuditPdfReport | AuditCsvReport | AuditHtmlReport | AuditMarkdownReport |

Each class must express both the business content of the report and how data is exported. Classes in the same row may duplicate report content construction; classes in the same column may duplicate formatting or data-writing code. When adding a new report type, we must consider creating a class for every supported format. When adding a new format, we must consider creating a class for every report type.

If only a subset of pairs is supported, the number of combined classes can drop to `K`. Even so, those classes still bind both dimensions into the same unit of code. Every change in one dimension risks forcing us to edit or create multiple classes in the other dimension.

## Estimating When Splitting into Two Hierarchies with Bridge

Bridge organizes the variants into two separate hierarchies:

- The abstraction hierarchy contains `M` business variants, such as `SalesReport`, `InventoryReport`, and `AuditReport`.
- The implementation hierarchy contains `N` execution variants, such as `PdfExporter`, `CsvExporter`, `HtmlExporter`, and `MarkdownExporter`.

Both hierarchies connect through two shared contracts: a base abstraction and an implementor interface. Thus, counting both contracts as well, the base number of type declarations can be estimated as:

\[
C_{\text{Bridge}} = M + N + 2
\]

Here `M` and `N` are the concrete variant classes; the 2 accounts for the two shared types playing the Abstraction and Implementor roles. When comparing only concrete variant classes, the corresponding count is `M + N`. Depending on the language and implementation approach, the Implementor is typically an interface or abstract class, while the Abstraction is typically an abstract class.

With 3 report types and 4 formats, Bridge requires 3 report classes, 4 exporter classes, one base Abstraction class, and one Implementor interface: 9 type declarations in total. Combinations are formed by composing objects rather than writing an extra class for each pair.

| Scale | Combined Inheritance | Bridge, Including Both Contracts | Variant Classes in Bridge |
|---|---:|---:|---:|
| 3 types × 4 formats | 12 | 9 | 7 |
| 5 types × 6 formats | 30 | 13 | 11 |
| 8 types × 10 formats | 80 | 20 | 18 |

This is an estimate of type declarations belonging to the Bridge structure, not a guarantee about total lines of code. The `BridgeEstimateDemo` class in the example is a demonstration entry point and is excluded from the pattern's structural count. Bridge requires additional contracts, constructors, input validation, and sites to wire objects together. With small variant counts, the extra structure may keep the total number of types from shrinking. Greater value emerges as both dimensions continue to expand independently over the system's lifetime.

## Coordination Code Still Needs to Be Accounted For

Splitting into two hierarchies does not automatically decide which format each report type must use. The application still has to instantiate the right object pairs. This code usually resides in a composition root, factory, dependency injection configuration, or orchestrating class.

For instance, the choices below only require pairing a report class with an exporter:

```java
Report salesAsPdf = new SalesReport(new PdfExporter());
Report salesAsCsv = new SalesReport(new CsvExporter());
Report auditAsHtml = new AuditReport(new HtmlExporter());
```

Those three lines represent three different configurations. There is no need to create `SalesPdfReport`, `SalesCsvReport`, or `AuditHtmlReport`. If the application allows users to select a format, a factory can receive the choice and return the appropriate object. The factory must still contain pairing rules, yet those rules are centralized in one place rather than scattered across many subclasses.

We can model this estimate as:

\[
\text{Bridge Cost} \approx (M + N + 2)\text{ type declarations} + K\text{ pairing configurations}
\]

This is a counting model for planning, not an exact effort formula. One configuration might be a single row in a lookup table or an entry in a config file; another configuration might need complex validation logic. You must evaluate the actual complexity of each pair.

## Java Example: Separating Report Types from Export Formats

The `ReportExporter` contract describes the shared export operation. `Report` holds a reference to this contract and delegates export work after subclasses supply the title and content.

```java
import java.util.Objects;

interface ReportExporter {
    void export(String title, String content);
}

abstract class Report {
    private final ReportExporter exporter;

    protected Report(ReportExporter exporter) {
        this.exporter = Objects.requireNonNull(exporter);
    }

    protected abstract String title();
    protected abstract String content();

    public final void export() {
        exporter.export(title(), content());
    }
}

final class SalesReport extends Report {
    SalesReport(ReportExporter exporter) {
        super(exporter);
    }

    @Override
    protected String title() {
        return "Sales Report";
    }

    @Override
    protected String content() {
        return "Revenue this period: 125000";
    }
}

final class InventoryReport extends Report {
    InventoryReport(ReportExporter exporter) {
        super(exporter);
    }

    @Override
    protected String title() {
        return "Inventory Report";
    }

    @Override
    protected String content() {
        return "Items in stock: 420";
    }
}

final class AuditReport extends Report {
    AuditReport(ReportExporter exporter) {
        super(exporter);
    }

    @Override
    protected String title() {
        return "Audit Report";
    }

    @Override
    protected String content() {
        return "Reconciliation result: passed";
    }
}

final class PdfExporter implements ReportExporter {
    @Override
    public void export(String title, String content) {
        System.out.println("PDF | " + title + " | " + content);
    }
}

final class CsvExporter implements ReportExporter {
    @Override
    public void export(String title, String content) {
        System.out.println("CSV | " + title + "," + content);
    }
}

final class HtmlExporter implements ReportExporter {
    @Override
    public void export(String title, String content) {
        System.out.println("<h1>" + title + "</h1><p>" + content + "</p>");
    }
}

final class MarkdownExporter implements ReportExporter {
    @Override
    public void export(String title, String content) {
        System.out.println("# " + title + "\n\n" + content);
    }
}

public class BridgeEstimateDemo {
    public static void main(String[] args) {
        Report first = new SalesReport(new PdfExporter());
        Report second = new SalesReport(new CsvExporter());
        Report third = new AuditReport(new HtmlExporter());

        first.export();
        second.export();
        third.export();
    }
}
```

In this example:

- `Report` is the Abstraction, holding `ReportExporter` via composition.
- `SalesReport`, `InventoryReport`, and `AuditReport` are three Refined Abstractions.
- `ReportExporter` is the Implementor.
- The four exporter classes are Concrete Implementors.
- `main` is where the variants are coordinated. It decides which pairs are created and can be replaced by a factory or dependency injection as the application grows.

To add a new format such as JSON, we create a `JsonExporter` implementing `ReportExporter`. Existing report classes do not have to change if the contract is already sufficient for the new format. To add a new report type, we create a subclass of `Report` and can pair it with compatible exporters.

## Building a Coordination Table Before Refactoring

Do not assume every pair is valid by default. Build a compatibility matrix before deciding the number of configurations and how to organize the factory.

For example, suppose sales and inventory reports support all four formats, whereas audit reports only support PDF and CSV:

| Report Type | PDF | CSV | HTML | Markdown |
|---|---|---|---|---|
| Sales | Yes | Yes | Yes | Yes |
| Inventory | Yes | Yes | Yes | Yes |
| Audit | Yes | Yes | No | No |

Here `M = 3`, `N = 4`, yet `K = 10`, not 12. With combined inheritance, we might need 10 pair classes. With Bridge, there are still 3 report classes and 4 exporter classes; the factory or configuration simply permits the 10 approved pairs. There is no need to create two combined classes for the disallowed pairs.

This matrix also helps reveal whether the Implementor contract is appropriate. If one report type demands an operation that other exporters cannot perform, revisit the abstraction boundary, split the contract, or explicitly model compatibility constraints. Do not force every class into an overly broad interface and then check concrete types with scattered `if` branches.

## Estimating Testing and Change Costs

Bridge reduces the number of combined classes, yet it does not make combinations disappear at the behavioral level. If all `M × N` pairs are supported and each pair can fail in its own way, those pairs still need integration-level testing. If only `K` pairs are valid, integration test scope should align with `K`.

A sensible testing plan typically has three layers:

1. **Test each abstraction variant.** Verify the content and business rules of each report type.
2. **Test each implementor.** Verify each exporter properly handles input data, encoding, and output formatting.
3. **Test compatible pairs.** Verify that pairing a report with an exporter produces the right result, and check that disallowed pairs are rejected at the coordination layer.

When adding a new exporter, test that exporter and the report pairs permitted to use it. When adding a new report type, test the report class and compatible exporters. Test scope depends on the compatibility matrix, not solely on how many classes were eliminated.

When estimating refactoring effort, also account for these questions:

- Who is responsible for creating and managing the lifecycle of implementor objects?
- Which pairs are permitted, and do those rules live in a factory, configuration, or the business layer?
- Must the implementation be swapped at runtime? If so, how is current state preserved or transferred?
- Is the implementor contract stable and small enough for variants to implement cleanly?
- Which legacy classes currently mix business logic with formatting code and must be split apart?

If swapping implementations only happens at instantiation time, passing the dependency via constructor is usually simple and easy to test. If swapping occurs at runtime, clearly specify state consistency and behavior during the transition; merely swapping a reference does not guarantee that state from the old object is transferred to the new one.

## Estimation Workflow Before Choosing Bridge

You can use the following sequence to make an informed decision:

1. List the two dimensions of change and count concrete variants `M`, `N`.
2. Build a compatibility matrix and count valid pairs `K`.
3. Estimate the current or projected number of combined classes: `K`, up to `M × N`.
4. Estimate the number of Bridge types: `M + N + 2`, then separately count the required pairing configurations and factories.
5. Compare duplicated code, the number of touchpoints when adding a variant, and integration test scope.
6. Refactor only when the benefit of separating the two dimensions outweighs the cost of extra contracts and coordination code.

Do not choose Bridge merely because arithmetic shows fewer classes. If one dimension has only a single variant and little chance of changing, or if both dimensions always evolve together, a simpler design may be easier to understand and maintain. Bridge fits best when two dimensions genuinely have independent reasons to exist and are expected to be extended separately.

## Key Takeaways

With `M` abstraction variants and `N` implementation variants, combined inheritance may require up to `M × N` classes if every pair is supported. Bridge splits them into roughly `M + N` variant classes plus two shared contracts; coordination code still has to represent the `K` permitted pairs. This pattern reduces class duplication and isolates change, yet it does not eliminate the need for configuration, testing, or managing compatibility between object pairs.
