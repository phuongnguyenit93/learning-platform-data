# Spread of new, Concrete Class Names, and if or switch Conditions in Client Code

## 1. Recognizing the problem in Abstract Factory

When learning **Abstract Factory** (a design pattern for creating a family of related objects), the first sign usually does not lie in the name of a design pattern, but in **client code**: a class responsible for performing a task knows too much about **how to select and instantiate concrete objects**.

For example, an application has two sets of UI components:

- **Light** family consisting of `LightButton` and `LightCheckbox`.
- **Dark** family consisting of `DarkButton` and `DarkCheckbox`.

A checkout screen needs both a button and a checkbox; a preferences dialog also needs both. The requirement is that each screen must use components **belonging to the same family**. If every screen instantiates them itself with `new`, hardcodes `Light*`/`Dark*` class names, and branches on the `light`/`dark` theme, the design smell begins to emerge.

What matters to recognize is not "having `new` is wrong" or "having `if` means you must use Abstract Factory". The issue is that **the decision of choosing a product family is duplicated across multiple clients**, whereas each client only needs to use the created products.

## 2. Symptoms in source code

Suppose `LightButton` and `DarkButton` implement the `Button` interface; `LightCheckbox` and `DarkCheckbox` implement the `Checkbox` interface.

Two existing client classes might be written as follows (the snippet focuses on initialization; remaining fields and methods are omitted):

```java
class CheckoutScreen {
    private final Button payButton;
    private final Checkbox acceptTerms;

    CheckoutScreen(String theme) {
        if ("dark".equals(theme)) {
            payButton = new DarkButton();
            acceptTerms = new DarkCheckbox();
        } else {
            payButton = new LightButton();
            acceptTerms = new LightCheckbox();
        }
    }
}

class PreferencesDialog {
    private final Button saveButton;
    private final Checkbox notifications;

    PreferencesDialog(String theme) {
        switch (theme) {
            case "dark" -> {
                saveButton = new DarkButton();
                notifications = new DarkCheckbox();
            }
            case "light" -> {
                saveButton = new LightButton();
                notifications = new LightCheckbox();
            }
            default -> throw new IllegalArgumentException(
                "Unsupported theme: " + theme
            );
        }
    }
}
```

Both clients are currently performing **two separate jobs**:

1. Deciding which UI family the components should belong to.
2. Using those components to serve the screen or dialog.

The first job appears in multiple classes; this is where changes spread when the application adds variants.

### Three signs to watch closely

| Sign | How it looks in code | Why it matters |
| --- | --- | --- |
| `new` appears across clients | Many screens contain `new LightButton()`, `new DarkCheckbox()` | Clients are taking responsibility for assembling product families themselves |
| Concrete class names are repeated | Clients know `LightButton`, `DarkButton`, `LightCheckbox`, `DarkCheckbox` | A new family impacts many consuming classes |
| The same `if`/`switch` branch is duplicated | Each screen distinguishes `light` and `dark` | Family selection rules easily diverge and get missed during edits |

In the example, `CheckoutScreen` implicitly treats any value other than `dark` as `light`, while `PreferencesDialog` rejects invalid values. This small discrepancy already causes inconsistent behavior when a configuration value has a typo like `drak`.

Even if both classes validate input properly, adding a new variant still requires editing multiple places.

## 3. From local symptom to cost of change

Suppose the team wants to add a **High Contrast** theme, consisting of `HighContrastButton` and `HighContrastCheckbox`.

With the old design, you must find every client branching on `theme`, add `case "high-contrast"` or `else if`, and instantiate the matching classes at each location. If one screen is left unedited, that feature may throw an error or silently fall back to the default theme.

A typical cascade of changes:

```mermaid
flowchart TD
    A["Add High Contrast family"] --> B["Find every client with theme if / switch"]
    B --> C["Edit CheckoutScreen"]
    B --> D["Edit PreferencesDialog"]
    B --> E["Edit other screens"]
    C --> F["Verify matching Button and Checkbox selection"]
    D --> F
    E --> F
    F --> G["Test application-wide consistency"]
```

Common technical consequences:

- **Tight coupling:** clients depend on the names and constructors of multiple concrete classes rather than only on the behavior they need.
- **Widespread edits:** one new product family forces changes in many clients even though their business logic has not changed.
- **Risk of mixing families:** a branch might create `DarkButton` but accidentally create `LightCheckbox`. Individual objects are still type-valid, yet they no longer belong to the same variant.
- **Inconsistent branching rules:** one screen has a default, another throws an error; another place might accept uppercase variant names while others do not.
- **Hard to test in isolation:** to test a client, tests must deal with concrete classes or all selection branches instead of passing a simple substitute set of objects.

This is a symptom of **entangling creation decisions with usage logic**. Abstract Factory resolves the decision of creating a *family* of products and lets clients depend only on a shared contract.

### The "what if it changes…" test

When reading code, try asking:

1. **If a third product family is added**, how many clients must be modified?
2. **If a concrete product's constructor changes**, how many screens are affected?
3. **If Button and Checkbox compatibility must be guaranteed**, who currently enforces it?
4. **If a client needs to be tested independently**, is it easy to pass in a mock product set?
5. **If another product type is added** such as `Menu`, which families must provide a corresponding version?

If the answer repeatedly is "multiple clients must be edited" and the products **are selected along the same variant**, that is a strong signal to consider Abstract Factory.

## 4. Separating "choosing a family" from "using a family"

An appropriate organization is:

- **Abstract products:** `Button`, `Checkbox` describe the shared capabilities of each product type.
- **Concrete products:** `LightButton`, `LightCheckbox`, `DarkButton`, `DarkCheckbox` implement the behavior of each variant.
- **Abstract factory:** `UiFactory` declares methods for creating related products.
- **Concrete factories:** `LightUiFactory` creates the entire Light family; `DarkUiFactory` creates the entire Dark family.
- **Client:** `CheckoutScreen`, `PreferencesDialog` only call methods on `UiFactory`.
- **Composition root:** the application startup site selects a concrete factory and provides it to clients.

```mermaid
flowchart TD
    ROOT["Composition root: select variant"] --> LF["LightUiFactory"]
    ROOT --> DF["DarkUiFactory"]
    LF -. "implements" .-> AF["UiFactory"]
    DF -. "implements" .-> AF
    AF -->|createButton| B["Button"]
    AF -->|createCheckbox| C["Checkbox"]
    SCREEN["CheckoutScreen / PreferencesDialog"] -->|depends on| AF
    LF --> LB["LightButton + LightCheckbox"]
    DF --> DB["DarkButton + DarkCheckbox"]
```

`new` and variant selection **still exist**, but they are consolidated into the place responsible for creation. Clients do not need to know concrete product names; as a result, new decisions rarely leak into usage code.

## 5. Java 17 example: from self-creating clients to receiving a factory

The complete example below uses string outputs to simulate component rendering. Save it as `FactoryRecognitionDemo.java` and compile with JDK 17 or later.

```java
public final class FactoryRecognitionDemo {

    // 1. Abstract products
    interface Button {
        String render();
    }

    interface Checkbox {
        String render();
    }

    // 2. Concrete products of the Light family
    static final class LightButton implements Button {
        @Override
        public String render() {
            return "Light Button";
        }
    }

    static final class LightCheckbox implements Checkbox {
        @Override
        public String render() {
            return "Light Checkbox";
        }
    }

    // Concrete products of the Dark family
    static final class DarkButton implements Button {
        @Override
        public String render() {
            return "Dark Button";
        }
    }

    static final class DarkCheckbox implements Checkbox {
        @Override
        public String render() {
            return "Dark Checkbox";
        }
    }

    // 3. Abstract factory: contract for the entire product family
    interface UiFactory {
        Button createButton();
        Checkbox createCheckbox();
    }

    // 4. Concrete factories
    static final class LightUiFactory implements UiFactory {
        @Override
        public Button createButton() {
            return new LightButton();
        }

        @Override
        public Checkbox createCheckbox() {
            return new LightCheckbox();
        }
    }

    static final class DarkUiFactory implements UiFactory {
        @Override
        public Button createButton() {
            return new DarkButton();
        }

        @Override
        public Checkbox createCheckbox() {
            return new DarkCheckbox();
        }
    }

    // 5. Clients use only the shared contract
    static final class CheckoutScreen {
        private final Button payButton;
        private final Checkbox acceptTerms;

        CheckoutScreen(UiFactory factory) {
            this.payButton = factory.createButton();
            this.acceptTerms = factory.createCheckbox();
        }

        void show() {
            System.out.println("Checkout: "
                    + payButton.render() + ", " + acceptTerms.render());
        }
    }

    static final class PreferencesDialog {
        private final Button saveButton;
        private final Checkbox notifications;

        PreferencesDialog(UiFactory factory) {
            this.saveButton = factory.createButton();
            this.notifications = factory.createCheckbox();
        }

        void show() {
            System.out.println("Preferences: "
                    + saveButton.render() + ", " + notifications.render());
        }
    }

    // 6. Select factory at the application entry point
    public static void main(String[] args) {
        if (args.length > 1) {
            throw new IllegalArgumentException(
                    "Accepts at most one theme argument");
        }

        String theme = args.length == 0 ? "light" : args[0];
        UiFactory factory = switch (theme) {
            case "light" -> new LightUiFactory();
            case "dark" -> new DarkUiFactory();
            default -> throw new IllegalArgumentException(
                    "Unsupported theme: " + theme);
        };

        new CheckoutScreen(factory).show();
        new PreferencesDialog(factory).show();
    }
}
```

Run it:

```bash
javac -encoding UTF-8 FactoryRecognitionDemo.java
java FactoryRecognitionDemo dark
```

Output:

```text
Checkout: Dark Button, Dark Checkbox
Preferences: Dark Button, Dark Checkbox
```

The key difference is that the two clients **do not receive the `theme` parameter at all**. They only receive `UiFactory`, call the two creation methods, and use the returned objects. The same factory is passed to both clients, so the selected product family is consistent in the example.

Try searching for `new LightButton`, `new DarkCheckbox`, `case "dark"`:

- They only appear where **concrete factories are implemented** or **the factory is selected**.
- They do not appear inside `CheckoutScreen` or `PreferencesDialog`.

This shift is the goal of the refactoring: moving variant knowledge out of clients.

## 6. When adding a variant, what actually needs to change?

Suppose the **High Contrast** set is added. With Abstract Factory, you can:

1. Create `HighContrastButton` and `HighContrastCheckbox` implementing `Button` and `Checkbox`.
2. Create `HighContrastUiFactory implements UiFactory`, returning those two new concrete products.
3. Add the selection case for `HighContrastUiFactory` at the initialization point.

`CheckoutScreen` and `PreferencesDialog` **do not need to change** as long as the `UiFactory` contract still meets their needs.

This does not mean adding a variant requires zero lines of code changed. Configuration-to-factory mapping still needs to know about the new variant; if there are many families, an appropriate factory registry can be considered. The benefit is that **the scope of edits is localized** with minimal impact on the business logic consuming the products.

It is also important to distinguish two axes of extension:

| Change | Typical impact with Abstract Factory |
| --- | --- |
| **Add a product family** (`HighContrast`) | Add concrete products/factory and update the factory selection site; clients usually stay unchanged |
| **Add a product type** (`Slider` alongside `Button`/`Checkbox`) | Must add `createSlider()` to the abstract factory and implement it in every concrete factory; clients using `Slider` also need corresponding usage code |

Abstract Factory is usually convenient when **adding product families**, but carries a cost when frequently adding **product types**. Identifying the right axis of variation helps avoid applying the pattern out of habit.

## 7. Having `new` or `if` does not automatically mean Abstract Factory is needed

Do not apply this pattern automatically just because you spot a keyword:

| Observed situation | Approach that may fit better |
| --- | --- |
| Client creates a simple object with no variants and no duplication across places | Keeping direct `new` may be clear and sufficient |
| Only need to create **one product type** with multiple initialization options | Consider simple factory, factory method, `Supplier`, or constructor injection |
| `if` decides business rules, not an object family | Keep the condition in the proper business logic layer |
| Product family has multiple compatible components and multiple clients choose them together | Abstract Factory is a strong candidate |
| Only colors, labels, or a few configuration values differ, not product types | A data configuration or theme object may be simpler |

For example:

```java
// Business rule: not a sign for Abstract Factory.
if (invoice.isOverdue()) {
    sendReminder(invoice);
}

// Simple instantiation scoped to one class: no spreading problem yet.
Money total = new Money(amount, currency);
```

Similarly, removing every `new` from a program is impossible and unnecessary. The design pattern simply **places product creation where the responsibility belongs**. One centralized `switch` at the composition root to select `UiFactory` is usually a clearer design than many duplicated `switch` statements in clients.

## 8. Process for recognizing and improving existing code

When encountering multiple object-creation branches, you can proceed in order:

1. **List the product types:** for example, `Button` and `Checkbox`.
2. **List the compatible families:** for example, Light and Dark, and build a matrix showing which complete products each family has.
3. **Find duplicated selection decisions:** `if`/`switch` statements branching on the same parameter alongside `new ConcreteClass()` across multiple clients.
4. **Define responsibility boundaries:** clients use products; the factory creates the product family; the startup point decides which factory to choose.
5. **Introduce product interfaces and the factory interface:** abstract only the behaviors clients actually need.
6. **Create each concrete factory and update clients to accept the factory:** prefer constructor injection so dependencies are explicit.
7. **Re-verify behavior:** for each variant, created products must belong to the same family; invalid configurations must be handled uniformly; clients no longer directly mention concrete product names.

Questions to confirm the refactoring achieved its goal:

- Does adding a new family still require modifying `CheckoutScreen` and `PreferencesDialog`?
- Can clients accept a mock `UiFactory` in tests?
- Does each concrete factory always produce both `Button` and `Checkbox` of its exact variant?
- Is the variant selection rule decided in one clear place?

### Self-check exercise

A reporting application supports two output families:

- `PdfExportFactory` creates `PdfDocument` and `PdfChart`.
- `HtmlExportFactory` creates `HtmlDocument` and `HtmlChart`.

Currently, `InvoiceReport` and `SalesReport` both take `format` and use `if` to directly `new` each document and chart type.

Identify the **clients**, the **two abstract product types**, the **two concrete product families**, the **abstract factory**, and the **place to select the concrete factory**. Then answer for yourself: when adding the `Markdown` format with both document and chart, which classes should change and which classes should remain unchanged?

Hint: report content generation should rely only on the document and chart contracts. The decision of "PDF or HTML" belongs to the factory selection site, while creating compatible components for each format belongs to the concrete factory.

---

**Conclusion:** the strongest signal of this problem is **multiple clients knowing concrete class names and duplicating selection logic for a family of related objects**. Abstract Factory centralizes product family instantiation, keeping clients dependent only on abstractions and reducing the blast radius of edits when new variants are added.
