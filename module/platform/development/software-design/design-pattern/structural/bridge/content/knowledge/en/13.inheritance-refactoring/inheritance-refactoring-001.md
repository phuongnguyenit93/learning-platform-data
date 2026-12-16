# Identifying an Inheritance Tree Simultaneously Encoding Two Dimensions of Variation

An inheritance tree can start simple, yet gradually become difficult to extend when each subclass represents **a combination of two independent choices**. For example, a reporting system has multiple report types such as summary and audit, while also having multiple formats such as HTML and Markdown. If each combination is encoded as a separate subclass, the inheritance tree is merging two dimensions of variation into the same hierarchy.

This is a sign to consider the **Bridge** design pattern. Bridge separates the high-level functionality from the implementation into two distinct type hierarchies, then connects them via composition. Before refactoring, it is necessary to accurately identify the two dimensions, the classes representing combinations, and the areas where source code is duplicated or cross-dependent.

## 1. Look at Class Names to Find Combinations

Start from the leaf classes in the inheritance tree. Class names often contain two parts with different meanings:

- One part describes the **business functionality or concept**: Summary, Audit, Invoice, Notification.
- One part describes the **technology or execution mechanism**: Html, Markdown, Pdf, Email, Sms.

For example, the following classes may be a sign of two dimensions of variation:

| Class | Functional Dimension | Implementation Dimension |
|---|---|---|
| SummaryHtmlReport | Summary report | HTML |
| SummaryMarkdownReport | Summary report | Markdown |
| AuditHtmlReport | Audit report | HTML |
| AuditMarkdownReport | Audit report | Markdown |

A class name combining two concepts does not automatically prove the design has a problem. What needs to be verified is whether those two parts can change relatively independently. If adding a new report type means rewriting the business rules of each renderer, or adding a new renderer forces creating a report class for every existing type, the class tree may be encoding two dimensions.

## 2. Identify via a Combination Matrix

Write the variants into two separate lists and place them in a matrix. Using the reporting example:

| Report Type | HTML | Markdown |
|---|---|---|
| Summary | SummaryHtmlReport | SummaryMarkdownReport |
| Audit | AuditHtmlReport | AuditMarkdownReport |

Each cell is a combined class. If there are 3 report types and 4 formats, this design could require up to:

\[
3 \times 4 = 12 \text{ combined classes}
\]

When adding a report type, we must consider adding one class for each format. When adding a format, we must consider adding one class for each report type. The number of classes grows as the product of the number of variants in the two dimensions.

The matrix also helps identify unsupported combinations. Bridge does not force an application to allow every cell. If a report type cannot be exported in a certain format, a factory or business rule can reject that combination. What must be avoided is using a separate class for every cell simply because the two dimensions are merged into inheritance.

## 3. Observe the Inheritance Tree, Not Just Class Names

Two dimensions can be mixed in different tree shapes.

### Flat tree: each leaf class represents a combination

~~~mermaid
classDiagram
    class Report
    class SummaryHtmlReport
    class SummaryMarkdownReport
    class AuditHtmlReport
    class AuditMarkdownReport

    Report <|-- SummaryHtmlReport
    Report <|-- SummaryMarkdownReport
    Report <|-- AuditHtmlReport
    Report <|-- AuditMarkdownReport
~~~

In a flat tree, leaf classes often repeat a naming structure following a pattern. When a new report type or format appears, the number of leaf classes that need to be added grows along the other dimension.

### Multi-level tree: one dimension sits in intermediate classes

~~~mermaid
classDiagram
    class Report
    class HtmlReport
    class MarkdownReport
    class HtmlSummaryReport
    class HtmlAuditReport
    class MarkdownSummaryReport
    class MarkdownAuditReport

    Report <|-- HtmlReport
    Report <|-- MarkdownReport
    HtmlReport <|-- HtmlSummaryReport
    HtmlReport <|-- HtmlAuditReport
    MarkdownReport <|-- MarkdownSummaryReport
    MarkdownReport <|-- MarkdownAuditReport
~~~

In a multi-level tree, `HtmlReport` and `MarkdownReport` encode the format dimension in the intermediate classes; the subclasses below encode the report type. If the order is swapped, the report type can sit in the intermediate classes and the format in the leaf classes. Regardless of how it is arranged, when adding a variant in the second dimension, we still have to extend beneath each branch of the first dimension.

Do not just count inheritance levels. Ask what reason for change each level is describing. If a class must both understand business content rules and generate syntax for a specific format, two responsibilities may be residing together in a single branch.

## 4. Look for Signs of Code Duplication and Cross-Dependencies

Class names and diagrams are only the starting point. Open the leaf classes and compare method bodies. The following signs often indicate that two dimensions are mixed:

- `SummaryHtmlReport` and `AuditHtmlReport` have the same HTML tag generation code, differing only in data or content.
- `SummaryHtmlReport` and `SummaryMarkdownReport` repeat the way report data is retrieved, but differ in output rendering.
- A single class contains both the report's business rules and calls to the HTML/PDF library.
- Adding a format requires modifying multiple existing report classes.
- Adding a report type requires copying formatting code from other classes.
- The client or factory has to check concrete class names to decide how to export.

For example, if every HTML class contains code creating `h1` and `p` tags, the rendering logic may belong to a shared renderer. If each format independently calculates revenue, filters transactions, or applies audit rules, the business logic is being duplicated on the implementation side.

A practical test is to compare two changes:

1. Add `ComplianceReport`. Which classes must be created or modified?
2. Add `JsonRenderer`. Which classes must be created or modified?

If both changes require creating combined classes for every variant in the other dimension, the inheritance tree reflects the product of the two dimensions.

## 5. Java Example: Subclasses Merging Report Type and Format

The following code illustrates the old design. Each class both determines the business content and formats the content into HTML or Markdown.

~~~java
abstract class Report {
    public abstract String export();
}

final class SummaryHtmlReport extends Report {
    @Override
    public String export() {
        String title = "Summary Report";
        String content = "Revenue increased by 8%.";
        return "<h1>" + title + "</h1><p>" + content + "</p>";
    }
}

final class AuditHtmlReport extends Report {
    @Override
    public String export() {
        String title = "Audit Report";
        String content = "There are 3 transactions to review.";
        return "<h1>" + title + "</h1><p>" + content + "</p>";
    }
}

final class SummaryMarkdownReport extends Report {
    @Override
    public String export() {
        String title = "Summary Report";
        String content = "Revenue increased by 8%.";
        return "# " + title + "\n\n" + content;
    }
}

final class AuditMarkdownReport extends Report {
    @Override
    public String export() {
        String title = "Audit Report";
        String content = "There are 3 transactions to review.";
        return "# " + title + "\n\n" + content;
    }
}
~~~

Read the classes along both the rows and columns of the matrix:

- Along the rows: the two summary report classes share the same title and content, but differ in how they are rendered.
- Along the columns: the two HTML classes use the same tag structure, but the content comes from two different report types.
- Each leaf class contains both business data and formatting code. Changes in one dimension can spill over into classes belonging to the other dimension.

This is not merely an issue of class count. Each class has two reasons to change: report rules change according to business needs, and export formatting changes according to format requirements. When those two reasons are placed together in one inheritance tree, extending one often entails modifying unrelated code.

## 6. Distinguish a Valid Inheritance Tree from One Merging Two Dimensions

Not every tree with many subclasses needs Bridge. Inheritance remains appropriate when subclasses only represent variants along a single dimension and have a clear substitutability relationship.

| Indicator | Single Dimension of Variation | Two Merged Dimensions |
|---|---|---|
| Subclass meaning | Each class is a specialized kind of the same concept | Each class is a combination of two choices |
| Reason for change | Primarily one group of requirements | Two independent groups of requirements |
| Adding a variant | Add one class in the same tree | Must add a combined class for each variant of the other dimension |
| Duplicated code | May exist in a few subclasses | Usually repeats along rows or columns of the matrix |
| Technology coupling | Abstraction may not need to know specific technologies | Business classes often contain code for each technology |

For example, `SavingsAccount` and `CheckingAccount` can be valid subtypes of `Account` if they only represent account types with substitutable behavior. However, if the application creates `SavingsAccountSql`, `SavingsAccountInMemory`, `CheckingAccountSql`, and `CheckingAccountInMemory`, the class names indicate there may be two dimensions: account type and storage mechanism. Reasons for change and combinability should be checked before deciding to use Bridge.

## 7. Use Two Tests to Confirm Independence

### Change test

Describe a new requirement for each dimension:

- **Business dimension:** Add a new report type with its own rules and data.
- **Implementation dimension:** Add a new output format.

Then check whether each change can be made within the type hierarchy of its own dimension. If adding a renderer forces modifying `SummaryReport` and `AuditReport`, the abstraction may depend on the technology. If adding a report type forces modifying each renderer, the renderer may know too much about the business logic.

### Combination test

Ask whether the variants can be paired in multiple ways. If the same report type can be exported to HTML or Markdown, and the same renderer can handle multiple report types, the two dimensions are combinable. If the choices are strictly bound by a single rule, they may not be two independent dimensions.

These two tests complement each other. There can be two different reasons to change without a need for combination; there can also be many combinations where each combination has its own distinct business rules. Do not apply Bridge solely because you see a matrix with many cells.

## 8. Reorganization Direction Once Two Dimensions Are Confirmed

When the inheritance tree genuinely merges two dimensions, identify the roles before modifying the code:

| Current Part | Question to Answer | Organization Direction in Bridge |
|---|---|---|
| Superclass `Report` | What high-level operations does the client need? | Keep as the abstraction |
| Business variants | Which content or rules differ? | Create refined abstractions such as `SummaryReport`, `AuditReport` |
| Repeated HTML/Markdown code | Which representation changes independently? | Move into an implementor contract such as `ReportRenderer` |
| Specific formatting snippets | How does each technology produce output? | Create `HtmlRenderer`, `MarkdownRenderer` |
| Instantiation site of combined classes | Who decides how to pair report type and renderer? | Move the decision into a factory or composition root |

The target shape can be:

~~~mermaid
classDiagram
    class Report {
        <<Abstraction>>
        -ReportRenderer renderer
        +export() String
        #title() String
        #content() String
    }
    class SummaryReport
    class AuditReport
    class ReportRenderer {
        <<Implementor>>
        +render(title, content) String
    }
    class HtmlRenderer
    class MarkdownRenderer

    Report <|-- SummaryReport
    Report <|-- AuditReport
    ReportRenderer <|.. HtmlRenderer
    ReportRenderer <|.. MarkdownRenderer
    Report --> ReportRenderer : composition
~~~

In this structure, `Report` holds a `ReportRenderer` and delegates rendering. `SummaryReport` and `AuditReport` focus on business content. `HtmlRenderer` and `MarkdownRenderer` focus only on producing output. The client or factory creates allowed combinations.

## 9. Warning Signs When Reviewing a Codebase

- **Class names made of two joined parts.** For example `PdfInvoice`, `HtmlInvoice`, `EmailAlert`, or `SmsAlert`. Check which part is the business concept and which is the technology.
- **A subclass appears across every branch.** If adding `Json` requires creating `SummaryJson`, `AuditJson`, and `ComplianceJson`, the format dimension may be coupled to the business dimension.
- **Every subclass includes the same library.** If multiple report classes call the same HTML library, that part can be extracted into an implementor.
- **Changing one dimension forces editing the other.** This is a stronger signal than class count alone.
- **Multiple conditional branches by technology type.** For example, `if (format == HTML)` inside every business class indicates the abstraction knows about concrete implementors.
- **Clients directly instantiate combined classes.** If many places must know about `SummaryHtmlReport` or `AuditMarkdownReport`, wiring decisions are leaking outward.

When reviewing, examine both class names and method bodies. A project might not use compound names like `SummaryHtmlReport`, yet still merge two dimensions via conditional branches and configuration fields within the same class.

## 10. When Not to Split with Bridge Yet

There are situations where a combined inheritance tree can still be a reasonable choice:

- The two choices cannot practically change independently because business rules bind them together.
- There are only a few fixed combinations, with no plans to add variants along both dimensions.
- The combined classes have genuinely different business behavior, not just data and formatting.
- Splitting into two type hierarchies would create hard-to-understand abstractions or implementors without reducing coupling.

In such cases, keeping explicit classes may be simpler. Bridge is useful when the two dimensions have separate reasons to change and need to be extended without recreating every combination.

## 11. Self-Check

**Scenario A:** The codebase has `PdfInvoice`, `HtmlInvoice`, `PdfReceipt`, and `HtmlReceipt`. What could the dimensions of variation be?

**Hint:** `Invoice` and `Receipt` form the functional dimension; `PDF` and `HTML` form the presentation dimension. Check whether invoice/receipt content can be independent of the format and whether renderers can be shared across multiple document types.

**Scenario B:** The application has `LocalFileReport`, `RemoteFileReport`, and `CachedFileReport`. Is there enough evidence to conclude this requires Bridge?

**Hint:** Not yet. These names may simply represent data-retrieval strategies for the same report type—meaning a single dimension of variation. Look for another independent dimension and a separate reason to change before choosing Bridge.

**Scenario C:** Adding `JsonRenderer` forces the team to create `SummaryJsonReport`, `AuditJsonReport`, and `ComplianceJsonReport`. What is this a sign of?

**Hint:** The format is being encoded together with the report type in combined classes. If the dimensions are truly independent, `ReportRenderer` can be separated from the `Report` hierarchy and connected via composition.

**Scenario D:** An audit report type is legally required to be exported as PDF, whereas other reports can be exported as HTML or Markdown. Must every combination be supported after using Bridge?

**Hint:** No. Bridge separates dimensions so they can evolve independently; a factory or business rules can still restrict which combinations are permitted.

When identifying an inheritance tree that simultaneously encodes two dimensions of variation, list the leaf classes, classify each part of their names by responsibility, build a combination matrix, and test two independent changes. Only when there are two separate reasons to change and a valid need for combination should you consider splitting into an abstraction and an implementor connected via composition.
