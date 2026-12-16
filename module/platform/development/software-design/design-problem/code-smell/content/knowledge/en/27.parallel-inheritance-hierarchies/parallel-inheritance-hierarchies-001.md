# Recognizing Hierarchies That Must Grow Together (Parallel Inheritance Hierarchies)

## Learning Objectives

After this lesson, you can:

- Explain what **Parallel Inheritance Hierarchies** are: when adding a subclass to one hierarchy, the team often has to add a corresponding subclass to another hierarchy for the feature to work.
- Spot **paired types, paired factories, matching class names, `instanceof` checks, type casts, one-to-one conversions**, and repetitive simultaneous changes.
- Distinguish **two unnecessarily coupled hierarchies** from pairs of components that are intentionally separated due to domain, framework, integration, or extension contract boundaries.
- Build **dependency maps and change matrices** to verify using code, tests, commit/PR history, and bug data rather than relying solely on similar class names.
- Choose an appropriate improvement approach: **Move Method, Collapse Hierarchy, Extract Policy/Strategy, Replace Inheritance with Delegation/Composition, Adapter, or leave as is**.
- Practice with a Java 17/JUnit 5 example: turning two report-format hierarchies into **a single data model and a group of renderers composed into a service**.
- Recognize refactoring risks: changes in output format, exceptions, public APIs, object creation, mutable state, and **Premature Generalization**.

## 1. What Are Parallel Inheritance Hierarchies?

An **inheritance hierarchy** consists of a parent type and its child types. For example:

```java
abstract class ReportDocument {}
final class TextReportDocument extends ReportDocument {}
final class TsvReportDocument extends ReportDocument {}
```

Having a hierarchy by itself does not mean the design is wrong. A sign worth investigating appears when **each new subclass in the first hierarchy brings along a new subclass in the second hierarchy**:

```java
abstract class ReportExporter {}
final class TextReportExporter extends ReportExporter {}
final class TsvReportExporter extends ReportExporter {}
```

When adding the `MARKDOWN` format, the team has to simultaneously create `MarkdownReportDocument` and `MarkdownReportExporter`, update the place that pairs the two classes, and then verify that they match properly.

**Parallel Inheritance Hierarchies** is a code smell in which two hierarchies must **evolve in pairs**, while that coupling does not reflect two valuable, independent responsibilities.

The key question:

> **If adding a subtype in hierarchy A almost always requires adding a similarly named subtype in hierarchy B, are these two genuinely independent axes of variation, or is the same concept being represented twice?**

The crux is not *that both use inheritance*, but the **coupling during extension** and the **cost of keeping two structures synchronized**.

### A Typical Diagram

```mermaid
flowchart TB
    subgraph H1["Hierarchy 1: Format-specific data"]
        D["ReportDocument"] --> DT["TextReportDocument"]
        D --> DV["TsvReportDocument"]
        D --> DM["MarkdownReportDocument"]
    end
    subgraph H2["Hierarchy 2: Format-specific exporter"]
        E["ReportExporter"] --> ET["TextReportExporter"]
        E --> EV["TsvReportExporter"]
        E --> EM["MarkdownReportExporter"]
    end
    DT -. "must pair with" .-> ET
    DV -. "must pair with" .-> EV
    DM -. "must pair with" .-> EM
```

The diagram illustrates a **suspicious pair of hierarchies**. Before calling this a smell, you must check whether the classes are actually tied one-to-one in code/callers and whether adding a new kind forces simultaneous edits.

## 2. Why Do Parallel Hierarchies Easily Form?

Several common paths lead here:

1. **Starting from one data type and one operation.** When a second format arrives, the team creates two subclasses to avoid `if/else`.
2. **Reusing code via inheritance.** Subclasses only differ by a type string or how an exporter is created, yet each still requires a whole class.
3. **Extending by copying the existing pattern.** Developers see `TextReportDocument` and `TextReportExporter`, so they copy-paste them into TSV and Markdown pairs.
4. **Each factory maintains a set of type codes.** Both the document factory and the exporter factory must be updated when a format is added.
5. **Pairing by name or type casting.** An exporter expects a subtype matching its format; only the names differ, yet at runtime they can still be mismatched.
6. **No clear owner of the variation.** "Format" is placed simultaneously in the data type and in the export algorithm.

A seemingly small change can turn into:

```text
Add MARKDOWN format
  -> Create MarkdownReportDocument
  -> Create MarkdownReportExporter
  -> Edit DocumentFactory
  -> Edit ExporterFactory
  -> Edit pair selection logic
  -> Add pairing tests + formatting tests
```

**The number of changed files by itself is not a bug.** A new feature can legitimately require API, UI, tests, and documentation to be updated together. The smell lies in **two inheritance representations having to keep up with each other** and in the possibility that one side changes without the other.

## 3. How to Identify Them: Look at Extension Relationships, Not Just Class Names

### 3.1. Subclass Names Follow a One-to-One Pattern

A team has:

| Data hierarchy | Processing hierarchy | Correspondence |
| --- | --- | --- |
| `TextReportDocument` | `TextReportExporter` | TEXT |
| `TsvReportDocument` | `TsvReportExporter` | TSV |
| `MarkdownReportDocument` | `MarkdownReportExporter` | MARKDOWN |

This is an **initial signal**. A system may intentionally have pairs like `CreateOrderCommand`–`CreateOrderHandler` or `ApiOrderDto`–`OrderMapper` because each side belongs to its own boundary. Do not draw conclusions from similar names alone.

### 3.2. Factories Select Two Types Along the Same Branch

```java
// Two places need to understand the same set of formats.
ReportDocument document = documentFactory.create("TEXT", data);
ReportExporter exporter = exporterFactory.forFormat("TEXT");
```

If two factories must always be kept in sync, a new type might succeed in creating a document while failing to find an exporter.

Look for **duplicated conditionals**, **type codes**, and places where callers have to pass the same format information multiple times.

### 3.3. Type Casting and `instanceof` to Check for the "Right Pair"

```java
String export(ReportDocument document) {
    if (!(document instanceof TextReportDocument)) {
        throw new IllegalArgumentException("Wrong report subtype");
    }
    // ...
}
```

If each exporter does the same thing with its own subtype, the parent type `ReportDocument` is no longer enough to express the real contract. A caller can pair `TsvReportDocument` with `TextReportExporter` and only fail at runtime.

### 3.4. Duplicated Data While Subclasses Have No Distinct Invariants

`TextReportDocument` and `TsvReportDocument` both hold only **the same sales lines**, with no distinct fields or rules, yet each type uses its class name to indicate "which format to export in."

It is possible that **the format is a choice about the export algorithm**, not a subtype of the report content.

### 3.5. Changes That Always Travel in Pairs

When changing one data kind, many commits may have to modify the processor class bearing the matching name. When adding a subtype, two classes and two factory branches usually appear. This is a signal verifiable through change history, though it does not by itself prove duplicated responsibility: you need to read **why** they changed.

## 4. Three Levels of Evidence

| Evidence level | Observed example | Meaning |
| --- | --- | --- |
| **Suggestive** | Two class hierarchies share prefixes or suffixes | Worth inspecting, not conclusive yet |
| **Stronger** | Exporters cast to the corresponding subclass; two factories use the same type code | Structural coupling exists |
| **Impactful** | Adding a kind forces edits to both hierarchies; past bugs from mismatched pairs or a missing branch | Real maintenance cost and risk exist |

A good diagnosis must also record **counter-evidence**:

- Do the two groups have separate contracts?
- Is there a security, persistence, or wire-protocol boundary?
- Is simultaneous extension a legitimate requirement of a plugin architecture?
- Is one hierarchy auto-generated from a schema?
- Do external callers depend on subtypes or constructors?
- If merged, would responsibility and substitutability risks increase?

**There is no threshold such as "three class pairs equals a smell."** Even one pair may have already caused bugs, or many pairs may still make sense when serving two independent contracts.

## 5. Running Example: Sales Report Data and Report Exporters

Suppose an application generates simple sales reports:

- Each line has `sku`, `quantity`, `unitPriceVnd`.
- `sku` consists only of uppercase letters, digits, or hyphens in this example.
- Quantity must be positive; unit price in VND must be non-negative.
- Line amount = quantity × unit price; report total is the sum of the lines.
- Overflow-checked arithmetic is used.
- The `TEXT` format renders lines in a human-readable way.
- The `TSV` format renders tab-separated columns according to the illustrative contract.
- Line order is preserved as in the input; line endings are normalized to LF (`\n`).

This specification serves the lesson and does not represent a real commercial reporting contract. A real system might require multiple currencies, taxes, returns, discounts, CSV/TSV escaping, locales, and format versioning.

### 5.1. Shared Data Type for a Line

Java 17:

```java
import java.util.Objects;

record SalesLine(String sku, int quantity, long unitPriceVnd) {
    SalesLine {
        Objects.requireNonNull(sku, "sku");

        if (!sku.matches("[A-Z0-9-]+")) {
            throw new IllegalArgumentException("Invalid SKU");
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException(
                "Quantity must be positive"
            );
        }
        if (unitPriceVnd < 0L) {
            throw new IllegalArgumentException(
                "Negative unit price"
            );
        }
    }

    long totalVnd() {
        return Math.multiplyExact(
            unitPriceVnd, (long) quantity
        );
    }
}
```

Restricting `sku` lets the TSV example use product codes directly without encountering tabs or newlines in the data. **Do not apply this SKU rule to every real system**; if user-supplied data is supported, proper escaping/encoding and spreadsheet formula-injection checks are required.

### 5.2. Formatting Results to Preserve Before and After Refactoring

With two lines:

| SKU | Quantity | Unit Price | Line Total |
| --- | ---: | ---: | ---: |
| BOOK | 2 | 120,000 VND | 240,000 VND |
| PEN | 1 | 50,000 VND | 50,000 VND |
| **Total** | | | **290,000 VND** |

Expected TEXT:

```text
BOOK: 2 x 120000 VND = 240000
PEN: 1 x 50000 VND = 50000
TOTAL: 290000 VND
```

Expected TSV (`\t` in the description represents **an actual tab character**):

```text
sku\tqty\tunitPriceVnd\tlineTotalVnd
BOOK\t2\t120000\t240000
PEN\t1\t50000\t50000
TOTAL\t\t\t290000
```

In the actual output, the `\t` sequences will be tab characters, not a literal backslash followed by `t`. Java tests will compare exact strings containing control characters.

## 6. Before Refactoring: Two Hierarchies Along the Same Format Axis

First, a parent class for the report and two subtypes that differ only in format name:

```java
import java.util.List;
import java.util.Objects;

abstract class LegacySalesReport {
    private final List<SalesLine> lines;

    LegacySalesReport(List<SalesLine> lines) {
        Objects.requireNonNull(lines, "lines");
        if (lines.isEmpty()) {
            throw new IllegalArgumentException("Empty report");
        }
        this.lines = List.copyOf(lines);
    }

    List<SalesLine> lines() {
        return lines;
    }

    long totalVnd() {
        long total = 0L;
        for (SalesLine line : lines) {
            total = Math.addExact(total, line.totalVnd());
        }
        return total;
    }
}

final class TextSalesReport extends LegacySalesReport {
    TextSalesReport(List<SalesLine> lines) {
        super(lines);
    }
}

final class TsvSalesReport extends LegacySalesReport {
    TsvSalesReport(List<SalesLine> lines) {
        super(lines);
    }
}
```

Observations:

- Both subtypes **use the same data and formula**.
- There is no intrinsic invariant that makes `TextSalesReport` and `TsvSalesReport` two different data types.
- The difference lies in **how the string is exported**, a responsibility belonging to the presentation/output layer.

Next, the second hierarchy consists of exporters:

```java
abstract class LegacyReportExporter {
    abstract String export(LegacySalesReport report);
}

final class TextSalesExporter extends LegacyReportExporter {
    @Override
    String export(LegacySalesReport report) {
        if (!(report instanceof TextSalesReport textReport)) {
            throw new IllegalArgumentException(
                "TEXT exporter requires TextSalesReport"
            );
        }

        StringBuilder out = new StringBuilder();
        for (SalesLine line : textReport.lines()) {
            out.append(line.sku()).append(": ")
                .append(line.quantity()).append(" x ")
                .append(line.unitPriceVnd())
                .append(" VND = ")
                .append(line.totalVnd()).append('\n');
        }
        return out.append("TOTAL: ")
            .append(textReport.totalVnd())
            .append(" VND\n").toString();
    }
}

final class TsvSalesExporter extends LegacyReportExporter {
    @Override
    String export(LegacySalesReport report) {
        if (!(report instanceof TsvSalesReport tsvReport)) {
            throw new IllegalArgumentException(
                "TSV exporter requires TsvSalesReport"
            );
        }

        StringBuilder out = new StringBuilder(
            "sku\tqty\tunitPriceVnd\tlineTotalVnd\n"
        );
        for (SalesLine line : tsvReport.lines()) {
            out.append(line.sku()).append('\t')
                .append(line.quantity()).append('\t')
                .append(line.unitPriceVnd()).append('\t')
                .append(line.totalVnd()).append('\n');
        }
        return out.append("TOTAL\t\t\t")
            .append(tsvReport.totalVnd())
            .append('\n').toString();
    }
}
```

Both exporters must know the **corresponding subtype** of the first hierarchy. This is the dependency that needs investigation.

### 6.1. A Factory Pairing by Subtype

```java
final class LegacyExportFactory {
    LegacyReportExporter forReport(LegacySalesReport report) {
        if (report instanceof TextSalesReport) {
            return new TextSalesExporter();
        }
        if (report instanceof TsvSalesReport) {
            return new TsvSalesExporter();
        }
        throw new IllegalArgumentException(
            "Unsupported report subtype"
        );
    }
}
```

Caller:

```java
LegacySalesReport report = new TextSalesReport(lines);
LegacyReportExporter exporter =
    new LegacyExportFactory().forReport(report);

String text = exporter.export(report);
```

**Awkwardness:** the choice of TEXT already sits in the **type `TextSalesReport`**, yet the factory still has to inspect it to select `TextSalesExporter`.

A pairing mistake such as:

```java
new TsvSalesExporter().export(
    new TextSalesReport(lines)
);
```

will throw an exception at runtime even though both have valid parent types. The two inheritance hierarchies give the impression of substitutability, yet **the real contract only allows matching pairs**.

### 6.2. What If We Add the MARKDOWN Format?

In the current design, at least the following must be considered:

- A `MarkdownSalesReport extends LegacySalesReport`.
- A `MarkdownSalesExporter extends LegacyReportExporter`.
- A new branch in the factory.
- A path to construct the new subclass in callers or the report factory.
- Output tests and pairing tests.

Notably: **sales content does not change** when adding the MARKDOWN format. Therefore, creating another data subtype may bring no value.

## 7. Identifying Responsibilities: Data and Format Are Two Different Things

Let's compare:

| Component | Question it should answer | What does it need to know? |
| --- | --- | --- |
| Report data | What sales lines exist? What is the total amount? | SKU, quantity, unit price, order |
| TEXT renderer | How is the data written as a human-readable string? | TEXT rules, no need for data subtypes |
| TSV renderer | How does data become tabs and columns? | TSV rules, no need for data subclasses |
| Orchestrating service | Which format did the caller request? Which renderer to use? | Selecting an implementation, handling unsupported formats |
| File/HTTP adapter | How to write the string to a file or return a response? | Encoding, headers, I/O, and infrastructure errors |

In the example, format is not an invariant property of **sales content**. It is an **output axis of variation**.

When modeled properly, we can keep:

- **A single data type `SalesReport`** for content.
- **A single contract `ReportRenderer`** for ways of turning content into a string.
- **One renderer-selection step** by format.

There is no longer a requirement that "adding `XReport` means adding `XExporter`."

### Improvement Diagram

```mermaid
flowchart LR
    A["SalesReport (shared data)"] --> S["SalesReportExportService"]
    B["ExportFormat.TEXT / TSV"] --> S
    S --> I["ReportRenderer"]
    I --> T["TextReportRenderer"]
    I --> V["TsvReportRenderer"]
    T --> R["TEXT string"]
    V --> U["TSV string"]
```

On each export call, the service picks **one** suitable renderer without needing to create format-specific report subtypes.

## 8. After Refactoring: An Immutable Data Model

```java
import java.util.List;
import java.util.Objects;

record SalesReport(List<SalesLine> lines) {
    SalesReport {
        Objects.requireNonNull(lines, "lines");
        if (lines.isEmpty()) {
            throw new IllegalArgumentException("Empty report");
        }
        lines = List.copyOf(lines);
    }

    long totalVnd() {
        long total = 0L;
        for (SalesLine line : lines) {
            total = Math.addExact(
                total,
                line.totalVnd()
            );
        }
        return total;
    }
}
```

`SalesReport` only holds content and the summation rule. It knows nothing about TEXT, TSV, or any new format.

**Why is `List.copyOf` important?**

It creates a list snapshot that cannot be modified via List methods; combined with the `SalesLine` record whose data consists only of primitives/strings, the example has no mutable elements that can be mutated after creation.

Still, `List.copyOf` **does not automatically deep-copy every object**. With mutable elements in real systems, you must examine ownership and how snapshots are taken. Do not call something "immutable" merely because a field is declared `final`.

**Do not silently change error timing:** the new design rejects an empty list in the constructor just like the old code. If the old code allowed creating an empty report and populating it gradually, switching to an immutable record may change the contract and requires a separate plan.

## 9. After Refactoring: Format Belongs to the Renderer, Not Report Subtypes

### 9.1. Supported Formats

```java
enum ReportFormat {
    TEXT,
    TSV
}
```

This enum is an **export-format choice**. It does not force `SalesReport` to change into `TextSalesReport` or `TsvSalesReport`.

### 9.2. A Small Contract for the Rendering Algorithm

```java
interface ReportRenderer {
    String render(SalesReport report);
}
```

Here, the renderer produces a **plain string**; writing to files, streams, networks, or HTTP responses can belong to another adapter. This separation prevents mixing formatting errors with I/O errors.

### 9.3. TEXT Renderer

```java
import java.util.Objects;

final class TextReportRenderer implements ReportRenderer {
    @Override
    public String render(SalesReport report) {
        Objects.requireNonNull(report, "report");

        StringBuilder out = new StringBuilder();
        for (SalesLine line : report.lines()) {
            out.append(line.sku()).append(": ")
                .append(line.quantity()).append(" x ")
                .append(line.unitPriceVnd())
                .append(" VND = ")
                .append(line.totalVnd()).append('\n');
        }

        return out.append("TOTAL: ")
            .append(report.totalVnd())
            .append(" VND\n").toString();
    }
}
```

### 9.4. TSV Renderer

```java
import java.util.Objects;

final class TsvReportRenderer implements ReportRenderer {
    @Override
    public String render(SalesReport report) {
        Objects.requireNonNull(report, "report");

        StringBuilder out = new StringBuilder(
            "sku\tqty\tunitPriceVnd\tlineTotalVnd\n"
        );
        for (SalesLine line : report.lines()) {
            out.append(line.sku()).append('\t')
                .append(line.quantity()).append('\t')
                .append(line.unitPriceVnd()).append('\t')
                .append(line.totalVnd()).append('\n');
        }

        return out.append("TOTAL\t\t\t")
            .append(report.totalVnd())
            .append('\n').toString();
    }
}
```

Both renderers share the same contract against a data type that **carries no format information**. There is no need to cast to `TextSalesReport` or `TsvSalesReport`.

### 9.5. Service Composing Data and Renderers

```java
import java.util.Collections;
import java.util.EnumMap;
import java.util.Map;
import java.util.Objects;

final class SalesReportExportService {
    private final Map<ReportFormat, ReportRenderer> renderers;

    SalesReportExportService(
            Map<ReportFormat, ReportRenderer> configured
    ) {
        Objects.requireNonNull(configured, "configured");

        EnumMap<ReportFormat, ReportRenderer> copy =
            new EnumMap<>(ReportFormat.class);

        for (var entry : configured.entrySet()) {
            ReportFormat format =
                Objects.requireNonNull(entry.getKey(), "format");
            ReportRenderer renderer =
                Objects.requireNonNull(entry.getValue(), "renderer");
            copy.put(format, renderer);
        }

        this.renderers = Collections.unmodifiableMap(copy);
    }

    String export(SalesReport report, ReportFormat format) {
        Objects.requireNonNull(report, "report");
        Objects.requireNonNull(format, "format");

        ReportRenderer renderer = renderers.get(format);
        if (renderer == null) {
            throw new IllegalArgumentException(
                "Unsupported report format: " + format
            );
        }
        return renderer.render(report);
    }
}
```

This is an example of **composition**:

- The service **has renderers**; it does not inherit from a renderer.
- Format selection lives where dependencies are wired.
- Callers cannot pair a report subtype with an incompatible exporter subtype.
- If a format is not configured, the service **fails explicitly** rather than silently falling back to TEXT.
- The renderer configuration is captured in a private `EnumMap` and wrapped to prevent mutation through the original reference. That **does not prove each renderer is thread-safe**; that still depends on the implementation.

Wiring:

```java
import java.util.List;
import java.util.Map;

SalesReport report = new SalesReport(
    List.of(
        new SalesLine("BOOK", 2, 120_000L),
        new SalesLine("PEN", 1, 50_000L)
    )
);

SalesReportExportService exporter =
    new SalesReportExportService(
        Map.of(
            ReportFormat.TEXT, new TextReportRenderer(),
            ReportFormat.TSV, new TsvReportRenderer()
        )
    );

String text = exporter.export(report, ReportFormat.TEXT);
String tsv = exporter.export(report, ReportFormat.TSV);
```

Both calls use **the exact same report** and receive two different presentations. There is no need to duplicate data or maintain a report hierarchy.

## 10. What Was Actually Reduced After Refactoring?

| Question | Before | After |
| --- | --- | --- |
| Adding MARKDOWN format | Create data subclass and matching exporter | Add renderer, format value, and appropriate wiring |
| Does report content know the format? | Yes, through subtype | No |
| Does the exporter cast the report? | Yes | No |
| Can two subtypes be mismatched? | Yes, runtime error | No matching pair types left |
| Where does the total formula live? | Data parent class | `SalesReport` |
| Who owns formatting? | Exporters, but tied to subtypes | Renderers |
| Who owns renderer selection? | Factory by report subtype | Export service by `ReportFormat` |
| Legacy API compatibility | Must check before changing | Still needs migration if public API was used |
| Number of classes | Potentially many | Potentially fewer, not the sole criterion |

**After refactoring, you may still have to edit an enum, renderer registration, tests, and documentation when adding a format.** Those are reasonable changes for adding a new feature. The difference is that you no longer have **two subclass hierarchies created in pairs** just for a format variation.

## 11. Verifying Results with JUnit 5

Before migrating the structure, you need **characterization tests** for the legacy output, and then **contract tests** for the new output.

### 11.1. Testing Exact Lines and Amounts

The following tests use Java 17/JUnit 5 and the classes declared in the previous sections.

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;

class SalesReportExportServiceTest {
    private final SalesReportExportService exporter =
        new SalesReportExportService(
            Map.of(
                ReportFormat.TEXT, new TextReportRenderer(),
                ReportFormat.TSV, new TsvReportRenderer()
            )
        );

    private SalesReport sample() {
        return new SalesReport(
            List.of(
                new SalesLine("BOOK", 2, 120_000L),
                new SalesLine("PEN", 1, 50_000L)
            )
        );
    }

    @Test
    void textOutputHasExpectedLinesAndTotal() {
        String expected =
            "BOOK: 2 x 120000 VND = 240000\n"
            + "PEN: 1 x 50000 VND = 50000\n"
            + "TOTAL: 290000 VND\n";

        assertEquals(
            expected,
            exporter.export(sample(), ReportFormat.TEXT)
        );
    }

    @Test
    void tsvOutputHasCorrectColumnsAndTotal() {
        String expected =
            "sku\tqty\tunitPriceVnd\tlineTotalVnd\n"
            + "BOOK\t2\t120000\t240000\n"
            + "PEN\t1\t50000\t50000\n"
            + "TOTAL\t\t\t290000\n";

        assertEquals(
            expected,
            exporter.export(sample(), ReportFormat.TSV)
        );
    }

    @Test
    void oneReportSupportsDifferentRenderers() {
        SalesReport report = sample();

        assertEquals(290_000L, report.totalVnd());
        assertTrue(
            exporter.export(report, ReportFormat.TEXT)
                .contains("TOTAL: 290000 VND")
        );
        assertTrue(
            exporter.export(report, ReportFormat.TSV)
                .contains("TOTAL\t\t\t290000")
        );
    }

    @Test
    void missingRendererIsAnExplicitError() {
        SalesReportExportService onlyText =
            new SalesReportExportService(
                Map.of(
                    ReportFormat.TEXT,
                    new TextReportRenderer()
                )
            );

        assertThrows(
            IllegalArgumentException.class,
            () -> onlyText.export(
                sample(), ReportFormat.TSV
            )
        );
    }
}
```

### 11.2. Protecting Data and Boundary Arithmetic

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

class SalesReportContractTest {
    @Test
    void rejectsInvalidLineAndEmptyReport() {
        assertThrows(
            IllegalArgumentException.class,
            () -> new SalesLine("book", 1, 10L)
        );
        assertThrows(
            IllegalArgumentException.class,
            () -> new SalesLine("BOOK", 0, 10L)
        );
        assertThrows(
            IllegalArgumentException.class,
            () -> new SalesLine("BOOK", 1, -1L)
        );
        assertThrows(
            IllegalArgumentException.class,
            () -> new SalesReport(List.of())
        );
    }

    @Test
    void externalListChangesDoNotModifyReport() {
        List<SalesLine> source = new ArrayList<>();
        source.add(new SalesLine("BOOK", 2, 120_000L));

        SalesReport report = new SalesReport(source);
        source.add(new SalesLine("PEN", 1, 50_000L));

        assertEquals(240_000L, report.totalVnd());
        assertEquals(1, report.lines().size());
        assertThrows(
            UnsupportedOperationException.class,
            () -> report.lines().add(
                new SalesLine("NEW", 1, 1L)
            )
        );
    }

    @Test
    void overflowIsNotSilentlyWrapped() {
        SalesReport report = new SalesReport(
            List.of(
                new SalesLine("BIG", 1, Long.MAX_VALUE),
                new SalesLine("EXTRA", 1, 1L)
            )
        );

        assertThrows(
            ArithmeticException.class,
            report::totalVnd
        );
    }
}
```

Do not use `int` for VND amounts that can grow large; even when using `long`, you still need to consider overflow, units, and rounding rules. In a real system, a `Money` type with currency or `BigDecimal` may be needed depending on the contract.

### 11.3. Comparing Old and New Behavior

On a migration branch that holds both old and new code, you can verify that both produce identical outputs:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;

class LegacyParityTest {
    @Test
    void oldAndNewTextOutputsMatchForRepresentativeInput() {
        List<SalesLine> lines = List.of(
            new SalesLine("BOOK", 2, 120_000L),
            new SalesLine("PEN", 1, 50_000L)
        );

        LegacySalesReport oldReport =
            new TextSalesReport(lines);
        String oldOutput =
            new LegacyExportFactory()
                .forReport(oldReport)
                .export(oldReport);

        SalesReportExportService newExporter =
            new SalesReportExportService(
                Map.of(
                    ReportFormat.TEXT,
                    new TextReportRenderer()
                )
            );
        String newOutput = newExporter.export(
            new SalesReport(lines),
            ReportFormat.TEXT
        );

        assertEquals(oldOutput, newOutput);
    }

    @Test
    void oldAndNewTsvOutputsMatchForRepresentativeInput() {
        List<SalesLine> lines = List.of(
            new SalesLine("BOOK", 2, 120_000L),
            new SalesLine("PEN", 1, 50_000L)
        );

        LegacySalesReport oldReport =
            new TsvSalesReport(lines);
        String oldOutput =
            new LegacyExportFactory()
                .forReport(oldReport)
                .export(oldReport);

        SalesReportExportService newExporter =
            new SalesReportExportService(
                Map.of(
                    ReportFormat.TSV,
                    new TsvReportRenderer()
                )
            );
        String newOutput = newExporter.export(
            new SalesReport(lines),
            ReportFormat.TSV
        );

        assertEquals(oldOutput, newOutput);
    }
}
```

These comparison tests are **examples of how to verify**, not a report of tests executed in a repository. Matching results on **two representative inputs** do not prove full equivalence: you still need to check multiple lines, overflow boundaries, invalid data, encoding, locale, and all callers.

### 11.4. What Is Proven, and What Is Not?

| Verification | Proven within test scope | Not proven |
| --- | --- | --- |
| TEXT/TSV expected string | Output for selected cases | That all versions/locales/inputs are right |
| Old vs. new parity | Both implementations match on some behaviors | No breaking change in public API |
| Missing renderer | No silent fallback used | That production DI configuration is always right |
| List snapshot | Caller cannot mutate list via the example alias | All arbitrary elements are deeply immutable |
| Overflow | One overflowing addition case is blocked | Absence of every kind of arithmetic error |
| Render two formats | Same data can use two algorithms | That renderers with external I/O or cache are always thread-safe |

**Do not delete old tests as soon as new tests pass.** Keep enough contract tests during migration and confirm consumers have switched over properly.

## 12. Distinguishing Two Truly Independent Hierarchies

Not every pair of corresponding hierarchies should be merged.

For example, in an application:

- `ApiCustomerDto` and `CustomerMapper` are designed to isolate the external API schema.
- `CreateOrderCommand` and `CreateOrderHandler` separate an **immutable message** from **execution behavior with dependencies**.
- An AST node hierarchy and a visitor hierarchy may be an **intentional choice** to group operations over nodes.
- A set of domain entities and a set of persistence adapters protect different boundaries.

In these situations, adding a new kind may legitimately require adding both the data type and its processing component. **One-to-one correspondence is not a smell by itself.**

### 12.1. What Conditions Should Be Checked?

- **Are there two independent responsibilities?** Does the data have its own invariants and lifecycle? Does the handler need its own dependencies or transactions?
- **Is the boundary valuable?** Does the DTO/adapter isolate an external schema? Does the repository decouple domain from persistence?
- **Can the contracts be verified separately?** Are there tests for both data and behavior?
- **Are multiple implementations needed for one data type?** Can one message be handled differently by environment or version?
- **Is adding a class pair an accepted extension protocol?** Is there documentation and tooling to help generate pairs?
- **If merged into one class, would it drag I/O, SDKs, permissions, or transactions into the domain?**

For example, moving `CreateOrderHandler`'s logic into `CreateOrderCommand` just to eliminate a class pair would force the command to know about repositories, payment gateways, and transactions. That design could be worse.

### 12.2. Visitor: Accepting Intentional Extension Trade-Offs

In the Visitor pattern, a set of nodes can run alongside `visitX` handlers. When adding a new node, visitors must be revisited. This is a **trade-off**: adding a new node type is harder, while adding a new operation over a stable set of nodes can be convenient.

If the system frequently adds nodes, Visitor can become a burden. If the node set is mostly stable and the team often adds new operations, Visitor can be beneficial.

Evaluate by the **actual axis of change**, not by slogans like "Visitor is good" or "Visitor always creates parallel hierarchies."

## 13. Two Independent Axes of Variation and Combinatorial Explosion

A related but distinct hazard: **two independent axes are merged into a product inheritance tree**.

For example, reports have:

- Business kind: SALES, INVENTORY.
- Format: TEXT, TSV, MARKDOWN.

If you create one class per combination:

```text
SalesTextReport
SalesTsvReport
SalesMarkdownReport
InventoryTextReport
InventoryTsvReport
InventoryMarkdownReport
```

then the number of types can grow as **number of business kinds × number of formats**. That is *combinatorial explosion* rather than strictly a one-to-one hierarchy pair, though it has the same common cause: using inheritance to represent independent axes.

### One Way to Separate Axes

- `SalesReport`, `InventoryReport`: separate data/domain types if their structures and invariants are genuinely different.
- `TextRenderer`, `TsvRenderer`, `MarkdownRenderer`: display formatting can use an appropriate read model or projection.
- A service selects the renderer or how data is converted into the view model.

**Do not force every report type into one giant DTO with dozens of nullable fields.** If Sales and Inventory are truly different, you may need two domain models and a narrowly scoped projection/renderer contract.

### Two-Axis Graph

```mermaid
flowchart LR
    S["Sales data"] --> P["ReportProjection"]
    I["Inventory data"] --> P
    P --> T["TextRenderer"]
    P --> V["TsvRenderer"]
    P --> M["MarkdownRenderer"]
```

The diagram is only an option when the projection has **genuine shared semantics**. If Sales and Inventory formatting differ completely, keeping separate renderers can be better than a confusing generic hierarchy.

## 14. Different Refactoring Options

There is no single formula like "replace with Strategy."

| Actual diagnosis | Option to consider | What to protect |
| --- | --- | --- |
| Two subclasses only carry the same type code | **Collapse Hierarchy / Replace Subclass with Fields** | Are subtype invariants and behavior really different? |
| Behavior belongs entirely to the other class's data | **Move Method** | Do not pull policy/I/O into the wrong place |
| Variation is an independent algorithm | **Extract Policy / Strategy + Composition** | Single place to pick policy, clear algorithm contract |
| Parent and subclass exist only to reuse one formula | **Replace Inheritance with Delegation / Extract Method** | Do not create pointless forwarding wrappers |
| Two hierarchies share an owner and are always paired | **Merge responsibilities when sensible** | Do not merge independent boundaries |
| One hierarchy represents an external SDK contract | **Adapter / Anti-Corruption Layer** | Compatibility and limiting vendor leakage |
| A framework requires subclasses/visitors | **Keep the structure and improve contracts/tooling** | Do not break extension points |
| New types only differ by a simple enum | **Clear switch/lookup may suffice** | Do not build a plugin framework prematurely |
| Two independent axes of change | **Composition or separating axes** | Do not create a class for every combination |
| Structure is stable, few bugs, clear boundaries | **Leave as is** | Avoid refactoring that creates no value |

### 14.1. You Don't Always Need an Interface

For two simple internal formats, a method accepting `ReportFormat` and using `switch` can be easier to read than two renderer classes plus a registry:

```java
String render(SalesReport report, ReportFormat format) {
    return switch (format) {
        case TEXT -> renderText(report);
        case TSV -> renderTsv(report);
    };
}
```

If two helpers are short, share one owner, and do not need independent implementation swapping, this design can be **good enough**.

If each format needs an independent algorithm, owning unit, tests, or plugin, `ReportRenderer` and composition become more valuable.

Do not judge an option solely by the number of classes removed or lines of code.

### 14.2. Move Method Can Eliminate an Entire Hierarchy

If every `XProcessor` only calls a few operations on `XEntity` without its own dependencies, you can consider **moving behavior onto the entity** and no longer needing the processor hierarchy.

But if the processor owns repositories, networking, authorization, or transactions, moving it directly onto the entity can introduce **Misplaced Behavior** or **Inappropriate Intimacy**.

### 14.3. Composition Can Also Hide Tight Coupling

A "solution" like:

```java
final class TextDocument {
    private final TextExporter exporter;
}

final class TsvDocument {
    private final TsvExporter exporter;
}
```

can still force creating two classes every time a format is added. **Changing `extends` into a field does not solve the source of extension coupling.** You must inspect the axes of variation, contracts, and actual owners.

## 15. A Change Scenario to Test the Design

Suppose the team wants to add the **MARKDOWN** format.

### Before: Changes Can Spread Widely

1. Add `MarkdownSalesReport`.
2. Add `MarkdownSalesExporter`.
3. Edit the report factory.
4. Edit the exporter factory.
5. Edit places aware of subtypes and type codes.
6. Add matching-pair, mismatched-pair, and output tests.

If step 4 is forgotten, the report can be created successfully yet fail to export.

### After: One Data Type and Independent Renderers

1. Confirm MARKDOWN requirements, character escaping, and format contract.
2. Add a `MARKDOWN` value to `ReportFormat`.
3. Write a renderer handling the same `SalesReport`.
4. Register the renderer at the composition root.
5. Add content, escaping, format-selection, and API compatibility tests if applicable.

**There is still work to do** to support a new feature, but there is no need to add a data subtype when the content has not changed.

### A Stronger Test: Changing the Total Formula

If the business changes how line amounts are calculated (for instance, a line-level discount), the place to edit belongs to the **data model/pricing policy**, not every renderer. If both TEXT and TSV simply call `report.totalVnd()`, they do not have to recalculate it in each class.

Conversely, changing tab delimiters, headers, or escaping should only affect the TSV renderer. That is a sign that **the axes of change have been cleanly separated**.

### When Does the New Design Fail?

If every renderer still holds a copy of the entire summation or business validation, the system has not truly clarified ownership. If adding a format forces edits to all report types because format codes were embedded into the domain, the coupling remains.

**Test two independent change scenarios**, not just the subtype-addition scenario.

## 16. Diagnosing via Dependency Maps and Change History

You can build a short profile for two hierarchies:

| Question | Evidence in the example |
| --- | --- |
| What are the two hierarchies? | `LegacySalesReport` and `LegacyReportExporter` |
| Subtype pairs? | Text–Text, Tsv–Tsv |
| Who selects the pair? | `LegacyExportFactory.forReport` |
| Are there runtime checks? | `instanceof` inside each exporter |
| Where do the two data subtypes differ? | Only in type, no distinct fields/invariants |
| How many places must a change edit? | Adding a format needs two classes + factory/callers |
| What if mismatched? | Runtime exception |
| Real axes of change? | Sales content vs. output format |
| Boundaries to preserve? | Output and public contracts if any |
| Proposal | One `SalesReport` + renderer chosen by format |
| Counter-evidence | External consumers depend on old subtypes or framework requires the hierarchy |

### 16.1. Finding Dependencies Without Jumping to Conclusions

In a real repository, you can use code search tools to look up:

- `extends LegacySalesReport` and `extends LegacyReportExporter`.
- `instanceof TextSalesReport` or casts to subclasses.
- Factories, DI registrations, plugin metadata, annotations, reflection.
- Concrete constructors at call sites.
- Public methods returning a concrete subtype instead of the parent type.
- Serialization discriminators using class names.

In the context of authoring this lesson, those search commands are **study methods**, not work performed on a repository.

### 16.2. Commit/PR History as Additional Evidence

A series of commits can show:

- Every time a new kind was added, two similarly named subclasses were added.
- A bug occurred because an exporter was missing for a report subtype.
- Two factories once had inconsistent format lists.
- A change to report content forced edits to many exporters even though formats did not change.
- There is an architectural reason for two hierarchies, such as a framework boundary or public contract.

**Do not claim "co-change = duplication" from statistics alone.** A feature PR legitimately touches code, tests, and docs together. You need to identify which changes reflect **two ways of expressing the same decision**.

## 17. Metrics Help Prioritize, Not Judge Alone

| Signal / metric | Helps detect | Limitation |
| --- | --- | --- |
| Number of name-paired subclasses | Likelihood that two hierarchies grow together | Similar names may be a valid convention |
| Frequency that adding subtype A drags subtype B | Coupling on extension | May be an intentional paired contract |
| Count of `instanceof`/casts between hierarchies | Runtime pairing, type risk | Protocol adapters sometimes need them |
| Number of factories/registries holding the same variant list | Duplicated type-code knowledge | Multi-layer wiring can be legitimate |
| Commits modifying both hierarchies | Co-change | Affected by squashing and PR structure |
| Bugs from missing pairs or mismatches | Real-world impact | Bug patterns must be inspected specifically |
| LOC and inheritance depth | Cost of understanding structure | Does not reflect responsibility alone |
| Cyclomatic/cognitive complexity in factory | Dispatch complexity | A clear switch may beat a complex registry |
| Number of consumers calling concrete subtypes | Breaking-change risk | External consumers are invisible to static search |
| Time to add a new variant | Actual extension cost | Depends on tests, process, and team skill |
| Rate of independent changes across two axes | Hint on whether to split axes | Needs enough data and business-reason context |

There is no rule like **"five class pairs means you must Collapse Hierarchy."** The signal can already be very strong when a production bug has happened due to a mismatch, even with only two pairs.

## 18. Risks When Changing Structure

### 18.1. Source, Binary, and Stored Data Compatibility

If `TextSalesReport` is a public type in a library, deleting the class or changing constructors can break external callers.

If legacy data was serialized using the subtype name as discriminator, switching to `SalesReport + ReportFormat` can affect how historical records are read.

You need to determine:

- Are there public Java APIs or legacy plugins?
- Does JSON/XML/DB store subtype names?
- Does code outside the repo instantiate old classes?
- Does any protocol distinguish formats by class name?
- Are adapters, deprecations, or versioned migrations needed?

**Refactoring inside an internal module** is different from a **breaking change to a published API**.

### 18.2. Exception Behavior and Failure Timing

Before refactoring, pairing `TextSalesReport` with `TsvSalesExporter` is rejected when calling `export()`.

After refactoring, an unregistered format is rejected immediately at `SalesReportExportService.export()`. That is reasonable handling in the example, yet **where the exception is thrown or the error type** may differ from the legacy API.

If consumers rely on a specific exception, you must protect that contract or plan the change.

### 18.3. Encoding, Locale, and Formatting

A TEXT or TSV renderer may involve:

- UTF-8 encoding, with or without BOM.
- LF/CRLF across platforms.
- Decimal separators, thousands separators, locale.
- Column order and headers.
- Escaping tabs, newlines, and control characters.
- Data that spreadsheet software might interpret as formulas.

In the example, SKU is tightly constrained, whereas real systems may accept user input. In that case, escaping and file generation must follow a **format contract**, not merely copy string concatenation.

### 18.4. State and Concurrency

Making a `Renderer` a singleton is only safe when the implementation holds no **per-render mutable state** or has proper synchronization.

The example uses a local `StringBuilder` per call. If a real renderer keeps mutable fields such as `currentReport`, `buffer`, or `currentLocale` across requests, composition does not eliminate race conditions.

### 18.5. Side Effects When Output Is More Than a String

Rendering PDFs, uploading files, or sending emails can involve I/O, filesystems, networking, and transactions. If previously an exporter both rendered and saved a file, splitting into a pure renderer + file-writing adapter must preserve:

- Timing and number of writes.
- Valid paths/destinations and access permissions.
- File naming, idempotency, and error handling.
- Auditing/metrics and retry behavior.
- Format controls and sensitive-data protections.

**Do not assume Move Method and composition preserve side effects automatically**; integration tests matching real scope are required.

### 18.6. Over-Generalizing After Removing Hierarchies

A registry with 30 generic type parameters, reflection, and plugin auto-scanning can be more complex than two clear `if` statements. Keep the design **proportional to the real number of variants** and confirmed extension requirements.

## 19. Step-by-Step Safe Refactoring Process

An applicable workflow:

1. **Scope the two specific hierarchies.** Record parent classes, subclasses, creation sites, and callers.
2. **Build a pair matrix.** Identify one-to-one, one-to-many, or many-to-many relationships; are there casts or runtime conditionals?
3. **Confirm responsibility boundaries.** Do data, policy, presentation, integration, or domain have separate reasons to change?
4. **Read public/framework contracts.** Find subtypes used by deserialization, reflection, plugins, or external consumers.
5. **Capture legacy behavior.** Test outputs, invalid inputs, exceptions, ordering, overflow, I/O, and existing cases.
6. **Try an extension scenario.** Design-test adding a new kind and see which places would require edits.
7. **Pick the smallest useful change.** It could be removing fake data subtypes, extracting policy, moving a method, or keeping the hierarchy.
8. **Migrate callers incrementally.** If a legacy API exists, use an adapter or approved migration plan.
9. **Review tests and structure.** Were exceptions lost, formats altered, or new Middle Man or Data Clumps introduced?
10. **Verify runtime behavior where relevant.** Serialization, DI, plugins, I/O, transactions, and performance.
11. **Evaluate the stopping point.** Adding a variant no longer forces meaningless paired classes; owners are clear; behavior and contracts are protected.
12. **Lock down scope.** Do not keep building a generic framework without demonstrated need.

### Decision Flowchart

```mermaid
flowchart TD
    A["See two hierarchies with matching subclass pairs"] --> B{"Does adding a kind in A force adding a kind in B?"}
    B -->|"No"| C["May just be similar names; investigate further"]
    B -->|"Yes"| D{"Do the two hierarchies have genuinely independent responsibilities and boundaries?"}
    D -->|"Yes"| E["Keep if the contract adds value; improve tooling/contracts"]
    D -->|"Unclear"| F["Inspect owners, callers, tests, history, and is-a"]
    F --> D
    D -->|"No"| G{"Is one axis of variation being represented twice?"}
    G -->|"Yes"| H["Try collapsing one hierarchy, composition/policy"]
    G -->|"No"| I["Try Move Method or separating two independent axes"]
    H --> J["Test outputs, errors, API, legacy data, and runtime"]
    I --> J
    E --> J
    J --> K{"Coupling reduced, behavior intact, cost reasonable?"}
    K -->|"Yes"| L["Stop and document remaining risks"]
    K -->|"No"| M["Revisit the structure or keep the old design"]
```

Worth remembering: **leaving it as is** is also a valid conclusion if the two hierarchies protect distinct contracts and the extension cost was accepted deliberately.

## 20. Relationship to Other Code Smells

| Code smell | Relationship to Parallel Inheritance Hierarchies |
| --- | --- |
| **Duplicate Code** | Two hierarchies or factories express the same type code or variant-selection rule |
| **Shotgun Surgery** | Adding or editing a variant forces edits across multiple places lacking independent responsibilities |
| **Feature Envy** | Exporter reads deeply into a report subtype's data and depends on its internals |
| **Misplaced Behavior** | Intrinsic calculations of the report sit in the exporter, or vice versa |
| **Inappropriate Intimacy** | Exporter knows the matching data type's subclass, fields, or private lifecycle |
| **Middle Man** | One hierarchy merely forwards to the other with no contract of its own |
| **Large Class** | Factory/registry aggregates every variant and report type, bloating over time |
| **Long Method** | One method picks pairs and handles many formats across hundreds of branches |
| **Long Parameter List / Data Clumps** | Shared data passed piecemeal when replacing inheritance |
| **Primitive Obsession** | Using `String type` across two factories instead of a meaningful format type |
| **Mutable Data / Global Data** | Paired classes share state or mutable registries, making implementation swaps hard |
| **Premature Generalization** | Turning two hierarchies into a massive plugin framework with no real need |
| **Lazy Class** | Empty subclasses carrying only a format tag, adding cost with little value |
| **Repeated Conditionals** | The same format list handled across multiple factories, controllers, and renderers |

These signals can appear together, so you must isolate the **root cause** and choose the scope of the fix. Removing one hierarchy while duplicating business formulas in every renderer may simply **transform the code smell**.

## 21. Common Misconceptions

1. **"Two hierarchies with similar class names are definitely a smell."** They may be two boundaries that belong apart.
2. **"Adding two classes for a new feature means the design is wrong."** A command and handler or DTO and adapter can be legitimate.
3. **"Every subclass must be deleted."** Subtyping with clear contracts and LSP still has value.
4. **"Turning `extends` into a field means you used composition properly."** If you still must create two paired classes and edit both factories, the coupling may remain.
5. **"Putting all exporter behavior into the report is the solution."** It can make the domain depend on formats, SDKs, I/O, or UI.
6. **"An enum and a switch are always better than Strategy."** With complex independent algorithms, Strategy can be clearer.
7. **"Strategy is always better than switch."** With a few stable branches, an interface and registry can be overkill.
8. **"Co-change is always Shotgun Surgery."** A real requirement can legitimately touch multiple components.
9. **"No bugs means no diagnosis needed."** A smell may be a dormant maintenance risk, though it may also not yet warrant priority.
10. **"Reducing LOC is the main goal."** Clear ownership and change cost matter more.
11. **"One renderer can accept any data type via `Object` and cast it."** That merely pushes the pairing problem to runtime.
12. **"Creating one shared DTO with many nullable fields merges the two hierarchies."** It can destroy invariants and semantics.
13. **"A registry that auto-discovers implementations via reflection is always flexible."** It can increase debugging, wiring, and security difficulties.
14. **"`List.copyOf` guarantees deep immutability for every element."** It only copies the list structure, not mutable objects inside.
15. **"Passing unit output tests means the old API can be deleted."** You must check external consumers, plugins, serializers, and compatibility.
16. **"Changing the template and changing the pricing formula together is just refactoring."** Those are two separate kinds of changes.
17. **"A new format never requires changing data."** Sometimes a format demands valid new business data; just prove the need instead of creating empty subtypes.
18. **"Adding a format should only touch one file."** Enum/wiring/tests/docs may legitimately change; the goal is removing unnecessary paired-class coupling.
19. **"Visitor is always a bad Parallel Inheritance Hierarchy."** Visitor has trade-offs chosen according to the real extension axis.
20. **"DTOs and domain entities should be merged if they correspond one-to-one."** That can break API and domain boundaries.
21. **"Every type value must have a subclass."** Many differences are data, policies, or enums, not is-a relationships.
22. **"Having pairing tests means the structure is fine."** Tests reduce risk but do not eliminate the cost of synchronizing two hierarchies.
23. **"A new kind doesn't need invalid-value tests."** Unsupported formats and wiring errors must fail explicitly.
24. **"Counting classes is enough to decide on refactoring."** You need evidence about responsibilities, dependencies, and history.
25. **"A tiny class holding just a subtype tag is always valuable."** If it only represents an existing format, it may be a Lazy Class or Speculative Generality.

## 22. Applied Exercises

### Scenario A — Two Report Hierarchies

A codebase has:

```text
BaseReport
  ├── TextReport
  ├── TsvReport
  └── MarkdownReport

BaseExporter
  ├── TextExporter
  ├── TsvExporter
  └── MarkdownExporter
```

Each exporter accepts only its corresponding report subtype.

**Questions:**

1. Does the report data differ in invariants or only in output format?
2. How many pairing points must be updated when adding JSON?
3. Must each exporter cast or check `instanceof`?
4. If sharing `ReportData` and renderers, what must be verified before and after?
5. Do any public APIs or serialized data depend on the subtypes?

**Hint:** try creating one report exported to two different formats without changing its content.

### Scenario B — Command and Handler

```java
record CreateInvoiceCommand(String orderId) {}
final class CreateInvoiceHandler {
    // Coordinates repository, transaction, and policy.
}
```

When adding refunds, the team creates `RefundCommand` and `RefundHandler`.

**Questions:**

1. Are these two hierarchies in the technical sense, or just a paired naming convention?
2. Are command data and handler responsibilities independent?
3. If the handler were moved into the command, what dependencies and side effects would be pulled into the data?
4. Should you keep the pair and clarify the contract/DI instead of merging them?
5. Which metrics could help evaluate real extension cost?

### Scenario C — AST and Visitor

A language parser has `Expression` with subtypes `Add`, `Multiply`, `Literal` and multiple visitors such as `EvaluationVisitor` and `PrettyPrintVisitor`.

**Questions:**

1. When adding a `Divide` node, what must be modified?
2. If visitors are added more often than nodes, what benefits can Visitor bring?
3. If the node set changes weekly, will visitor maintenance cost be high?
4. Are sealed hierarchies, pattern matching, or another representation needed?
5. Which contract tests protect evaluation and formatting?

### Scenario D — Adapter Between API and Domain

A team has `UserCreatedEvent` and `UserCreatedEventMapper`; adding a new event usually requires a new mapper to protect the domain from partner schemas.

**Questions:**

1. Do the two classes have independent reasons to change?
2. Does the mapper protect a schema boundary and validation, or merely forward fields?
3. If merged, would the domain depend on external SDKs/schemas?
4. Can boilerplate be reduced with tooling while keeping the boundary?
5. When does this pair become Middle Man or Premature Generalization?

### Scenario E — Two Axes Creating a Combinatorial Product

An application has two report types SALES/INVENTORY and three formats TEXT/TSV/MARKDOWN, creating six subclasses such as `SalesTextReport` and `InventoryTsvReport`.

**Questions:**

1. How many classes would exist if you add report type RETURNS and format HTML?
2. Which two axes are being mixed?
3. Can domain data be separated from renderers via composition?
4. If Sales and Inventory have very different structures, what meaningful projection or interface is needed?
5. When should you pick a simple switch over multiple renderer classes?

### Scenario F — Refactoring Changes Exported Data

Before moving the code, TSV exported `sku`, `qty`, `unitPriceVnd`, and `lineTotalVnd` with LF. After refactoring, the new renderer uses CRLF and locale-formatted numbers.

**Questions:**

1. Is this a purely structural refactoring?
2. How could consumers of the TSV file be affected?
3. Which characterization tests must preserve the legacy format?
4. If you want to change the format, what versioning or contract is needed?
5. Why is testing only the total amount insufficient?

### Capstone Exercise — Parallel Inheritance Hierarchies Assessment Sheet

Pick two suspicious hierarchies in a hypothetical project and complete:

| Investigation item | What to record |
| --- | --- |
| Hierarchy A and hierarchy B | Parent class names, list of subtypes |
| Corresponding pairs | One-to-one, one-to-many, or many-to-many? |
| Creation and pairing sites | Factory, registry, DI, switch, cast, reflection |
| Responsibilities | Data, policy, presentation, transport, persistence |
| Evidence of growing together | Commits/PRs, tests, bugs, kind-addition rules |
| Counter-evidence | API, plugin, Visitor, Command–Handler, DTO–Adapter |
| Current risks | Type mismatch, duplicate rules, Shotgun Surgery, coupling |
| Contracts to preserve | Public API, encoding, errors, outputs, I/O, data migration |
| Change scenario test | Add subtype, edit intrinsic rule, change output |
| Recommendation | Keep / Move Method / Collapse / Strategy–Composition |
| Tests | Characterization, contract, boundary, wiring, integration |
| Metrics | Co-change, cast count, factory count, bugs, extension time |
| Stopping criteria | Clear owners, no redundant pairs needed, behavior intact |

Conclude with **PARALLEL HIERARCHY WORTH REFACTORING / INTENTIONAL PAIR TO KEEP / NEED TO SEPARATE TWO AXES / INSUFFICIENT EVIDENCE** and state one concrete future change that will help validate the decision.

## Key Takeaways

**Parallel Inheritance Hierarchies are suspicious when every new subtype in one inheritance tree forces a corresponding subtype in another tree, even though both merely express the same axis of variation.** Look for **paired classes, parallel factories, casts/`instanceof`, and evidence of growing together**; then compare responsibilities, callers, tests, and history to confirm whether this is unnecessary coupling or a valuable boundary. In many cases, **a data model + composed policies/renderers** or **Move Method/Collapse Hierarchy** is clearer, yet you should not remove Command–Handler, DTO–Adapter, or Visitor pairs simply because they travel together. The goal is **every decision having a clear owner, low-risk extension, and protected behavior**, not reducing class count by a mechanical formula.
