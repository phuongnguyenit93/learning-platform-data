# Naming Creation Methods to Clearly Express Product and Usage Intent

**Chapter:** Interface Design  
**Topic:** `SOFTWARE_DESIGN_DESIGN_PATTERN_CREATIONAL_ABSTRACT_FACTORY` — Learning Abstract Factory in Design Patterns.

## Learning Objectives

After this lesson, you will be able to:

- Name product creation methods in **Abstract Factory** so readers recognize the **product type** and, when needed, its **usage role**.
- Distinguish names based on *abstract contracts* from names tied to specific implementation families such as `Light` or `Dark`.
- Recognize the harm of vague names (`create()`, `makeItem()`), overly business-specific names (`createSaveButton()` when the factory only manages styling), or names that mislead about object lifecycles.
- Write and use Java factory interfaces with consistent, extensible, and readable method names at call sites.
- Decide when `createButton()` is clear enough and when `createPrimaryActionButton()` or a role parameter is warranted.

## 1. Why Creation Method Names Matter

In **Abstract Factory**, an interface describes a set of methods for creating **related product types**. Concrete factories create variants corresponding to each **product family**. For example, a Java application supports two UI component families, `Light` and `Dark`:

| Product type / role | Light family | Dark family |
| --- | --- | --- |
| Primary action button (`Button`) | `LightPrimaryActionButton` | `DarkPrimaryActionButton` |
| Option checkbox (`Checkbox`) | `LightOptionCheckbox` | `DarkOptionCheckbox` |

The chosen factory must supply a **complete suite of compatible products**. A screen built with `DarkUiFactory` should receive Dark products, while the screen code depends only on `UiFactory`, `Button`, and `Checkbox`.

If the interface only has methods like:

```java
interface PoorlyNamedFactory {
    Button create();
    Checkbox createOther();
}
```

then the call site `factory.createOther()` does not tell the reader what is being created or what it is for. To understand it, they must jump to the return type declaration or trace the implementation. When the system adds a third product, names like `createThird()` become even harder to maintain.

Good names provide enough information **right at the call site**:

```java
Button saveButton = factory.createPrimaryActionButton();
Checkbox notifications = factory.createOptionCheckbox();
```

The reader clearly sees that the first product is a **button** with the **primary action** role, and the second product is a **checkbox** used to toggle an option. The names do not mention Light/Dark because the concrete family has already been decided by the factory instance.

## 2. Two Layers of Information in a Method Name

An easy naming pattern to apply is:

```text
create + [meaningful role/variant] + [product type]
```

Where:

1. **Creation verb:** `create` indicates an operation that supplies a product; apply it consistently across methods in the same factory.
2. **Product type:** `Button`, `Checkbox`, `Dialog`, etc., indicates **what kind of object is returned**.
3. **Meaningful role or variant** (when needed): `PrimaryAction`, `Option`, `Confirmation`, etc., indicates **which role in the factory contract** the created product serves.

Examples:

| Method name | Product | Meaning conveyed to the reader |
| --- | --- | --- |
| `createButton()` | `Button` | Creates a button; suitable when the factory provides only one kind of button. |
| `createCheckbox()` | `Checkbox` | Creates a checkbox; suitable when no role distinction is needed yet. |
| `createPrimaryActionButton()` | `Button` | Creates a button intended for the screen's primary action. |
| `createSecondaryActionButton()` | `Button` | Creates a button for a secondary action, if that is a distinct variant in the design. |
| `createOptionCheckbox()` | `Checkbox` | Creates a checkbox used for an on/off option. |
| `createConfirmationDialog()` | `Dialog` | Creates a dialog for confirmation actions, if the factory provides this product type. |

**Not every method has to have all three parts.** If `UiFactory` has only one kind of button and no separate variants, `createButton()` is both concise and clear. Add a role only when it is **stably defined in the contract** and helps distinguish among created products.

A quick test: if removing the modifier could cause callers to pick the wrong product or miss an important distinction, the modifier adds value. Conversely, if the modifier merely repeats what is already obvious from context, omit it.

## 3. Name After the Abstraction, Not After Implementation Families

Suppose `UiFactory` must support Light and Dark. The following design forces the client to know concrete families:

```java
// Anti-example: method names embed implementation families.
interface UiFactory {
    Button createLightButton();
    Button createDarkButton();
    Checkbox createLightCheckbox();
    Checkbox createDarkCheckbox();
}
```

This design defeats the purpose of **selecting one factory to swap an entire product family**: the interface itself exposes Light/Dark selection per product. It also forces modifying the interface and every implementing factory whenever a third family is added.

A better approach:

```java
interface UiFactory {
    Button createPrimaryActionButton();
    Checkbox createOptionCheckbox();
}

// Concrete Light and Dark factories both implement UiFactory,
// while deciding which product classes belong to their own family.
```

The differences:

- **Same method names across all families:** `createPrimaryActionButton()` has the same meaning whether the current factory is Light or Dark.
- **Concrete factory chooses the version:** `LightUiFactory` returns `LightPrimaryActionButton`, while `DarkUiFactory` returns `DarkPrimaryActionButton`.
- **Client never mentions family names:** switching from Light to Dark only requires swapping the injected factory.

Implementation class names can still include Light/Dark so maintainers recognize them. This restriction applies to the **abstract factory contract** that clients depend on.

## 4. Do Not Turn a UI Factory into a Container for One Screen's Business Logic

Suppose the settings screen has a **Save** button and the profile screen has an **Update** button. Both are primary actions with the same styling. Creating:

```java
// Too specific for a shared UI factory:
Button createSavePreferencesButton();
Button createUpdateProfileButton();
Button createSubmitRegistrationButton();
```

risks bloating the interface every time a new feature is added. The factory owns **UI component styling and structure**, whereas “save preferences,” “update profile,” or “submit registration” are **business purposes of the caller**.

A method with a more stable role:

```java
interface UiFactory {
    Button createPrimaryActionButton();
    Checkbox createOptionCheckbox();
}

// The "Save" label and save behavior live in the client;
// the factory only decides that the product needs primary styling.
```

This **does not mean every business-oriented name is wrong**. If you are designing a factory specialized in creating *invoice document components*, names like `createInvoiceHeader()` and `createInvoiceLineItem()` can be completely appropriate because those are the very products of the factory's contract. The factory's scope of responsibility determines which “usage intent” belongs in the name.

## 5. Complete Java Example: Names Expressing Product and Role

The following example simulates a settings screen containing a primary action button and an option checkbox. Products use `render()` to return descriptive strings rather than drawing a real UI. The goal is to observe **method names, dependencies, and product family consistency**.

Save the code into **`FactoryMethodNamingDemo.java`**, runnable with Java 8 or higher.

```java
import java.util.Locale;
import java.util.Objects;

// 1. Abstract products: describe the behavior of each product type.
interface Button {
    String render(String label);
}

interface Checkbox {
    String render(String label, boolean checked);
}

// 2. Abstract Factory: methods clearly state product and role.
interface UiFactory {
    Button createPrimaryActionButton();
    Checkbox createOptionCheckbox();
}

// 3. Light family.
final class LightPrimaryActionButton implements Button {
    @Override
    public String render(String label) {
        return "[Light] Primary Button: " + label + " (nền sáng, chữ tối)";
    }
}

final class LightOptionCheckbox implements Checkbox {
    @Override
    public String render(String label, boolean checked) {
        return "[Light] Option Checkbox: " + label
                + " " + (checked ? "[x]" : "[ ]") + " (nền sáng)";
    }
}

final class LightUiFactory implements UiFactory {
    @Override
    public Button createPrimaryActionButton() {
        return new LightPrimaryActionButton();
    }

    @Override
    public Checkbox createOptionCheckbox() {
        return new LightOptionCheckbox();
    }
}

// 4. Dark family.
final class DarkPrimaryActionButton implements Button {
    @Override
    public String render(String label) {
        return "[Dark] Primary Button: " + label + " (nền tối, chữ sáng)";
    }
}

final class DarkOptionCheckbox implements Checkbox {
    @Override
    public String render(String label, boolean checked) {
        return "[Dark] Option Checkbox: " + label
                + " " + (checked ? "[x]" : "[ ]") + " (nền tối)";
    }
}

final class DarkUiFactory implements UiFactory {
    @Override
    public Button createPrimaryActionButton() {
        return new DarkPrimaryActionButton();
    }

    @Override
    public Checkbox createOptionCheckbox() {
        return new DarkOptionCheckbox();
    }
}

// 5. Client: unaware of Light*/Dark* class names.
final class PreferencesScreen {
    private final Button saveButton;
    private final Checkbox notificationsCheckbox;

    PreferencesScreen(UiFactory factory) {
        Objects.requireNonNull(factory, "factory");
        this.saveButton = factory.createPrimaryActionButton();
        this.notificationsCheckbox = factory.createOptionCheckbox();
    }

    String render() {
        return notificationsCheckbox.render("Nhận thông báo", true)
                + System.lineSeparator()
                + saveButton.render("Lưu");
    }
}

// 6. Composition root: selects one factory for the whole screen.
public final class FactoryMethodNamingDemo {
    private static UiFactory selectFactory(String theme) {
        String normalized = Objects.requireNonNull(theme, "theme")
                .trim().toLowerCase(Locale.ROOT);

        switch (normalized) {
            case "light":
                return new LightUiFactory();
            case "dark":
                return new DarkUiFactory();
            default:
                throw new IllegalArgumentException(
                        "Theme không được hỗ trợ: " + theme);
        }
    }

    public static void main(String[] args) {
        String theme = args.length == 0 ? "light" : args[0];
        UiFactory factory = selectFactory(theme);
        PreferencesScreen screen = new PreferencesScreen(factory);
        System.out.println(screen.render());
    }
}
```

### Compile and Observe

```bash
javac -encoding UTF-8 FactoryMethodNamingDemo.java
java FactoryMethodNamingDemo light
java FactoryMethodNamingDemo dark
```

Output when passing `light`:

```text
[Light] Option Checkbox: Nhận thông báo [x] (nền sáng)
[Light] Primary Button: Lưu (nền sáng, chữ tối)
```

Output when passing `dark`:

```text
[Dark] Option Checkbox: Nhận thông báo [x] (nền tối)
[Dark] Primary Button: Lưu (nền tối, chữ sáng)
```

Without arguments, the example selects Light. Passing `blue` triggers an `IllegalArgumentException` at the factory selection point.

**At the call site**, `factory.createPrimaryActionButton()` states both the product type (`Button`) and role (`PrimaryAction`); `factory.createOptionCheckbox()` states that it is a checkbox for an option. No Light/Dark family name appears in the methods. Meanwhile, the `"Lưu"` and `"Nhận thông báo"` labels are passed by the client via `render()` because they belong to the settings screen's specific content.

## 6. Diagram: Stable Interface Across Multiple Families

```mermaid
classDiagram
    direction LR
    class UiFactory {
        <<interface>>
        +createPrimaryActionButton() Button
        +createOptionCheckbox() Checkbox
    }
    class Button {
        <<interface>>
        +render(label) String
    }
    class Checkbox {
        <<interface>>
        +render(label,checked) String
    }
    class LightUiFactory
    class DarkUiFactory
    class PreferencesScreen

    UiFactory <|.. LightUiFactory
    UiFactory <|.. DarkUiFactory
    PreferencesScreen --> UiFactory : receives via constructor
    UiFactory ..> Button : creates
    UiFactory ..> Checkbox : creates
```

All factories implement **the exact same method names**. The client only needs to know the `UiFactory` contract. Each family's product implementation classes are details behind the factory.

## 7. When to Use Separate Methods vs. a Parameter?

Suppose a UI library has **two** distinct button roles: primary and secondary. There are two reasonable design approaches.

**Option A — Methods named after roles:**

```java
interface UiFactory {
    Button createPrimaryActionButton();
    Button createSecondaryActionButton();
    Checkbox createOptionCheckbox();
}
```

Advantages: easy to discover via autocomplete, no parameter required, every role is explicit on the interface. Works well when the number of roles is **small, stable, and differs in how they are constructed**. Drawback: with many variants, the method count grows quickly; adding a new method requires updating all concrete factories.

**Option B — Passing a strongly typed role:**

```java
enum ButtonRole {
    PRIMARY_ACTION,
    SECONDARY_ACTION
}

interface UiFactory {
    Button createButton(ButtonRole role);
    Checkbox createOptionCheckbox();
}

// Call site:
// Button save = factory.createButton(ButtonRole.PRIMARY_ACTION);
```

Advantages: avoids inflating the method count when many roles share the same product type. In return, concrete factories must handle every `ButtonRole` value, and adding a role still requires updating the corresponding implementations. With enums, the compiler does not force a statement-form `switch` to handle every new constant; you must check branches or enforce an error convention so values are not silently skipped.

An API needing many options that **have no difference in product type or instantiation mechanism** can be simpler with a single `createButton()` method and a separate style/data configuration. Do not create multiple methods merely to reflect UI labels that vary from screen to screen.

## 8. Misleading Names and How to Fix Them

| Problematic name | Risk | Clearer alternative |
| --- | --- | --- |
| `create()` | Cannot tell which product is created at the call site. | `createButton()` |
| `createOther()` | Name depends on ordering or another product; breaks easily when extended. | `createOptionCheckbox()` |
| `makeThing()` | Fails to express product type, inconsistent verb usage. | `createConfirmationDialog()`, if that is the actual role. |
| `createLightButton()` in a shared interface | Leaks implementation family; clients might mix products. | `createPrimaryActionButton()`, letting each factory choose Light/Dark. |
| `createSaveButton()` in a general UI factory | Ties a styling API to one specific business action. | `createPrimaryActionButton()`, letting the client supply the save label and behavior. |
| `getPrimaryActionButton()` when it creates a new object each time | `get` may lead readers to expect retrieving an existing instance. | `createPrimaryActionButton()` if that fits the API creation convention; document lifecycle. |
| `createPrimary()` | Missing product type; is “primary” a button, dialog, or something else? | `createPrimaryActionButton()` |
| `createButton(boolean primary)` | `true`/`false` is not self-explanatory at the call site. | Two clearly named methods or `createButton(ButtonRole.PRIMARY_ACTION)`. |

### Must `create`, `get`, and `build` Have One Fixed Meaning?

No Java language rule forces these verbs to map to a single implementation mechanism. Typically, `create...` suggests **creating/providing a product**, `get...` suggests **retrieving an object or value**, and `build...` is often used for **assembling from configuration or a builder**. However, a factory method named `create...` is not guaranteed by Java to always return a brand-new instance. If objects are cached, pooled, have a special lifecycle, or are singletons, design the contract and documentation clearly so callers do not make false assumptions.

Within the same `UiFactory`, pick a consistent verb convention aligned with **API semantics**, rather than arbitrarily mixing `make...`, `get...`, and `new...`.

## 9. Checking Interface Design Quality Before Publishing

Before finalizing a creation method name, ask these questions in order:

1. **Is the product type clear?** Just by reading `factory.create...()`, can you tell whether it is a button, checkbox, or dialog?
2. **Is the role necessary?** If multiple variants share the same type, what part of the name distinguishes them? If there is only one variant, can the role part be omitted?
3. **Is the name stable across family changes?** When switching from Light to Dark or HighContrast, does the client still call the exact same method name?
4. **Does the name reflect the factory's responsibility?** Does `createSavePreferencesButton()` couple a UI factory to one specific screen?
5. **Are methods in the interface consistent?** Do they share the same verb convention and level of specificity without mixing business names and style names?
6. **Can every factory implement that meaning?** Does `createPrimaryActionButton()` in every family produce a button serving the primary role, even if visual styles differ?
7. **Will maintainers understand it at the call site?** Compare `factory.createOther()` against `factory.createOptionCheckbox()` to verify.

Note when renaming a widely used method: in Java, this is a **breaking API change** for clients and all classes implementing `UiFactory`. Refactoring requires updating call sites and implementations; for public libraries, a suitable backward-compatibility period may be needed rather than removing the old method immediately.

## 10. Practice Exercises

**Exercise 1 — Spot unclear names.** A factory creating a button, checkbox, and dialog declares:

```java
interface ScreenFactory {
    Button create();
    Checkbox create2();
    Dialog create3();
}
```

Propose new names. **Suggested answer:** `createButton()`, `createCheckbox()`, and `createDialog()` are clear enough when each type has only one variant. If distinct roles exist, add a description of the actual role.

**Exercise 2 — Avoid leaking product families.** Evaluate `createDarkCheckbox()` inside a `UiFactory` used for both Light and Dark. **Suggested answer:** inappropriate; the name depends on an implementation family. Use `createOptionCheckbox()` or `createCheckbox()` depending on the contract, letting `DarkUiFactory` choose the concrete class.

**Exercise 3 — Separate role from business action.** Should `createDeleteAccountButton()` be placed in a general styling factory? **Suggested answer:** usually no. If the factory only provides styles, use `createDestructiveActionButton()` when “destructive action” is an official design variant, or configure styling via a typed parameter. Account deletion logic belongs in the client.

**Exercise 4 — Extend the system.** Add a `HighContrast` family to the Java example above. **Hint:** implement `HighContrastPrimaryActionButton`, `HighContrastOptionCheckbox`, and `HighContrastUiFactory implements UiFactory`; register the new factory in `selectFactory()`. The method names `createPrimaryActionButton()` and `createOptionCheckbox()` **stay unchanged**.

**Exercise 5 — API trade-offs.** With six button roles, would you choose six `create...Button()` methods or `createButton(ButtonRole role)`? **Hint:** there is no single fixed answer. Weigh role stability, differences in construction, how often roles are added, and readability at call sites; avoid booleans or opaque strings like `createButton("2")`.

## Conclusion

When **designing interfaces** for Abstract Factory, creation method names should clearly state **which product type is being created** and **its usage role if that role carries contract meaning**. `createButton()` works well for a single button kind; `createPrimaryActionButton()` helps when distinguishing the primary action button. Method names on the interface must remain **stable across Light, Dark, and HighContrast families**, while choosing the concrete implementation belongs to the concrete factory. Naming methods according to the factory's true responsibility keeps call sites readable, reduces coupling to implementations, and preserves the whole-family substitution benefit that Abstract Factory aims for.
