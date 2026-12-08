# UI Component Kits Sharing a Theme or Platform

In the `SOFTWARE_DESIGN_DESIGN_PATTERN_CREATIONAL_ABSTRACT_FACTORY` module (*Learning about the Abstract Factory design pattern*), a very typical application scenario of **Abstract Factory** is building a consistent **UI component kit** per **theme** (for example, Light/Dark) or **platform** (for example, Windows/macOS, Android/iOS). This lesson focuses on how to design, integrate, and evaluate the pattern when a screen simultaneously requires multiple UI components sharing the same style.

## 1. Real-World Problem: Consistency Across an Entire UI Kit

Imagine an account management application with a Settings screen containing:

- `Button`: a "Save changes" button;
- `TextField`: a display name input field;
- `Dialog`: a confirmation dialog before saving.

The application supports **Light** and **Dark** themes. For each theme, all three components must share consistent background colors, contrast, border styles, and interaction state rendering rules. If the button has a Dark style while the input field and dialog follow Light, the screen becomes inconsistent, hard to maintain, and may cause readability issues.

| Component Type (product type) | Light Family (product family) | Dark Family (product family) |
| --- | --- | --- |
| Button | `LightButton` | `DarkButton` |
| Text field | `LightTextField` | `DarkTextField` |
| Dialog | `LightDialog` | `DarkDialog` |

According to this matrix, **each column is a compatible set of products**. The screen should receive *a single component creation source* and obtain all three product types from it; it should not choose concrete classes independently in multiple places.

**Abstract Factory** solves the part of **instantiating families of related objects**. It provides an interface for creating components; concrete factories decide which family's products are created.

## 2. Mapping the Problem to Abstract Factory Roles

| Role in the Pattern | In the Theme Example | Responsibility |
| --- | --- | --- |
| Abstract product | `Button`, `TextField`, `Dialog` | Defines common behavior for each component type |
| Concrete product | `LightButton`, `DarkButton`, … | Implements the component for a specific theme |
| Abstract factory | `UiFactory` | Declares `createButton()`, `createTextField()`, `createDialog()` |
| Concrete factory | `LightUiFactory`, `DarkUiFactory` | Creates the product set matching the theme |
| Client | `SettingsScreen` | Combines components to build the screen, using only interfaces |
| Composition root | `main()` or startup configuration | Selects the appropriate factory and passes it to the client |

The diagram shows that the client **depends on interfaces** and theme selection happens only at the application startup boundary:

```mermaid
classDiagram
    direction TB
    class UiFactory {
      <<interface>>
      +createButton() Button
      +createTextField() TextField
      +createDialog() Dialog
    }
    class LightUiFactory
    class DarkUiFactory
    class SettingsScreen
    class Button {
      <<interface>>
      +render(label) String
    }
    class TextField {
      <<interface>>
      +render(placeholder) String
    }
    class Dialog {
      <<interface>>
      +render(title) String
    }
    class LightButton
    class DarkButton
    class LightTextField
    class DarkTextField
    class LightDialog
    class DarkDialog
    UiFactory <|.. LightUiFactory
    UiFactory <|.. DarkUiFactory
    SettingsScreen --> UiFactory : uses
    LightUiFactory ..> LightButton : creates
    LightUiFactory ..> LightTextField : creates
    LightUiFactory ..> LightDialog : creates
    DarkUiFactory ..> DarkButton : creates
    DarkUiFactory ..> DarkTextField : creates
    DarkUiFactory ..> DarkDialog : creates
    Button <|.. LightButton
    Button <|.. DarkButton
    TextField <|.. LightTextField
    TextField <|.. DarkTextField
    Dialog <|.. LightDialog
    Dialog <|.. DarkDialog
```

Notable point: `SettingsScreen` contains no `isDark` checks to pick each button, text field, or dialog. When the factory changes, **the entire set of products** created from the factory changes with it.

## 3. Java Example: Creating Three Components of the Same Theme

The example below uses `render()` returning simulated strings so learners can see the theme of each product. This illustrates the **Abstract Factory structure**, not real UI rendering code. When applied with Swing, JavaFX, Android, or another framework, the concrete products can wrap the widgets and styles of that platform/framework.

Save as `UiThemeFactoryDemo.java`:

```java
public class UiThemeFactoryDemo {
    // 1. Abstract products: the client uses these contracts.
    interface Button {
        String render(String label);
    }

    interface TextField {
        String render(String placeholder);
    }

    interface Dialog {
        String render(String title);
    }

    // 2. Abstract factory: a single place to create the whole component kit.
    interface UiFactory {
        Button createButton();
        TextField createTextField();
        Dialog createDialog();
    }

    // 3. Concrete products of the Light family.
    static class LightButton implements Button {
        public String render(String label) {
            return "Button[light]: " + label;
        }
    }

    static class LightTextField implements TextField {
        public String render(String placeholder) {
            return "TextField[light]: " + placeholder;
        }
    }

    static class LightDialog implements Dialog {
        public String render(String title) {
            return "Dialog[light]: " + title;
        }
    }

    // 4. Concrete products of the Dark family.
    static class DarkButton implements Button {
        public String render(String label) {
            return "Button[dark]: " + label;
        }
    }

    static class DarkTextField implements TextField {
        public String render(String placeholder) {
            return "TextField[dark]: " + placeholder;
        }
    }

    static class DarkDialog implements Dialog {
        public String render(String title) {
            return "Dialog[dark]: " + title;
        }
    }

    // 5. Concrete factories responsible for selecting the right family.
    static class LightUiFactory implements UiFactory {
        public Button createButton() {
            return new LightButton();
        }

        public TextField createTextField() {
            return new LightTextField();
        }

        public Dialog createDialog() {
            return new LightDialog();
        }
    }

    static class DarkUiFactory implements UiFactory {
        public Button createButton() {
            return new DarkButton();
        }

        public TextField createTextField() {
            return new DarkTextField();
        }

        public Dialog createDialog() {
            return new DarkDialog();
        }
    }

    // 6. Client does not need to know Light*/Dark* class names.
    static class SettingsScreen {
        private final UiFactory factory;

        SettingsScreen(UiFactory factory) {
            this.factory = factory;
        }

        void show() {
            Button saveButton = factory.createButton();
            TextField nameField = factory.createTextField();
            Dialog confirmDialog = factory.createDialog();

            System.out.println(saveButton.render("Save changes"));
            System.out.println(nameField.render("Enter display name"));
            System.out.println(confirmDialog.render("Confirm save?"));
        }
    }

    // 7. Single configuration point selecting the theme for the screen.
    public static void main(String[] args) {
        boolean darkMode = args.length > 0
                && args[0].equalsIgnoreCase("dark");
        UiFactory factory = darkMode
                ? new DarkUiFactory()
                : new LightUiFactory();

        new SettingsScreen(factory).show();
    }
}
```

Compile and run in the directory containing the file:

```bash
javac UiThemeFactoryDemo.java
java UiThemeFactoryDemo
java UiThemeFactoryDemo dark
```

Output when run without arguments:

```text
Button[light]: Save changes
TextField[light]: Enter display name
Dialog[light]: Confirm save?
```

When run with the `dark` argument:

```text
Button[dark]: Save changes
TextField[dark]: Enter display name
Dialog[dark]: Confirm save?
```

Both runs invoke the exact three methods `createButton()`, `createTextField()`, and `createDialog()` from the client. The only difference is **the factory passed in**. This demonstrates the benefit of *dependency inversion*: the screen depends on contracts, while deciding the concrete variant stays in the configuration layer.

## 4. Similar Scenario: A Component Kit by Platform

Suppose desktop software has the same "Save profile" flow on Windows and macOS. Each platform has its own conventions for buttons, dialogs, and text fields. We can replace the Light/Dark families with **Windows/macOS**:

| Abstract product | Windows | macOS |
| --- | --- | --- |
| `Button` | `WindowsButton` | `MacButton` |
| `TextField` | `WindowsTextField` | `MacTextField` |
| `Dialog` | `WindowsDialog` | `MacDialog` |
| Abstract factory | `WindowsUiFactory` | `MacUiFactory` |

Example of selection at startup:

```java
// Sketch assuming the corresponding concrete factories exist.
UiFactory factory = isMacOs
        ? new MacUiFactory()
        : new WindowsUiFactory();
SettingsScreen screen = new SettingsScreen(factory);
screen.show();
```

The snippet above is a **sketch**, not part of the complete Java file in Section 3: `MacUiFactory` and `WindowsUiFactory` would need to be implemented when building a platform example. An Android/iOS application can organize factories similarly when it needs to select **an entire set of native widgets** by operating system.

What matters is that each concrete factory returns products **suited to the same platform**. The Abstract Factory pattern does not automatically create native widgets, apply accessibility, or guarantee platform guideline compliance: concrete products and GUI libraries still have to do that work.

### What if both theme *and* platform must be supported simultaneously?

These two properties are **two independent dimensions**. For example, each platform has both Light and Dark:

| | Light | Dark |
| --- | --- | --- |
| Windows | Windows Light | Windows Dark |
| macOS | macOS Light | macOS Dark |

Combined families such as `WindowsLightUiFactory`, `WindowsDarkUiFactory`, `MacLightUiFactory`, and `MacDarkUiFactory` can be defined when **both component behavior and implementation style truly differ**. However, if only colors change, creating a new set of classes for every combination can cause **class explosion**. When dimensions vary independently, consider separating:

- **Platform-specific factory or adapter** to choose the right widgets/controls;
- **Theme tokens, style configuration, or strategy** to determine colors, spacing, and typography.

Choosing one or multiple factories should reflect the **actual variation boundaries** of the application. There is no requirement that every combination of theme and platform must become a separate concrete factory.

## 5. Benefits for the Product and Development Team

**Consistency at the point of creation.** A properly written `DarkUiFactory` supplies all components belonging to Dark; screens do not have to pick each class by theme themselves. This centralizes the rule of *which component goes with which*.

**Reduced dependencies on the screen side.** The client works with `Button`, `TextField`, `Dialog`. When switching implementation families, screen-building code does not necessarily have to change. As a result, creating screens and testing them with fake factories becomes simpler.

**Easy to add a new family when the set of product types is stable.** If later you need to add `HighContrastUiFactory` for a high-contrast UI kit, you create the required concrete products and new factory without modifying `UiFactory`. However, accessibility requirements still need to be verified in practice: the name "HighContrast" by itself does not guarantee the UI meets any standard.

**The trade-off is adding a new *type* of component.** If `UiFactory` gains `createSlider()`, every concrete factory implementing this interface will have to provide the new method. Abstract Factory is therefore a better fit when **the set of component types is relatively stable**, while **families** may expand.

## 6. When to Use It and When to Choose a Simpler Approach?

| Context | Approach | Reason |
| --- | --- | --- |
| App has multiple widget types that switch together for Light/Dark or Windows/macOS | Consider Abstract Factory | Needs to create a *family of related objects* and keep the client independent of variants |
| Frequently adding a new style/brand kit while widget types are stable | Abstract Factory can fit well | Add a concrete factory and concrete products for the new family |
| Only changing color palettes and sizes without changing how widgets are created | Prefer existing theme providers/design tokens | A shared set of widgets can be used; separate factories per style are redundant |
| Only a single button needs behavioral variation | Consider Strategy or direct configuration | There is no *multi-product family* that must be created together |
| System constantly adds new widget types and rarely adds themes | Re-evaluate the cost of Abstract Factory | Every new type forces changes across all factories |
| UI framework already supports dynamic theming and cross-platform widgets out of the box | Leverage framework mechanisms first | Building a custom factory layer may duplicate built-in capabilities |

Abstract Factory **does not mean** you are forced to have one Java class per visible button on screen. In real applications, a concrete factory can instantiate GUI library widgets and apply shared configuration, or return adapters; what defines the pattern is **an interface creating multiple related products** and **the ability to swap an entire family**.

## 7. Practical Risks During Integration

### 7.1. Mixing products from multiple families

The following snippet works against the consistency goal:

```java
UiFactory factory = new DarkUiFactory();
Button button = factory.createButton();
TextField field = new LightTextField(); // Mixing Light into a Dark screen
```

It may still **compile** because both satisfy the interface, yet it violates the design convention. Creation of same-family components should be centralized through one factory, and this rule should be tested.

### 7.2. Switching themes at runtime

Changing the `factory` variable from Light to Dark **does not automatically transform already-created Light objects**. With the organization in Section 3, the application needs to **recreate the components that need to change**, while restoring user state (text being typed, focused field, scroll position, ...), or build a dynamic theming mechanism inside the widgets.

If users switch themes continuously, design tokens or a theme provider mechanism may fit better than rebuilding the entire UI tree. When the theme is chosen only at startup, a factory is usually simpler.

### 7.3. Pushing all business logic into the factory

A factory should answer **which component type of which family to create**. It should not take responsibility for validating emails, calling data-saving APIs, or deciding access permissions. Those belong to application logic. Concrete products handle widget behavior; the client or controller coordinates screen flow.

### 7.4. Treating theme names as proof of quality

Two products both carrying the `Dark` suffix can still have incompatible colors and contrast. A clear **design contract** should be defined: background/text colors, minimum sizes, hover/focus/disabled states, error display, keyboard support, and accessibility. The factory helps **assemble** already-designed products, while their actual compatibility must be ensured through implementation and testing.

## 8. Process for Applying to a Project

1. **List component types that must always go together**, such as `Button`, `TextField`, `Dialog`; identify the shared behavior truly needed by the client.
2. **Identify the primary variation axis:** Light/Dark, Windows/macOS, or a specific brand kit. Separate independent attributes like colors if possible.
3. **Design the abstract products and abstract factory**. Avoid putting methods specific to only one theme into the shared contract.
4. **Implement each family completely** and verify that the factory returns the right components belonging to that family.
5. **Inject the factory into the client** at application startup or via dependency injection; restrict direct concrete product instantiation to appropriate places.
6. **Test key combinations**: every component in each family, consistent behavior, focus/disabled/error states, and theme switching if supported.

A simple check for the Java example is passing `LightUiFactory` and `DarkUiFactory` in turn to `SettingsScreen`, then verifying **all three** output lines share the same theme label. Try adding a third theme to observe whether `SettingsScreen` and `UiFactory` need any modification.

## 9. Reinforcement Exercises

**Exercise A — Add High Contrast.** Write `HighContrastButton`, `HighContrastTextField`, `HighContrastDialog`, and `HighContrastUiFactory`. Add a `contrast` command-line option. Record where changes occur and explain why `SettingsScreen` can stay unchanged.

**Exercise B — Handle state.** Add a field holding the name currently being entered to `SettingsScreen`. Simulate a user switching from Light to Dark after typing a name. Propose how to switch themes without losing entered data; point out what Abstract Factory does **not** solve on its own.

**Exercise C — Architectural decision.** An application supports Windows/macOS, each platform has Light/Dark, and there are 20 widget types. If requirements differ only in colors, compare two options: (1) four concrete factories for the combinations; (2) platform-based factories combined with theme tokens. State the extension and testing costs of each option.

**Self-check:** In a multi-screen application, how do you ensure all buttons, text fields, and dialogs are created under the same theme? Why does adding a new theme usually impact the factory interface less than adding a new widget **type**?

## Conclusion

Abstract Factory fits the problem of **UI component kits sharing a theme or platform** when a screen must create **multiple compatible product types** and swap between **families** without modifying client logic. The key is choosing the right variation axis, centralizing product creation rules in concrete factories, and considering existing theme/native UI mechanisms to avoid unnecessary class proliferation.
