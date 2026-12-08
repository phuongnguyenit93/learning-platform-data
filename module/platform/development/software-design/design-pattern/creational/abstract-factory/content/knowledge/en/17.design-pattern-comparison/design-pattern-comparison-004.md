# Abstract Factory vs. Prototype When Products Are Created by Copying Prototypes

When designing software with **Abstract Factory**, we often imagine each concrete factory using `new` to create a suite of products belonging to the same family. However, if products have complex configurations or need to be based on pre-prepared sample objects, a factory can also **create products by copying prototypes**.

This is the intersection between two creational design patterns:

- **Abstract Factory** defines *which product types must be created together in a family* and provides an interface for clients to request them.
- **Prototype** defines *which template object a new object is created from and how it is copied*, instead of forcing the client to know the concrete class constructor.

The two patterns address **two different aspects of instantiation**. They can be used independently or combined: a **concrete abstract factory stores compatible prototypes**, and each creation method returns a copy of the corresponding prototype.

## 1. Identifying the Need Before Choosing a Pattern

Suppose an application has two UI themes: **Light** and **Dark**. Each theme requires a `Button` and a `Dialog`. Products on the same screen must share the same theme to coordinate consistently.

| Product type / Product family | Light | Dark |
| --- | --- | --- |
| `Button` | Light button with Light color and styles | Dark button with Dark color and styles |
| `Dialog` | Light dialog | Dark dialog |

If your main concern is selecting the **themed button and dialog pair**, Abstract Factory is the direct candidate:

```java
interface UiFactory {
    Button createButton();
    Dialog createDialog();
}
```

Each factory is responsible for creating compatible products in one column of the table. The internal creation mechanism can call a constructor, invoke a builder, pull from a pool, or copy from a prototype, as long as the product and factory contracts are upheld.

If the problem is simply **creating another button configured like an existing template button**, Prototype may be enough:

```java
Button newButton = buttonPrototype.copy();
```

That snippet does not by itself define a product *family* or coordination rules between buttons and dialogs. To solve the product-family problem, you also need Abstract Factory or another mechanism managing compatible object selection.

## 2. Direct Comparison: Abstract Factory vs. Prototype

| Criterion | Abstract Factory | Prototype |
| --- | --- | --- |
| Purpose | Create **families of related products** through product interfaces | Create new objects by **copying a template object** |
| Unit of abstraction | Product family, e.g. `Button` + `Dialog` in the same theme | Template object and copy operation |
| What the client knows | Factory interface and product-type interfaces | Prototype's copy contract; may not know concrete classes |
| Variant decision | Choose a concrete factory representing a family | Choose or pass a prototype to copy |
| Natural extension point | Add a concrete factory for a new family when product types are stable | Supply or swap prototypes, potentially even at runtime |
| Characteristic challenge | Adding a **new product type** typically affects multiple concrete factories | Correctly copying **nested state, identifiers, resources, and reference relationships** |
| Compatibility relationship | Each concrete factory must supply same-family products | Copies must satisfy the product type's contract; Prototype alone does not ensure different prototype types are compatible |
| Requires `new`? | No | No; copy implementation can use a copy constructor, factory, suitable serialization, or other mechanisms |

The core difference: **Abstract Factory answers "which whole suite should we create?"; Prototype answers "which template is each element of the suite created from?"**.

### Prototype Is Not Synonymous with Java `Cloneable`

In Java, the Prototype pattern **does not require** implementing `java.lang.Cloneable` or calling `Object.clone()`. A custom method like `copy()` and a copy constructor are often easier to control, because the developer explicitly decides which fields must be copied, which are shared, and which must be reset.

`Object.clone()` typically requires careful handling because its default copying mechanism creates a **shallow copy** for object references. Merely implementing `Cloneable` also does not define a deep-copy contract for the entire structure.

## 3. Two Ways to Implement an Abstract Factory

### Approach A: Concrete Factory Creates Products with Constructors

A factory for the Light theme can instantiate directly:

```java
final class LightUiFactory implements UiFactory {
    public Button createButton() {
        return new LightButton();
    }

    public Dialog createDialog() {
        return new LightDialog();
    }
}
```

`LightButton` and `LightDialog` here are illustrative names for the corresponding implementations. This approach is clean when the default configuration of each variant is simple and stable.

### Approach B: Concrete Factory Copies from Two Template Objects

A factory can also pre-hold:

- A `Button` prototype already configured with colors and styles.
- A `Dialog` prototype already configured with a title and theme.

When the client calls `createButton()` or `createDialog()`, the factory **copies the corresponding prototype** and returns a new product. To add a new UI suite, the program can prepare another pair of prototypes and pass them to the factory.

```mermaid
flowchart TD
    C[FormScreen] --> F[UiFactory]
    F --> A[createButton]
    F --> B[createDialog]
    P[PrototypeUiFactory] -. implements .-> F
    P --> PB[Button prototype]
    P --> PD[Dialog prototype]
    PB -->|copy| NB[New Button]
    PD -->|copy| ND[New Dialog]
    NB --> S[Same-theme product suite]
    ND --> S
```

**The role of Abstract Factory stays intact.** The client requests products through `UiFactory` without needing to know whether the factory creates them via constructors or via Prototype. **The role of Prototype** lives inside how each creation method produces new instances.

## 4. Complete Java Example: Constructor Creation vs. Prototype Copying

The following example demonstrates both approaches in a single file `FactoryPrototypeDemo.java`:

- `DirectUiFactory` creates products via constructors.
- `PrototypeUiFactory` stores a button prototype and a dialog prototype, returning copies whenever requested.
- `FormScreen` uses only `UiFactory` and does not need to distinguish the instantiation mechanism.

To illustrate the **shallow copy** pitfall, the button object holds a mutable `styles` list. The `copy()` method must create **a new list** so buttons do not accidentally share state.

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.Objects;

public class FactoryPrototypeDemo {
    // Prototype contract: custom copy(), no Cloneable needed.
    interface Prototype<T> {
        T copy();
    }

    // Abstract products: shared contracts for variants.
    interface Button extends Prototype<Button> {
        String theme();
        String label();
        void setLabel(String label);
        void addStyle(String style);
        List<String> styles();
    }

    interface Dialog extends Prototype<Dialog> {
        String theme();
        void setTitle(String title);
        void show(Button action);
    }

    // Abstract Factory: creates both product types of a family.
    interface UiFactory {
        Button createButton();
        Dialog createDialog();
    }

    // A Button implementation that can carry Light or Dark configuration.
    static final class ThemedButton implements Button {
        private final String theme;
        private String label;
        private final List<String> styles;

        ThemedButton(String theme, String label, List<String> styles) {
            this.theme = Objects.requireNonNull(theme);
            this.label = Objects.requireNonNull(label);
            // Copy input list so we do not depend on the caller.
            this.styles = new ArrayList<>(Objects.requireNonNull(styles));
        }

        // Copy via full constructor: styles is independent.
        public Button copy() {
            return new ThemedButton(theme, label, styles);
        }

        public String theme() {
            return theme;
        }

        public String label() {
            return label;
        }

        public void setLabel(String label) {
            this.label = Objects.requireNonNull(label);
        }

        public void addStyle(String style) {
            styles.add(Objects.requireNonNull(style));
        }

        public List<String> styles() {
            return Collections.unmodifiableList(styles);
        }
    }

    static final class ThemedDialog implements Dialog {
        private final String theme;
        private String title;

        ThemedDialog(String theme, String title) {
            this.theme = Objects.requireNonNull(theme);
            this.title = Objects.requireNonNull(title);
        }

        public Dialog copy() {
            return new ThemedDialog(theme, title);
        }

        public String theme() {
            return theme;
        }

        public void setTitle(String title) {
            this.title = Objects.requireNonNull(title);
        }

        public void show(Button action) {
            if (action == null || !theme.equals(action.theme())) {
                throw new IllegalArgumentException(
                    "Button and Dialog are not in the same theme");
            }
            System.out.println("[" + theme + "] " + title
                    + " | action: " + action.label());
        }
    }

    // Concrete factory: creates new instances directly via constructors.
    static final class DirectUiFactory implements UiFactory {
        private final String theme;

        DirectUiFactory(String theme) {
            this.theme = Objects.requireNonNull(theme);
        }

        public Button createButton() {
            return new ThemedButton(
                theme, "Confirm", Arrays.asList("base", theme));
        }

        public Dialog createDialog() {
            return new ThemedDialog(theme, "Notice");
        }
    }

    // Concrete factory: creates by copying two same-family prototypes.
    static final class PrototypeUiFactory implements UiFactory {
        private final Button buttonPrototype;
        private final Dialog dialogPrototype;

        PrototypeUiFactory(Button button, Dialog dialog) {
            // Defensive copy: caller mutating originals does not affect the factory.
            Button buttonCopy = Objects.requireNonNull(button).copy();
            Dialog dialogCopy = Objects.requireNonNull(dialog).copy();
            if (buttonCopy == null || dialogCopy == null
                    || !buttonCopy.theme().equals(dialogCopy.theme())) {
                throw new IllegalArgumentException(
                    "Both prototypes must share a family and copy validly");
            }
            this.buttonPrototype = buttonCopy;
            this.dialogPrototype = dialogCopy;
        }

        public Button createButton() {
            return buttonPrototype.copy();
        }

        public Dialog createDialog() {
            return dialogPrototype.copy();
        }
    }

    // Client does not depend on how the concrete factory creates objects.
    static final class FormScreen {
        private final UiFactory factory;

        FormScreen(UiFactory factory) {
            this.factory = Objects.requireNonNull(factory);
        }

        void render() {
            Button first = factory.createButton();
            Button second = factory.createButton();
            Dialog dialog = factory.createDialog();

            first.setLabel("Delete");
            first.addStyle("danger");
            dialog.show(first);

            System.out.println("Second button: " + second.label()
                    + ", styles=" + second.styles());
            System.out.println("Separate instances: " + (first != second));
            System.out.println("Isolated styles: "
                    + !second.styles().contains("danger"));
        }
    }

    public static void main(String[] args) {
        System.out.println("=== Abstract Factory using constructors ===");
        new FormScreen(new DirectUiFactory("light")).render();

        System.out.println("=== Abstract Factory using Prototype ===");
        Button originalButton = new ThemedButton(
            "dark", "Confirm", Arrays.asList("base", "dark"));
        Dialog originalDialog = new ThemedDialog("dark", "Notice");

        UiFactory prototypeFactory =
            new PrototypeUiFactory(originalButton, originalDialog);

        // The factory already holds its own copies of the provided templates.
        originalButton.setLabel("Modified original template");

        new FormScreen(prototypeFactory).render();
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 FactoryPrototypeDemo.java
java FactoryPrototypeDemo
```

Sample output:

```text
=== Abstract Factory using constructors ===
[light] Notice | action: Delete
Second button: Confirm, styles=[base, light]
Separate instances: true
Isolated styles: true
=== Abstract Factory using Prototype ===
[dark] Notice | action: Delete
Second button: Confirm, styles=[base, dark]
Separate instances: true
Isolated styles: true
```

Notable details:

1. `FormScreen` knows only `UiFactory`: switching from `new` to `copy()` does not change how the client invokes the factory.
2. `PrototypeUiFactory` holds **two prototypes**, because a family contains **two product types**. Copying a button prototype does not automatically produce a compatible dialog prototype.
3. `PrototypeUiFactory`'s constructor **copies the input templates**. Thus, if the caller modifies `originalButton` after creating the factory, new buttons produced by the factory are unaffected.
4. Each `createButton()` call creates a separate instance and a separate `styles` list. If copies shared a mutable list, modifying the first button would unintentionally affect the second.
5. `ThemedDialog.show(...)` checks the Button's theme at runtime: a shared interface does not by itself prove two products belong to the same family.

## 5. Important Limitations When Copying Prototypes

### Shallow Copy vs. Deep Copy

**Shallow copy** creates a new outer object while keeping shared references to child objects. **Deep copy** recreates child components that require separate ownership so the two copies have independent state.

Suppose a Button holds a `List<String> styles`. The following shallow copy can cause bugs:

```java
// Illustration of a flawed design: copy() shares the mutable list.
final class IncorrectButtonCopy {
    private final List<String> styles;

    IncorrectButtonCopy(List<String> styles) {
        this.styles = styles; // Keeps the exact reference!
    }

    IncorrectButtonCopy copy() {
        return new IncorrectButtonCopy(styles); // Still the same List.
    }
}
```

The snippet above is an anti-pattern **to avoid** for mutable lists; both objects point to the same `List`. In the complete program in section 4, `ThemedButton`'s constructor proactively creates `new ArrayList<>(styles)` to prevent this bug.

Not every field needs a deep copy. **Immutable** data such as `String`, enums, or genuinely immutable configuration objects can be shared safely. Conversely, mutable collections, buffers, mutable tree structures, or state counters require an **explicit copy policy**.

| Data type inside a prototype | Typically appropriate strategy | Risk if copied incorrectly |
| --- | --- | --- |
| `String`, enum, immutable values | Share reference or value | Low if truly immutable |
| `ArrayList`, mutable map | Create a new collection, copying mutable elements if needed | Two copies accidentally mutate each other's state |
| Object graph with cross-references | Design copy with identity and cycle handling | Infinite recursion or broken reference relationships |
| Unique identifier (ID) | Specify whether to generate a new ID or keep it per business rules | Two new objects carry the same identity when disallowed |
| File handle, socket, DB connection | Usually recreate/borrow via dedicated resource management; do not blindly copy | Invalid resource access, closing a resource still in use |
| Immutable cache or shared config | Can be shared by contract | Risk if an object assumed immutable is actually mutable |

**Prototype does not mean blindly deep-copying everything.** The copy contract must specify which parts are shared, copied, or re-initialized. If an object holds live resources, ownership and lifecycle must be designed explicitly.

### Not Every Object Should Be Copied

An open connection, an active transaction, a thread, or a lock cannot be treated as "a configuration you can duplicate" with just a copy constructor. In such cases, a prototype might hold only the **configuration for creating the resource**, while each new instance initializes or borrows the resource properly. If there is no safe way to copy it, use another constructor/factory instead of forcing Prototype into the design.

### Prototype Modified After Being Passed to the Factory

If a concrete factory keeps a direct reference to a mutable prototype passed from outside, an accidental mutation can cause all subsequently created products to carry the new configuration. Two common approaches exist:

- **Freeze the prototype:** use an immutable object without providing mutating operations after configuration.
- **Defend at the boundary:** copy the prototype upon receiving it into the factory, then return only isolated copies as in the `PrototypeUiFactory` example.

Concurrent use across multiple threads also needs consideration: if a prototype is mutated while `copy()` runs, the copy may observe inconsistent state. Use immutable prototypes or protect state reads/writes according to a thread-safety contract.

## 6. When Combined, Where Does Each Pattern's Responsibility Lie?

To avoid mixing responsibilities, you can split the design into three layers:

| Component | Responsibility | What not to assume |
| --- | --- | --- |
| Client using `UiFactory` | Requests `Button` and `Dialog`; interacts via interfaces | Needs no knowledge of whether products are copied or directly instantiated |
| `PrototypeUiFactory` | Supplies a **set of prototypes from the same family** and returns copies of the right types | Does not automatically guarantee every product's `copy()` copied state properly |
| `Button.copy()` / `Dialog.copy()` | Creates an instance according to the defined copy policy | Does not decide whether two prototypes of different types are semantically compatible |

Suppose the application wants to add a `HighContrast` theme without creating a new set of subclasses for every product type. One design option is to **instantiate a Button and a Dialog with the HighContrast configuration**, then pass them into `PrototypeUiFactory`. The client still selects the family once, while the factory produces copies on demand.

This **does not eliminate the need for compatibility checks**: a Button tagged with `HighContrast` may need fonts, contrast ratios, sizing, and interaction mechanics aligned with a Dialog of the same theme. Comparing theme strings in the example is just a simple check; full correctness requires contracts and behavioral tests.

## 7. Choosing Abstract Factory, Prototype, or Both?

| Scenario | Option worth considering | Reason |
| --- | --- | --- |
| Multiple compatible `Button` + `Dialog` suites; concrete classes easy to instantiate | Abstract Factory with direct creation | Emphasizes product-family relationships with minimal copy logic |
| Only need to clone one complexly configured object | Prototype | No requirement to manage multiple product types in a family |
| Multiple product families, each product needs template-based configuration and cloning | Abstract Factory + Prototype | Abstract Factory keeps families consistent; Prototype supplies pre-configured instances |
| Products own sockets, connections, or transactions | Lifecycle-managing factory/builder | Copying live state is usually inappropriate |
| Product families change frequently from config or plugins | Consider a factory holding controlled prototypes/registries | Families can be added via config data and templates, still requiring contract verification |
| Only one product role with a few easy-to-create variants | Simple factory, Factory Method, or direct injection | No clear reason to manage an entire family |

Patterns are also not mutually exclusive. A concrete factory **can use Prototype for some product types** while using constructors for others. What must remain stable is the creation contract and family compatibility for the client.

### Cost of Extension

**Adding a family:** With a direct-creation concrete factory, you typically add a new factory and the necessary implementation classes. With a prototype-holding factory, you can configure a new set of templates if existing classes can be reused across variants. The ability to add families via data **depends on product design**, rather than coming automatically from Prototype.

**Adding a product type:** If `UiFactory` adds `createCheckbox()`, every concrete factory must satisfy the new contract. A Prototype-based factory must also receive or hold **a Checkbox prototype**. Prototype does not eliminate the cost of changing the Abstract Factory interface.

**Changing default configuration:** A constructor-based factory updates instantiation logic; a Prototype-based factory updates the configured template. For mutable products, define when changes take effect so active instances are not unexpectedly impacted.

## 8. Common Misconceptions

**"Abstract Factory requires one class per variant."** Not necessarily. A factory configured with a set of prototypes can also implement the Abstract Factory interface. Family scope is determined by the creation and collaboration contract, not solely by class count.

**"Prototype is always faster than `new`."** There is no such guarantee. Copying collections or object graphs can consume more time and memory than calling a constructor. Choose based on configuration needs and correctness; only claim performance gains after measuring.

**"Having `copy()` means you already have an independent copy."** False if the contract and implementation only shallow-copy mutable references. Define `copy()` semantics clearly and verify mutable state after copying.

**"Copying from the same theme guarantees products are compatible."** Matching theme values alone do not prove constraints around colors, styles, state, or behavior. The concrete factory must supply prototypes designed and tested to work together.

**"Prototype creates a new instance, so it must copy every field verbatim."** Not necessarily. Unique IDs, creation timestamps, sessions, or transient state may need to be regenerated. That policy is part of the copy contract.

**"Combining both patterns complicates the client."** The client using Abstract Factory can stay unchanged. Complexity sits primarily in preparing prototypes and implementing copying properly inside the concrete factory.

## 9. Contract Testing for a Prototype-Based Factory

A useful test checks **both the product family** and **the copy-creation policy**. For instance, with the Java program in section 4:

```java
// This method can be placed inside FactoryPrototypeDemo.
static void verifyFactory(UiFactory factory) {
    Button first = factory.createButton();
    Button second = factory.createButton();
    Dialog dialog = factory.createDialog();

    if (first == second) {
        throw new AssertionError("Two createButton calls returned the same instance");
    }
    if (!first.theme().equals(second.theme())
            || !first.theme().equals(dialog.theme())) {
        throw new AssertionError("Products belong to different families");
    }

    String originalLabel = second.label();
    first.setLabel("Edited");
    first.addStyle("temporary");

    if (!originalLabel.equals(second.label())
            || second.styles().contains("temporary")) {
        throw new AssertionError("Copies share mutable state");
    }

    dialog.show(first); // Verify collaborative behavior.
}
```

Beyond this example test, when products have complex structure, verify:

1. **Right type and right family:** every product created by the factory satisfies its interface and compatibility rules.
2. **State independence:** mutating copy A does not mutate copy B in fields that must stay isolated.
3. **Preserved required configuration:** copies maintain the prototype's configuration attributes accurately.
4. **Identity and resources:** unique IDs are reissued when needed, and live handles are not shared in violation of the contract.
5. **Protection from external mutation:** modifying input prototypes after creating the factory does not alter the factory if the contract requires a snapshot.
6. **Errors and edge cases:** copy failures are reported clearly without corrupting the prototype or leaking resources.
7. **Concurrency:** copying behaves safely if the factory is used across multiple threads.

Not every factory promises **a separate instance per call**: some factory interfaces may be designed to reuse immutable objects or use pooling. In the **Prototype creates fresh copies** scenario, that is part of the contract and should be tested explicitly.

## 10. Design Exercise

A report-exporting application supports two formatting suites: **Corporate** and **Minimal**. Each suite consists of a `HeaderRenderer` and a `TableRenderer` configured with fonts, colors, margins, and styles. Users can save new custom configuration sets and then generate multiple reports from those sets.

Identify:

1. The two **product types** and the **product families** in the requirement.
2. Which creation methods the Abstract Factory interface needs.
3. Which objects are suitable as prototypes, and how copies should handle fonts, styles, and column lists.
4. If each export must create a new file handle, should the file handle be copied directly from the prototype?
5. What tests confirm that one report modifying a style locally will not affect another report?

**Hint:** Design a `ReportFactory` with `createHeaderRenderer()` and `createTableRenderer()`. Each configuration set supplies a pair of prototypes built under the same conventions. The factory stores a snapshot of the pair and returns copies for each report; mutable collections must be copied appropriately. File handles should be opened and managed by the report-export process or a resource-management class, not blindly copied from a prototype.

## Summary

**Abstract Factory** solves the problem of **creating a compatible product family** through a shared contract; **Prototype** solves the problem of **creating a new object from a pre-configured template**. When combined, a concrete factory can hold multiple prototypes belonging to the same family and copy each prototype to supply products to the client.

The most important rule is keeping **both contracts** clear: the factory must provide the right set of products that work together, and `copy()` must produce objects with the required configuration, identity, and state isolation. This combination is especially helpful when product families have flexible configurations or come from templates, though it does not replace testing compatibility, resource lifecycles, and copy behavior.
