# Updating Every ConcreteFactory and Each Supported Product Family

> **Chapter:** Adding Product Types  
> **Module:** `SOFTWARE_DESIGN_DESIGN_PATTERN_CREATIONAL_ABSTRACT_FACTORY` — Learning about Abstract Factory in Design Patterns.

## 1. Learning objectives

**Abstract Factory** provides an interface for creating **families of related objects** that clients can use through abstractions. This design is typically favorable when adding a **new product family**, but requires coordinated changes across the board when adding a **new product type**.

After this lesson, you will be able to:

- Distinguish adding a **product type** from adding a **product family**.
- Identify every place that must be updated when an abstract factory gains a new product creation method.
- Ensure each `ConcreteFactory` creates the right concrete product **belonging to its own family**.
- Build a complete matrix to catch factories that omit the new product or create the wrong family.
- Check the impact on client code, tests, and implementations outside the development team's scope.
- Choose an appropriate handling strategy if **not every family supports** the new product type.

## 2. Scenario: adding Slider for two themes

Suppose an application supports **Light** and **Dark** themes. Previously, each family provided two component types:

| Product type | Light family | Dark family |
| --- | --- | --- |
| `Button` | `LightButton` | `DarkButton` |
| `Checkbox` | `LightCheckbox` | `DarkCheckbox` |

The initial abstract factory looks like this:

```java
interface UIFactory {
    Button createButton();
    Checkbox createCheckbox();
}
```

The two concrete factories are `LightUIFactory` and `DarkUIFactory`, each creating the two products of its corresponding family.

New requirement: the settings screen needs to add a **volume slider (`Slider`)**. The slider must follow whichever Light or Dark theme is selected and share the behaviors the client needs: setting a value from 0 to 100 and rendering.

The **post-change** matrix must become:

| Product type | Light family | Dark family |
| --- | --- | --- |
| `Button` | `LightButton` | `DarkButton` |
| `Checkbox` | `LightCheckbox` | `DarkCheckbox` |
| **`Slider` (new)** | **`LightSlider`** | **`DarkSlider`** |

Key point to remember: **adding a row to the matrix** means every **existing column** must have a valid cell in the new row. In this example, adding `Slider` is not just writing a `LightSlider` class and calling it done.

## 3. Why is every ConcreteFactory affected?

Abstract Factory guarantees a shared set of product-creation capabilities. When adding the `createSlider()` method to `UIFactory`, every concrete factory implementing that interface must satisfy the new contract.

```mermaid
flowchart TD
    A["Requirement to add Slider product type"] --> B["Define abstract product Slider"]
    B --> C["Add createSlider() to UIFactory"]
    C --> D["Implement LightSlider, DarkSlider"]
    D --> E["LightUIFactory creates LightSlider"]
    D --> F["DarkUIFactory creates DarkSlider"]
    E --> G["Verify completeness and consistency"]
    F --> G
    G --> H["Clients needing Slider call via interface"]
```

There are two reasons forcing a synchronized update:

1. **Satisfying the contract:** Every class implementing `UIFactory` must provide `createSlider()` (unless the interface has a default implementation, which can hide missing support).
2. **Preserving family consistency:** `LightUIFactory` must return `LightSlider` and `DarkUIFactory` must return `DarkSlider`. Merely returning an object of type `Slider` is **not enough**.

If `DarkUIFactory.createSlider()` returns `LightSlider`, the program still compiles because `LightSlider` is a `Slider`. However, the Dark screen will mix Light and Dark products, violating the pattern's goal.

## 4. Update process from contract to implementation

### Step 1 — Confirm Slider is a shared product type

Before modifying the interface, determine:

- **Shared behavior:** `setValue(int)` and `render()` make sense across all families.
- **Value range:** in this lesson, from 0 to 100 inclusive.
- **Same-family constraint:** the same screen must use `Button`, `Checkbox`, and `Slider` from the same configuration.
- **Support scope:** both Light and Dark are capable of implementing a slider.

If a product is only used inside the Dark family, it **does not necessarily** belong in the shared abstract factory. Adding it to the contract should stem from a common need, not simply because a new concrete class appeared.

### Step 2 — Create the new abstract product

```java
interface Slider {
    void setValue(int value);
    String render();
}
```

The client will call these methods through `Slider`. Do not put methods into the interface that only make sense for `LightSlider` or only for `DarkSlider`.

### Step 3 — Extend the abstract factory

```java
interface UIFactory {
    Button createButton();
    Checkbox createCheckbox();
    Slider createSlider(); // New method
}
```

The contract expands from **two** to **three** product types. In Java, a concrete class implementing `UIFactory` that has not yet implemented `createSlider()` will not compile (if that class is not `abstract`).

This is a helpful signal when all implementations are recompiled together. However, **you should not rely solely on compilation errors**: unbuilt modules, separately distributed plugins, or factories returning the wrong family can still slip past checks.

### Step 4 — Create one concrete product per family

```java
final class LightSlider implements Slider {
    private int value;

    @Override
    public void setValue(int value) {
        if (value < 0 || value > 100) {
            throw new IllegalArgumentException("Giá trị phải từ 0 đến 100");
        }
        this.value = value;
    }

    @Override
    public String render() {
        return "Light slider: " + value + "%";
    }
}

final class DarkSlider implements Slider {
    private int value;

    @Override
    public void setValue(int value) {
        if (value < 0 || value > 100) {
            throw new IllegalArgumentException("Giá trị phải từ 0 đến 100");
        }
        this.value = value;
    }

    @Override
    public String render() {
        return "Dark slider: " + value + "%";
    }
}
```

Both classes adhere to `Slider` while deciding how to render according to their respective families. Bounds validation in the example can be consolidated into a shared helper when a real project needs to avoid code duplication.

### Step 5 — Update **all** concrete factories

```java
final class LightUIFactory implements UIFactory {
    @Override
    public Button createButton() {
        return new LightButton();
    }

    @Override
    public Checkbox createCheckbox() {
        return new LightCheckbox();
    }

    @Override
    public Slider createSlider() {
        return new LightSlider();
    }
}

final class DarkUIFactory implements UIFactory {
    @Override
    public Button createButton() {
        return new DarkButton();
    }

    @Override
    public Checkbox createCheckbox() {
        return new DarkCheckbox();
    }

    @Override
    public Slider createSlider() {
        return new DarkSlider();
    }
}
```

When adding a new product type, **every concrete factory in the supported set of families** must be reviewed. A factory cannot be considered complete just because it has a method with the matching signature; the method must also return the **right-family** variant.

### Step 6 — Update clients that need to use Slider

```java
class SettingsScreen {
    private final Button button;
    private final Checkbox checkbox;
    private final Slider volumeSlider;

    SettingsScreen(UIFactory factory) {
        this.button = factory.createButton();
        this.checkbox = factory.createCheckbox();
        this.volumeSlider = factory.createSlider();
    }

    void display() {
        button.click();
        checkbox.toggle();
        volumeSlider.setValue(70);
        System.out.println(volumeSlider.render());
    }
}
```

`SettingsScreen` does not need to know about `LightSlider` or `DarkSlider`. **Existing client code that does not use the slider** does not necessarily need to be modified either. The extension mainly impacts the factory contract, factory implementations, and new clients that require the new product.

### Step 7 — Review and test per family

The change is only complete when both questions have the answer "Yes":

- **Complete products?** Does each factory provide all of `Button`, `Checkbox`, and `Slider`?
- **Correct family?** Do all products created by the same factory belong to a compatible family?

## 5. Complete runnable Java example

The following example puts all components into a single file for easy verification, using nested classes so they do not conflict with the illustrative snippets above. Save as `AddingProductTypeDemo.java`:

```java
public class AddingProductTypeDemo {
    interface Button {
        void click();
    }

    interface Checkbox {
        void toggle();
    }

    // New abstract product.
    interface Slider {
        void setValue(int value);
        String render();
    }

    // Updated abstract factory.
    interface UIFactory {
        Button createButton();
        Checkbox createCheckbox();
        Slider createSlider();
    }

    static final class LightButton implements Button {
        @Override
        public void click() {
            System.out.println("Light button clicked");
        }
    }

    static final class LightCheckbox implements Checkbox {
        @Override
        public void toggle() {
            System.out.println("Light checkbox toggled");
        }
    }

    static final class LightSlider implements Slider {
        private int value;

        @Override
        public void setValue(int value) {
            validate(value);
            this.value = value;
        }

        @Override
        public String render() {
            return "Light slider: " + value + "%";
        }
    }

    static final class DarkButton implements Button {
        @Override
        public void click() {
            System.out.println("Dark button clicked");
        }
    }

    static final class DarkCheckbox implements Checkbox {
        @Override
        public void toggle() {
            System.out.println("Dark checkbox toggled");
        }
    }

    static final class DarkSlider implements Slider {
        private int value;

        @Override
        public void setValue(int value) {
            validate(value);
            this.value = value;
        }

        @Override
        public String render() {
            return "Dark slider: " + value + "%";
        }
    }

    static void validate(int value) {
        if (value < 0 || value > 100) {
            throw new IllegalArgumentException("Giá trị phải từ 0 đến 100");
        }
    }

    // Every concrete factory implements the new method.
    static final class LightUIFactory implements UIFactory {
        @Override
        public Button createButton() {
            return new LightButton();
        }

        @Override
        public Checkbox createCheckbox() {
            return new LightCheckbox();
        }

        @Override
        public Slider createSlider() {
            return new LightSlider();
        }
    }

    static final class DarkUIFactory implements UIFactory {
        @Override
        public Button createButton() {
            return new DarkButton();
        }

        @Override
        public Checkbox createCheckbox() {
            return new DarkCheckbox();
        }

        @Override
        public Slider createSlider() {
            return new DarkSlider();
        }
    }

    static final class SettingsScreen {
        private final Button button;
        private final Checkbox checkbox;
        private final Slider volumeSlider;

        SettingsScreen(UIFactory factory) {
            button = factory.createButton();
            checkbox = factory.createCheckbox();
            volumeSlider = factory.createSlider();
        }

        void show() {
            button.click();
            checkbox.toggle();
            volumeSlider.setValue(70);
            System.out.println(volumeSlider.render());
        }
    }

    // Choose a concrete factory at the application initialization point.
    static UIFactory chooseFactory(String theme) {
        if ("light".equalsIgnoreCase(theme)) {
            return new LightUIFactory();
        }
        if ("dark".equalsIgnoreCase(theme)) {
            return new DarkUIFactory();
        }
        throw new IllegalArgumentException("Theme không hỗ trợ: " + theme);
    }

    public static void main(String[] args) {
        String theme = args.length == 0 ? "light" : args[0];
        UIFactory factory = chooseFactory(theme);
        SettingsScreen screen = new SettingsScreen(factory);
        screen.show();
    }
}
```

Compile and run:

```bash
javac AddingProductTypeDemo.java
java AddingProductTypeDemo light
java AddingProductTypeDemo dark
```

Expected output:

```text
# java AddingProductTypeDemo light
Light button clicked
Light checkbox toggled
Light slider: 70%

# java AddingProductTypeDemo dark
Dark button clicked
Dark checkbox toggled
Dark slider: 70%
```

You can compare directly: with `light`, all three products belong to the Light family; with `dark`, all three belong to the Dark family. `SettingsScreen` and the `show()` method are completely identical in both runs.

## 6. Verifying with a change matrix

One way to avoid omissions is to start from a table with concrete factories as columns and product types as rows, then mark both **the created class** and **implementation status**.

| Creation contract | `LightUIFactory` | `DarkUIFactory` | Expected result |
| --- | --- | --- | --- |
| `createButton()` | `LightButton` | `DarkButton` | Existing, no family mixing |
| `createCheckbox()` | `LightCheckbox` | `DarkCheckbox` | Existing, no family mixing |
| **`createSlider()`** | **`LightSlider`** | **`DarkSlider`** | **New, mandatory in both** |

Alongside the matrix, check all four layers of changes:

| Change group | Action needed | Consequence if forgotten |
| --- | --- | --- |
| **Abstract product** | Define `Slider` and shared behavioral contract | Clients must depend on concrete classes or lack a unified contract |
| **Abstract factory** | Add `Slider createSlider()` | Clients have no way to request the new product via the shared factory |
| **Concrete products** | Create `LightSlider`, `DarkSlider` | One family lacks a corresponding implementation |
| **Concrete factories** | Add `createSlider()` in every factory, returning the right variant | Missing method or wrong family created |
| **Clients needing new feature** | Receive `UIFactory` and call `createSlider()` | New feature cannot be used |
| **Tests / design docs** | Expand test cases and the matrix | Missing-family bugs can slip through review |

In a system that also has `HighContrastUIFactory` or `MobileUIFactory`, those two factories are **also** on the list of what must be updated if they follow the same `UIFactory` contract. Do not review only the factories that the author of the new feature frequently uses.

## 7. When adding product types, how does extension cost grow?

Let:

- `F` be the number of supported product families, corresponding to the number of concrete factories.
- `P` be the number of product types created by the abstract factory.

In a full matrix model, there are roughly **`F × P` concrete products** if each family–type pair has its own implementation class. This is a conceptual count; real systems may share an implementation across multiple cells while still preserving compatibility requirements.

When adding **one product type**, you usually need to add:

1. One new abstract product interface.
2. One corresponding creation method on the abstract factory.
3. Up to `F` new concrete products (one variant per family).
4. A new method implementation in **all `F` concrete factories**.
5. Changes in clients that actually need the product and in tests.

Conversely, when adding **one product family**, you usually need one new concrete factory and implementations for the **`P` existing product types**, plus changes at the family-selection site; the abstract factory and ordinary clients do not have to be modified.

| Change | What usually must be modified | Conceptual impact |
| --- | --- | --- |
| Adding a **family** | One new factory and all existing product types | Proportional to **number of product types `P`** |
| Adding a **type** | The abstract factory and all existing factories/families | Proportional to **number of families `F`** |

Therefore, Abstract Factory fits best when **families may continue to grow**, while the set of **product types is relatively stable**. If new product types appear frequently, carefully weigh the cost of synchronized changes.

## 8. Common mistakes and how to handle them

### Mistake 1 — Adding the implementation for only one family

```java
// Not enough: UIFactory already has createSlider(),
// but only LightUIFactory was updated.
class LightUIFactory implements UIFactory {
    // ... other methods
    @Override
    public Slider createSlider() {
        return new LightSlider();
    }
}
```

`DarkUIFactory` will have an incomplete contract (if it continues implementing `UIFactory`). Fix: use the matrix to check **every factory**, including factories belonging to other modules or plugins.

### Mistake 2 — Factory creates the right interface but the wrong family

```java
// Wrong for product consistency, though valid by type.
@Override
public Slider createSlider() {
    return new LightSlider(); // Currently placed in DarkUIFactory
}
```

This mistake easily slips past the compiler. You need to test each factory's output and the design criterion "all products within a family are compatible with one another."

### Mistake 3 — Dodging the update with null or runtime errors

```java
// This is not full Slider support.
@Override
public Slider createSlider() {
    return null; // Or throw new UnsupportedOperationException()
}
```

If the shared contract requires every factory to support `Slider`, returning `null` or throwing an error when the client uses it means the contract is not fulfilled at runtime. Systems can exist where lack of support is expressed explicitly via a different contract, but that must be designed and communicated clearly to clients, not hidden under a creation method assumed to always succeed.

### Mistake 4 — Pushing variant-selection logic back into the client

```java
// Wrong place: the client now has to know both variants.
Slider slider = darkMode ? new DarkSlider() : new LightSlider();
```

Client code becomes coupled to concrete products and the risk of mismatch rises. The client should use `factory.createSlider()` after a factory has been selected for the screen scope.

### Mistake 5 — Treating "compiles successfully" as finished

The project compiling only proves that signatures and types are compatible. It **does not prove** that `DarkUIFactory` creates `DarkSlider`, does not prove value-range validation is correct, and does not detect implementations outside the build scope.

You need to add matrix checks and appropriate behavioral test cases.

## 9. What if some families do not support the new product?

Suppose the `LegacyTerminal` UI cannot render a slider, while Light and Dark can. At that point, you need to redefine the **design contract**, because the meaning of `UIFactory.createSlider()` is that every implementation of `UIFactory` can create a `Slider`.

Several approaches exist, depending on business needs:

| Approach | Suitable when | Things to note |
| --- | --- | --- |
| **Provide a valid alternative variant** | The Legacy family can offer another volume control that still conforms to `Slider` | Keep shared behavior meaningful; do not create a dummy object just to satisfy the signature |
| **Split contracts by capability** | Only some factories need to create Slider and that capability is genuinely optional | E.g., `BasicUIFactory` and `SliderCapableUIFactory`; clients must check capability via an explicit contract |
| **Separate product groups into distinct factories** | Slider has a different change scope and does not strictly need to travel with the UI family | Must ensure splitting does not break important compatibility constraints |
| **Limit support scope** | The new feature requirement does not apply to Legacy | Document clearly which UIs/families support it and guard call paths at wiring time |

**You should not by default** add `createSlider()` to every factory and have unsupported families throw `UnsupportedOperationException`. That misleads clients into trusting a capability the factory does not actually provide. At the same time, do not split interfaces solely because a capability *might* diverge in the future: only change the model when there is a clear requirement.

## 10. Compatibility notes and phased rollout

Adding a method to an interface is a **contract change**. If factories are developed by other teams, or packaged in separately released plugins/modules, a new application version may encounter old factories that have not implemented the new method.

To reduce risk:

1. **Inventory every actual implementation** of the interface, not just factories in the current module.
2. **Communicate the new contract and rollout timeline** to teams owning external implementations.
3. **Ensure compatible implementations are updated** before enabling `createSlider()` call paths; if versions roll out out of sync, use capability negotiation or contract versioning.
4. **Build and test with every supported family**, then verify runtime behavior under each configuration.
5. **Update the matrix/contract documentation** so anyone adding a new family later knows `Slider` is mandatory.

In Java, adding an abstract method to an interface does not guarantee that all previously compiled implementations automatically support that method when combined with a new version. Therefore, managing version dependencies at module/plugin boundaries is practical work alongside editing code.

## 11. Minimum testing after the change

You should separate **product-creation contract** tests from **client behavior** tests.

| Test case | How to test | Expected result |
| --- | --- | --- |
| Light creates Slider | `new LightUIFactory().createSlider()` | Object is a `Slider` with Light-family type/appearance |
| Dark creates Slider | `new DarkUIFactory().createSlider()` | Object is a `Slider` with Dark-family type/appearance |
| Matrix completeness | For each factory, create `Button`, `Checkbox`, `Slider` | All three products present and same-family |
| Valid values | `slider.setValue(0)`, `slider.setValue(100)` | Both boundaries accepted |
| Invalid values | `slider.setValue(-1)`, `slider.setValue(101)` | Rejected with a clear error |
| Client swaps families | Construct `SettingsScreen` with Light then Dark | Client needs no code changes; products display according to factory |
| Fake factory for client | Pass a fake `UIFactory` creating three fake products | Client can be tested independently of concrete UI |

Pseudocode example for matrix verification:

```text
for each factory in [LightUIFactory, DarkUIFactory]:
    products = [
        factory.createButton(),
        factory.createCheckbox(),
        factory.createSlider()
    ]
    assert all products are available
    assert all products belong to factory's intended family
```

You must define the criterion for "belongs to the right family" according to the system: in the Java example you can inspect the concrete class; in a real application you can verify theme, configuration, or behavioral compatibility of the products, provided the checks do not introduce reverse dependencies into production client code.

## 12. Practice exercise

Extend the Light/Dark design you just learned to add the **`Tooltip`** product type with the contract:

```java
interface Tooltip {
    void show(String message);
}
```

Perform step by step:

1. Add **a `Tooltip` row** to the two-family matrix for Light and Dark; fill in the concrete product names.
2. Write the signature to add to `UIFactory`.
3. Sketch `LightTooltip`, `DarkTooltip`, and the corresponding methods in both concrete factories.
4. Provide a `HelpScreen` client that accepts `UIFactory`, creates and calls `Tooltip` without referencing Light/Dark classes.
5. Suppose `HighContrastUIFactory` is introduced later; explain why the new factory must provide all four product types (`Button`, `Checkbox`, `Slider`, `Tooltip`).
6. Suppose one family cannot display tooltips; propose a way to express the missing capability without pretending `createTooltip()` is always supported.

**Self-check hint:** The new matrix has **4 rows × 2 columns**; `UIFactory` adds `Tooltip createTooltip()`; `LightUIFactory` returns `LightTooltip` and `DarkUIFactory` returns `DarkTooltip`. `HelpScreen` depends only on `UIFactory` and `Tooltip`.

## 13. Pre-completion checklist

- [ ] Clearly distinguished a **new product type** from a **new product family**.
- [ ] The new abstract product defines shared behavior meaningful across all supported families.
- [ ] The abstract factory has a method to create the new product, returning the **abstract product**.
- [ ] Every concrete factory genuinely implements the new contract.
- [ ] Each concrete factory creates the right product of **its own family**.
- [ ] The matrix has no missing cells or incompatible variant combinations.
- [ ] Clients use the new product through its interface; family selection remains separated.
- [ ] Accounted for factories in other modules/plugins and version compatibility issues.
- [ ] Included tests per family, value boundaries, and factory substitutability in the client.
- [ ] If any family does not support the new product, support contract/limits are explicitly defined.

**Takeaway:** In Abstract Factory, **adding a product type expands the contract for all existing families**. You must update the abstract product, abstract factory, all concrete factories, and each corresponding concrete product; verify both **type completeness** and **family correctness** before considering the change done.
