# Checking That Each Family Fully Meets the Contract and Compatibility Rules

**Chapter:** Design Evaluation  
**Topic:** `SOFTWARE_DESIGN_DESIGN_PATTERN_CREATIONAL_ABSTRACT_FACTORY` — Learning about Abstract Factory in Design Patterns.

## Learning Objectives

After this lesson, you will be able to:

- Evaluate each **product family** in Abstract Factory against both **interface contracts** and **compatibility rules** between products.
- Distinguish errors caught by Java at compile time from errors that only surface at runtime or during experience inspection.
- Build a verification matrix so no product of the `Light`, `Dark`, or `HighContrast` families is missed.
- Write a shared **contract test** suite (`contract tests`) reusable across multiple concrete factories.
- Analyze cases where a factory returns `null`, returns the wrong family, mixes families, or creates products with the right types but wrong behavioral conventions.

## 1. The Evaluation Problem: Having All Products Does Not Guarantee Correctness

Suppose a Java application uses **Abstract Factory** to create UI components across three families: `Light`, `Dark`, and `HighContrast`. Each family needs two product types: `Button` and `Checkbox`.

| Product Family | Required `Button` | Required `Checkbox` | Factory |
| --- | --- | --- | --- |
| Light | `LightButton` | `LightCheckbox` | `LightUiFactory` |
| Dark | `DarkButton` | `DarkCheckbox` | `DarkUiFactory` |
| HighContrast | `HighContrastButton` | `HighContrastCheckbox` | `HighContrastUiFactory` |

**Columns** represent product types; **rows** represent product families. For a family to be valid, its factory must be able to create every product type promised in the contract, and the products must coordinate according to the rules expected by the application.

For example, `DarkUiFactory` has two methods `createButton()` and `createCheckbox()`. The compiler can confirm both methods are implemented with valid return types. However, the following still compiles:

```java
// Assume classes and interfaces are already defined in the project.
final class BrokenDarkFactory implements UiFactory {
    public Button createButton() {
        return new DarkButton();
    }

    public Checkbox createCheckbox() {
        return new LightCheckbox(); // Right interface, wrong product family.
    }
}
```

`LightCheckbox` is still a `Checkbox`, so **the type checker does not inherently understand** the rule "every product of Dark must belong to the Dark family." Likewise, `createCheckbox()` can return `null` without being rejected by the compiler. That is why a design must be evaluated at **multiple contract layers**.

## 2. Three Contract Layers to Check

| Check Layer | Key Questions | Detection Mechanism |
| --- | --- | --- |
| **Structural / type contract** | Does the factory implement all methods? Do return types satisfy `Button`, `Checkbox`? | Java compiler checking `implements UiFactory`. |
| **Product creation / family contract** | Does each method return a valid product? Is any `null`? Do products match the selected family? | Contract tests executed against each concrete factory. |
| **Compatibility / behavioral contract** | Do products in the same family share conventions? Do selection state, focus, labels, and behavior work as required? | Behavioral tests, design property checks, and real UI inspection. |

### 2.1. Checking the Interface Contract

```java
interface Button {
    String render(String label);
}

interface Checkbox {
    String render(String label, boolean checked);
}

interface UiFactory {
    Button createButton();
    Checkbox createCheckbox();
}
```

A class declaring `implements UiFactory` but missing `createCheckbox()` will fail to compile if it is a concrete class (`concrete class`). When adding a new abstract method to `UiFactory`, concrete factories must also supply a matching implementation. This is a good mechanism to prevent **missing methods**.

However, the compiler does not automatically guarantee that methods **return non-`null` values**, **belong to the right family**, or **follow business rules**. Those must be turned into explicit verification criteria.

### 2.2. Checking Completeness of Each Family

For each row in the matrix, verify:

1. A factory belonging to that family can be instantiated.
2. **Every** creation method published in the interface can be invoked.
3. Each method returns a usable product per the contract; in this example, results must not be `null`.
4. Each product belongs to the **requested family**, not another family.
5. The products can be used together according to the application's rules.

Merely looking at the class name `DarkUiFactory` or seeing `createButton()` and `createCheckbox()` methods is not enough. You must inspect **the returned values**.

### 2.3. Checking Compatibility of Products Within the Same Family

"Compatibility" depends on the application domain. In a UI suite, it may require:

- **Shared token set**: products use the right UI family, agreed text/background colors, and focus conventions.
- **State and interaction**: checkbox clearly shows checked/unchecked state; button has a label and supports action as expected by the client.
- **Coordination**: button and checkbox do not create a jarring mix between Light, Dark, and HighContrast.
- **Substitutability**: a client using only interfaces works across all families.

Do not rigidly assert that **every property of button equals every property of checkbox**. Two component types can have distinct backgrounds, borders, or sizes while still belonging to the same family. Only rules **defined as shared** need to match; type-specific details must be checked against that type's own contract.

## 3. Building a Contract Test Matrix

A test matrix can start from the same criteria across every factory:

| Criterion | Light | Dark | HighContrast |
| --- | --- | --- | --- |
| `createButton()` returns non-null `Button` | ✓ must check | ✓ must check | ✓ must check |
| `createCheckbox()` returns non-null `Checkbox` | ✓ must check | ✓ must check | ✓ must check |
| Button belongs to the selected family | ✓ | ✓ | ✓ |
| Checkbox belongs to the selected family | ✓ | ✓ | ✓ |
| Both products comply with their family's shared tokens | ✓ | ✓ | ✓ |
| Button renders a valid label | ✓ | ✓ | ✓ |
| Checkbox represents both states | ✓ | ✓ | ✓ |
| Real UI checks per the family's specification | ✓ | ✓ | ✓ |

The ✓ mark here indicates a **verification target**, not an assertion that the program has already passed. If a `Dialog` product type is added later, **add a column/criterion for Dialog across all families**. If a `HighContrast` family is added to a system with Light and Dark, run the same test suite on the new factory; at the same time, re-run checks on older families to catch regressions.

The key idea is **reusing one shared set of criteria** instead of writing completely different test suites per factory. When the contract changes, you update the criteria in one place and apply them across all supported factories.

## 4. Complete Java Example: Checking Every Factory Against One Contract

The following example uses a console UI to focus on design evaluation. The `Palette` object represents **the shared tokens of the entire family**, including family name, foreground color, surface color, and focus color. Button and Checkbox can render differently, yet both must reference the appropriate shared tokens.

To make it easy to run, the entire example resides in **`FactoryContractEvaluationDemo.java`**, using Java 8 or later. Checks throw `IllegalStateException` on contract violations; this works even when the JVM **does not enable** the `assert` keyword.

```java
import java.util.Objects;

// 1. Families supported by the application.
enum Family {
    LIGHT, DARK, HIGH_CONTRAST
}

// 2. Shared conventions among products of the same family.
final class Palette {
    final Family family;
    final String foreground;
    final String background;
    final String focus;

    Palette(Family family, String foreground, String background, String focus) {
        this.family = Objects.requireNonNull(family, "family");
        this.foreground = Objects.requireNonNull(foreground, "foreground");
        this.background = Objects.requireNonNull(background, "background");
        this.focus = Objects.requireNonNull(focus, "focus");
    }

    boolean sameSharedTokens(Palette other) {
        return other != null
            && family == other.family
            && foreground.equals(other.foreground)
            && background.equals(other.background)
            && focus.equals(other.focus);
    }
}

final class Palettes {
    static final Palette LIGHT =
        new Palette(Family.LIGHT, "#111111", "#FFFFFF", "#1769AA");
    static final Palette DARK =
        new Palette(Family.DARK, "#FFFFFF", "#202124", "#8AB4F8");
    static final Palette HIGH_CONTRAST =
        new Palette(Family.HIGH_CONTRAST, "#FFFFFF", "#000000", "#00FFFF");

    private Palettes() { }
}

// 3. Product-type contracts.
interface Button {
    Palette palette();
    String render(String label);
}

interface Checkbox {
    Palette palette();
    String render(String label, boolean checked);
}

// 4. Abstract factory contract: every family must provide both products.
interface UiFactory {
    Button createButton();
    Checkbox createCheckbox();
}

// Base class only groups repeated behavior for the console example.
abstract class BaseButton implements Button {
    private final Palette palette;

    BaseButton(Palette palette) {
        this.palette = Objects.requireNonNull(palette, "palette");
    }

    @Override
    public final Palette palette() {
        return palette;
    }

    @Override
    public final String render(String label) {
        return "[" + palette.family + "] Button: " + label;
    }
}

abstract class BaseCheckbox implements Checkbox {
    private final Palette palette;

    BaseCheckbox(Palette palette) {
        this.palette = Objects.requireNonNull(palette, "palette");
    }

    @Override
    public final Palette palette() {
        return palette;
    }

    @Override
    public final String render(String label, boolean checked) {
        return "[" + palette.family + "] Checkbox: " + label
            + " " + (checked ? "[x]" : "[ ]");
    }
}

// 5. Concrete products of the three families.
final class LightButton extends BaseButton {
    LightButton() { super(Palettes.LIGHT); }
}

final class LightCheckbox extends BaseCheckbox {
    LightCheckbox() { super(Palettes.LIGHT); }
}

final class DarkButton extends BaseButton {
    DarkButton() { super(Palettes.DARK); }
}

final class DarkCheckbox extends BaseCheckbox {
    DarkCheckbox() { super(Palettes.DARK); }
}

final class HighContrastButton extends BaseButton {
    HighContrastButton() { super(Palettes.HIGH_CONTRAST); }
}

final class HighContrastCheckbox extends BaseCheckbox {
    HighContrastCheckbox() { super(Palettes.HIGH_CONTRAST); }
}

// 6. Concrete factories: each factory creates one full family.
final class LightUiFactory implements UiFactory {
    @Override
    public Button createButton() {
        return new LightButton();
    }

    @Override
    public Checkbox createCheckbox() {
        return new LightCheckbox();
    }
}

final class DarkUiFactory implements UiFactory {
    @Override
    public Button createButton() {
        return new DarkButton();
    }

    @Override
    public Checkbox createCheckbox() {
        return new DarkCheckbox();
    }
}

final class HighContrastUiFactory implements UiFactory {
    @Override
    public Button createButton() {
        return new HighContrastButton();
    }

    @Override
    public Checkbox createCheckbox() {
        return new HighContrastCheckbox();
    }
}

// 7. Two faulty factories: still implement UiFactory and still compile.
final class MixedDarkFactory implements UiFactory {
    @Override
    public Button createButton() {
        return new DarkButton();
    }

    @Override
    public Checkbox createCheckbox() {
        return new LightCheckbox(); // Error: mixing Light with Dark.
    }
}

final class MissingDarkFactory implements UiFactory {
    @Override
    public Button createButton() {
        return new DarkButton();
    }

    @Override
    public Checkbox createCheckbox() {
        return null; // Error: method exists but product is missing.
    }
}

// 8. Contract test suite shared across all factories.
public final class FactoryContractEvaluationDemo {
    private static void require(boolean condition, String message) {
        if (!condition) {
            throw new IllegalStateException(message);
        }
    }

    private static Palette expectedPalette(Family family) {
        switch (family) {
            case LIGHT:
                return Palettes.LIGHT;
            case DARK:
                return Palettes.DARK;
            case HIGH_CONTRAST:
                return Palettes.HIGH_CONTRAST;
            default:
                throw new IllegalArgumentException("Họ không hỗ trợ: " + family);
        }
    }

    private static UiFactory factoryFor(Family family) {
        switch (family) {
            case LIGHT:
                return new LightUiFactory();
            case DARK:
                return new DarkUiFactory();
            case HIGH_CONTRAST:
                return new HighContrastUiFactory();
            default:
                throw new IllegalArgumentException("Họ không hỗ trợ: " + family);
        }
    }

    static void verifyFactoryContract(Family expected, UiFactory factory) {
        Objects.requireNonNull(expected, "expected");
        Objects.requireNonNull(factory, "factory");

        // Completeness check: every product in the contract exists.
        Button button = factory.createButton();
        Checkbox checkbox = factory.createCheckbox();
        require(button != null, "Thiếu Button cho " + expected);
        require(checkbox != null, "Thiếu Checkbox cho " + expected);

        Palette buttonPalette = button.palette();
        Palette checkboxPalette = checkbox.palette();
        require(buttonPalette != null, "Button thiếu palette");
        require(checkboxPalette != null, "Checkbox thiếu palette");

        // Check same family and match with the family chosen at wiring.
        require(buttonPalette.family == expected
                && checkboxPalette.family == expected,
                "Trộn họ hoặc trả về sai họ: " + expected);

        // Check shared tokens of each product per specification.
        Palette contract = expectedPalette(expected);
        require(buttonPalette.sameSharedTokens(contract),
                "Button sai token chung của " + expected);
        require(checkboxPalette.sameSharedTokens(contract),
                "Checkbox sai token chung của " + expected);

        // Check minimum behavior that the client will use.
        String buttonText = button.render("Lưu");
        String checkedText = checkbox.render("Nhận thông báo", true);
        String uncheckedText = checkbox.render("Nhận thông báo", false);
        require(buttonText != null && buttonText.contains("Lưu"),
                "Button không hiển thị nhãn");
        require(checkedText != null && checkedText.contains("[x]"),
                "Checkbox không biểu diễn checked");
        require(uncheckedText != null && uncheckedText.contains("[ ]"),
                "Checkbox không biểu diễn unchecked");

        System.out.println("PASS " + expected);
    }

    private static void verifyExpectedFailure(
            String name, Family expected, UiFactory faultyFactory) {
        try {
            verifyFactoryContract(expected, faultyFactory);
            throw new AssertionError("Không phát hiện lỗi của " + name);
        } catch (IllegalStateException violation) {
            System.out.println("DETECTED " + name + ": "
                    + violation.getMessage());
        }
    }

    public static void main(String[] args) {
        // Every valid family runs the same set of criteria.
        for (Family family : Family.values()) {
            verifyFactoryContract(family, factoryFor(family));
        }

        // Demonstrate that the criteria catch errors not exposed at compile time.
        verifyExpectedFailure("mixed", Family.DARK, new MixedDarkFactory());
        verifyExpectedFailure("missing", Family.DARK, new MissingDarkFactory());
    }
}
```

### Compile and Observe

Save the file, then run:

```bash
javac -encoding UTF-8 FactoryContractEvaluationDemo.java
java FactoryContractEvaluationDemo
```

Expected output:

```text
PASS LIGHT
PASS DARK
PASS HIGH_CONTRAST
DETECTED mixed: Trộn họ hoặc trả về sai họ: DARK
DETECTED missing: Thiếu Checkbox cho DARK
```

The three `PASS` lines indicate that valid factories passed **the criteria encoded in the example**, rather than automatically proving the entire UI system meets quality standards. The two `DETECTED` lines provide evidence that the suite catches family mixing and missing products even though both faulty factories syntactically implement `UiFactory` completely.

### Reading the Result of Each Check Step

1. `factory.createButton()` and `factory.createCheckbox()` confirm all creation paths yield results.
2. `buttonPalette.family == expected` and `checkboxPalette.family == expected` confirm **both products** match the selected family.
3. `sameSharedTokens(expectedPalette(expected))` checks the **designated shared** tokens. This is specific to the example and does not force every display property of Button and Checkbox to be identical.
4. `render()` is called with sample state and labels to check the minimal behavior used by the client.
5. One `verifyFactoryContract()` function is used for **every family**. When adding a family, add the new factory to the check set; when adding a product type, extend the criteria accordingly.

In real systems, there is no need to put `family()` or `palette()` into every product interface solely for tests. The example uses `Palette` as part of the design to illustrate explicit rules. In projects with complex products, you can verify via **observable behavior**, style metadata, component contracts, or existing test verification mechanisms.

## 5. Process for Evaluating a Concrete Factory Before Integration

A practical process can proceed as follows:

**Step 1 — Lock down the product contract.** List which types `UiFactory` creates and what operations each type exposes. If there are only `Button` and `Checkbox`, both must be checked; if `Dialog` is added, add criteria for `Dialog` immediately.

**Step 2 — Define the standard for each family.** For example, Light has Light tokens, Dark has Dark tokens. Rules on focus, state, data binding, or communication format must be described clearly enough to test, rather than relying only on class names.

**Step 3 — Run one contract test against each factory.** Reuse the same test suite, passing `LightUiFactory`, `DarkUiFactory`, and `HighContrastUiFactory` sequentially with their expected family. Verify non-`null` results, right family, and minimal behavior.

**Step 4 — Test failure scenarios.** Intentionally replace a product with a wrong-family variant, or make a creation path return `null`, to confirm the test suite detects violations missed by the compiler. These cases can be tested with fake factories in the test suite without putting faulty classes into production code.

**Step 5 — Check integration at the client.** Ensure the screen uses one selected factory for the scope needing synchronization, without quietly instantiating concrete products or pulling additional products from another factory.

**Step 6 — Check user experience and re-run after changes.** For real UI, check hover, focus, disabled, checked states, text, and contrast against requirements. After changing interfaces, adding product types, or editing shared tokens, re-run tests for **all families** to catch regressions.

## 6. Do Not Confuse "Right Family" with "All Products Look the Same"

Two products can belong to the same family yet have different visual appearances due to different responsibilities:

| Component | Reasonable Distinct Property | Shared Rule to Preserve |
| --- | --- | --- |
| `Button` | Background color and size by action role | Belongs to selected family; follows shared token set and focus visibility |
| `Checkbox` | Checkmark shape and label placement | Belongs to selected family; clear checked/unchecked state |
| `Dialog` (if present) | Content area size and close button | Belongs to selected family; consistent focus, typography, and navigation conventions |

Therefore, a test comparing the entire DOM structure, every CSS property, or `render()` strings across products is often too rigid and prone to false positives. Separate:

- **Per-family invariants**: mandatory shared conditions, such as family identifier or agreed token set.
- **Per-product-type invariants**: specific behaviors such as rendering a button label or reflecting checkbox state.
- **Integration-point invariants**: the client only assembles compatible products and properly manages their lifecycle.

If products are immutable, create or verify them so they cannot be arbitrarily mutated after the factory supplies them. If they hold mutable state, tests must cover state transitions; checking only initial values is insufficient.

## 7. Common Pitfalls When Self-Evaluating a Design

| Incomplete Check | Why It Is Insufficient | Improvement |
| --- | --- | --- |
| "Implementing `UiFactory` makes it valid" | Only confirms methods and types; can still return `null` or wrong family. | Add checks on actual products and family rules. |
| Checking only `createButton()` | Misses `Checkbox` or other product types. | Cover all contract methods. |
| Using only `instanceof Button` | Does not prove the button belongs to the selected family. | Check family specification or expected behavior. |
| Relying on `getClass().getSimpleName()` containing "Dark" | Class names can change; products may use decorators/proxies. | Check meaningful contract properties/behavior. |
| Comparing only against text snapshots | Snapshots can change due to formatting without behavioral change, or miss critical state. | Separate semantic checks from rendering checks. |
| Running tests only for the new family | Changes to abstract products or shared code can break old families. | Re-run the same contract test suite across all families. |
| Using `assert` while running JVM without `-ea` | Checks using `assert` are usually disabled by default. | Use a test framework or explicit exception-throwing checks. |
| Forcing every Button property to equal Checkbox | Confuses family consistency with style uniformity across product types. | Compare only specified shared rules. |

## 8. When Adding a Family or Product Type, What Needs Re-Evaluation?

**Scenario A — Adding the `HighContrast` family:** The `UiFactory` contract still has `createButton()` and `createCheckbox()`. You add `HighContrastButton`, `HighContrastCheckbox`, `HighContrastUiFactory`, register it at the factory selection point, and run the contract test suite for the new family. Also re-run Light and Dark to verify shared parts introduce no regressions.

**Scenario B — Adding the `Dialog` product type:** `UiFactory` gains `createDialog()`; every concrete factory must implement that method. The compiler catches factories missing the implementation. However, the contract test suite still needs checks such as: dialog is non-`null`, belongs to the right family, can show/close per contract, and coordinates properly with the remaining products.

**Scenario C — Allowing runtime theme switching:** Creating new Dark products does not automatically replace an existing Light Button on screen. You must define the **consistency scope** (screen, request, or user session), update the entire related group of products, and verify state after switching. This is a lifecycle/integration design responsibility alongside each factory's contract.

The impact can be summarized with one rule: **adding a row** to the matrix checks all products of the new family; **adding a column** checks the new product type across **all families**. Any change to the shared contract must be verified across existing families.

## 9. Practice Exercises and Self-Check

**Question 1.** Why does `DarkUiFactory` returning `new LightCheckbox()` still compile when `createCheckbox()` returns `Checkbox`?

**Suggested answer:** `LightCheckbox` still implements `Checkbox`. Java checks return-type compatibility but does not automatically know compatibility requirements between two products of the same family. Tests must verify that the product matches the family and complies with shared rules.

**Question 2.** Is checking `createButton() != null` and `createCheckbox() != null` sufficient to declare a family valid?

**Suggested answer:** No. Both results could still belong to different families or fail to obey behavior and UI standards. Both consistency and usability must be checked.

**Question 3.** If the Dark family's Button uses a darker background than the Dark family's Checkbox, does that automatically violate Abstract Factory?

**Suggested answer:** No. Two product types can have distinct styling. A violation occurs only if they break shared rules or specified compatibility requirements. Do not force every property to be identical.

**Question 4.** When adding `createDialog()` to `UiFactory`, what does the compiler catch and what must tests still check?

**Suggested answer:** The compiler catches concrete factories missing the required method or having the wrong return type. Tests still need to verify non-`null` results, correct family, dialog behavior, and coordination with other products.

**Hands-on exercise.** Modify `HighContrastUiFactory.createCheckbox()` in the example to return `new DarkCheckbox()`. Predict and compare the message from `verifyFactoryContract(Family.HIGH_CONTRAST, ...)`. Then change it to `return null;` to see completeness checks catch a different error. Restore the correct implementation and re-verify all three families.

## Conclusion

Evaluating an **Abstract Factory** design does not stop at confirming a factory `implements` an interface. Each family must supply **all product types**, return **valid objects belonging to the right family**, and satisfy **specified compatibility rules** when the client coordinates those products. Combining compiler checks with a **shared contract test suite across all factories** and real integration checks helps catch `null` returns, family mixing, wrong tokens, and faulty behavior before they reach the client. Rules must be clearly defined per family, per product type, and per usage scope, avoiding rigid checks on valid differences between components.
