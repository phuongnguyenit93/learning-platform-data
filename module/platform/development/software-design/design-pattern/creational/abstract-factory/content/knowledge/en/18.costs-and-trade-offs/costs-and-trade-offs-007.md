# Choosing a Simpler Solution When There Is No Need for Product Families

**Abstract Factory** solves the problem of creating multiple **related product types** per **product family**, allowing clients to swap the whole suite without knowing concrete implementation classes. However, not every application with multiple classes, configurations, or providers needs Abstract Factory. If only one kind of object needs to be swapped, or objects vary independently, immediately building a multi-layered factory hierarchy often increases complexity without delivering value.

This lesson belongs to the **Costs and Trade-offs** chapter of the **Learning Abstract Factory in Design Patterns** module. The focus is on choosing **a simpler solution when there is no need for product families**, while recognizing concrete signals indicating it is time to upgrade the design. We will compare direct instantiation, dependency injection, Strategy, simple factory, and Abstract Factory through a Java receipt-export scenario.

## 1. Start from current needs, not from a pattern name

Suppose a retail application needs to export receipts. The first version only needs to return a plain-text receipt. Later, HTML may be added. The business requirements are:

- Accept a list of line items, quantities, and unit prices.
- Calculate the total amount using the same rule.
- Turn the receipt into **one exported output** in the selected format.

In this case, the client needs only one role: **`ReceiptRenderer`**. Having two implementations, `TextReceiptRenderer` and `HtmlReceiptRenderer`, does not mean we already have two families with multiple coordinating product types. Those are simply **two strategies for performing the same task**.

| Question | Initial receipt-export scenario | Design implication |
| --- | --- | --- |
| How many product types does the client need? | One `ReceiptRenderer` | No need yet for a factory creating multiple product types |
| How many ways to perform it? | Text first, HTML later | One interface and two implementations may suffice |
| Must products coordinate by family? | No separate products needing pairing | No primary reason yet for Abstract Factory |
| Is swapping implementations needed? | Yes, by selected format | Strategy or DI can satisfy this |
| Are there complex instantiation branches? | No | Can use `new` directly at the configuration site |

The key point is distinguishing **variants of a single product** from **a family of multiple compatible product types**. Abstract Factory is primarily useful for the second case.

## 2. What costs does Abstract Factory add?

An Abstract Factory design typically involves an **abstract factory**, **concrete factories**, **product interfaces**, and **concrete products**. With two families and three product types, you might need three product interfaces, one factory interface, two concrete factories, and six concrete products. This is only an illustrative count under the common structure; in practice, classes, adapters, or shared components may be reused.

Without coordination constraints across product types, this cost may not pay for itself:

| Cost | Manifestation in the project | Consequence when the problem is still small |
| --- | --- | --- |
| **More types and classes** | Adds factory interface, concrete factories, product interfaces | Newcomers must navigate more files to find object creation |
| **More indirection steps** | Client calls factory, factory picks product and returns interface | Harder to trace logic than a direct constructor call |
| **Costly product-type changes** | Adding `createNewProduct()` touches the interface and every concrete factory | A small change can affect many implementations |
| **Testing extra relationships** | Verifying each factory creates products of the right family | Increases test cases and maintenance responsibility |
| **Premature contract design** | Must decide shared product types and behaviors upfront | Easy to guess the wrong abstraction before requirements stabilize |
| **Hard to express specialized capabilities** | One family lacks a method another family has | Tends to produce `null`, `instanceof`, or `UnsupportedOperationException` |

The largest cost is usually not a few lines of `new`, but **freezing an abstraction boundary too early**. When requirements change, the whole factory hierarchy may have to adapt around a structure built on unverified assumptions.

> **Pragmatic rule:** Only pay the cost of Abstract Factory when there is a clear benefit from creating and replacing **multiple product types as a compatible family**.

## 3. Simpler alternatives and their scope

| Solution | When to use? | Trade-offs to accept |
| --- | --- | --- |
| **Direct instantiation** `new Concrete()` | One stable implementation, few creation sites, no immediate need to swap | Client or configuration site knows the concrete class |
| **Interface-based constructor injection** | Client needs easy testability or swapping a single dependency | Must have a site to instantiate and pass the dependency |
| **Strategy** | Need to swap **one algorithm/behavior** by config or at runtime | Each strategy must conform to the same contract |
| **Simple Factory** | Logic to choose **one object** becomes repetitive or complex | Selection function may need edits when adding variants |
| **Abstract Factory** | Need a **suite of multiple related product types** swapped together by family | Increases class count and makes adding new product types harder |

These options are not mutually exclusive. You can use a `ReceiptRenderer` interface as a Strategy, select the implementation via a simple factory function in the composition root, and inject it into the service. That remains a simple design if the client needs only one renderer.

### 3.1. Direct instantiation is not always a mistake

If the application only has a plain-text format:

```java
ReceiptService service = new ReceiptService(new TextReceiptRenderer());
```

This statement in the **composition root** is a normal choice. The composition root is where concrete dependencies are decided and wired together; its awareness of `TextReceiptRenderer` does not break the reusability of `ReceiptService`.

There is no need to add `ReceiptAbstractFactory` just to replace a single `new` call.

### 3.2. When multiple variants of one behavior are needed, Strategy is enough

```java
interface ReceiptRenderer {
    String render(Receipt receipt);
}

final class ReceiptService {
    private final ReceiptRenderer renderer;

    ReceiptService(ReceiptRenderer renderer) {
        this.renderer = renderer;
    }

    String export(Receipt receipt) {
        return renderer.render(receipt);
    }
}
```

The service does not need to ask whether the renderer is text or HTML. It only knows `render()`. When there is only a single product type, this achieves nearly all the replaceability the application currently needs.

## 4. Complete Java 17 example: A simple design for a single role

The following example shows a sufficient solution when no product families exist yet. Each renderer produces **the entire receipt**; `ReceiptService` receives only one renderer via its constructor, and an implementation-selection function sits at the configuration site. Total calculation lives in the business data to avoid discrepancies between formats.

Save all code as `Demo.java`:

```java
import java.util.List;
import java.util.Objects;

public final class Demo {
    private Demo() {}

    public record ReceiptLine(String name, long unitPrice, int quantity) {
        public ReceiptLine {
            if (name == null || name.isBlank()) {
                throw new IllegalArgumentException("name is blank");
            }
            if (unitPrice < 0 || quantity <= 0) {
                throw new IllegalArgumentException("invalid price or quantity");
            }
        }

        public long amount() {
            return Math.multiplyExact(unitPrice, quantity);
        }
    }

    public record Receipt(List<ReceiptLine> lines) {
        public Receipt {
            lines = List.copyOf(Objects.requireNonNull(lines, "lines"));
            if (lines.isEmpty()) {
                throw new IllegalArgumentException("receipt has no lines");
            }
        }

        public long total() {
            long sum = 0;
            for (ReceiptLine line : lines) {
                sum = Math.addExact(sum, line.amount());
            }
            return sum;
        }
    }

    // One product interface: enough for current needs.
    public interface ReceiptRenderer {
        String render(Receipt receipt);
    }

    public static final class TextReceiptRenderer
            implements ReceiptRenderer {
        @Override
        public String render(Receipt receipt) {
            Objects.requireNonNull(receipt, "receipt");
            StringBuilder result = new StringBuilder("RECEIPT\n");
            for (ReceiptLine line : receipt.lines()) {
                result.append("- ").append(line.name())
                    .append(": ").append(line.amount()).append("\n");
            }
            return result.append("Total: ").append(receipt.total()).toString();
        }
    }

    public static final class HtmlReceiptRenderer
            implements ReceiptRenderer {
        private static String escapeHtml(String value) {
            return value.replace("&", "&amp;")
                .replace("<", "&lt;")
                .replace(">", "&gt;")
                .replace("\"", "&quot;")
                .replace("'", "&#39;");
        }

        @Override
        public String render(Receipt receipt) {
            Objects.requireNonNull(receipt, "receipt");
            StringBuilder result = new StringBuilder(
                "<article><h1>Receipt</h1><ul>"
            );
            for (ReceiptLine line : receipt.lines()) {
                result.append("<li>").append(escapeHtml(line.name()))
                    .append(": ").append(line.amount()).append("</li>");
            }
            return result.append("</ul><strong>Total: ")
                .append(receipt.total())
                .append("</strong></article>").toString();
        }
    }

    // Client consumes behavior through an abstraction.
    public static final class ReceiptService {
        private final ReceiptRenderer renderer;

        public ReceiptService(ReceiptRenderer renderer) {
            this.renderer = Objects.requireNonNull(renderer, "renderer");
        }

        public String export(Receipt receipt) {
            return renderer.render(Objects.requireNonNull(receipt, "receipt"));
        }
    }

    public enum OutputFormat { TEXT, HTML }

    // Simple factory for a single product, not yet Abstract Factory.
    public static ReceiptRenderer rendererFor(OutputFormat format) {
        return switch (Objects.requireNonNull(format, "format")) {
            case TEXT -> new TextReceiptRenderer();
            case HTML -> new HtmlReceiptRenderer();
        };
    }

    // Composition root wires the service with a chosen renderer.
    public static void main(String[] args) {
        OutputFormat format = args.length > 0
                && args[0].equalsIgnoreCase("html")
            ? OutputFormat.HTML
            : OutputFormat.TEXT;

        Receipt receipt = new Receipt(List.of(
            new ReceiptLine("Book", 50, 2),
            new ReceiptLine("Pen", 20, 1)
        ));
        ReceiptService service = new ReceiptService(rendererFor(format));
        System.out.println(service.export(receipt));
    }
}
```

Run with JDK 17 or newer:

```bash
javac -encoding UTF-8 Demo.java
java Demo text
java Demo html
```

With `java Demo text`, the output is:

```text
RECEIPT
- Book: 100
- Pen: 20
Total: 120
```

With `java Demo html`, the output is rendered as an HTML string:

```html
<article><h1>Receipt</h1><ul><li>Book: 100</li><li>Pen: 20</li></ul><strong>Total: 120</strong></article>
```

This design has only **one product interface** and two implementations. `rendererFor(...)` picks one renderer, making it a **simple factory**, not an Abstract Factory. `ReceiptService` stays decoupled from implementation variants through constructor injection. There are no relationships across multiple product types that must be kept in the same family.

### 4.1. Why is it still easy to test?

You can inject a fake renderer without creating an entire family of fake products:

```java
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class ReceiptServiceTest {
    @Test
    void serviceDelegatesToInjectedRendererExactlyOnce() {
        AtomicInteger calls = new AtomicInteger();
        Demo.ReceiptRenderer fake = receipt -> {
            calls.incrementAndGet();
            return "total=" + receipt.total();
        };
        Demo.ReceiptService service = new Demo.ReceiptService(fake);
        Demo.Receipt receipt = new Demo.Receipt(List.of(
            new Demo.ReceiptLine("Book", 50, 2)
        ));

        assertEquals("total=100", service.export(receipt));
        assertEquals(1, calls.get());
    }

    @Test
    void htmlEscapesUntrustedItemNames() {
        Demo.Receipt receipt = new Demo.Receipt(List.of(
            new Demo.ReceiptLine("<VIP>", 100, 1)
        ));
        Demo.ReceiptService service = new Demo.ReceiptService(
            Demo.rendererFor(Demo.OutputFormat.HTML)
        );

        String html = service.export(receipt);
        assertTrue(html.contains("&lt;VIP&gt;"));
        assertFalse(html.contains("<VIP>"));
        assertTrue(html.contains("Total: 100"));
    }

    @Test
    void bothFormatsPreserveBusinessTotal() {
        Demo.Receipt receipt = new Demo.Receipt(List.of(
            new Demo.ReceiptLine("A", 5, 3),
            new Demo.ReceiptLine("B", 7, 1)
        ));
        for (Demo.OutputFormat format : Demo.OutputFormat.values()) {
            String output = new Demo.ReceiptService(
                Demo.rendererFor(format)
            ).export(receipt);
            assertTrue(output.contains("22"));
        }
    }
}
```

The tests use **JUnit Jupiter 5** and require configuring the corresponding dependency in the project. In real applications, set more specific expectations for data, output structure, and currency formatting. The example models money as integers solely to focus on design pattern choice.

When a bug occurs in total calculation, fix `Receipt.total()`; when a bug occurs in HTML escaping, fix `HtmlReceiptRenderer`. Neither issue calls for an Abstract Factory hierarchy.

## 5. A decision tree before adding a factory

```mermaid
flowchart TD
    A["Need to create objects"] --> B{"Does the client need multiple related product types?"}
    B -->|"Not yet"| C{"Need to swap implementations?"}
    C -->|"No"| D["Instantiate directly at configuration site"]
    C -->|"Yes"| E["Interface + DI / Strategy"]
    E --> F{"Is single-object selection logic repetitive or complex?"}
    F -->|"Yes"| G["Add simple factory"]
    F -->|"No"| H["Keep simple injection"]
    B -->|"Yes"| I{"Must types belong to the same family, swap together, and stay compatible?"}
    I -->|"No"| J["DI/Strategy or per-responsibility factory"]
    I -->|"Yes"| K{"Do all families share a fitting contract?"}
    K -->|"No"| L["Revisit boundaries/capabilities first"]
    K -->|"Yes"| M["Consider Abstract Factory"]
```

This is a **thinking aid**, not an algorithm that replaces architectural judgment. For example, if a system has three product types but all of them live completely inside `ReceiptRenderer` and the client only calls `render()`, a single interface can still suffice. Internal code having multiple components **does not automatically create a need** for clients to consume multiple product interfaces.

### 5.1. Five questions to verify real need

1. Does the client genuinely invoke **multiple distinct creation methods** such as `createHeader()`, `createTable()`, and `createFooter()`?
2. Do the created products have any **coordination invariants**, such as sharing the same format, schema, theme, or transaction context?
3. When switching variants, is it necessary to **swap the entire suite** to preserve correctness?
4. Do all supported families share **the same core product types** and the same behavioral semantics?
5. Is the number of product families likely to grow while **the set of product types remains relatively stable**?

If the answers are mostly "not yet," a simpler option usually cuts immediate costs. If many answers are "yes," especially questions 2 and 3, consider Abstract Factory.

## 6. When might the receipt problem genuinely need Abstract Factory?

Suppose a new requirement emerges: a document-export toolkit lets clients **create and arrange individual parts** of a receipt across multiple workflows. Clients need three distinct product types:

- `HeaderRenderer`: produces the header section.
- `LineItemsRenderer`: produces the line-items section.
- `TotalsRenderer`: produces the totals section.

At the same time, one receipt must maintain **the same format** across all three parts, because the assembler processes them under compatibility rules. Users can switch **the whole suite** between HTML and text, and workflows may use only a subset of the components.

Only then is there justification for using:

```java
interface HeaderRenderer {
    Fragment renderHeader(String title);
}

interface LineItemsRenderer {
    Fragment renderLines(List<ReceiptLine> lines);
}

interface TotalsRenderer {
    Fragment renderTotal(long amount);
}

interface ReceiptFamilyFactory {
    HeaderRenderer createHeaderRenderer();
    LineItemsRenderer createLineItemsRenderer();
    TotalsRenderer createTotalsRenderer();
}
```

The `Fragment` and `ReceiptLine` types in this illustrative snippet are format-neutral types defined by the application; `Fragment` needs explicit rules regarding format and proper composition, not an arbitrary string understood by any assembler.

Each concrete factory creates **three product types belonging to the same family**:

```java
final class HtmlReceiptFamilyFactory implements ReceiptFamilyFactory {
    public HeaderRenderer createHeaderRenderer() {
        return new HtmlHeaderRenderer();
    }

    public LineItemsRenderer createLineItemsRenderer() {
        return new HtmlLineItemsRenderer();
    }

    public TotalsRenderer createTotalsRenderer() {
        return new HtmlTotalsRenderer();
    }
}
```

The concrete classes above illustrate the intended architecture and are **not part of the standalone `Demo.java` example in Section 4**. When implementing fully, declare the corresponding interfaces, fragments, and concrete products for each format. Shared client code receives only `ReceiptFamilyFactory` and uses the three product interfaces.

Moving from simple factory to Abstract Factory is only worth doing when **clients must coordinate multiple product types like this**. If the requirement remains `render(receipt)` producing one complete output, keeping `ReceiptRenderer` is usually simpler and more effective, even when the renderer internally splits work across multiple helpers.

## 7. Comparing change costs across three scenarios

| Change request | One renderer + DI/Strategy | Abstract Factory with multiple renderers |
| --- | --- | --- |
| Add CSV format exporting full receipt | Write `CsvReceiptRenderer` and add option in composition root | Add `CsvHeaderRenderer`, `CsvLineItemsRenderer`, `CsvTotalsRenderer`, and concrete factory if all three types are required |
| Change total calculation | Modify domain logic in `Receipt` | Should still modify shared domain logic rather than duplicating across products |
| Add `DiscountSummaryRenderer` product type for all formats | Can be handled inside existing renderers if clients do not use it separately | Add product interface, factory method, and implementations in **every family** |
| Need an HTML header and text table in the same document | Client still picks one renderer; renderer handles it per contract | Must decide if mixing is valid; Abstract Factory usually aims to keep compatible suites |
| Clients need to pick header/table/totals separately, always same format | A monolithic renderer may become hard to reuse across workflows | Abstract Factory can prevent family-mixing bugs and centralize implementation selection |

**Do not infer from line counts alone that Abstract Factory is always more time-consuming.** If multiple workflows must coordinate compatible product suites themselves, lacking a factory can duplicate format-selection logic and make family-mixing bugs harder to spot. The payoff depends on the number of usage sites and how often **the whole family** changes, not on class count alone.

### 7.1. Cost of change along two axes

With Abstract Factory, there are typically two extension axes:

- **Adding a new family:** create corresponding concrete products and one concrete factory; shared clients usually remain unchanged if interfaces are stable.
- **Adding a new product type:** add a product interface, a factory method, and implementations across concrete factories; this case has broader propagation cost.

If the roadmap continually adds **product types** while rarely adding **product families**, standardizing a large abstract factory upfront can make simple changes expensive.

## 8. Safe evolution process from a simple design

You do not need to predict all product families that might appear years from now. An evidence-driven approach:

1. **Write the direct version first if requirements are simple.** Keep `new` calls in a few easy-to-find places, preferring the composition root.
2. **Extract one product interface when there is clear value.** For instance, needing to swap renderers or test the service motivates creating `ReceiptRenderer` and injecting it via constructor.
3. **Add a selection function if selection logic repeats.** `rendererFor(OutputFormat)` centralizes selection without requiring multiple product types.
4. **Track real changes.** If requests regularly ask to "swap Header, Lines, and Totals in sync," record that as evidence of product families.
5. **Write characterization/contract tests protecting old behavior.** For example, totals, exported contents, special-character escaping, and error rules must hold while structure changes.
6. **Only then extract product interfaces and the abstract factory.** Migrate creation logic incrementally, keep shared clients free of concrete classes, and test that each factory produces the right family.
7. **Remove legacy creation paths once migration completes.** Do not keep multiple public product-selection mechanisms simultaneously if they allow callers to mix families or create ambiguity over configuration sources.

**Note:** Refactoring is a structural change that in principle preserves committed behavior. Adding a new format or feature is a feature change; keep the two kinds of changes separate so testing and reviews can easily verify root causes.

## 9. Signs of over-engineering

| Code review sign | Why is it worth revisiting? | Leaner alternative |
| --- | --- | --- |
| `FactoryOfFactories` just to return one `ReceiptRenderer` | Adds a layer without creating a multi-type product family | A single `rendererFor(...)` function |
| Every factory has only a single `createRenderer()` | No coordination across product types exists yet | Strategy + DI |
| Every new class gets an interface despite having one fixed caller | Variant boundary lacks evidence | Use a concrete class; extract an interface when needed |
| Adding `WindowsHeaderFactory`, `WindowsFooterFactory` for a simple report | Splits creation points when clients do not need separate parts | A single renderer if sufficient for the workflow |
| Must fake five products just to test a sum calculation | Design pulls too many dependencies into business logic | Move calculation into a pure domain object |
| Many implementations return `null` or throw `UnsupportedOperationException` | Contract does not fit every family | Split capabilities or shrink the product-type set |
| Every client has `if (factory instanceof ...)` | Abstraction fails to hide important differences | Redesign the contract or keep separate flows |
| Creating speculative backup families with no actual usage | Carrying maintenance cost for future assumptions | Build when a concrete use case arrives |

Avoid misinterpreting **YAGNI** (*You Aren't Gonna Need It*) as "never abstract." A small interface that makes testing or swapping an existing dependency easier has clear value. Here, YAGNI reminds us **not to build an entire product-family hierarchy based on needs that have not appeared**.

## 10. Three comparison scenarios

### 10.1. Swapping only a sorting algorithm

An application needs to sort products by price, rating, or posting date. The client needs only `SortStrategy.sort(...)`. Each strategy produces a different ordering, not a suite of multiple product types that must go together. **Strategy** is usually clearer than Abstract Factory.

### 10.2. Choosing a storage driver

An application only needs a `DocumentRepository` to save and load documents; it may be backed by a database or object storage. If the client consumes only one repository interface and there are no related product types that must switch together, **DI with a single repository interface** may already suffice. When repository, transaction, and query builder must share a compatible context, a session-level or unit-of-work factory should be considered then.

### 10.3. Cross-platform UI widget suite

A screen needs `Button`, `Checkbox`, and `Dialog` in the same theme and platform. The whole widget set must swap between Windows and macOS, while components have consistent interaction conventions. This is a **good candidate for Abstract Factory** because there are multiple product types and a clear family invariant. However, if the UI framework already provides a built-in consistent theme and widget mechanism, there is no need to add another factory layer just to replicate it.

## 11. Decision table for a new requirement

Before choosing a pattern, you can fill out:

| Question to answer | Current example | Impact on decision |
| --- | --- | --- |
| What output does the client need? | One exported receipt string | Prefer a single `ReceiptRenderer` |
| How many product types must the client invoke? | One | Do not need Abstract Factory yet |
| Which variants need support now? | Text and HTML | Select implementation via Strategy/DI |
| What is the invariant across product types? | Not yet multiple product types | No need for family verification mechanisms |
| Must a whole suite swap when config changes? | Only swapping one renderer | Simple factory if centralizing selection is helpful |
| Is shared behavior stable? | `render(Receipt)` fits both formats | Keep interface small |
| What future signal triggers re-evaluation? | Clients start using separate section renderers that must match the same format | Re-evaluate Abstract Factory |

Conclusion for the current example: choose **`ReceiptRenderer` + constructor injection**, and add `rendererFor(...)` if you want to centralize format selection. When requirements shift toward multiple related product types, use the results of this table as the starting point for redesign.

## 12. Practice exercises

### Exercise 1 — Should we create product families?

An application only needs to send notifications via email or SMS. Initially there is `NotificationSender.send(message)` with two implementations. Explain why Strategy can satisfy the requirement. Next, suppose the system also needs `MessageComposer`, `DeliveryClient`, and `DeliveryReceiptParser` from the same provider protocol, which must not be mixed across families. Identify the signals that make Abstract Factory worth considering; explain how capability differences such as email attachments vs. SMS length limits should be handled.

### Exercise 2 — Simplifying a design

A teammate created `ReceiptAbstractFactory`, `ReceiptFactoryProvider`, `TextReceiptFactory`, `HtmlReceiptFactory`, and `ReceiptRenderer`, while each factory returns only **one** `ReceiptRenderer`. Propose a leaner organization for the same requirement, list which classes can be merged or removed, and write a test proving `ReceiptService` can still swap renderers.

### Exercise 3 — Identifying when to upgrade

Starting from `Demo.java`, suppose a new requirement forces clients to create and use three types independently—`HeaderRenderer`, `LineItemsRenderer`, and `TotalsRenderer`—across multiple export pipelines. Each HTML/text variant must use the same `Format` when assembling a receipt.

1. Draw the **product type × product family** matrix.
2. Design `ReceiptFamilyFactory` returning the three product interfaces.
3. Point out where the factory is chosen and where same-format fragments are verified.
4. Write a negative test with a factory intentionally mixing an HTML header and text totals.
5. Compare how many places must change when adding a Markdown family vs. adding a `TaxSummaryRenderer` product type.

### Exercise 4 — Critiquing an architectural proposal

The development team plans to create `CloudPlatformFactory` with `createEmailSender()`, `createCache()`, and `createPaymentGateway()` solely because all three can use the same cloud vendor. State the **coordination invariant** that must be proved before accepting the proposal. If the three services can switch vendors independently, propose injecting each interface separately instead of forcing the entire application to swap as one family.

## 13. Principles to remember

- **A variant is not a family:** two ways of performing one behavior usually need only Strategy or a simple interface.
- **A family needs a coordination reason:** multiple related product types that must be compatible and are typically swapped together.
- **Simplicity does not mean abandoning design:** placing `new` at the configuration boundary, keeping domain logic independent, and writing behavioral tests remain good architecture.
- **Upgrade only with evidence:** observe the need to create multiple product types, shared context/format constraints, and real risk of family-mixing bugs.
- **Understand the cost of both change axes:** Abstract Factory is usually convenient when adding new families, whereas adding new product types can affect every factory.

**Takeaway:** For **Learning Abstract Factory in Design Patterns**, what matters is not applying Abstract Factory everywhere, but **recognizing when the need for product families has genuinely formed**. Until that need exists, a simple class, an interface with dependency injection, or Strategy can be clearer, easier to test, and lower cost. Once multiple product types begin carrying compatibility constraints and must be swapped as a suite, Abstract Factory delivers value commensurate with its cost.
