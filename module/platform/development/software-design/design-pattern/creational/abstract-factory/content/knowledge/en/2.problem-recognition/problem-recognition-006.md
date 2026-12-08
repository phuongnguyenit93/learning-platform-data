# Criteria for Choosing Abstract Factory and Cases Where a Simple Factory Suffices

**Abstract Factory** is a design pattern in the **Creational Design Pattern** group, typically used when an application needs to create **multiple related product types** belonging to **a unified family**. However, simply seeing many constructors, multiple classes implementing an interface, or a `switch` statement does not mean you should apply Abstract Factory. In many applications, **a simple factory with a single method selecting an implementation** already solves the problem well, with fewer classes and better readability.

This lesson belongs to the **Problem Recognition** chapter of the **SOFTWARE_DESIGN_DESIGN_PATTERN_CREATIONAL_ABSTRACT_FACTORY** module — learning Abstract Factory in design patterns. The goal is to provide **verifiable selection criteria**, analyze trade-offs, and use Java 17 examples to determine when Abstract Factory is warranted and when a simple factory suffices.

## 1. Two different creation needs

Compare the following two requirements:

**Scenario A — report export:** The user chooses `PDF` or `CSV`. The application only needs a single `ReportExporter` object to export the report in that format.

**Scenario B — cross-platform UI:** The user chooses `LIGHT` or `DARK`. A screen needs **both** a `Button` and a `Dialog` of the same theme; creating a `LightButton` alongside a `DarkDialog` makes the UI inconsistent.

| Question | Report export | Multi-theme UI |
| --- | --- | --- |
| How many **product types** does the client need to create? | One: `ReportExporter` | Two: `Button`, `Dialog` |
| Are there interchangeable implementations? | `PdfExporter`, `CsvExporter` | `LightButton`/`DarkButton` and `LightDialog`/`DarkDialog` |
| Must the product types **change together**? | Not applicable since there is only one type | Yes: both components must share the same theme |
| What does the client need the factory to do? | `create(format)` returns one exporter | `createButton()` and `createDialog()` from the same factory |
| Design that usually suffices | **Simple Factory** or a variant-selecting creation method | **Abstract Factory** |

Class count is not the deciding criterion. A more valuable criterion is the **business invariant**: *must multiple product types be created as a compatible set under the same variant decision?*

## 2. Getting terminology right before choosing

Several factory terms are easily used interchangeably:

| Term | Role | Identifying sign |
| --- | --- | --- |
| **Simple Factory** | A class or method centralizing selection and instantiation of an implementation | Usually has `create(type)` and an internal `switch`/config mapping |
| **Abstract Factory** | An interface declaring how to create **multiple product types** in a family; each concrete factory represents one family | `UiFactory` has `createButton()`, `createDialog()`; `LightUiFactory` implements both |
| **Factory Method** | A creation method that subclasses can override to decide the created product within an inheritance hierarchy | A base class calls a factory method implemented by subclasses |
| **Builder** | Constructs one object with multiple steps or optional configuration parameters | `builder.set...().build()` produces a complete object |

**Simple Factory** is a common code-organization idiom, not one of the 23 named GoF patterns. Naming a class `ReportExporterFactory` **does not automatically make it an Abstract Factory**. Nor should a **static factory method** like `ReportExporter.of(format)` be equated with the GoF Factory Method pattern: the names sound similar, yet the mechanics and goals can differ.

## 3. Criteria checklist: when does Abstract Factory add value?

Evaluate the following questions in order. Do not merely count occurrences of `new` in code.

### Criterion 1: Are there at least two genuinely related **product types**?

For example, `Button` and `Dialog` are two product types. Each type has multiple implementing classes, yet they serve distinct responsibilities on the same screen. If there is only `ReportExporter` with `PdfExporter` and `CsvExporter`, we only have **multiple options for one product type**; a simple factory usually suffices.

The number two is a **heuristic for typical usage**, not a hard requirement of Java or the pattern: a system can introduce abstractions early to prepare for extension, yet there should be a **clear need** before accepting an extra layer of indirection.

### Criterion 2: Are there product families that change together along one variation axis?

For example, the `theme` axis creates the families:

| Theme | Button | Dialog |
| --- | --- | --- |
| `LIGHT` | `LightButton` | `LightDialog` |
| `DARK` | `DarkButton` | `DarkDialog` |

Switching from `LIGHT` to `DARK` means **swapping the entire product set**. If `Button` changes with the theme while `Dialog` is completely independent of the theme, forcing them into a single `UiFactory` may bring no benefit.

### Criterion 3: Are there incompatible or undesirable combinations?

An invariant can be stated clearly: **every `Button` and `Dialog` appearing on the same screen must belong to the same theme**. Abstract Factory centralizes the responsibility for enforcing this invariant inside `LightUiFactory` or `DarkUiFactory`.

If *every product combination is valid*, with no requirement to swap together, the reason to bundle them into one family becomes much weaker. Merely having multiple interfaces or a shared package prefix is not enough to prove a product family exists.

### Criterion 4: Do clients need to stay independent of concrete implementations?

If many screens, services, or modules need `Button`/`Dialog`, having clients use `UiFactory`, `Button`, and `Dialog` avoids scattering `new Light...` calls and theme selection conditionals. However, if only one place creates one simple object type, **a small factory centralizing selection** already provides the needed decoupling.

### Criterion 5: Is the variation axis likely to change together while product types stay relatively stable?

Abstract Factory is usually favorable when **adding new families**: add `HighContrastUiFactory` while clients keep using the existing contract. Conversely, when **adding a new product type** such as `Tooltip`, every concrete factory typically has to add `createTooltip()`. If the list of product types changes constantly, the cost of updating the contract and factories rises.

### Criterion 6: Is the indirection cost worth paying?

Abstract Factory typically adds product interfaces, an abstract factory interface, a concrete factory per family, concrete products, and a wiring site to select the factory. The benefit is clear only when those classes help **prevent family-mixing bugs, avoid duplicated selection logic, or isolate real volatility**. Otherwise, they lengthen the trace of a single instantiation call.

## 4. Pragmatic decision flowchart

```mermaid
flowchart TD
    Start["Need to choose an object creation approach"]
    Multi{"Are there multiple product types<br/>that must coordinate?"}
    Families{"Must they switch<br/>along the same variation axis?"}
    Constraint{"Is there a compatibility invariant<br/>between the product types?"}
    AF["Consider Abstract Factory"]
    SF["Simple factory / DI / direct new"]
    Separated["Small independent factories<br/>or DI as needed"]

    Start --> Multi
    Multi -->|No| SF
    Multi -->|Yes| Families
    Families -->|No| Separated
    Families -->|Yes| Constraint
    Constraint -->|Yes| AF
    Constraint -->|No or unclear| Separated
```

The diagram is an **analysis guide**, not a mandatory algorithm. For instance, if only one family exists today yet adding several families is already approved on the roadmap, an Abstract Factory design can still be justified. Conversely, even with two product types and two families, if creation happens in just one small place, compare the simplicity of the current solution before splitting out multiple interfaces.

## 5. When a Simple Factory suffices: selecting a ReportExporter

Requirement: the application exports the same data to `PDF` or `CSV`. The client needs only one **product type** `ReportExporter`; `PdfExporter` and `CsvExporter` are **interchangeable alternatives**, with no second product needing to match the family.

### 5.1. Standalone Java 17 example

Save the following code into `SimpleExporterDemo.java`:

```java
import java.util.Locale;

public final class SimpleExporterDemo {
    enum Format {
        PDF, CSV;

        static Format parse(String raw) {
            if (raw == null || raw.isBlank()) {
                throw new IllegalArgumentException("Format must not be blank");
            }
            return switch (raw.trim().toLowerCase(Locale.ROOT)) {
                case "pdf" -> PDF;
                case "csv" -> CSV;
                default -> throw new IllegalArgumentException(
                        "Unsupported format: " + raw);
            };
        }
    }

    interface ReportExporter {
        String export(String title);
    }

    static final class PdfExporter implements ReportExporter {
        @Override
        public String export(String title) {
            return "PDF report: " + title;
        }
    }

    static final class CsvExporter implements ReportExporter {
        @Override
        public String export(String title) {
            return "CSV report: " + title;
        }
    }

    // A simple factory returning one product type.
    static final class ReportExporterFactory {
        static ReportExporter create(Format format) {
            return switch (java.util.Objects.requireNonNull(format)) {
                case PDF -> new PdfExporter();
                case CSV -> new CsvExporter();
            };
        }
    }

    static final class ReportService {
        private final ReportExporter exporter;

        ReportService(ReportExporter exporter) {
            this.exporter = java.util.Objects.requireNonNull(exporter);
        }

        String run(String title) {
            return exporter.export(title);
        }
    }

    public static void main(String[] args) {
        if (args.length > 1) {
            throw new IllegalArgumentException("Accepts at most one format");
        }

        Format format = Format.parse(args.length == 0 ? "pdf" : args[0]);
        ReportExporter exporter = ReportExporterFactory.create(format);
        System.out.println(new ReportService(exporter).run("Q1 Revenue"));
    }
}
```

Compile and run with JDK 17 or later:

```bash
javac -encoding UTF-8 SimpleExporterDemo.java
java SimpleExporterDemo pdf
java SimpleExporterDemo csv
```

Output of both runs:

```text
PDF report: Q1 Revenue
CSV report: Q1 Revenue
```

The example returns illustrative strings only, without creating real PDF/CSV files. `ReportExporterFactory.create()` centralizes the `Format → ReportExporter` mapping; `ReportService` knows only the interface and receives the implementation via constructor injection. Thus, **decoupling from concrete classes is still achieved** without adding `AbstractReportFactory`, `PdfReportFactory`, and `CsvReportFactory` with unneeded creation methods.

### 5.2. When can it be even simpler?

If there is only one implementation `PdfExporter`, no variant-selection configuration, and the object is created in just one place, calling `new PdfExporter()` at the composition root and passing it into `ReportService` is completely reasonable. A separate factory class adds no value if it merely wraps a single constructor. Match abstraction level to **actual change needs**.

## 6. When Abstract Factory shows its value: creating a full UI set

Requirement: every screen must create `Button` and `Dialog` in the same theme. If each product has its own separate factory, the client or composition root must remember to pick **both variants consistently**. Having one `UiFactory` create the entire set turns this rule into a design boundary.

### 6.1. Product matrix and family-mixing risk

| | `LightDialog` | `DarkDialog` |
| --- | --- | --- |
| `LightButton` | Valid: both `LIGHT` | Undesirable when theme consistency is required |
| `DarkButton` | Undesirable when theme consistency is required | Valid: both `DARK` |

What makes Abstract Factory useful is **the two undesirable diagonal cells**. Java can still compile code creating `LightButton` and `DarkDialog` if both classes satisfy their interfaces. A properly implemented concrete factory centralizes responsibility for creating same-family products, helping clients avoid independent selection.

### 6.2. Standalone Java 17 example

Save the code into `UiFamilyDemo.java`:

```java
import java.util.Locale;

public final class UiFamilyDemo {
    interface Button {
        String render();
    }

    interface Dialog {
        String render();
    }

    // Abstract Factory: declares multiple product types in one family.
    interface UiFactory {
        Button createButton();
        Dialog createDialog();
    }

    record LightButton() implements Button {
        @Override
        public String render() { return "LIGHT button"; }
    }

    record LightDialog() implements Dialog {
        @Override
        public String render() { return "LIGHT dialog"; }
    }

    record DarkButton() implements Button {
        @Override
        public String render() { return "DARK button"; }
    }

    record DarkDialog() implements Dialog {
        @Override
        public String render() { return "DARK dialog"; }
    }

    static final class LightUiFactory implements UiFactory {
        @Override
        public Button createButton() { return new LightButton(); }

        @Override
        public Dialog createDialog() { return new LightDialog(); }
    }

    static final class DarkUiFactory implements UiFactory {
        @Override
        public Button createButton() { return new DarkButton(); }

        @Override
        public Dialog createDialog() { return new DarkDialog(); }
    }

    static final class SettingsScreen {
        private final UiFactory factory;

        SettingsScreen(UiFactory factory) {
            this.factory = java.util.Objects.requireNonNull(factory);
        }

        String render() {
            Button save = factory.createButton();
            Dialog confirm = factory.createDialog();
            return save.render() + " | " + confirm.render();
        }
    }

    // Assembly point responsible for selecting one concrete factory.
    static UiFactory select(String rawTheme) {
        String theme = java.util.Objects.requireNonNull(rawTheme)
                .trim().toLowerCase(Locale.ROOT);
        return switch (theme) {
            case "light" -> new LightUiFactory();
            case "dark" -> new DarkUiFactory();
            default -> throw new IllegalArgumentException("Unsupported theme: " + rawTheme);
        };
    }

    public static void main(String[] args) {
        if (args.length > 1) {
            throw new IllegalArgumentException("Accepts at most one theme");
        }

        UiFactory factory = select(args.length == 0 ? "light" : args[0]);
        System.out.println(new SettingsScreen(factory).render());
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 UiFamilyDemo.java
java UiFamilyDemo light
java UiFamilyDemo dark
```

Output of both runs:

```text
LIGHT button | LIGHT dialog
DARK button | DARK dialog
```

`SettingsScreen` does not need to know `LightButton` or `DarkDialog`; it simply calls two methods on the same factory selected at the composition root. This is the core difference from Simple Factory in section 5: **one theme choice governs multiple product types that must operate consistently**.

Abstract Factory **does not automatically prove** a concrete factory is always bug-free: a developer can still mistakenly make `DarkUiFactory.createDialog()` return `LightDialog`. Hence, compatibility testing at the factory level is needed, especially when plugins or external implementations exist.

## 7. Do not confuse multiple product types with a product family

An application might need `EmailSender`, `Logger`, `Cache`, and `PaymentGateway`, yet having four interfaces present together **does not prove** they belong in an `ApplicationFactory`. Examine whether they change together under one decision and whether any combinations are forbidden.

For example:

- If `Cache` can be Redis or in-memory, while `EmailSender` can be SMTP or an API provider, and **every pair combination is valid**, the two dependencies should be chosen independently. Constructor injection or two small factories are usually easier to maintain.
- If `SqlConnection` and `SqlQueryBuilder` must use the same `PostgreSQL` or `SQL Server` dialect, that is a clear reason to consider a `DatabaseFactory` creating both under the same family.
- If `PdfExporter` and `CsvExporter` are just two implementations of **one** `ReportExporter`, having two classes does not form a product suite.

The distinction lies in **the relationship among product types**, not package location, concrete class count, or the name `Factory`.

## 8. Trade-off costs when choosing Abstract Factory

With `P` product types and `F` product families, an Abstract Factory structure typically has `P` product interfaces, one abstract factory, `F` concrete factories, and up to `P × F` concrete products if each matrix cell needs its own class. This is a model for estimating **source-code type count**, not a runtime performance formula.

| Type of change | Simple Factory for one product | Abstract Factory for multiple products |
| --- | --- | --- |
| Add an implementation of the same product type | Add class and one mapping in `create(type)` | If it is a **new family**, usually add products for each type, a concrete factory, and factory selection |
| Add an independent product type | Add interface/class or separate factory if needed | Add product interface, method on abstract factory, and update **all** required concrete factories |
| Trace where an object is created | Follow `create(type)` then constructor | Follow configuration → selector → concrete factory → `create...()` method |
| Ensure same-family products | Not applicable if creating only one type; multiple independent factories require separate coordination | Concrete factory centralizes creating a consistent product set |
| Cost for a small team | Less abstraction, easier to read | More classes, contracts, and tests |

Adding a product family is usually smooth with Abstract Factory because clients stay unchanged, whereas adding a new **product type** can bloat the contract. When multiple concrete factories are maintained externally, adding `createTooltip()` to the interface also forces those implementers to update their source code or face runtime risks with older binaries.

A system with only one screen, two product types, and one fixed theme can use a relatively simple direct structure. Once there are **multiple clients all swapping a product set**, the risk of duplicated variant-selection conditionals rises, and Abstract Factory becomes more worthwhile.

## 9. Path from Simple Factory to Abstract Factory as requirements grow

There is no need to predict every future variant upfront. A practical evolution path:

1. **Start from real needs.** If only `ReportExporter` is needed, build `ReportExporterFactory.create(format)` or pick the implementation right at the composition root.
2. **Observe new requirements.** If the same export format also mandates choosing `DocumentWriter`, `ImageRenderer`, and `ChartRenderer` consistently between `HTML`/`PDF`, write out the product matrix and compatibility invariants explicitly.
3. **Extract product interfaces.** For example, `DocumentWriter` and `ChartRenderer`: define the shared behavior clients need, avoiding format-specific types in the contract.
4. **Create the abstract factory.** Declare creation methods for the product types that genuinely must switch together, such as `ReportFamilyFactory.createWriter()` and `createChartRenderer()`.
5. **Create concrete factories per format.** `HtmlReportFactory` creates both HTML implementations; `PdfReportFactory` creates both PDF implementations.
6. **Move selection into the composition root.** Read configuration once per export task, select one concrete factory, and pass it to clients.
7. **Add contract tests.** Verify each factory produces compatible products and test business flows that combine them.

Crucially, **do not maintain two uncontrolled product creation paths simultaneously**. If a client still calls `ReportExporterFactory.create(PDF)` while another place selects an `HTML` renderer, family-mixing risk remains despite having added an abstract factory. When refactoring, migrate all clients responsible for coordinating products onto the same contract.

## 10. Testing the criterion with a concrete invariant

An Abstract Factory design is valuable when it protects a testable requirement. For the UI example, the invariant is: **the `Button` and `Dialog` pair returned by a factory must belong to the same theme**.

JUnit 5 test example (placed in an appropriate package with access to `UiFamilyDemo`'s nested classes):

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class UiFamilyDemoTest {
    @Test
    void lightFactoryCreatesMatchingFamily() {
        var screen = new UiFamilyDemo.SettingsScreen(
                new UiFamilyDemo.LightUiFactory());
        assertEquals("LIGHT button | LIGHT dialog", screen.render());
    }

    @Test
    void darkFactoryCreatesMatchingFamily() {
        var screen = new UiFamilyDemo.SettingsScreen(
                new UiFamilyDemo.DarkUiFactory());
        assertEquals("DARK button | DARK dialog", screen.render());
    }
}
```

This illustrative test assumes the project already has JUnit Jupiter configured. In real UI applications, verify **actual behavior, theme rules, and real compatibility** rather than relying only on `LIGHT`/`DARK` strings. If you cannot state an important multi-product invariant worth testing, that is a signal to reconsider applying Abstract Factory.

## 11. Common mistakes when choosing a pattern

| Mistake | Why it is problematic | How to reconsider |
| --- | --- | --- |
| "There are many classes, so use Abstract Factory" | Class count does not indicate a need to create multiple product types of one family | List product types, families, and compatibility matrix |
| "One interface has three implementations, so Abstract Factory is needed" | Still only one product type | Use Simple Factory, DI, or choose implementation at composition root |
| Creating an `AbstractFactory` with just one `create()` method and subclassing it for every variant | Adds inheritance layers without solving a product-family problem | Pick a simple factory if creating only one product type |
| Bundling everything into `GlobalFactory` | Creates a bloated contract even when objects vary independently | Split by groups that share a real compatibility invariant |
| Letting clients `switch(theme)` separately for each product | Easy to pick cross-family products within one workflow | Select one concrete factory for the whole set at the assembly point |
| Using Abstract Factory when every combination is valid | Imposes unnecessary constraints and maintenance cost | Use independent dependencies/factories |
| Building factories upfront for non-existent products just out of fear of the future | Increases reading and test overhead with no verified value | Design small first and refactor when real requirements appear |
| Treating having a factory as enough proof of same-family consistency | Concrete factories can still instantiate the wrong product | Add contract tests verifying each family |

## 12. Three scenarios to make your own decision

**Scenario 1 — payments:** The application selects `StripePaymentGateway` or `BankTransferGateway`. Once selected, business logic only calls `PaymentGateway.pay()`. If there is no second product type that must switch together, **a simple factory or DI** suffices. Naming it `PaymentGatewayFactory` does not itself require Abstract Factory.

**Scenario 2 — cross-platform UI:** The application runs on Windows and macOS; each platform has a different `Button`, `Menu`, and `Dialog` that must preserve matching style within a window. **Abstract Factory fits** because one platform decision governs multiple related product types.

**Scenario 3 — sales system:** The application uses `SmsSender` (provider A/B) and `InvoiceGenerator` (PDF/HTML). The two choices are independent; all combinations are valid. **Do not force them into a `SalesFactory` just because both appear in the sales flow.** If legal or business rules later require certain sender/generator pairs to go together, define the new invariant clearly before changing the design.

To review another requirement, fill out this table:

| Clarify | Question |
| --- | --- |
| Product types | **Which distinct product types** does the client need? |
| Families | Which configuration/variant defines a **suite** of products? |
| Compatibility | Which combinations are valid, which must be forbidden, and why? |
| Variation | Are new families added often, or are new product types added often? |
| Scope | Is the choice made at startup, per request, or per task? |
| Cost | Does the consistency benefit outweigh the cost of contracts and concrete factories? |

## 13. Final checklist before applying Abstract Factory

- [ ] There are **multiple product types**, not just multiple classes implementing the same interface.
- [ ] There is a **shared selection axis** (theme, platform, database dialect, provider...) affecting those product types.
- [ ] There is a **compatibility invariant** or concrete business reason requiring the products to share a family.
- [ ] Clients need to work across families without knowing concrete classes.
- [ ] Planned family additions/changes make centralizing selection in a factory genuinely save edits.
- [ ] Considered the cost of adding product interfaces, abstract factory, concrete factories, tests, and wiring site.
- [ ] Recognized the consequence of adding a new **product type**: concrete factories will need updates.
- [ ] If only selecting one implementation of one product type, considered Simple Factory, DI, or `new` at the composition root.
- [ ] If products are independent, avoided lumping them into one large factory lacking a shared invariant.
- [ ] Can test consistency of each product family when choosing Abstract Factory.

**Takeaway:** Choose **Abstract Factory** when the problem demands creating **a suite of products belonging to the same family** and isolating family selection from clients. Choose **a simple factory** when the requirement is merely selecting **one product among multiple implementations**. The decisive criterion is **compatibility and co-variation among product types**, not class count or whether the project uses the word `Factory`.
