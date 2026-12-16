# Evaluating Refactoring Results by Edit Points and Duplication Reduction

Refactoring from paired inheritance to Bridge only makes sense if the resulting structure makes anticipated changes more localized and reduces code that must be maintained in duplicate. Fewer boxes on a class diagram or adding interfaces alone is not enough to declare a refactoring successful. You must measure the same type of change before and after refactoring, clearly define the measurement scope, and verify whether edit points and duplicated code have genuinely decreased.

This lesson uses a reporting system with multiple report types and output formats. We will define two practical metrics: **edit points** (the number of production source files added or modified for a specific requirement) and **duplication rate** (the number of lines residing in duplicated blocks relative to total lines within the measurement scope). We will then compare a paired-inheritance design with a Bridge design, compute illustrative results, and examine the limitations of these metrics.

## 1. Starting with the Same Set of Requirements

Suppose the system needs to export four report types:

- `SalesReport`: sales revenue report.
- `IncidentReport`: incident report.
- `InventoryReport`: inventory report.
- `CustomerReport`: customer report.

Each report can be exported in three formats:

- HTML for web display.
- Markdown for storage in a documentation repository.
- PDF for distribution or archiving.

The two dimensions of variation have separate reasons to change:

| Dimension | Variants | Responsibility |
|---|---|---|
| Abstraction | Report type | Provides report data and business rules. |
| Implementor | Rendering format | Converts report data into HTML, Markdown, or PDF. |

If both dimensions are paired via inheritance, the system might have classes such as `SalesHtmlReport`, `SalesMarkdownReport`, `SalesPdfReport`, `IncidentHtmlReport`, and so on for every combination. With four report types and three formats, 4 × 3 = 12 combined classes may be needed.

```mermaid
flowchart TD
    R[4 report types] --> C[12 combined classes]
    F[3 formats] --> C
    C --> M[Business logic and formatting logic reside in the same class]
    M --> E[Changing one format can touch many classes]
```

After refactoring, Bridge maintains two independent hierarchies. `Report` is the abstraction, and report types are refined abstractions; `ReportRenderer` is the implementor, while HTML/Markdown/PDF renderers are concrete implementors. Composition connects each report with the chosen renderer.

## 2. Defining Edit Points Before Measuring

A measurement is useful only when others can reproduce it. In this lesson, we use **production source files** as the unit:

> An edit point is a production source file added or modified to fulfill a single requirement. A file is counted only once within the same requirement, regardless of how many lines change.

When measuring, follow consistent rules:

1. Specify a concrete change requirement, such as "add CSV format for all four report types".
2. Count only production source files that need to be added or modified to complete the requirement.
3. Count a configuration or registry file if it is source code responsible for registering implementations.
4. Record the number of test files added or modified separately; do not mix them into production code metrics.
5. Exclude auto-generated files, build files, or unrelated formatting changes.
6. Use the exact same unit and rules on both the pre-refactor and post-refactor designs.

We can express the metric as:

\[
P = N_{\text{files added}} + N_{\text{files modified}}
\]

If a requirement needs four new classes in four new files, then `P = 4`. If it needs one new renderer and modifying one registry file, then `P = 2`. This is the number of edit points, not lines changed or working hours.

### Why specify the unit explicitly?

Counting classes, methods, files, and lines of code yields different results. One project may place ten classes in a single file, while another uses one file per class. Counting classes on one side and files on the other makes the comparison unfair.

The file unit is suitable for assessing change scope in this example. For repositories where modules or packages are the primary deployment boundary, a team may choose modules or packages instead, provided the counting method stays consistent across measurements and the rule is documented.

## 3. Measuring Edit Points Before and After Bridge

Consider two independent extension requirements.

### Requirement A: add CSV format

With the paired-inheritance design, each report type needs its own CSV class:

- `SalesCsvReport`
- `IncidentCsvReport`
- `InventoryCsvReport`
- `CustomerCsvReport`

If each class resides in its own file, we have four new source files. Thus `P_before = 4`.

With Bridge, we add one `CsvReportRenderer` and register the renderer in the factory/registry. We have one new renderer file and one modified registry file: `P_after = 2`.

### Requirement B: add a supplier report type

With the paired-inheritance design, three classes must be created for the three formats:

- `SupplierHtmlReport`
- `SupplierMarkdownReport`
- `SupplierPdfReport`

Thus `P_before = 3`.

With Bridge, we add `SupplierReport` to provide business data and register the report type if the application uses an explicit registry. Then `P_after = 2`. If the system auto-discovers classes or needs no registration, only one new file is needed and `P_after = 1`.

| Requirement | Paired Inheritance | Bridge with Explicit Registry | Edit-Point Reduction |
|---|---:|---:|---:|
| Add CSV format for 4 report types | 4 new files | 1 new renderer file + 1 modified registry file = 2 | 50% |
| Add a new report type with 3 formats | 3 new combined class files | 1 new refined abstraction file + 1 modified registry file = 2 | 33.3% |

Reduction formula:

\[
\text{Reduction in P} = \frac{P_{\text{before}} - P_{\text{after}}}{P_{\text{before}}} \times 100\%
\]

For adding CSV:

\[
\frac{4-2}{4} \times 100\% = 50\%
\]

For adding a new report type:

\[
\frac{3-2}{3} \times 100\% \approx 33.3\%
\]

These numbers show that Bridge reduces the number of files touched in the two chosen scenarios. They do not prove every change becomes cheaper. If a new business rule forces all report types to change, Bridge's edit points may be higher or similar. Therefore, measure multiple scenarios representing both dimensions of change rather than picking only a scenario favorable to the new design.

## 4. Measuring Duplicated Code with the Same Rule

Edit points measure the scope of affected files. They do not tell you how much identical logic is copied across files. To evaluate duplication, first define what constitutes a duplicated block.

In this illustrative example, the team uses a fixed clone-detection rule: identify blocks of at least six similar statements after ignoring whitespace and local variable names; count only duplicate copies beyond the one original. Let:

- `D`: total lines residing in duplicate copies, excluding the first original.
- `L`: total lines of production source code within the measurement scope.

The duplication rate is calculated as:

\[
\text{Duplication rate} = \frac{D}{L} \times 100\%
\]

It is critical to use the same tool, same clone threshold, same directory scope, and same handling of generated files on both measurements. Changing the detection threshold midway makes before-and-after results incomparable directly.

### Example of duplicated code in the inheritance design

`SalesHtmlReport` and `IncidentHtmlReport` might repeat the same HTML heading and list construction snippet:

```java
StringBuilder output = new StringBuilder("<article>");
output.append("<h1>").append(escape(title)).append("</h1>");
output.append("<ul>");
for (String item : sections) {
    output.append("<li>").append(escape(item)).append("</li>");
}
output.append("</ul></article>");
```

Each class may vary how it retrieves data, but HTML formatting is a shared responsibility. When four report types each support three formats, loops, escaping rules, and document structures can end up duplicated across many combined classes.

### After moving formatting logic to the implementor

Bridge puts formatting logic into a concrete implementor:

```java
interface ReportRenderer {
    String render(ReportData data);
}

final class HtmlReportRenderer implements ReportRenderer {
    @Override
    public String render(ReportData data) {
        StringBuilder output = new StringBuilder("<article>");
        output.append("<h1>").append(escape(data.title())).append("</h1>");
        output.append("<ul>");
        for (String item : data.sections()) {
            output.append("<li>").append(escape(item)).append("</li>");
        }
        return output.append("</ul></article>").toString();
    }

    private String escape(String value) {
        return value.replace("&", "&amp;").replace("<", "&lt;");
    }
}
```

Refined abstractions only supply report data. Loops and HTML formatting rules sit in a single place, eliminating the need to copy them for every report type.

## 5. Computing Duplication Reduction in a Measurement Example

Suppose the team measures the same production code scope before and after refactoring with the same clone detector configuration:

| Metric | Before Refactoring | After Refactoring |
|---|---:|---:|
| Total lines of code in scope `L` | 480 | 360 |
| Lines in duplicate copies `D` | 72 | 12 |
| Duplication rate `D / L` | 15% | 3.3% |

Reduction in duplicated lines:

\[
\frac{72-12}{72} \times 100\% = 83.3\%
\]

The duplication rate drops from 15% to about 3.3%, a decrease of roughly 11.7 percentage points. These are hypothetical figures to illustrate the calculation, not measurements from an actual repository.

Do not look only at the percentage rate. If total lines of code change significantly, the rate can drop even if duplicated lines barely decrease, or rise even if absolute duplicated lines drop. Report `L`, `D`, the `D/L` ratio, and absolute reduction together so readers understand the cause.

## 6. Combining Both Metrics to Evaluate Refactoring

The two metrics complement each other:

| Observed Result | Interpretation |
|---|---|
| Edit points drop, duplication drops | Good signal: changes are more localized and shared logic is centralized. |
| Edit points drop, duplication stays unchanged | Change scope is tighter, but duplication may lie elsewhere or outside the two separated axes. |
| Edit points do not drop, duplication drops | Refactoring may have improved content maintainability, yet extensions still touch many files. Check factories, configuration, and module boundaries. |
| Both increase | The new structure may have added unnecessary abstractions, or measurement scopes are not equivalent. Revisit the design and measurement setup. |

A report table should capture both the change scenario and corresponding figures. For example:

| Scenario | `P_before` | `P_after` | `D_before` | `D_after` | Notes |
|---|---:|---:|---:|---:|---|
| Add CSV | 4 | 2 | 72 | 12 | Fewer files to touch; duplicated formatting code decreased. |
| Add report type | 3 | 2 | 72 | 12 | Added one new abstraction; no renderer copied per format. |

In a real report, `D_before` and `D_after` must be re-measured for each corresponding snapshot. Do not copy the same figure across multiple rows if measurement scopes or commits differ. The table above only illustrates how to present results for a refactoring iteration.

## 7. Avoid Gaming Metrics by Stuffing Everything into One File

File-based edit points can be artificially inflated or minimized. For example, a team could lump all renderers and reports into one giant file to reduce touched files. Edit points might drop, yet that file becomes a hotspot, hard to review, with many reasons to change.

Therefore, read metrics alongside structure and responsibilities:

- Should a renderer file contain one rendering format or multiple unrelated formats?
- Does the factory perform wiring only, or has it absorbed business logic?
- Does the abstraction remain focused on high-level behavior?
- Can implementors be tested independently?
- Does a change in CSV format force editing sales report logic?

If a file changes constantly due to multiple dimensions of variation, file-level edit points do not fully reflect complexity. You can supplement with changed classes or methods, provided you report them separately and define counting rules up front.

## 8. Factors to Control for Fair Measurement

### Keep functional requirements identical

Before and after refactoring must support the same report types, formats, business rules, and error behaviors. If the Bridge version drops a feature, less code does not mean a better refactoring.

### Keep code scope identical

Compare only the same packages or modules related to report exporting. Do not include extra libraries, auto-generated code, or unrelated code on only one side.

### Keep clone detection rules identical

Record the tool, version, line threshold, clone type, and list of analyzed files. If the team changes tools or thresholds, re-run both pre- and post-refactor snapshots with the new configuration.

### Measure independent change requirements

Measure at least one requirement on the abstraction dimension and one on the implementor dimension. Bridge is designed for both dimensions to change independently; measuring only adding a format does not test the impact of adding a report type.

### Track tests separately

Changed test files should not be hidden inside production code numbers. Record new tests, updated tests, and regression checks run separately. A refactoring may require adding contract tests per implementor; this is worthwhile cost to protect the contract.

## 9. Pre- and Post-Refactor Evaluation Workflow

The following workflow can be used for a real refactoring effort:

1. **Capture baseline.** Record commit, file scope, combined class count, lines of code, and clone detection results before refactoring.
2. **Select representative change scenarios.** For example, adding a format, adding a report type, and modifying a shared business rule.
3. **Define the measurement unit.** Choose file, class, or method as the edit-point unit; note that test files are counted separately.
4. **Record edit points.** For each scenario, list added and modified files in the old and new designs.
5. **Run the same clone detector.** Use the same tool and configuration on both snapshots; record `L`, `D`, and duplication rate.
6. **Verify equivalent behavior.** Run the same functional test suite and implementor contract tests.
7. **Analyze results.** Determine whether reductions stem from clean responsibility separation or merely moving code to other files.
8. **Document limitations.** State unmeasured requirements, out-of-scope code, and new overhead such as factories or interfaces.

```mermaid
flowchart TD
    BASE[Pre-refactor baseline] --> SCENARIOS[Select change scenarios]
    SCENARIOS --> OLD[Measure P and D on old design]
    SCENARIOS --> NEW[Refactor to Bridge]
    NEW --> NEWMETRIC[Measure P and D on new design]
    OLD --> COMPARE[Compare with same unit and scope]
    NEWMETRIC --> COMPARE
    COMPARE --> TEST[Verify functionality and contracts]
    TEST --> REVIEW[Evaluate responsibilities and limitations]
    REVIEW --> REPORT[Report evidence-backed results]
```

## 10. Template for Recording Refactoring Results

When reporting, preserve enough information for others to reproduce the measurement:

| Field | What to Record |
|---|---|
| Baseline | Commit or version prior to refactoring. |
| Refactored snapshot | Commit or version after refactoring. |
| Scope | Packages/modules and file types included. |
| Change scenario | Specific requirement used for measurement. |
| Edit-point unit | File, class, or method; exact definition. |
| `P_before` / `P_after` | Edit points before and after. |
| Duplication tool/config | Tool, version, clone threshold, and filter rules. |
| `L_before`, `D_before` | Total lines and duplicated lines before refactoring. |
| `L_after`, `D_after` | Total lines and duplicated lines after refactoring. |
| Regression checks | Functional tests, contract tests, and execution results. |
| Limitations | Unmeasured changes or packages. |

An evidence-backed conclusion states clearly which scenario had fewer edit points, how much the duplication rate changed, and which tests confirm behavior remains correct. Avoid sweeping claims like "Bridge reduces complexity by 50%" if the 50% figure came solely from a format-addition scenario.

## 11. Limitations of the Metrics

Edit points and duplication rate are observational metrics, not complete measures of design quality.

- **Edit points do not measure the difficulty of each change.** One file might contain a simple registration line or a complex algorithm.
- **Duplicated code is not always bad.** Two similar blocks may belong to two distinct business rules that need to evolve separately.
- **Centralizing code does not guarantee right responsibilities.** A monolithic renderer can reduce clones while becoming a dumping ground for unrelated policies.
- **Fewer classes are not automatically better.** Bridge adds interfaces and composition relationships; structural overhead must be weighed against extensibility benefits.
- **Change scenarios can be biased.** Measuring only format changes favors designs with multiple renderers; measuring only business rule changes may yield different results.

Therefore, combine metrics with responsibility reviews, testing, code readability, and real change requirements. The goal is to reduce change propagation and meaningless duplication, not to chase attractive numbers at all costs.

## 12. Takeaways

- Measure the same change requirement before and after refactoring, with a pre-defined scope and counting unit.
- Edit points can be measured as the number of production source files added or modified; track test files separately.
- Duplication rate equals lines in duplicate copies divided by total lines within scope; use the same clone detection configuration.
- Evaluate changes on both the abstraction and implementor dimensions to properly verify Bridge's benefits.
- Report absolute counts alongside percentages so changes in total LOC do not obscure the results.
- Metrics must be paired with behavioral tests, responsibility reviews, and measurement limitations; they support decisions rather than replacing design judgment.
