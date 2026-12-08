# Evaluating Cohesion and Capability Gaps Before Grouping Services Into a Family

A common mistake when learning **Abstract Factory** is seeing a few services on the same platform and immediately placing them under one factory. For example, because you have `CloudEmailService`, `CloudCacheService`, and `CloudPaymentService`, you create `CloudServiceFactory` to instantiate all three. The fact that they all run in the cloud **does not prove they form a meaningful product family**.

In the **Application Scenarios** chapter of the **Learning about Abstract Factory in Design Patterns** module, this lesson focuses on an architectural decision required **before writing a factory interface**: whether the services truly cohere in purpose, collaboration capability, and lifecycle; and whether the variants possess sufficient capability to honor the same contract.

Abstract Factory is useful when a client needs **a set of related, compatible products that can be swapped for another set without modifying shared logic**. Grouping services with unrelated capabilities and rates of change turns the factory into a catch-all dumping ground, obscures real differences, and causes small changes to ripple across many parts of the system.

## 1. Properly Defining a "Product Family"

Abstract Factory has two classification dimensions:

- **Product type:** a role needed by the client, such as `HeaderRenderer`, `TableRenderer`, `ReportAssembler`.
- **Product family:** a compatible set of implementations for those types, such as the HTML report export suite or the plain-text report export suite.

| Component | HTML Family | Plain-Text Family |
| --- | --- | --- |
| `HeaderRenderer` | `HtmlHeaderRenderer` | `TextHeaderRenderer` |
| `TableRenderer` | `HtmlTableRenderer` | `TextTableRenderer` |
| `ReportAssembler` | `HtmlReportAssembler` | `TextReportAssembler` |
| Factory | `HtmlReportFactory` | `TextReportFactory` |

All three product types participate in **one report export workflow**. Fragments produced by header and table must be in a format the assembler understands. Taking an HTML header and combining it with a text assembler can produce invalid output. That is a **genuine collaboration requirement**, a strong indicator to consider Abstract Factory.

Conversely, `EmailSender`, `CacheClient`, and `PaymentGateway` can be implemented by different providers and still function properly. If no constraint requires switching **all of them together**, placing all of them into one factory merely because they share "the same provider" creates a poorly cohesive family.

**First rule:** A family must be defined by **compatibility relationships and usage goals**, not merely by provider name, source folder, or shared underlying technology.

## 2. Across Which Dimensions Should Cohesion Be Evaluated?

Do not merely ask, "Do these services share a theme?". Examine a concrete business flow and look for evidence of relationships:

| Evaluation Dimension | Diagnostic Question | Sign of Strong Cohesion |
| --- | --- | --- |
| **Business purpose** | Do the products together serve a single client task? | Header, table, and assembler together build one report |
| **Cross-product compatibility** | Is there a rule requiring them to share format/protocol/context? | HTML assembler accepts HTML fragments |
| **Synchronized substitution** | When switching variants, must the client swap the whole group? | Switching from HTML to text reports requires swapping both renderers and assembler |
| **Lifecycle and configuration** | Do they share a processing session, locale, schema, or session context? | Renderers share the same report export configuration |
| **Behavioral contract** | Can every family fulfill the same core operations with matching semantics? | All produce a header, data table, and assembled report |
| **Rate of change** | Do product types often change together for one requirement? | Changing report structure can impact header, table, and assembler |

Not every dimension needs to be strong. **Mandatory compatibility** and **synchronized substitutability** are typically the two core signals: if individual services can be selected independently and need no coordination through a shared contract, the benefit of Abstract Factory drops sharply.

### 2.1. Examining dependencies through a usage flow

Example reporting application:

```mermaid
flowchart TD
    U["User selects report format"] --> C["ReportClient"]
    C --> F["ReportFactory"]
    F --> H["HeaderRenderer"]
    F --> T["TableRenderer"]
    F --> A["ReportAssembler"]
    H --> P["Header fragment"]
    T --> Q["Table fragment"]
    P --> A
    Q --> A
    A --> R["Complete report"]
```

Header and table are not merely "both renderers." Their outputs must match the **formatting rules** expected by the assembler. Switching from HTML to text is therefore a pipeline-wide decision.

### 2.2. Running an elimination check

Ask: **If we swap just one service to a different provider while keeping the rest unchanged, does the system still work correctly without extra adapters or special conditionals?**

- If **no**, because of tight constraints on format, transaction, resource context, or protocol, grouping them into a family has a sound basis.
- If **yes**, and swapping individual services independently is also a common need, consider separate factories, Strategy, or per-service dependency injection.

This is an architectural test to uncover collaboration relationships, **not a mathematical proof** that Abstract Factory must be used.

## 3. Capability Matrix: Does One Interface Truly Fit?

Two families both providing `TableRenderer` may **differ in capability**. For HTML and text reports, an initial matrix might look like:

| Capability | HTML | Plain Text | Design Decision |
| --- | --- | --- | --- |
| Render title | Yes | Yes | Include in shared contract |
| Render list of data rows | Yes | Yes | Include in shared contract |
| Assemble a complete report | Yes | Yes | Include in shared contract |
| Emphasize text formatting | Yes, via tags/CSS | Limited by text medium | Standardize only needed semantics or keep separate |
| DOM/JavaScript interactivity | Can be supported | No | Keep outside shared contract or split capability |
| Clickable links in browser | Can be supported | Depends on text viewer | Do not make a shared promise without shared semantics |
| Output is HTML markup | Yes | No | Family detail; shared client makes no assumption |

If `renderInteractiveChart()` is put onto the shared `TableRenderer`, the text class may be forced to throw `UnsupportedOperationException`. That signals the interface was designed around **one variant's capabilities**, not the intersection of the families' behaviors.

Three types of differences must be distinguished:

1. **Different ways to deliver the same capability:** HTML uses `<table>`, text uses bulleted lines. Both can satisfy the contract "represent a list of rows."
2. **Missing an optional capability:** HTML supports interactive charts, text does not. Consider a separate capability interface, feature negotiation, or a specialized service if the client needs that feature.
3. **Different core semantics:** one family persists data durably while another writes only in memory, yet both claim `persist()` provides equal durability. In that case **no honest shared contract exists**; change the abstraction or do not group them into the same family.

**Key point:** Implementing the same Java interface only proves **method signature compatibility**, not compatibility of **semantics and user expectations**.

## 4. Decision Process Before Creating a Factory

### Step 1 — Choose a concrete user journey

Write a sentence such as: "The user selects HTML or text format, then the application builds a header, table, and assembles them into one report." Identify inputs, outputs, what is allowed to vary, and what must remain invariant.

Do not start from an existing list of classes and try to invent a factory name broad enough to hold them all.

### Step 2 — Draw the **product type × product family** matrix

For each planned family, list every product type that the shared client will request:

| Required Product Type | HTML | Text | Conclusion |
| --- | --- | --- | --- |
| Header | Yes | Yes | Complete |
| Table | Yes | Yes | Complete |
| Assembler | Yes | Yes | Complete |
| Interactive chart (if put in core) | Optional | No | Does not belong in shared core |

If a factory cannot supply a core product type without returning `null`, creating a dummy object, or throwing `UnsupportedOperationException`, you need to **revisit the family or interface boundaries**.

### Step 3 — State the coordination invariant explicitly

For example: "Every fragment in one export run must be generated in the same format the assembler can process." In other systems, the invariant might be the same database connection, schema version, tenant context, or transport protocol.

A concrete invariant can be protected by having the client accept one chosen factory, combined with assembly-boundary checks or contract/integration tests.

### Step 4 — Identify the capability intersection and optional parts

Create two lists: capabilities **every family commits to** and capabilities **only some families have**. Put only the first list into the base product interfaces. For the second list, explicitly decide whether capability negotiation, specialized interfaces, or a separate business flow is needed.

### Step 5 — Check rate of change and ownership

If adding a new product type to the abstract factory, **every concrete factory** usually must change to implement the new method. Thus the pattern fits best when the list of product types is relatively stable while the number of families is expected to change.

If service groups evolve on independent roadmaps, forcing another team to make edits for every new product carries high cost. Before grouping, check whether they are genuinely built, deployed, and tested as one suite.

### Step 6 — Pick the smallest structure meeting requirements

```mermaid
flowchart TD
    A["Services considered for grouping"] --> B{"Is there a coordination invariant<br/>or whole-suite swap?"}
    B -->|"No"| C["Separate interfaces / DI / Strategy"]
    B -->|"Yes"| D{"Does every family provide<br/>all core roles?"}
    D -->|"No"| E["Narrow core, split capabilities<br/>or redraw boundaries"]
    D -->|"Yes"| F{"Do contracts share<br/>the same semantics?"}
    F -->|"No"| E
    F -->|"Yes"| G["Consider Abstract Factory<br/>and contract tests"]
```

The flowchart is a discussion guide. Some systems only need a simple factory or configuration object even when conditions look favorable; a design pattern should appear only when it reduces real coupling and change costs.

## 5. Java 17 Example: Two Report Export Service Families

The following example intentionally uses **HTML** and **text** instead of mocking a real PDF file. Every piece works with plain Java: `HeaderRenderer` and `TableRenderer` return fragments; `ReportAssembler` checks formats and assembles the report. In production systems, the renderers can be swapped for corresponding rendering libraries.

### 5.1. Contracts and structure

```java
interface HeaderRenderer {
    Fragment render(String title);
}

interface TableRenderer {
    Fragment render(List<String> rows);
}

interface ReportAssembler {
    String assemble(Fragment header, Fragment table);
}

interface ReportFactory {
    HeaderRenderer createHeaderRenderer();
    TableRenderer createTableRenderer();
    ReportAssembler createAssembler();
}
```

The client receives exactly one `ReportFactory` and uses all three product types from the same factory. `Fragment` is a neutral data type representing intermediate output, carrying a `Format` so the assembler can detect family-mixing bugs.

### 5.2. Runnable code

Save the full code below into `Demo.java`:

```java
import java.util.List;
import java.util.Objects;

public final class Demo {
    private Demo() {}

    public enum Format { HTML, TEXT }

    public record ReportData(String title, List<String> rows) {
        public ReportData {
            if (title == null || title.isBlank()) {
                throw new IllegalArgumentException("title is blank");
            }
            rows = List.copyOf(Objects.requireNonNull(rows, "rows"));
        }
    }

    // Shared data type; Format here is used to detect format mixing.
    public record Fragment(Format format, String content) {
        public Fragment {
            Objects.requireNonNull(format, "format");
            Objects.requireNonNull(content, "content");
        }
    }

    // Product interfaces express only capabilities present in both families.
    public interface HeaderRenderer {
        Fragment render(String title);
    }

    public interface TableRenderer {
        Fragment render(List<String> rows);
    }

    public interface ReportAssembler {
        String assemble(Fragment header, Fragment table);
    }

    public interface ReportFactory {
        HeaderRenderer createHeaderRenderer();
        TableRenderer createTableRenderer();
        ReportAssembler createAssembler();
    }

    // Configuration selects the family; implementations sit behind interfaces.
    public static ReportFactory forFormat(Format format) {
        return switch (Objects.requireNonNull(format, "format")) {
            case HTML -> new HtmlReportFactory();
            case TEXT -> new TextReportFactory();
        };
    }

    private static String escapeHtml(String value) {
        return value.replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
            .replace("\"", "&quot;");
    }

    private static void requireFormat(
        Format expected, Fragment header, Fragment table
    ) {
        Objects.requireNonNull(header, "header");
        Objects.requireNonNull(table, "table");
        if (header.format() != expected || table.format() != expected) {
            throw new IllegalArgumentException(
                "Mixed report formats; expected " + expected
                    + ", header=" + header.format()
                    + ", table=" + table.format()
            );
        }
    }

    private static final class HtmlReportFactory implements ReportFactory {
        @Override
        public HeaderRenderer createHeaderRenderer() {
            return title -> new Fragment(
                Format.HTML, "<h1>" + escapeHtml(title) + "</h1>"
            );
        }

        @Override
        public TableRenderer createTableRenderer() {
            return rows -> {
                StringBuilder html = new StringBuilder("<table>");
                for (String row : rows) {
                    html.append("<tr><td>")
                        .append(escapeHtml(row))
                        .append("</td></tr>");
                }
                return new Fragment(
                    Format.HTML, html.append("</table>").toString()
                );
            };
        }

        @Override
        public ReportAssembler createAssembler() {
            return (header, table) -> {
                requireFormat(Format.HTML, header, table);
                return "<main>\n" + header.content() + "\n"
                    + table.content() + "\n</main>";
            };
        }
    }

    private static final class TextReportFactory implements ReportFactory {
        @Override
        public HeaderRenderer createHeaderRenderer() {
            return title -> new Fragment(Format.TEXT, "=== " + title + " ===");
        }

        @Override
        public TableRenderer createTableRenderer() {
            return rows -> {
                StringBuilder text = new StringBuilder();
                for (String row : rows) {
                    text.append("- ").append(row).append("\n");
                }
                return new Fragment(Format.TEXT, text.toString());
            };
        }

        @Override
        public ReportAssembler createAssembler() {
            return (header, table) -> {
                requireFormat(Format.TEXT, header, table);
                return header.content() + "\n" + table.content();
            };
        }
    }

    // Client does not depend on HtmlReportFactory or TextReportFactory.
    public static String buildReport(
        ReportFactory factory, ReportData report
    ) {
        Objects.requireNonNull(factory, "factory");
        Objects.requireNonNull(report, "report");

        HeaderRenderer header = factory.createHeaderRenderer();
        TableRenderer table = factory.createTableRenderer();
        ReportAssembler assembler = factory.createAssembler();

        Fragment titlePart = header.render(report.title());
        Fragment tablePart = table.render(report.rows());
        return assembler.assemble(titlePart, tablePart);
    }

    public static void main(String[] args) {
        Format format = args.length > 0
                && args[0].equalsIgnoreCase("html")
            ? Format.HTML : Format.TEXT;

        ReportData sample = new ReportData(
            "November Report",
            List.of("Customer <VIP>", "Orders: 42")
        );
        System.out.println(buildReport(forFormat(format), sample));
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 Demo.java
java Demo html
java Demo text
```

With `java Demo html`, the output is markup (special characters in data are escaped):

```html
<main>
<h1>November Report</h1>
<table><tr><td>Customer &lt;VIP&gt;</td></tr><tr><td>Orders: 42</td></tr></table>
</main>
```

With `java Demo text`:

```text
=== November Report ===
- Customer <VIP>
- Orders: 42
```

Both families share the **same core capability**: building a title, listing rows, and assembling the result. They differ in output encoding; the `buildReport` client does not check `instanceof Html...` or pick a renderer per section.

### 5.3. Families can still be mixed despite matching signatures

Consider a misimplemented factory: taking the header from HTML, the table from text, and the assembler from HTML. Java accepts it because all three methods return the right interfaces:

```java
Demo.ReportFactory mixed = new Demo.ReportFactory() {
    public Demo.HeaderRenderer createHeaderRenderer() {
        return Demo.forFormat(Demo.Format.HTML).createHeaderRenderer();
    }

    public Demo.TableRenderer createTableRenderer() {
        return Demo.forFormat(Demo.Format.TEXT).createTableRenderer();
    }

    public Demo.ReportAssembler createAssembler() {
        return Demo.forFormat(Demo.Format.HTML).createAssembler();
    }
};
```

When calling `Demo.buildReport(mixed, sample)`, the HTML assembler throws `IllegalArgumentException` because the table part has `Format.TEXT`. The example shows that **format tags and guards are intentional runtime checks**, not built-in guarantees of Abstract Factory.

A factory could even deliberately tag text content as `HTML`; guards do not automatically prove content is genuinely compatible. For a real rendering system, you also need format tests, output validity checks, and product collaboration checks.

## 6. Testing Shared Capabilities and Family Boundaries

To verify the design after choosing Abstract Factory, start from **committed behavior**: the same data produces content-accurate reports across both families, HTML escapes HTML-significant characters, and a mixed suite is rejected.

JUnit Jupiter 5 example for `Demo.java` above:

```java
import java.util.List;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class DemoTest {
    private static Demo.ReportData sample() {
        return new Demo.ReportData(
            "November Report", List.of("Customer <VIP>", "Orders: 42")
        );
    }

    @Test
    void htmlFamilyProducesEscapedMarkup() {
        String output = Demo.buildReport(
            Demo.forFormat(Demo.Format.HTML), sample()
        );

        assertTrue(output.contains("<h1>November Report</h1>"));
        assertTrue(output.contains("Customer &lt;VIP&gt;"));
        assertTrue(output.contains("<table>"));
    }

    @Test
    void textFamilyPreservesTheSameReportData() {
        String output = Demo.buildReport(
            Demo.forFormat(Demo.Format.TEXT), sample()
        );

        assertTrue(output.contains("November Report"));
        assertTrue(output.contains("- Customer <VIP>"));
        assertTrue(output.contains("- Orders: 42"));
    }

    @Test
    void intentionallyMixedFamilyIsRejected() {
        Demo.ReportFactory mixed = new Demo.ReportFactory() {
            public Demo.HeaderRenderer createHeaderRenderer() {
                return Demo.forFormat(Demo.Format.HTML)
                    .createHeaderRenderer();
            }

            public Demo.TableRenderer createTableRenderer() {
                return Demo.forFormat(Demo.Format.TEXT)
                    .createTableRenderer();
            }

            public Demo.ReportAssembler createAssembler() {
                return Demo.forFormat(Demo.Format.HTML)
                    .createAssembler();
            }
        };

        IllegalArgumentException error = assertThrows(
            IllegalArgumentException.class,
            () -> Demo.buildReport(mixed, sample())
        );
        assertTrue(error.getMessage().contains("Mixed report formats"));
    }
}
```

These tests illustrate **contract tests** and boundary checks. To run in a project, configure the appropriate JUnit Jupiter dependency. Matching format labels in a test alone is not enough to guarantee validity of a real HTML document or interactivity when a browser runs JavaScript.

## 7. When Capability Gaps Make Abstract Factory No Longer Suitable

Suppose the roadmap shifts from "export simple tables" to "build dashboards with interactive charts, filters, and live updates." HTML can fulfill these features, while text cannot represent the same semantics.

A weak design would extend:

```java
interface ReportAssembler {
    String assemble(Fragment header, Fragment table);
    String renderInteractiveChart(ChartData data);
}
```

And then make `TextReportAssembler.renderInteractiveChart()` throw `UnsupportedOperationException`. The client can no longer trust the shared contract: calling a type-valid method fails solely because of which family was selected.

Better options depending on need:

- **Keep the shared core small:** `ReportAssembler` only assembles content every family can supply; interactive charts live in a separate feature flow.
- **Split specialized capabilities:** `InteractiveDashboardRenderer` or a dashboard service is injected only when that feature is actually needed. Shared clients do not cast products to probe capabilities.
- **Split factories by domain responsibility:** `ReportFactory` for basic report export and `DashboardFactory` for interactive experiences if they evolve independently.
- **Feature negotiation if requirements fit:** in plugin systems, expose `Capabilities` metadata and check before enabling features. Explicitly define fallbacks and unsupported cases instead of throwing unexpected errors mid-flow.

**Do not** bloat product interfaces with every family-specific feature or add multiple `isHtml`, `isPdf`, `isText` flags to a shared method. The more family-based branches the client has, the weaker the case for Abstract Factory becomes.

## 8. Three Comparison Scenarios Outside Reporting

### 8.1. Justified to group: database connection services

A library providing `Transaction` and `Statement` may need to ensure they operate on the same connection/context. A factory creating both within the same transaction session has a clear cohesion reason. However, SQL dialects, isolation levels, and rollback behavior across database engines may differ; inspect **shared behavior that can be guaranteed** and separate engine-specific capabilities.

### 8.2. Proceed with caution: email and SMS service suites

Both channels may need a composer and sender. If `EmailComposer` produces HTML content/attachments while SMS accepts only plain text with length limits, ask whether the capability intersection adequately serves a shared client. You may only need `MessageSender` at the shared layer, while channel-specific composers stay in separate flows. **The label "notification" is not enough to conclude every product belongs to an equivalently substitutable family.**

### 8.3. Do not group by default: all services of a cloud provider

`CloudStorage`, `CloudEmail`, and `CloudAnalytics` typically have different APIs, lifecycles, SLAs, and replacement requirements. They do not automatically become a family merely by sharing a vendor. If the system needs to swap storage independently while keeping email, a `CloudEverythingFactory` turns independent changes into cross-cutting edits.

Only when **a whole-suite switching rule** exists (e.g., tenant policy requires the same provider/context, and each variant provides all product contracts) is a higher-level factory worth considering; document that invariant explicitly rather than inferring it from the "cloud" label.

## 9. Comparing Design Alternatives

| Structure | Fits When | Risk If Misused |
| --- | --- | --- |
| **Abstract Factory** | Multiple related product types exist; entire suite must swap by family | Adding a new product type impacts every concrete factory |
| **Strategy** | Swapping an independent algorithm/behavior, such as compression | Turns a single task into an unnecessary family |
| **Interface-based Dependency Injection** | Services swap independently; client only needs individual contracts | Does not automatically enforce shared context if required |
| **Adapter** | Disparate APIs can be unified under a contract with shared semantics | Adapter cannot invent capabilities the underlying service lacks entirely |
| **Facade** | Simplifying an orchestration flow across multiple services | Does not necessarily solve selecting among implementation families |
| **Simple Factory** | Only hiding creation logic of one product or configuration object | Does not fully express relationships among multiple product types |

These structures can be combined. For example, Abstract Factory picks the HTML renderer suite, while individual renderers use Strategy to decide alignment or data formatting. There is no need to turn every minor decision into a creation method on the abstract factory.

## 10. Warning Signs Before Grouping Services

| Sign in Proposed Design | What to Revisit |
| --- | --- |
| A factory has dozens of unrelated `createX()` methods | Responsibility boundary is too broad |
| A concrete factory must return `null` for some methods | The family does not supply all product types |
| An implementation throws `UnsupportedOperationException` for core behavior | Capability intersection was defined incorrectly |
| Clients frequently inspect factory type and branch | True substitutability through contracts is missing |
| Changing service A forces edits to factories of unrelated services B, C | Artificial coupling, mismatched rates of change |
| Factory methods take `createThing(String provider)` per product | Clients can mix families; family selection is not centralized |
| Cannot state a concrete coordination invariant | Likely grouping only by naming or technology |
| Families have conflicting error, durability, or security semantics | Do not assume matching interfaces imply compatibility |

When you encounter these signs, fix the model **before adding more concrete factories**. The cost of refactoring after dozens of clients depend on a bloated factory is much higher.

## 11. Quick Evaluation Sheet for an Architectural Decision

A development team can use the short form below during design reviews. Every row requires **concrete evidence**, not just a "yes" checkmark:

| Criterion | Evidence From Reporting Problem | Assessment |
| --- | --- | --- |
| Shared business flow | Build and export one report together | Pass |
| Coordination invariant | Fragments must match assembler format | Pass |
| Whole-suite substitution need | User selects HTML or text for entire report | Pass |
| All product types present in every family | Header, table, assembler all exist | Pass |
| Shared core contract | All represent a title and list of rows | Pass |
| Specialized capabilities separated | Interactive charts excluded from core | Define when extending |
| Clear lifecycle and context | Factory chosen for one export run | Pass |
| Tests proving substitutability | HTML/text tests and mixed-suite test | Ready to implement |

If a system fails the **complete product types** or **shared core semantics** criteria, do not try to "patch" it with stub methods or type casts. Adjust product types, split factories into smaller groups, or use a different design structure.

This is a context-based decision sheet, **not an absolute scorecard**. Two services with little in common yet bound by a strict transaction constraint might still need a shared boundary; conversely, many similarly named services swapped independently should not be forced into one family.

## 12. Practice Exercises

### Exercise 1 — Should a payment service suite be grouped?

An application has `CardTokenizer`, `PaymentAuthorizer`, and `RefundProcessor`. Provider A supports tokenization, authorization, and partial refunds; Provider B supports authorization and full refunds but does not allow direct tokenization.

Create the **service type × provider** matrix, state token/context invariants, and assess whether `PaymentFactory` can declare all three methods as mandatory. Propose a design that avoids forcing Provider B to fake tokenization or throw `UnsupportedOperationException`. Explain when to split capabilities and when operations must remain bound to the same provider.

### Exercise 2 — Spot the "false family"

A team wants to create `EnterpriseFactory` with `createEmailSender()`, `createCache()`, `createPdfExporter()`, `createSearchClient()`. Identify at least three questions about compatibility, lifecycle, and independent evolution that must be answered before accepting this design. Propose an alternative using interfaces and DI if no shared invariant is found.

### Exercise 3 — Extend the Java example

Starting from `Demo.java`, add handling for an empty row list according to an agreed rule. Write the same contract test for HTML and text to verify **the result remains a valid report**. Then try adding an HTML-only interactive chart requirement. Design a separate capability interface instead of adding a mandatory method to the shared `ReportAssembler`.

### Exercise 4 — Design critique

Suppose a third report provider has only `HeaderRenderer` and `TableRenderer` and lacks the ability to assemble content into a complete report itself. Would you:

1. Write an assembler adapter **if shared semantics can be preserved**?
2. Separate the assembler from the family if it does not actually need to vary by format?
3. Or reject treating this provider as a complete drop-in family?

State the conditions under which each option is justified. Avoid choosing a solution solely to make the code compile.

**Takeaway:** Before grouping services into an Abstract Factory family, evaluate **how tightly they serve one workflow**, **compatibility invariants**, **whole-suite substitution needs**, and **the capability intersection across variants**. Keep in product interfaces only behaviors sharing the same meaning across all families; place specialized capabilities at appropriate boundaries. A good factory makes coordination that already exists in the domain explicit, rather than creating artificial coupling between independent services.
