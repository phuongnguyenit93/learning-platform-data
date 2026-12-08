# Adding the HighContrast Family to the Java Example Product Matrix

**Chapter:** Adding Product Families  
**Topic:** `SOFTWARE_DESIGN_DESIGN_PATTERN_CREATIONAL_ABSTRACT_FACTORY` — Learning about the abstract factory in design patterns.

## Learning Objectives

After this lesson, you can:

- Distinguish **product types** (such as `Button`, `Checkbox`) from **product families** (such as `Light`, `Dark`, `HighContrast`).
- Add the `HighContrast` family to a Java system using **Abstract Factory** without adding theme-selection branches inside each screen.
- Identify the exact code that must be extended, verify product consistency, and recognize the cost as the number of product types grows.
- Understand why high-contrast styling is a UI design requirement that needs verification, rather than merely renaming classes.

## 1. Problem Statement: Extending Along the Product Family Dimension

Suppose a Java application has a preferences screen with two types of UI components: a button (`Button`) and a checkbox (`Checkbox`). Initially, the application supports two style families: `Light` and `Dark`. Each family provides **both component types**, and they must be consistent in text color, background color, border, checked state, and focus state.

A new requirement arrives: users need a **HighContrast** mode to easily distinguish text, borders, and checkmarks. We want to add this family without modifying the logic of the preferences screen.

The product matrix after extension is:

| Product family (concrete factory) | `Button` | `Checkbox` |
| --- | --- | --- |
| `Light` (`LightFactory`) | `LightButton` | `LightCheckbox` |
| `Dark` (`DarkFactory`) | `DarkButton` | `DarkCheckbox` |
| **`HighContrast` (`HighContrastFactory`)** | **`HighContrastButton`** | **`HighContrastCheckbox`** |

Read the matrix **by column** to see product types that share the same programming interface; read **by row** to see a family consisting of products designed to work together. Adding `HighContrast` means **adding a row**, not adding a column.

In Abstract Factory:

- **Abstract products** are the `Button` and `Checkbox` interfaces.
- **Abstract factory** is the `UiFactory` interface declaring `createButton()` and `createCheckbox()`.
- **Concrete products** are classes such as `HighContrastButton` and `HighContrastCheckbox`.
- **Concrete factory** is `HighContrastFactory`, responsible for creating the exact products belonging to the new family.
- **Client** is `PreferencesScreen`, which knows only the abstract interfaces.

## 2. Extension Rules and Relationship Diagram

A single factory choice must determine the styling for the **entire screen**. If the button is created from `HighContrastFactory` while the checkbox comes from `DarkFactory`, the UI can become inconsistent. Therefore, the client receives **one** `UiFactory` and requests every product through that factory.

```mermaid
classDiagram
    direction LR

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
    class HighContrastFactory
    class HighContrastButton
    class HighContrastCheckbox
    class PreferencesScreen

    UiFactory <|.. HighContrastFactory
    Button <|.. HighContrastButton
    Checkbox <|.. HighContrastCheckbox
    HighContrastFactory ..> HighContrastButton : creates
    HighContrastFactory ..> HighContrastCheckbox : creates
    PreferencesScreen --> UiFactory : receives via constructor
    PreferencesScreen --> Button : uses
    PreferencesScreen --> Checkbox : uses
```

The `Light*` and `Dark*` classes also implement the corresponding interfaces; the diagram focuses on the new family for clarity. The key dependency is `PreferencesScreen → UiFactory`, rather than `PreferencesScreen → HighContrastButton`.

## 3. Complete Java Example

The example uses `render()` to **print a description of display properties to the console**, making it easy to observe differences between families without depending on a UI library. This is a model illustrating the structure of Abstract Factory, not an actual UI toolkit or proof of real-world accessibility compliance.

Save all the code below into a file named **`AbstractFactoryHighContrastDemo.java`**. The code uses Java 8 syntax or higher.

```java
import java.util.Locale;

// 1. Two product types: the client depends only on these interfaces.
interface Button {
    String render();
}

interface Checkbox {
    String render();
}

// 2. Contract for EVERY product family.
interface UiFactory {
    Button createButton();
    Checkbox createCheckbox();
}

// 3. Existing Light family.
final class LightButton implements Button {
    @Override
    public String render() {
        return "Button[Light]: bg=#FFFFFF, fg=#111111, border=1px #777777";
    }
}

final class LightCheckbox implements Checkbox {
    @Override
    public String render() {
        return "Checkbox[Light]: bg=#FFFFFF, fg=#111111, mark=#111111, border=1px #777777";
    }
}

final class LightFactory implements UiFactory {
    @Override
    public Button createButton() {
        return new LightButton();
    }

    @Override
    public Checkbox createCheckbox() {
        return new LightCheckbox();
    }
}

// 4. Existing Dark family.
final class DarkButton implements Button {
    @Override
    public String render() {
        return "Button[Dark]: bg=#202124, fg=#FFFFFF, border=1px #888888";
    }
}

final class DarkCheckbox implements Checkbox {
    @Override
    public String render() {
        return "Checkbox[Dark]: bg=#202124, fg=#FFFFFF, mark=#FFFFFF, border=1px #888888";
    }
}

final class DarkFactory implements UiFactory {
    @Override
    public Button createButton() {
        return new DarkButton();
    }

    @Override
    public Checkbox createCheckbox() {
        return new DarkCheckbox();
    }
}

// 5. Two NEW products belonging to the same HighContrast family.
final class HighContrastButton implements Button {
    @Override
    public String render() {
        return "Button[HighContrast]: bg=#000000, fg=#FFFFFF, "
             + "border=3px #FFFF00, focus=3px #00FFFF";
    }
}

final class HighContrastCheckbox implements Checkbox {
    @Override
    public String render() {
        return "Checkbox[HighContrast]: bg=#000000, fg=#FFFFFF, "
             + "mark=#FFFF00, border=3px #FFFF00, focus=3px #00FFFF";
    }
}

// 6. NEW factory returning the matching pair of HighContrast products.
final class HighContrastFactory implements UiFactory {
    @Override
    public Button createButton() {
        return new HighContrastButton();
    }

    @Override
    public Checkbox createCheckbox() {
        return new HighContrastCheckbox();
    }
}

// 7. Client does not need to know the concrete component classes.
final class PreferencesScreen {
    private final Button saveButton;
    private final Checkbox notificationsCheckbox;

    PreferencesScreen(UiFactory factory) {
        this.saveButton = factory.createButton();
        this.notificationsCheckbox = factory.createCheckbox();
    }

    String render() {
        return saveButton.render() + System.lineSeparator()
             + notificationsCheckbox.render();
    }
}

// 8. Composition root: choose the factory once, at the application boundary.
public final class AbstractFactoryHighContrastDemo {
    private static UiFactory factoryFor(String theme) {
        switch (theme.trim().toLowerCase(Locale.ROOT)) {
            case "light":
                return new LightFactory();
            case "dark":
                return new DarkFactory();
            case "high-contrast":
                return new HighContrastFactory();
            default:
                throw new IllegalArgumentException("Unknown theme: " + theme);
        }
    }

    public static void main(String[] args) {
        String theme = args.length == 0 ? "high-contrast" : args[0];
        UiFactory factory = factoryFor(theme);
        PreferencesScreen screen = new PreferencesScreen(factory);
        System.out.println(screen.render());
    }
}
```

### Run and Observe

In the directory containing the Java file:

```bash
javac -encoding UTF-8 AbstractFactoryHighContrastDemo.java
java AbstractFactoryHighContrastDemo high-contrast
```

Expected output:

```text
Button[HighContrast]: bg=#000000, fg=#FFFFFF, border=3px #FFFF00, focus=3px #00FFFF
Checkbox[HighContrast]: bg=#000000, fg=#FFFFFF, mark=#FFFF00, border=3px #FFFF00, focus=3px #00FFFF
```

Replace the argument with `light` or `dark` to see the same `PreferencesScreen` use different families. An unsupported argument, such as `blue`, throws `IllegalArgumentException` instead of silently mixing UI styles. If no argument is passed, the example defaults to `high-contrast` so the new feature can be observed conveniently.

## 4. What Actually Changed?

If the project previously had `Button`, `Checkbox`, `UiFactory`, `LightFactory`, `DarkFactory`, and `PreferencesScreen`, the process of adding the `HighContrast` family consists of:

1. **Identify all abstract products:** here, `Button` and `Checkbox`. A new family must provide an implementation for every product type in the factory contract.
2. **Create concrete products:** write `HighContrastButton implements Button` and `HighContrastCheckbox implements Checkbox`, ensuring they share the same high-contrast rules.
3. **Create a concrete factory:** write `HighContrastFactory implements UiFactory` and implement **both** `createButton()` and `createCheckbox()`.
4. **Register the selection at the startup point:** add the `high-contrast` branch in `factoryFor()` (or register it in the configuration/DI container of a real application).
5. **Verify the product pair and rendering:** run with all three themes, confirming that families are not mixed and the two existing families are not broken.

Key point: `PreferencesScreen` **does not contain** `if (theme.equals("high-contrast"))` or calls to `new HighContrastButton()`. This class only receives a `UiFactory`. As a result, adding a **new family** typically does not require modifying existing clients. The application's factory-selection point still needs to know how to map the `high-contrast` configuration to `HighContrastFactory`.

In production code, each class can reside in its own file and be organized into packages. Placing them all in one file here is solely to make the example easy to run in full without creating multiple helper files.

## 5. Why Must the Entire Family Be Added?

Suppose you only create `HighContrastButton` and reuse `DarkCheckbox` inside `HighContrastFactory`:

```java
// Counter-example: factory claims to be HighContrast but mixes in a Dark product.
final class MixedHighContrastFactory implements UiFactory {
    public Button createButton() { return new HighContrastButton(); }
    public Checkbox createCheckbox() { return new DarkCheckbox(); } // Violates family intent
}
```

This code **still compiles** because `DarkCheckbox` satisfies the `Checkbox` interface, yet it violates experience consistency: the checkbox no longer follows high-contrast border and checkmark conventions. Abstract Factory centralizes family selection in one place; Java's type system itself **does not automatically prove** that the returned products belong to the same family semantically.

Therefore, the contract must be verified at two levels:

| Verification level | Question | How to verify |
| --- | --- | --- |
| Data types | Does the factory return valid `Button` and `Checkbox` instances? | The compiler checks `implements UiFactory`. |
| Family convention | Does the `HighContrast` factory actually create both HighContrast products? | Unit tests, concrete class checks, or output properties. |
| User experience | Are text, checkmarks, borders, and focus clearly distinguishable? | Inspect on a real UI; test keyboard navigation, states, and contrast. |
| Backward compatibility | Do the `Light` and `Dark` families still work as before? | Re-run scenarios for both existing families. |

The example uses white text `#FFFFFF` on a black background `#000000` (a theoretical 21:1 contrast ratio for those two colors), thick yellow borders, and a cyan focus indicator to express the intent of `HighContrast`. A real UI must also verify hover/disabled/checked states, keyboard navigation, accessible component names, legibility under OS settings, and how assistive technologies read content. **You cannot conclude that an entire UI meets accessibility standards solely from the descriptive strings in this example.**

## 6. Easy vs. Costly Extension Dimensions

Abstract Factory fits well when **multiple product types must go together** and the application frequently adds complete families.

- **Adding a family** (`HighContrast`): add one concrete factory class and one product class for each existing abstract product; `UiFactory`, `Button`, `Checkbox`, and clients usually remain unchanged.
- **Adding a product type** (for example `Dialog`): you must add `createDialog()` to `UiFactory`, create the `Dialog` interface, and implement `LightDialog`, `DarkDialog`, and `HighContrastDialog`; then update **every** concrete factory. This is a column-wise change in the matrix and has a broader impact.

With **m** families and **n** product types, a class-per-cell implementation like this example typically has about **m × n concrete product classes**, plus the factories. The growing number of classes is the trade-off for being able to swap an entire family consistently.

If an application only swaps a few color values without needing synchronized groups of objects, a `Theme`/`ColorPalette` or a set of design tokens can be simpler. Abstract Factory shows its clearest value when products differ by family in implementation, behavior, or instantiation rules.

## 7. Common Mistakes When Integrating HighContrast

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Creating new products but forgetting `HighContrastFactory` | The application has no way to instantiate the whole family | Add a factory implementing all of `UiFactory`. |
| Instantiating `HighContrastButton` directly in `PreferencesScreen` | Client depends on concrete classes, hard to switch families | Create products only through the injected factory. |
| Factory returns `HighContrastButton` and `DarkCheckbox` | Components render with mismatched conventions | Test consistency at the factory level. |
| Choosing the theme individually per widget | The same screen can end up mixing multiple families | Select one factory at the composition root. |
| Adding a new family without updating factory selection config | Users cannot activate the new mode | Register `high-contrast` where themes are mapped. |
| Changing only text color while ignoring focus/selected/disabled states | Hard to operate despite high text contrast | Verify all states on a real running UI. |

## 8. Self-Check Exercises

1. If `UiFactory` adds `createSlider()`, which classes must you modify to preserve the contract? **Hint:** this adds a *product type*, so every concrete factory must be updated.
2. Why can `HighContrastFactory` return `DarkCheckbox` and still be accepted by the compiler? **Hint:** the return type satisfies `Checkbox`, whereas belonging to the same family is a semantic constraint.
3. When a user selects `high-contrast`, should the branching logic live in `PreferencesScreen`, inside each widget, or at the application startup point? **Answer:** at the startup point (for example `factoryFor()`), which then passes a single `UiFactory` to the client.
4. Try creating `HighContrastDialog` when adding the `Dialog` product type. Which factories do you need to update? **Answer:** `LightFactory`, `DarkFactory`, `HighContrastFactory`, and the `UiFactory` interface.

## Conclusion

In the problem of **Adding Product Families**, the requirement to "add HighContrast" translates into a clear operation: **adding a row to the product matrix**. You create `HighContrastButton`, `HighContrastCheckbox`, and `HighContrastFactory`, then let the application select the new factory at startup. `PreferencesScreen` continues working with `Button`, `Checkbox`, and `UiFactory` just as before. This is the core benefit of Abstract Factory when you need to create products belonging to the **same compatible family** and swap the entire family without modifying client logic.
