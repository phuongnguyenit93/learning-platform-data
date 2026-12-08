# Adding Slider to Every Family and Comparing Impact with Adding a Variant

## 1. Context and Practice Objectives

In the **Abstract Factory** creational design pattern, a factory provides products belonging to **the same family** through shared product interfaces. For instance, an application has two UI families, **Light** and **Dark**; each family can create a `Button` and a `Checkbox`.

New requirements arrive along two different axes:

- **Adding a product type:** The settings screen needs a `Slider` to adjust volume. **Every supported family** must be able to create a Slider matching its appearance.
- **Adding a variant (new family):** Once Slider works, the application adds a **High Contrast** theme to improve visual distinction between components. The new family must provide Button, Checkbox, **and** Slider.

Both changes look similar because both add classes, yet their blast radius differs. This practice exercise asks you to modify the model directly, run tests, and **compare the changes when adding a product axis versus adding a family axis**.

After this lesson, you should be able to:

1. Extend `AbstractFactory` and every `ConcreteFactory` when adding **one product type**.
2. Define the `Slider` contract so `ConcreteProduct` implementations behave consistently.
3. Add one concrete factory and its corresponding products when adding a **family variant**.
4. Keep the client dependent on interfaces without instantiating concrete products directly.
5. Use a test matrix to prove each family provides all product types and same-family products are compatible.
6. Explain which parts of the design remain stable, which must change, and why.

**Example scope:** Java 17+ and JUnit 5. This is a command-line application simulating UI components, so `render()` returns strings for testing; in a real application, products could create widgets, DOM nodes, or graphical components.

## 2. Problem Statement and Acceptance Rules

A `SettingsScreen` uses `UiFactory` to create `Button` and `Checkbox`. New requirement: add a Slider adjusting volume from **0 to 100**, defaulting to **50**.

### 2.1. Slider Contract

| Scenario | Required Behavior |
| --- | --- |
| Newly created | `value() == 50` |
| `setValue(0)` | `value() == 0` |
| `setValue(100)` | `value() == 100` |
| `setValue(n)` with `0 <= n <= 100` | Stores `n` accurately |
| `setValue(-1)` or `setValue(101)` | Throws `IllegalArgumentException`, leaves previous value unchanged |
| `theme()` | Matches the creating factory's family |
| `render()` | Represents the family and current value, e.g., `LightSlider(80)` |

With `UiFactory`, each call to `createSlider()` must return **a new Slider with independent state**. This is a requirement of the exercise; in real systems, an Abstract Factory may return a shared instance if the contract allows it.

### 2.2. Completion Checklist

- [ ] `LightUiFactory` creates `LightButton`, `LightCheckbox`, and `LightSlider`.
- [ ] `DarkUiFactory` creates `DarkButton`, `DarkCheckbox`, and `DarkSlider`.
- [ ] `SettingsScreen` depends only on `UiFactory`, `Button`, `Checkbox`, and `Slider`.
- [ ] No `new LightSlider()` or `new DarkSlider()` calls exist in the client.
- [ ] Sliders of both families obey the 0–100 contract, defaulting to 50.
- [ ] Each created Slider has independent state.
- [ ] After adding `HighContrastUiFactory`, the client keeps its screen-building and rendering logic unchanged.
- [ ] Tests run against **all three families** and verify the theme of every product type.
- [ ] A table clearly documents affected files/classes for each extension direction.

## 3. Initial Model: Two Families, Two Product Types

Assume each family has `Button` and `Checkbox` as shown in the diagram:

~~~mermaid
classDiagram
    class UiFactory {
        <<interface>>
        +createButton() Button
        +createCheckbox() Checkbox
    }
    class Button {
        <<interface>>
        +render() String
    }
    class Checkbox {
        <<interface>>
        +render() String
    }
    class LightUiFactory
    class DarkUiFactory
    class LightButton
    class LightCheckbox
    class DarkButton
    class DarkCheckbox
    class SettingsScreen

    UiFactory <|.. LightUiFactory
    UiFactory <|.. DarkUiFactory
    Button <|.. LightButton
    Button <|.. DarkButton
    Checkbox <|.. LightCheckbox
    Checkbox <|.. DarkCheckbox
    LightUiFactory ..> LightButton : creates
    LightUiFactory ..> LightCheckbox : creates
    DarkUiFactory ..> DarkButton : creates
    DarkUiFactory ..> DarkCheckbox : creates
    SettingsScreen --> UiFactory : receives
~~~

For an executable starting point, save the code below as `BeforeSlider.java`. Concrete products differ only in family and rendering to keep the focus on the creation flow.

~~~java
public final class BeforeSlider {
    enum Theme { LIGHT, DARK }

    interface UiProduct {
        Theme theme();
        String render();
    }

    interface Button extends UiProduct {}
    interface Checkbox extends UiProduct {}

    interface UiFactory {
        Button createButton();
        Checkbox createCheckbox();
    }

    record LightButton() implements Button {
        public Theme theme() { return Theme.LIGHT; }
        public String render() { return "LightButton"; }
    }

    record LightCheckbox() implements Checkbox {
        public Theme theme() { return Theme.LIGHT; }
        public String render() { return "LightCheckbox"; }
    }

    record DarkButton() implements Button {
        public Theme theme() { return Theme.DARK; }
        public String render() { return "DarkButton"; }
    }

    record DarkCheckbox() implements Checkbox {
        public Theme theme() { return Theme.DARK; }
        public String render() { return "DarkCheckbox"; }
    }

    static final class LightUiFactory implements UiFactory {
        public Button createButton() { return new LightButton(); }
        public Checkbox createCheckbox() { return new LightCheckbox(); }
    }

    static final class DarkUiFactory implements UiFactory {
        public Button createButton() { return new DarkButton(); }
        public Checkbox createCheckbox() { return new DarkCheckbox(); }
    }

    static final class SettingsScreen {
        private final UiFactory factory;

        SettingsScreen(UiFactory factory) {
            this.factory = factory;
        }

        String render() {
            Button button = factory.createButton();
            Checkbox checkbox = factory.createCheckbox();

            return button.render() + " | " + checkbox.render();
        }
    }

    public static void main(String[] args) {
        System.out.println(new SettingsScreen(new LightUiFactory()).render());
        System.out.println(new SettingsScreen(new DarkUiFactory()).render());
    }
}
~~~

Compile and run:

~~~bash
javac BeforeSlider.java
java BeforeSlider
~~~

Expected output:

~~~text
LightButton | LightCheckbox
DarkButton | DarkCheckbox
~~~

At this point there are **2 families × 2 product types = 4 concrete product combinations**. Both factories implement the same interface, and the client uses products through abstractions.

## 4. Part A — Adding Slider to **Every Existing Family**

This is a change along the **product type axis**. Before checking the solution, perform the steps below on a copy of the `BeforeSlider` model.

### Step A1. Create the Abstract Product Slider

Add an interface extending `UiProduct`:

~~~java
interface Slider extends UiProduct {
    int value();
    void setValue(int value);
}
~~~

**Question:** Why shouldn't `Slider` extend `Button`? Because `Slider` has its own state and operation contract; their relationship is **belonging to the same product family**, not “a Slider is a Button.”

### Step A2. Extend the Abstract Factory

From the old interface:

~~~java
interface UiFactory {
    Button createButton();
    Checkbox createCheckbox();
}
~~~

Update it to:

~~~java
interface UiFactory {
    Button createButton();
    Checkbox createCheckbox();
    Slider createSlider();
}
~~~

This is a critical change point: every concrete factory directly implementing `UiFactory` now **must provide `createSlider()`**. Until the method is added, the Java compiler reports that the class does not fully implement the interface. In many systems, this kind of compile-time error is helpful because it pinpoints every place where the family must be completed.

### Step A3. Implement Light and Dark Sliders

Create `LightSlider` and `DarkSlider` adhering to the **same contract** of values 0–100 while rendering according to their family. You may use an abstract base class to share range-validation logic, as long as each concrete Slider still reports the right theme.

For example, the following two factory methods are required:

~~~java
// Inside LightUiFactory
@Override
public Slider createSlider() {
    return new LightSlider();
}

// Inside DarkUiFactory
@Override
public Slider createSlider() {
    return new DarkSlider();
}
~~~

**Mistake to avoid:** returning `new DarkSlider()` inside `LightUiFactory` just because `DarkSlider` also implements `Slider`. Type compatibility **does not guarantee family correctness**.

### Step A4. Update the Client to Use the New Product

`SettingsScreen` additionally calls `factory.createSlider()`, sets the volume via `slider.setValue(80)`, and renders all three products. The client does not know what classes `LightSlider` or `DarkSlider` are.

Expected output after Part A:

~~~text
LightButton | LightCheckbox | LightSlider(80)
DarkButton | DarkCheckbox | DarkSlider(80)
~~~

**Discussion prompt A:** List the interfaces, concrete factories, concrete products, tests, and clients that actually required edits. Explain why `UiFactory` is forced to change when adding a mandatory product type.

## 5. Part B — Adding the **High Contrast Variant** After Slider Exists

This is a change along the **product family axis**. Keep the `UiFactory`, `Button`, `Checkbox`, and `Slider` interfaces finalized in Part A untouched.

Add:

- `HighContrastButton` implementing `Button`.
- `HighContrastCheckbox` implementing `Checkbox`.
- `HighContrastSlider` implementing `Slider` with the same 0–100 value contract.
- `HighContrastUiFactory` implementing `UiFactory` and returning those exact three products.

If the example uses a `Theme` enum, add `HIGH_CONTRAST`. Register the new factory at the composition root or wherever configuration selects the family.

~~~java
UiFactory factory = switch (themeChoice) {
    case "light" -> new LightUiFactory();
    case "dark" -> new DarkUiFactory();
    case "high-contrast" -> new HighContrastUiFactory();
    default -> throw new IllegalArgumentException("Unknown theme");
};

SettingsScreen screen = new SettingsScreen(factory);
System.out.println(screen.render(80));
~~~

This snippet illustrates the **factory selection point**, where `themeChoice` is a hypothetical input variable. Once selected, the client still receives `UiFactory` and executes the exact same flow.

Expected output for all three families:

~~~text
LightButton | LightCheckbox | LightSlider(80)
DarkButton | DarkCheckbox | DarkSlider(80)
HighContrastButton | HighContrastCheckbox | HighContrastSlider(80)
~~~

**Discussion prompt B:** Why can we add the entire High Contrast family without editing the method list in `UiFactory` and without putting `new HighContrastSlider()` inside `SettingsScreen`? Which places **still had to change**?

## 6. Java 17 Reference Solution: Both Extension Axes Coexisting

After attempting Parts A and B yourself, use the complete program below for comparison. Save it as `AfterSlider.java`. To keep the focus on Abstract Factory, simulated rendering returns strings; `BaseSlider` only reuses range-checking logic across concrete products.

~~~java
import java.util.List;
import java.util.Objects;

public final class AfterSlider {

    enum Theme { LIGHT, DARK, HIGH_CONTRAST }

    // Abstract products
    interface UiProduct {
        Theme theme();
        String render();
    }

    interface Button extends UiProduct {}
    interface Checkbox extends UiProduct {}

    interface Slider extends UiProduct {
        int value();
        void setValue(int value);
    }

    // Abstract factory: every family supplies all three product types
    interface UiFactory {
        Button createButton();
        Checkbox createCheckbox();
        Slider createSlider();
    }

    // Existing products in the Light family
    record LightButton() implements Button {
        public Theme theme() { return Theme.LIGHT; }
        public String render() { return "LightButton"; }
    }

    record LightCheckbox() implements Checkbox {
        public Theme theme() { return Theme.LIGHT; }
        public String render() { return "LightCheckbox"; }
    }

    // Existing products in the Dark family
    record DarkButton() implements Button {
        public Theme theme() { return Theme.DARK; }
        public String render() { return "DarkButton"; }
    }

    record DarkCheckbox() implements Checkbox {
        public Theme theme() { return Theme.DARK; }
        public String render() { return "DarkCheckbox"; }
    }

    // Shares value contract, does not share family identity
    static abstract class BaseSlider implements Slider {
        private int value = 50;

        @Override
        public final int value() {
            return value;
        }

        @Override
        public final void setValue(int value) {
            if (value < 0 || value > 100) {
                throw new IllegalArgumentException(
                    "Slider value must be in [0, 100]: " + value
                );
            }
            this.value = value;
        }
    }

    static final class LightSlider extends BaseSlider {
        @Override
        public Theme theme() { return Theme.LIGHT; }

        @Override
        public String render() {
            return "LightSlider(" + value() + ")";
        }
    }

    static final class DarkSlider extends BaseSlider {
        @Override
        public Theme theme() { return Theme.DARK; }

        @Override
        public String render() {
            return "DarkSlider(" + value() + ")";
        }
    }

    // New family: High Contrast
    record HighContrastButton() implements Button {
        public Theme theme() { return Theme.HIGH_CONTRAST; }
        public String render() { return "HighContrastButton"; }
    }

    record HighContrastCheckbox() implements Checkbox {
        public Theme theme() { return Theme.HIGH_CONTRAST; }
        public String render() { return "HighContrastCheckbox"; }
    }

    static final class HighContrastSlider extends BaseSlider {
        @Override
        public Theme theme() { return Theme.HIGH_CONTRAST; }

        @Override
        public String render() {
            return "HighContrastSlider(" + value() + ")";
        }
    }

    // Two concrete factories extended in Part A
    static final class LightUiFactory implements UiFactory {
        @Override
        public Button createButton() { return new LightButton(); }

        @Override
        public Checkbox createCheckbox() { return new LightCheckbox(); }

        @Override
        public Slider createSlider() { return new LightSlider(); }
    }

    static final class DarkUiFactory implements UiFactory {
        @Override
        public Button createButton() { return new DarkButton(); }

        @Override
        public Checkbox createCheckbox() { return new DarkCheckbox(); }

        @Override
        public Slider createSlider() { return new DarkSlider(); }
    }

    // Concrete factory added in Part B
    static final class HighContrastUiFactory implements UiFactory {
        @Override
        public Button createButton() {
            return new HighContrastButton();
        }

        @Override
        public Checkbox createCheckbox() {
            return new HighContrastCheckbox();
        }

        @Override
        public Slider createSlider() {
            return new HighContrastSlider();
        }
    }

    // Client does not need to know concrete classes of any product
    static final class SettingsScreen {
        private final UiFactory factory;

        SettingsScreen(UiFactory factory) {
            this.factory = Objects.requireNonNull(factory);
        }

        String render(int volume) {
            Button button = factory.createButton();
            Checkbox checkbox = factory.createCheckbox();
            Slider slider = factory.createSlider();

            slider.setValue(volume);

            return button.render()
                + " | " + checkbox.render()
                + " | " + slider.render();
        }
    }

    public static void main(String[] args) {
        List<UiFactory> factories = List.of(
            new LightUiFactory(),
            new DarkUiFactory(),
            new HighContrastUiFactory()
        );

        for (UiFactory factory : factories) {
            System.out.println(new SettingsScreen(factory).render(80));
        }
    }
}
~~~

Run:

~~~bash
javac AfterSlider.java
java AfterSlider
~~~

The expected output is the three Light, Dark, and HighContrast lines shown in Section 5. Three things stand out when reading the solution:

1. `UiFactory` changed **only once in Part A** when adding the product type. Part B kept the three-method creation contract intact.
2. Both `LightUiFactory` and `DarkUiFactory` added `createSlider()`. When adding `HighContrastUiFactory` in Part B, the new factory simply implemented the three existing methods.
3. The client learned about Slider because **the screen's functionality changed**, yet the client still calls only `UiFactory` and `Slider`. Afterward, adding High Contrast required no edits to the body of `SettingsScreen.render()`.

To reduce duplication, `BaseSlider` supplies state and range validation for the three concrete Sliders. This is an implementation choice, **not a requirement of Abstract Factory**; each family could implement Slider using completely different techniques as long as it satisfies the product interface.

## 7. Testing: One Contract Suite for Every Family

Place `AfterSliderTest.java` in the same package as `AfterSlider.java` and configure JUnit Jupiter 5 along with the `junit-jupiter-params` module. In this exercise, the test suite must verify the **Slider contract**, **family consistency**, and **client reusability**.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.function.Supplier;
import java.util.stream.Stream;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.MethodSource;

class AfterSliderTest {

    record FamilyCase(
        String name,
        AfterSlider.Theme expected,
        Supplier<AfterSlider.UiFactory> factory,
        String expectedOutput
    ) {
        @Override
        public String toString() { return name; }
    }

    static Stream<FamilyCase> families() {
        return Stream.of(
            new FamilyCase(
                "Light",
                AfterSlider.Theme.LIGHT,
                AfterSlider.LightUiFactory::new,
                "LightButton | LightCheckbox | LightSlider(80)"
            ),
            new FamilyCase(
                "Dark",
                AfterSlider.Theme.DARK,
                AfterSlider.DarkUiFactory::new,
                "DarkButton | DarkCheckbox | DarkSlider(80)"
            ),
            new FamilyCase(
                "High Contrast",
                AfterSlider.Theme.HIGH_CONTRAST,
                AfterSlider.HighContrastUiFactory::new,
                "HighContrastButton | HighContrastCheckbox"
                    + " | HighContrastSlider(80)"
            )
        );
    }

    @ParameterizedTest(name = "{0} / Slider contract")
    @MethodSource("families")
    void slider_contract_is_shared_by_all_families(FamilyCase c) {
        AfterSlider.UiFactory factory = c.factory().get();
        AfterSlider.Slider slider = factory.createSlider();

        assertNotNull(slider);
        assertEquals(c.expected(), slider.theme());
        assertEquals(50, slider.value());

        slider.setValue(0);
        assertEquals(0, slider.value());

        slider.setValue(100);
        assertEquals(100, slider.value());

        assertThrows(IllegalArgumentException.class, () ->
            slider.setValue(-1));
        assertEquals(100, slider.value());

        assertThrows(IllegalArgumentException.class, () ->
            slider.setValue(101));
        assertEquals(100, slider.value());
    }

    @ParameterizedTest(name = "{0} / Factory completeness")
    @MethodSource("families")
    void factory_returns_complete_consistent_family(FamilyCase c) {
        AfterSlider.UiFactory factory = c.factory().get();

        AfterSlider.Button button = factory.createButton();
        AfterSlider.Checkbox checkbox = factory.createCheckbox();
        AfterSlider.Slider firstSlider = factory.createSlider();
        AfterSlider.Slider secondSlider = factory.createSlider();

        assertNotNull(button);
        assertNotNull(checkbox);
        assertNotNull(firstSlider);
        assertNotNull(secondSlider);

        assertEquals(c.expected(), button.theme());
        assertEquals(c.expected(), checkbox.theme());
        assertEquals(c.expected(), firstSlider.theme());
        assertEquals(c.expected(), secondSlider.theme());

        assertNotSame(firstSlider, secondSlider);
        firstSlider.setValue(90);
        assertEquals(50, secondSlider.value(),
            "Two new Sliders must not share state");
    }

    @ParameterizedTest(name = "{0} / SettingsScreen integration")
    @MethodSource("families")
    void same_client_supports_each_product_family(FamilyCase c) {
        AfterSlider.SettingsScreen screen =
            new AfterSlider.SettingsScreen(c.factory().get());

        assertEquals(c.expectedOutput(), screen.render(80));
    }
}
~~~

With **3 families** and **3 parameterized test methods**, **9 test executions** are expected. While still in Part A, you can temporarily run the same suite over the two Light and Dark `FamilyCase` entries before adding High Contrast.

The tests intentionally assert against **independent expected values** from the fixture. If you only compare `button.theme()` against `slider.theme()`, both could report the wrong family and the test would still pass.

### 7.1. Coverage Matrix

| Family | Button | Checkbox | Slider 0–100 | Independent Slider | Client Render |
| --- | :---: | :---: | :---: | :---: | :---: |
| Light | ✓ | ✓ | ✓ | ✓ | ✓ |
| Dark | ✓ | ✓ | ✓ | ✓ | ✓ |
| High Contrast | ✓ | ✓ | ✓ | ✓ | ✓ |

The ✓ mark indicates a **testing requirement**, not a recorded run result. When actually executing tests, replace it with PASS/FAIL status and retain evidence from JUnit or CI.

### 7.2. Testing Test Quality via Intentional Faults

| Faulty Change | Test Expected to Catch It |
| --- | --- |
| `LightUiFactory.createSlider()` returns `new DarkSlider()` | `factory_returns_complete_consistent_family` and `slider_contract_is_shared_by_all_families` |
| `DarkSlider` initializes value to 0 instead of 50 | `slider_contract_is_shared_by_all_families` |
| `HighContrastSlider.setValue(101)` clamps to 100 | Test requires throwing `IllegalArgumentException` |
| Two `createSlider()` calls return the same instance | `assertNotSame(firstSlider, secondSlider)` |
| Client directly instantiates `new LightSlider()` | Dark/High Contrast tests may fail output; code review is also needed to confirm abstraction dependency |
| Client skips `Slider` | `same_client_supports_each_product_family` returns output missing the Slider segment |

Tests protect behavior, yet verifying that **the client has no concrete class dependencies** still requires static analysis/code review because some architectural violations might accidentally produce the expected string output.

## 8. Impact Comparison: Adding a Product Type vs. Adding a Family Variant

The table below shows both changes **after the system already has Light/Dark with Button/Checkbox**.

| Affected Component | Part A: Adding **Slider** | Part B: Adding **High Contrast** |
| --- | --- | --- |
| Abstract product interface | **Add `Slider`** | Reuse `Button`, `Checkbox`, `Slider` |
| Abstract factory interface | **Add `createSlider()`** | Unchanged |
| Existing concrete factories | **Modify both Light and Dark** | Light/Dark untouched |
| Concrete products | Add `LightSlider` and `DarkSlider` | Add all three High Contrast products |
| New concrete factory | Not needed | **Add `HighContrastUiFactory`** |
| Client | Update screen where Slider is shown due to new business requirement | No edits to product creation/usage logic |
| Configuration selection point | Usually keeps old families unchanged | Add High Contrast option / DI registration |
| Contract tests | Add Slider contract and test every family | Register new family to re-run **all** existing contracts |
| Primary risk | A family misses a method or Slider deviates from contract | New factory omits a type or mixes products across families |

### 8.1. Combination Count Analysis

Let:

- `F` = number of product families.
- `P` = number of product types.

If every family must support **every type**, there are at least **`F × P` family–product pairs** whose behavior and creation must be verified. This number **does not necessarily equal the class count** when implementations share common components.

| Stage | Families `F` | Types `P` | Family–Product Pairs |
| --- | ---: | ---: | ---: |
| Initial | 2 | 2 | 4 |
| After Part A: added Slider | 2 | 3 | 6 |
| After Part B: added High Contrast | 3 | 3 | 9 |

General rule:

- **Adding one product type** with `F` families increases pairs by **`F`** and typically forces edits across all `F` existing concrete factories.
- **Adding one new family** with `P` types increases pairs by **`P`**; typically you add one concrete factory and `P` concrete products without changing existing factories.

Abstract Factory favors **adding new families** once the set of product types is stable. Conversely, adding a **new product type** is a widespread change because every factory's promise must expand. This is a design trade-off, not a Java-specific flaw.

### 8.2. Through the Lens of the Open/Closed Principle

At the **client** level, switching from Light to High Contrast can be extended without modifying client logic: a new concrete factory is injected into `UiFactory`.

At the **abstract factory interface** level, adding Slider alters the contract already implemented by concrete factories, so existing code must be modified. Thus, you should not interpret Abstract Factory as “guaranteeing every extension needs zero edits to existing code.”

A more accurate statement: **Abstract Factory fits systems whose product type set is relatively stable while the number of family variants may grow.** If product types change constantly, weigh the cost of updating all factories.

## 9. Two Extension Directions as a Decision Flowchart

~~~mermaid
flowchart TD
    R["New requirement?"] --> Q{"Add product type or add family?"}
    Q -->|"Add Slider"| P1["Define Slider interface"]
    P1 --> P2["Add UiFactory.createSlider()"]
    P2 --> P3["Update all concrete factories"]
    P3 --> P4["Test Slider across every family"]
    Q -->|"Add High Contrast"| F1["Create all concrete products of new family"]
    F1 --> F2["Create HighContrastUiFactory"]
    F2 --> F3["Register selection/injection of new factory"]
    F3 --> F4["Re-run contract tests for new family"]
~~~

Different starting points lead to different changes. Therefore, during PR reviews, check **which axis** the requirement extends and inspect the corresponding code.

## 10. Error-Prone Approaches to Avoid

### 10.1. Letting Slider Read a Global Theme Variable

~~~java
// Unsuitable when a screen must stay within a single family:
Slider slider = new GlobalThemeSlider(); // reads global theme directly
~~~

If the global theme changes between the factory creating Button and creating Slider, products can end up in different families. In this exercise's model, the selected factory is responsible for supplying consistent products: `LightUiFactory.createSlider()` returns `LightSlider`, and likewise for the other families.

In systems supporting dynamic theme switching, define the screen's lifecycle explicitly and recreate/update products consistently from a configuration snapshot captured at usage time.

### 10.2. Adding Slider in the Client by Checking the Factory Type

~~~java
// Implementation that couples the client to concrete families:
if (factory instanceof LightUiFactory) {
    slider = new LightSlider();
} else {
    slider = new DarkSlider();
}
~~~

When adding High Contrast, you have to add yet another branch, making it easy to create the wrong product. Calling `factory.createSlider()` keeps concrete-product selection in the concrete factory where it belongs.

### 10.3. Using `createProduct("slider")` Instead of Typed Methods

A generic factory might return `Object` by string key:

~~~java
Object product = factory.createProduct("slider");
~~~

This avoids editing the interface when adding a product name, at the expense of compile-time type checking, API discoverability, and family completeness checks. The client must cast and handle runtime errors. Only use a dynamic registry when products are genuinely dynamically identified and backed by appropriate contract checks; do not assume it is inherently better for this exercise.

### 10.4. Making Slider an Unintentional Optional Capability

If `UiFactory.createSlider()` returns `null` in an unsupported family, the exercise fails because the requirement states **every family has a Slider**. In real systems, if a feature applies only to certain families, express optionality transparently via a separate capability interface or pre-checked supported configuration. Do not silently weaken a mandatory contract.

### 10.5. Forgetting to Expand the Test Suite When Adding a Family

If the test data source still contains only Light and Dark, all old tests stay green even if `HighContrastUiFactory` returns broken products. Maintain an authoritative list of families and ensure test fixtures cover that list. The test example in Section 7 adds High Contrast to prevent this gap.

## 11. Advanced Exercise: Designing to Reduce Change Cost

After finishing the required parts, pick one of the two advanced prompts:

**Scenario 1 — Add a fourth product type: `Dialog`.** Predict how the number of family–product pairs grows from 9, which concrete factories need edits, and what tests must be added. Then try implementing `Dialog` for Light, Dark, and High Contrast.

**Scenario 2 — Slider is not supported by every family.** Suppose a `TextOnly` family only creates Button/Checkbox. Propose how to model Slider as an optional capability—such as extracting `SliderCapableFactory` as an explicitly advertised capability. Analyze how clients check capabilities and the risk of losing the “every factory builds a complete family” guarantee if interfaces are loosened carelessly.

Hint for Scenario 1: going from `F = 3, P = 3` to `F = 3, P = 4` yields **12 pairs**. This is an extension along the product type axis, so `createDialog()` must be added to all three existing concrete factories.

For Scenario 2, there is no single right answer. Base the design on the business contract: if Slider is **mandatory for every screen**, keep the shared contract; if truly optional, model the capability separately so clients handle it explicitly.

## 12. Reflection Questions After Completion

1. Why did the compiler require existing concrete factories to change when adding Slider?
2. Why did `UiFactory` need no new methods when adding High Contrast?
3. If `LightUiFactory.createSlider()` returns `DarkSlider`, does Java still compile? Which test catches the bug?
4. Why might `SettingsScreen` need edits when adding a product type while staying untouched when adding a family variant?
5. What does the formula `F × P` describe? Why should it not be used to claim there are always exactly `F × P` classes in production?
6. Should `createSlider()` be added to every factory if only one family needs Slider? How would you adjust the specification or interface structure?
7. Which tests must be expanded when introducing a brand-new family?
8. When does Abstract Factory stop being advantageous due to constantly changing product types?

## 13. Key Takeaways and Self-Grading Rubric

| Criterion | Suggested Points | What to Verify |
| --- | ---: | --- |
| Add Slider matching contract | 25 | Default 50, bounds 0/100, rejects out-of-range, keeps state |
| Consistent Light/Dark families | 20 | Concrete factories return the matching family's Slider |
| Complete High Contrast addition | 20 | Button/Checkbox/Slider and new factory all present |
| Client uses abstractions only | 15 | Does not instantiate concrete products or inspect concrete factories |
| Complete test suite | 15 | Contract, factory completeness, state independence, client integration |
| Two-axis impact analysis | 5 | Accurately identifies change scope and combination growth 4 → 6 → 9 |
| **Total** | **100** | |

Self-check of the most important concepts:

- **Adding a product type (Slider):** add a product interface, add a method to the abstract factory, add concrete products, and modify **every existing concrete factory**. Clients involving the Slider feature also need to use the new product.
- **Adding a family variant (High Contrast):** add a new set of concrete products and a new concrete factory, register factory selection, and expand test data; **no need** to modify the abstract factory or client logic that relies solely on shared interfaces.
- **Coverage:** grows from **4** combinations initially to **6** after adding Slider, and **9** after adding High Contrast.
- **Value of the pattern:** keeps clients independent of concrete classes and ensures each factory provides a **consistent product family**. The price of this consistency is coordinated edits across families whenever the mandatory set of product types expands.

## 14. Takeaway

This exercise illustrates the two evolution paths of Abstract Factory: **adding a product type** and **adding a product family**. With the new Slider, the factory contract changes and every family must be updated; with the new High Contrast family, the existing contract is reused and mostly new implementations are added. Always test the full **family × product type** grid, keep clients dependent on abstractions, and evaluate the rate of change along each axis before choosing a design for a real system.
