# Verify Business Outcomes Instead of Over-Relying on Internal Call Ordering

## What Should Bridge Tests Protect?

In Bridge, the Abstraction receives a business-level request and delegates to the Implementor to carry out concrete operations. A single high-level operation may invoke multiple Implementor methods, yet clients typically care about the **final outcome**: whether the report contains the right data, whether the device reaches the desired state, or whether the document is generated in the right format.

Testing internal call ordering too tightly makes the test suite brittle. For example, a test might fail simply because `SalesReport` changed how it aggregates data before calling the renderer, even though the output report remains accurate. In that case, the test is guarding a specific implementation rather than the contract clients rely on.

This does not mean call ordering never matters. When ordering is part of the observable contract—such as opening a transaction before writing, authenticating before charging, or closing a resource after use—it must be tested. The principle is to lock down ordering only when it affects the promised outcome or correctness of the system.

## Distinguishing Business Outcomes from Internal Interactions

Suppose `SalesReport` uses `ReportRenderer` to build a revenue report. The Abstraction may call `begin()`, `defineColumns()`, `addRow()` multiple times, and `finish()`. Clients care about the title, columns, row data, and total revenue.

| Should Test | Test Only When It Is a Contract to Protect |
|---|---|
| Report title is accurate. | `begin()` must be the first call if the renderer publishes a mandatory lifecycle protocol. |
| Columns have the right names and meanings. | `defineColumns()` must precede `addRow()` if that order is an Implementor precondition. |
| Rows contain accurate data and the exact total. | Internal `addRow()` call count if clients do not observe call counts and the outcome is already right. |
| Row order matches business rules, e.g., chronological order. | A specific sequence of private calls inside the Abstraction. |
| Output has a valid, usable format. | Whether one helper method runs before or after another if it does not alter the outcome. |
| Errors are reported per contract when data or backend is invalid. | Fake class names, variable names, or number of intermediate objects. |

A good test asks: *If we swap the Concrete Implementor or rewrite how the Abstraction coordinates calls while still returning the right result to the client, will the test stay green?* If the answer is no solely because internal call order changed, the test may be overly coupled to the implementation.

## Bridge Example: Generating Reports with Multiple Renderers

We have two dimensions of variation:

- Abstraction side: report types, such as `SalesReport`.
- Implementor side: presentation formats, such as CSV and HTML.

`SalesReport` is responsible for selecting data, building rows, and computing totals. `ReportRenderer` is responsible for turning the report structure into output. Clients do not need to know how many internal calls the renderer received; clients need an artifact containing accurate data and usable content.

```mermaid
classDiagram
    class SalesReport {
        -ReportRenderer renderer
        +export(sales) ReportArtifact
    }
    class ReportRenderer {
        <<interface>>
        +begin(title)
        +defineColumns(columns)
        +addRow(cells)
        +finish() ReportArtifact
    }
    class CsvRenderer
    class HtmlRenderer
    class ReportArtifact

    SalesReport --> ReportRenderer : composition and delegation
    ReportRenderer <|.. CsvRenderer
    ReportRenderer <|.. HtmlRenderer
    SalesReport --> ReportArtifact : returns business outcome
```

## Building a Testable Outcome Model

To test independently of formatting, the exported result can hold both a canonical data model and the rendered content. The canonical model lets tests check report semantics; the rendered content lets dedicated tests check each renderer.

The Java example below uses nested classes to keep one cohesive example in a single file. The code is Java 8 compatible.

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Objects;

public class BridgeOutcomeTestingDemo {
    static final class SaleLine {
        final String date;
        final String product;
        final long amount;

        SaleLine(String date, String product, long amount) {
            this.date = Objects.requireNonNull(date, "date");
            this.product = Objects.requireNonNull(product, "product");
            if (amount < 0) {
                throw new IllegalArgumentException("amount must be non-negative");
            }
            this.amount = amount;
        }
    }

    static final class ReportArtifact {
        final String title;
        final List<String> columns;
        final List<List<String>> rows;
        final String format;
        final String content;

        ReportArtifact(String title, List<String> columns,
                       List<List<String>> rows, String format, String content) {
            this.title = title;
            this.columns = Collections.unmodifiableList(new ArrayList<>(columns));

            List<List<String>> rowCopies = new ArrayList<>();
            for (List<String> row : rows) {
                rowCopies.add(Collections.unmodifiableList(new ArrayList<>(row)));
            }
            this.rows = Collections.unmodifiableList(rowCopies);
            this.format = format;
            this.content = content;
        }
    }

    // Implementor: primitive presentation operations.
    interface ReportRenderer {
        void begin(String title);
        void defineColumns(List<String> columns);
        void addRow(List<String> cells);
        ReportArtifact finish();
    }

    // Base class collects canonical data; subclasses only decide formatting.
    abstract static class CollectingRenderer implements ReportRenderer {
        private String title;
        private final List<String> columns = new ArrayList<>();
        private final List<List<String>> rows = new ArrayList<>();

        @Override
        public void begin(String title) {
            this.title = Objects.requireNonNull(title, "title");
            columns.clear();
            rows.clear();
        }

        @Override
        public void defineColumns(List<String> columns) {
            this.columns.clear();
            this.columns.addAll(columns);
        }

        @Override
        public void addRow(List<String> cells) {
            if (cells.size() != columns.size()) {
                throw new IllegalArgumentException("row must match column count");
            }
            rows.add(new ArrayList<>(cells));
        }

        @Override
        public ReportArtifact finish() {
            return new ReportArtifact(title, columns, rows,
                    formatName(), renderContent(title, columns, rows));
        }

        abstract String formatName();
        abstract String renderContent(String title, List<String> columns,
                                      List<List<String>> rows);
    }

    static final class CsvRenderer extends CollectingRenderer {
        @Override
        String formatName() { return "CSV"; }

        @Override
        String renderContent(String title, List<String> columns,
                             List<List<String>> rows) {
            StringBuilder out = new StringBuilder();
            out.append("# ").append(title).append('\n');
            appendCsvRow(out, columns);
            for (List<String> row : rows) {
                appendCsvRow(out, row);
            }
            return out.toString();
        }

        private void appendCsvRow(StringBuilder out, List<String> cells) {
            for (int i = 0; i < cells.size(); i++) {
                if (i > 0) out.append(',');
                String cell = cells.get(i);
                if (cell.contains(",") || cell.contains("\"")
                        || cell.contains("\n")) {
                    out.append('"').append(cell.replace("\"", "\"\""))
                            .append('"');
                } else {
                    out.append(cell);
                }
            }
            out.append('\n');
        }
    }

    static final class HtmlRenderer extends CollectingRenderer {
        @Override
        String formatName() { return "HTML"; }

        @Override
        String renderContent(String title, List<String> columns,
                             List<List<String>> rows) {
            StringBuilder out = new StringBuilder();
            out.append("<h1>").append(escape(title)).append("</h1><table><thead><tr>");
            for (String column : columns) {
                out.append("<th>").append(escape(column)).append("</th>");
            }
            out.append("</tr></thead><tbody>");
            for (List<String> row : rows) {
                out.append("<tr>");
                for (String cell : row) {
                    out.append("<td>").append(escape(cell)).append("</td>");
                }
                out.append("</tr>");
            }
            return out.append("</tbody></table>").toString();
        }

        private String escape(String value) {
            return value.replace("&", "&amp;")
                    .replace("<", "&lt;")
                    .replace(">", "&gt;")
                    .replace("\"", "&quot;");
        }
    }

    // Abstraction: determines report data and meaning.
    static final class SalesReport {
        private final ReportRenderer renderer;

        SalesReport(ReportRenderer renderer) {
            this.renderer = Objects.requireNonNull(renderer, "renderer");
        }

        ReportArtifact export(List<SaleLine> sales) {
            Objects.requireNonNull(sales, "sales");
            renderer.begin("Revenue report");
            renderer.defineColumns(java.util.Arrays.asList(
                    "Date", "Product", "Amount"));

            long total = 0;
            for (SaleLine sale : sales) {
                renderer.addRow(java.util.Arrays.asList(
                        sale.date, sale.product, Long.toString(sale.amount)));
                total += sale.amount;
            }

            renderer.addRow(java.util.Arrays.asList(
                    "", "Total", Long.toString(total)));
            return renderer.finish();
        }
    }
}
```

`SalesReport` calls several Implementor operations, yet the client receives a single `ReportArtifact`. Different renderers preserve the same model of title, columns, and rows; the `content` field varies by format. As a result, tests can verify business data independently of HTML or CSV.

## Using a Fake Implementor to Verify Outcomes

A fake in tests can extend `CollectingRenderer` and return the data model it collects. It does not need to simulate how HTML or CSV works. The goal is to verify that the Abstraction built the right report. Place `ModelRenderer` as a `static` class nested inside `BridgeOutcomeTestingDemo`; place the JUnit tests in a test file in the same package.

```java
// Place this class inside BridgeOutcomeTestingDemo.
static final class ModelRenderer
        extends BridgeOutcomeTestingDemo.CollectingRenderer {
    @Override
    String formatName() { return "MODEL"; }

    @Override
    String renderContent(String title, List<String> columns,
                         List<List<String>> rows) {
        return ""; // Business tests inspect the artifact's structured fields.
    }
}
```

JUnit 5 test example:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.Arrays;
import java.util.List;
import org.junit.jupiter.api.Test;

class SalesReportOutcomeTest {
    @Test
    void exportProducesCorrectBusinessData() {
        List<BridgeOutcomeTestingDemo.SaleLine> sales = Arrays.asList(
                new BridgeOutcomeTestingDemo.SaleLine("2026-12-01", "Book", 120),
                new BridgeOutcomeTestingDemo.SaleLine("2026-12-02", "Pen", 30));

        BridgeOutcomeTestingDemo.ReportArtifact result =
                new BridgeOutcomeTestingDemo.SalesReport(
                        new BridgeOutcomeTestingDemo.ModelRenderer()).export(sales);

        assertEquals("Revenue report", result.title);
        assertEquals(Arrays.asList("Date", "Product", "Amount"), result.columns);
        assertEquals(3, result.rows.size());
        assertEquals(Arrays.asList("2026-12-01", "Book", "120"), result.rows.get(0));
        assertEquals(Arrays.asList("2026-12-02", "Pen", "30"), result.rows.get(1));
        assertEquals(Arrays.asList("", "Total", "150"), result.rows.get(2));
    }

    @Test
    void emptyInputStillProducesAZeroTotal() {
        BridgeOutcomeTestingDemo.ReportArtifact result =
                new BridgeOutcomeTestingDemo.SalesReport(
                        new BridgeOutcomeTestingDemo.ModelRenderer())
                        .export(java.util.Collections.emptyList());

        assertEquals(1, result.rows.size());
        assertEquals(Arrays.asList("", "Total", "0"), result.rows.get(0));
    }
}
```

Both tests check the title, columns, row contents, total, and empty-input case. They do not verify via an interaction list that `begin()` was called once, `addRow()` was called three times, or `finish()` was the final call. If the Abstraction later computes the total first and then sends the rows, the outcome stays the same and the tests stay green.

Here, the row order in the artifact is still asserted because the report promises to preserve input data order and place the total row at the end. That is the ordering of the **business outcome**, as opposed to the exact ordering of each internal call.

## Testing Multiple Concrete Implementors with the Same Expectations

Once you have confirmed the Abstraction produces the right report model, test the concrete renderers separately. You can reuse the same input data and verify each format represents the same business content.

```java
@Test
void csvRendererPreservesReportValues() {
    BridgeOutcomeTestingDemo.ReportArtifact result =
            new BridgeOutcomeTestingDemo.SalesReport(
                    new BridgeOutcomeTestingDemo.CsvRenderer())
                    .export(Arrays.asList(
                            new BridgeOutcomeTestingDemo.SaleLine(
                                    "2026-12-01", "Book", 120)));

    assertEquals("CSV", result.format);
    assertTrue(result.content.contains("2026-12-01,Book,120"));
    assertTrue(result.content.contains("Total,120"));
}

@Test
void htmlRendererPreservesReportValues() {
    BridgeOutcomeTestingDemo.ReportArtifact result =
            new BridgeOutcomeTestingDemo.SalesReport(
                    new BridgeOutcomeTestingDemo.HtmlRenderer())
                    .export(Arrays.asList(
                            new BridgeOutcomeTestingDemo.SaleLine(
                                    "2026-12-01", "Book", 120)));

    assertEquals("HTML", result.format);
    assertTrue(result.content.contains("<th>Date</th>"));
    assertTrue(result.content.contains("<td>Book</td>"));
    assertTrue(result.content.contains("<td>120</td>"));
}
```

These tests inspect formatting details because they are dedicated tests for Concrete Implementors. Even so, they focus on meaningful content—dates, products, amounts, and totals—rather than comparing entire HTML or CSV strings character by character when whitespace or line breaks are not product guarantees.

If the format is a public API—such as CSV imported automatically by another system—stricter checks are needed: delimiters, quoting rules, encoding, headers, and newlines can all be part of the contract.

## When Must Call Ordering Actually Be Tested?

Some Implementors have stateful protocols. For instance, a streaming renderer requires `begin()` before writing and `finish()` exactly once. A transaction gateway requires `beginTransaction()` before `commit()`. A device must be powered on before adjusting configuration.

In those cases, ordering is a correctness condition, not merely an internal detail. Test the **necessary constraints** rather than copying the full execution trace of a single run.

| Scenario | Appropriate Testing Approach |
|---|---|
| Outcome does not depend on internal calculation step order | Assert the final output and business state. |
| Report rows must preserve chronological order | Assert row order in the output artifact. |
| `finish()` must not be called before starting | Check the protocol or use a fake that rejects invalid states. |
| Funds must be authorized before debiting | Assert the order of the two safety-critical side effects. |
| Calling one helper before another does not change the outcome | Do not lock down helper call order. |

A protocol test can use a small state machine. Place the enum and renderer class below as `static` types nested inside `BridgeOutcomeTestingDemo` so they share the `ReportRenderer` and `ReportArtifact` contracts declared in the earlier example:

```java
// Place these types inside BridgeOutcomeTestingDemo.
enum RendererState { NEW, STARTED, FINISHED }

static final class ProtocolCheckingRenderer
        implements BridgeOutcomeTestingDemo.ReportRenderer {
    private RendererState state = RendererState.NEW;

    @Override
    public void begin(String title) {
        if (state != RendererState.NEW) {
            throw new IllegalStateException("begin is only valid once");
        }
        state = RendererState.STARTED;
    }

    @Override
    public void defineColumns(List<String> columns) {
        requireStarted();
    }

    @Override
    public void addRow(List<String> cells) {
        requireStarted();
    }

    @Override
    public BridgeOutcomeTestingDemo.ReportArtifact finish() {
        requireStarted();
        state = RendererState.FINISHED;
        return new BridgeOutcomeTestingDemo.ReportArtifact("",
                Collections.emptyList(), Collections.emptyList(), "PROTOCOL", "");
    }

    private void requireStarted() {
        if (state != RendererState.STARTED) {
            throw new IllegalStateException("renderer has not started or is finished");
        }
    }
}
```

This fake protects the Implementor's lifecycle contract. It does not force tests to assert that every call happens in one rigid trace; it simply rejects invalid state transitions. If multiple valid orderings exist, the state machine should allow all of them.

## Avoiding Brittle Interaction Testing Patterns

Some mock-based tests verify the exact sequence of calls:

```java
// Overly tight interaction example: illustrates what to reconsider.
// verify(renderer).begin("Revenue report");
// InOrder order = inOrder(renderer);
// order.verify(renderer).defineColumns(...);
// order.verify(renderer).addRow(...);
// order.verify(renderer).addRow(...);
// order.verify(renderer).finish();
```

This testing style can help when verifying a mandatory protocol. However, when the goal is ensuring an accurate report, it locks the test to a specific row count and call sequence. If the Abstraction switches to collecting data in a collection and sending it in batches, the test fails even though the outcome has not changed.

Prefer:

- Fakes that produce observable results or state.
- Assertions on return values, content, state, or business events.
- Contract tests running the same expectations across multiple Concrete Implementors.
- Narrow interaction tests reserved only for protocols with mandatory ordering.

You do not need to eliminate mocks or `verify`. Use them when an interaction itself is the outcome to protect—such as never submitting a payment twice or always releasing resources on error. Avoid using `verify` to mirror every implementation step when clients do not depend on them.

## Testing Failures and Side Effects at the Boundary

Testing happy-path outcomes is not enough. Bridge often delegates to an Implementor that accesses the network, filesystem, hardware, or third-party libraries. Test the failure modes that matter to clients:

- Backend unavailable: the Abstraction reports the error per contract instead of returning a bogus success artifact.
- Invalid data: errors are caught at the appropriate boundary before causing irreversible side effects.
- Mid-operation send or write failure: result state is not marked complete if the work did not finish.
- Retries: retry only when the operation is idempotent or guarded by a deduplication key.
- Cleanup: opened resources are closed or released when an error occurs.

If a workflow involves multiple Implementors, test the final state and compensating actions when one step fails. Do not assert the order of every call just to mimic current code; assert the conditions needed to protect data and consistency.

## A Layered Testing Strategy

| Testing Layer | Subject Under Test | Primary Assertions |
|---|---|---|
| Abstraction unit tests | `SalesReport` with fake `ModelRenderer` | Title, columns, rows, total, and data rules. |
| Implementor contract tests | Every renderer or fake implementing the interface | Same input semantics, results, errors, and protocol. |
| Concrete Implementor unit tests | `CsvRenderer`, `HtmlRenderer` | Formatting, escaping, encoding, and rendered content. |
| Integration tests | Renderer with real library or system | Connectivity, file writes, real rendering, and environment error handling. |
| End-to-end tests | Client calling full Abstraction API | User receives an accurate, usable report. |

Each layer answers a different question. Abstraction unit tests do not need to know HTML has a `<table>` tag; HTML renderer unit tests do not need to recompute total revenue; integration tests confirm the real backend works in the target environment.

## Workflow for Writing Tests When Refactoring to Bridge

1. Identify the outcomes clients observe from the current API.
2. Separate business rules from library or backend call details.
3. Build a fake Implementor that returns or records a meaningful outcome.
4. Write tests for outcomes, state, data, and errors; avoid locking internal ordering unless required.
5. Write contract tests to run the same expectations across all Concrete Implementors.
6. Add protocol tests only for orderings that are genuine contract preconditions or postconditions.
7. Refactor incrementally and re-run tests after each structural change.
8. If a test fails, determine whether it is a behavioral regression or a test coupled to implementation details before changing code or expectations.

## Common Design Mistakes

- **Asserting a full mock trace for a simple outcome:** small internal changes turn tests red even when output is unchanged.
- **Ignoring business-meaningful ordering:** tests check only the final balance without catching wrong debit or confirmation ordering.
- **Using an overly smart fake:** the fake duplicates the Abstraction's logic, causing tests to validate a copy of the bug.
- **Checking formatted strings at every layer:** Abstraction tests get tied to HTML or CSV even though they only need business data.
- **Testing only one Concrete Implementor:** the remaining backend can violate the contract undetected.
- **Neglecting failures and partial state:** tests pass on the happy path while leaving resources or data dangling on errors.
- **Using tests to force a single implementation:** when switching to another valid internal algorithm, tests should stay green if the contract has not changed.

## Key Takeaways

Bridge tests should focus on the outcomes the Abstraction promises to clients: data, state, outputs, and errors. Use fake Implementors to verify business rules without backend dependencies; use contract tests to ensure Concrete Implementors preserve the same semantics; test formatting in the corresponding renderer layer. Verify call ordering only when that ordering is part of a protocol or business guarantee. That way, tests protect the contract while still allowing internal structure and coordination to evolve.
