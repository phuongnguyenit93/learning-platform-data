# Replacing Inheritance with Composition Step by Step Under Tests

Inheritance lets subclasses reuse parent behavior and override extension points. This works well when a subclass is genuinely a kind of the parent class and can substitute for it while upholding behavioral commitments. Yet in many systems, inheritance is used primarily to reuse part of an algorithm or swap a few implementation steps. When that happens, subclasses become bound to parent state, protected methods, call ordering, and internal assumptions.

**Composition** enables an object to use another object's behavior through an explicit contract. Instead of inheriting to override part of an algorithm, the orchestrating component receives a collaborator such as a `Formatter`, `Policy`, or `Strategy` and delegates the varying part to it.

Replacing inheritance with composition should be done step by step under tests. First capture existing behavior, then extract the varying part into a small contract, wire in the new implementation, and migrate callers one by one. Boundary tests verify that outcomes before and after refactoring remain equivalent.

## 1. When Does Inheritance Create Hard-to-Change Dependencies?

Consider a parent class implementing a shared report export workflow:

~~~java
abstract class AbstractReportExportService {
    private final ReportStorage storage;

    protected AbstractReportExportService(ReportStorage storage) {
        this.storage = storage;
    }

    public final void export(Report report) {
        String content = format(report);
        storage.save(report.id(), fileExtension(), content);
    }

    protected abstract String format(Report report);
    protected abstract String fileExtension();
}
~~~

Two subclasses define different formatting approaches:

~~~java
final class CsvReportExportService
        extends AbstractReportExportService {

    CsvReportExportService(ReportStorage storage) {
        super(storage);
    }

    @Override
    protected String fileExtension() {
        return ".csv";
    }

    @Override
    protected String format(Report report) {
        StringBuilder result = new StringBuilder("label,value\n");

        for (ReportRow row : report.rows()) {
            result.append(csvCell(row.label()))
                    .append(',')
                    .append(csvCell(row.value()))
                    .append('\n');
        }

        return result.toString();
    }

    private String csvCell(String value) {
        return "\"" + value.replace("\"", "\"\"") + "\"";
    }
}
~~~

~~~java
final class MarkdownReportExportService
        extends AbstractReportExportService {

    MarkdownReportExportService(ReportStorage storage) {
        super(storage);
    }

    @Override
    protected String fileExtension() {
        return ".md";
    }

    @Override
    protected String format(Report report) {
        StringBuilder result =
                new StringBuilder("# " + report.title() + "\n\n");

        for (ReportRow row : report.rows()) {
            result.append("- **")
                    .append(row.label())
                    .append(":** ")
                    .append(row.value())
                    .append('\n');
        }

        return result.toString();
    }
}
~~~

This approach can work fine when the overall algorithm is stable and subclasses only supply cleanly designed extension points. Yet it also introduces constraints:

- Subclasses must inherit the parent class's constructor and lifecycle.
- The parent class dictates the call order of `format`, `fileExtension`, and `storage.save`.
- If the parent class adds a new hook or changes how hooks are invoked, every subclass may need adjustment.
- It is hard to reuse the formatter independently without pulling along the entire service class.
- A change in the parent class can simultaneously alter behavior across all subclasses.

This is a form of *base-class coupling*. Subclasses depend not only on the public contract, but potentially also on protected details and execution-order assumptions of the parent class.

## 2. Not Every Inheritance Relationship Needs Replacement

Before refactoring, determine why the inheritance relationship exists.

Inheritance can be appropriate when:

- The subclass is genuinely a specialized form of the parent class in the domain model.
- The subclass can substitute for the parent everywhere without breaking behavioral commitments.
- The parent class has a stable contract and cleanly designed extension points.
- Shared behavior truly belongs to the type relationship rather than serving merely as a code-reuse utility.

Composition is usually a better fit when:

- The primary goal of inheritance is reusing an algorithm or a few methods.
- Variants can change independently of the orchestrating class.
- One class needs to coordinate multiple capabilities without creating a multi-level inheritance hierarchy.
- Subclasses must know protected state or call `super` in a confusing sequence.
- Implementations need to be swapped at runtime or in tests.

| Criterion | Inheritance | Composition |
|---|---|---|
| Relationship | Subclass is a kind of parent class | Object uses a collaborator |
| Reuse | Via inherited behavior and state | Via delegation to another component |
| Changing variants | Usually create a subclass or override | Swap the provided implementation |
| Dependencies | On parent contract and assumptions | On collaborator contract |
| Testing | May need to test both parent and child classes | Can test collaborator and orchestrator separately |

Do not replace an inheritance tree simply because it has multiple classes. If the type relationship is accurate and substitutability holds, keeping inheritance can make the model easier to understand. The goal of refactoring is to reduce unnecessary coupling and clarify responsibilities, not to eliminate inheritance at all costs.

## 3. Step One: Capture Current Behavior with Tests

Before changing structure, test the behavior consumers actually observe. For the report export example, things to safeguard include:

- Formatted content of CSV and Markdown.
- File extension saved.
- Report identifier passed to storage.
- Empty report case.
- Special character escaping rules in CSV.
- Storage errors propagated or translated under the current contract.

For example, a characterization test for CSV can verify content and storage side effects:

~~~java
@Test
void csvExporterStoresExpectedContent() {
    InMemoryReportStorage storage =
            new InMemoryReportStorage();

    AbstractReportExportService exporter =
            new CsvReportExportService(storage);

    Report report = sampleReport();

    exporter.export(report);

    assertEquals(report.id(), storage.lastSaved().reportId());
    assertEquals(".csv", storage.lastSaved().extension());
    assertEquals(
            "label,value\n\"name\",\"Keyboard\"\n\"price\",\"49.00\"\n",
            storage.lastSaved().content());
}
~~~

A similar test for Markdown should verify the heading, data lines, and `.md` extension. Additional tests can cover data containing commas, quotes, newlines, and reports with zero rows.

This is a **characterization test**: a test that records existing behavior as a baseline when changing structure. It does not assert that the current design is good; it records what clients currently receive.

Prefer testing public behavior such as outputs, persisted data, and observable errors. Avoid directly asserting call ordering of protected methods if that ordering is not a contract commitment.

## 4. Step Two: Find the Varying Part and Create a Small Contract

In this example, the report saving workflow is the shared part, while turning a report into content and a file extension is the varying part. We can extract the varying part into a separate abstraction:

~~~java
interface ReportFormatter {
    String fileExtension();
    String format(Report report);
}
~~~

This contract describes exactly what the export service needs: content and file extension. It does not depend on `AbstractReportExportService`, `ReportStorage`, or any framework.

Next, move logic from subclasses into standalone implementations:

~~~java
final class CsvReportFormatter implements ReportFormatter {
    @Override
    public String fileExtension() {
        return ".csv";
    }

    @Override
    public String format(Report report) {
        StringBuilder result = new StringBuilder("label,value\n");

        for (ReportRow row : report.rows()) {
            result.append(csvCell(row.label()))
                    .append(',')
                    .append(csvCell(row.value()))
                    .append('\n');
        }

        return result.toString();
    }

    private String csvCell(String value) {
        return "\"" + value.replace("\"", "\"\"") + "\"";
    }
}
~~~

~~~java
final class MarkdownReportFormatter implements ReportFormatter {
    @Override
    public String fileExtension() {
        return ".md";
    }

    @Override
    public String format(Report report) {
        StringBuilder result =
                new StringBuilder("# " + report.title() + "\n\n");

        for (ReportRow row : report.rows()) {
            result.append("- **")
                    .append(row.label())
                    .append(":** ")
                    .append(row.value())
                    .append('\n');
        }

        return result.toString();
    }
}
~~~

Formatters are no longer subclasses of the report export service. They are solely responsible for converting report data into content in a given format.

Keep the contract small and shaped by the consumer's needs. Do not add storage management, application config, or report state methods into `ReportFormatter` if formatters do not need them.

## 5. Step Three: Move the Orchestrator to Composition

Create a report export service that receives a formatter and storage through its constructor:

~~~java
final class ReportExportService {
    private final ReportFormatter formatter;
    private final ReportStorage storage;

    ReportExportService(
            ReportFormatter formatter,
            ReportStorage storage) {
        this.formatter = formatter;
        this.storage = storage;
    }

    void export(Report report) {
        String content = formatter.format(report);

        storage.save(
                report.id(),
                formatter.fileExtension(),
                content);
    }
}
~~~

This service orchestrates the workflow: accept the report, ask the formatter to produce content, then save the result. It does not need to know how CSV escapes quotes or how Markdown builds headings.

New collaboration graph:

~~~mermaid
flowchart LR
    CALLER[Report Controller / Use Case] --> SERVICE[ReportExportService]
    SERVICE --> FORMATTER[ReportFormatter]
    SERVICE --> STORAGE[ReportStorage]
    FORMATTER -. implemented by .-> CSV[CsvReportFormatter]
    FORMATTER -. implemented by .-> MD[MarkdownReportFormatter]
~~~

Inheritance between the service and formatting classes is replaced by a usage relationship via `ReportFormatter`. The service can accept another formatter without creating a new subclass.

This also creates clear test boundaries: formatters are tested as standalone components; the export service is tested with a fake formatter and fake storage; the storage adapter is tested at the appropriate integration level.

## 6. Step Four: Re-Test Behavior Through the New Contract

Once composition is in place, rerun the characterization tests written before refactoring while keeping business expectations identical.

Example:

~~~java
@Test
void composedCsvExporterKeepsExistingOutput() {
    InMemoryReportStorage storage =
            new InMemoryReportStorage();

    ReportExportService exporter =
            new ReportExportService(
                    new CsvReportFormatter(),
                    storage);

    Report report = sampleReport();

    exporter.export(report);

    assertEquals(report.id(), storage.lastSaved().reportId());
    assertEquals(".csv", storage.lastSaved().extension());
    assertEquals(
            "label,value\n\"name\",\"Keyboard\"\n\"price\",\"49.00\"\n",
            storage.lastSaved().content());
}
~~~

Output expectations remain unchanged compared to the inherited class test. If the new test fails, determine whether the discrepancy is a refactoring bug or an intentionally approved business change.

In addition to integration tests between service and formatter, contract tests can be written for formatters:

- Result is never null.
- File extension has a valid and stable format.
- Input data is represented according to published rules.
- Empty reports are handled consistently.
- Special characters do not break format structure.

You do not need an identical test suite for every implementation when formats have differing rules. Contract tests should verify truly shared commitments, while dedicated tests protect format-specific rules for CSV or Markdown.

## 7. Step Five: Wire Implementations at the Composition Root

Once the service accepts `ReportFormatter`, the wiring point selects the concrete formatter:

~~~java
enum ReportFormat {
    CSV,
    MARKDOWN
}

class ReportConfiguration {
    ReportExportService reportExportService(
            ReportFormat format,
            ReportStorage storage) {

        ReportFormatter formatter = switch (format) {
            case CSV -> new CsvReportFormatter();
            case MARKDOWN -> new MarkdownReportFormatter();
        };

        return new ReportExportService(formatter, storage);
    }
}
~~~

If each endpoint or use case uses a fixed format, separate service instances can be constructed per format. If the format is chosen per request, define a narrow factory or registry with a clear contract.

Importantly, the business class does not instantiate `new CsvReportFormatter()` itself or query a DI container to look up a formatter. Selecting the implementation is a composition decision; the export workflow uses only the abstraction.

## 8. Step Six: Migrate Callers Incrementally

In a live system, not all callers have to be switched in the same change. You can migrate gradually:

1. Keep the legacy inherited classes during the transition phase.
2. Move formatting logic into `CsvReportFormatter` and `MarkdownReportFormatter`.
3. Have the legacy classes delegate to the new formatters to avoid maintaining two copies of the logic.
4. Create `ReportExportService` using composition.
5. Migrate each controller, job, or use case to the new service.
6. Track callers still using the legacy classes.
7. Once no callers remain, remove the old parent class and subclasses.

For example, during the transition, a legacy class can continue fulfilling its current API while delegating formatting:

~~~java
final class CsvReportExportService
        extends AbstractReportExportService {

    private final ReportFormatter formatter =
            new CsvReportFormatter();

    CsvReportExportService(ReportStorage storage) {
        super(storage);
    }

    @Override
    protected String format(Report report) {
        return formatter.format(report);
    }

    @Override
    protected String fileExtension() {
        return formatter.fileExtension();
    }
}
~~~

This transition allows legacy callers to keep working while new callers use composition. Once every site has moved to `ReportExportService`, the old inheritance hierarchy can be deleted in a separate change.

If the legacy classes are part of a public library API used externally, consider source and binary compatibility policies. You can keep a facade or mark them deprecated for a release, provide migration guides, and remove them on a published schedule.

## 9. Testing at Different Boundaries

A safe refactor needs checks at the right behavioral layers:

| Test Type | Goal | Example |
|---|---|---|
| Characterization test | Capture behavior before refactoring | CSV, Markdown content and extensions |
| Unit test for formatter | Verify formatting rules independently | Escaping commas and quotes |
| Unit test for service | Verify orchestration via abstraction | Formatter is called and result is saved |
| Contract test | Protect shared commitments of implementations | Valid output and file extension |
| Integration test | Test real storage adapter | Writing files or saving objects to storage |
| Regression test | Confirm legacy callers work during transition | Legacy API delegates to new formatter |

There is no need to test every internal detail. If a test fails solely because a protected method was renamed while public outcomes remained identical, that test may be tightly coupled to implementation.

Also preserve tests for errors and side effects. For example, if storage fails, the new service's error behavior must match the old contract. If the system previously emitted an event after saving, refactoring must verify the event is still emitted at the right time.

## 10. Handling Complex Refactoring Scenarios

### Subclasses Overriding Many Hooks

If a subclass overrides many protected methods, do not convert everything into one giant interface all at once. Group behaviors sharing the same purpose into one or a few small collaborators. Each abstraction should represent a decision that can vary independently.

### Subclasses Accessing Protected State

If a subclass reads or modifies a protected field of the parent class, determine who owns that data. You can move the state to the component responsible for managing it, expose appropriate public operations, or pass required data as contract parameters.

Avoid generating getters/setters for every field just to make refactoring easier. Preserve encapsulation and expose only behavior collaborators actually need.

### Subclasses Calling `super`

A `super` call often indicates the subclass depends on part of the parent class's algorithm. Identify the shared portion that can become a collaborator or pure function. If the order of `super` calls matters, characterization tests must capture observable effects before making changes.

### Initialization Order and Parent Class Constructors

A parent constructor may invoke overridden methods before subclass state finishes initializing. This is a common inheritance pitfall. When moving to composition, construct collaborators completely first, then pass them into the orchestrator's constructor; avoid invoking overridable behavior inside constructors.

### Behavior That Varies Per Request

If implementations vary by request data, do not hold global mutable state to swap formatters or policies between requests. Use a concurrency-safe factory or resolver, or pass the strategy for the specific execution.

## 11. Common Mistakes

- **Removing inheritance before having tests:** leaves no reliable baseline to know what behavior changed.
- **Turning the entire parent class into one large interface:** coupling merely changes shape, and the contract still bundles too many responsibilities.
- **Creating collaborators just to forward every call:** adds classes without establishing a meaningful boundary or substitutability.
- **Letting the orchestrator pick implementations itself:** deployment decisions remain scattered in business logic.
- **Changing output in the same refactor:** makes it hard to distinguish structural bugs from business changes.
- **Maintaining two copies of formatting logic:** legacy classes and new formatters can drift apart over time.
- **Migrating all callers at once:** large change scope makes root-cause analysis and rollback harder.
- **Deleting legacy classes while callers remain:** can break unmigrated APIs or execution flows.
- **Assuming composition is always better than inheritance:** can overcomplicate the domain model when a subtype relationship is genuinely valid.

## 12. Controlled Refactoring Process

When replacing an inheritance relationship with composition, follow this sequence:

1. **Read the parent class and all related subclasses:** identify constructors, protected fields, hooks, `super` calls, and ordering assumptions.
2. **Determine the reason for change:** does inheritance describe a subtype or merely reuse an algorithm/behavioral variant?
3. **List observable behaviors:** outputs, errors, side effects, and commitments callers rely on.
4. **Write characterization tests:** protect critical cases before modifying structure.
5. **Extract the varying part:** design a small abstraction like Strategy, Policy, or Formatter shaped by the orchestrator's needs.
6. **Move logic to standalone implementations:** remove dependence on parent class or protected state.
7. **Inject collaborators via constructor:** the orchestrator delegates through the contract.
8. **Wire at the Composition Root:** pick the right implementation per configuration or use case.
9. **Migrate callers incrementally:** use a facade or forwarding class if legacy APIs must be preserved.
10. **Re-run boundary tests:** compare before/after outcomes, verify errors and side effects.
11. **Delete legacy structure when safe:** remove parent and child classes only after no callers depend on them.
12. **Review abstractions:** ensure every collaborator has a clear responsibility and no useless forwarding layers were introduced.

## 13. Checklist

- [ ] Determined whether inheritance models a subtype or merely reuses behavior.
- [ ] Checked protected fields, hooks, `super` calls, and initialization order.
- [ ] Captured current behavior with tests before refactoring.
- [ ] Tests safeguard outputs, errors, and side effects observed by callers.
- [ ] Varying part is extracted into a small abstraction based on real need.
- [ ] New implementations do not depend on parent class state or details.
- [ ] Orchestrator receives collaborators via constructor or clear contract.
- [ ] Composition Root is responsible for choosing implementations.
- [ ] Legacy callers are migrated along a controllable path.
- [ ] Outcomes before and after refactoring are equivalent under the contract.
- [ ] Old inherited classes are deleted only when no callers need them.
- [ ] No interfaces, factories, or intermediate classes were created without adding useful boundaries.

Replacing inheritance with composition step by step under tests reduces dependence on parent class state and extension points while preserving behavior other components rely on. Characterization tests provide a safety baseline; small abstractions represent the varying parts; constructor injection and the Composition Root wire new implementations. By migrating callers incrementally and deleting legacy structures only after verification, development teams can improve adaptability while keeping regression risks under control.
