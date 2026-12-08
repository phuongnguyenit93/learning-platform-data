# Organizing the Composition Root as the Single Place to Wire Implementations

**Chapter:** Creation Flow  
**Topic:** `SOFTWARE_DESIGN_DESIGN_PATTERN_CREATIONAL_ABSTRACT_FACTORY` — Learning about the Abstract Factory design pattern.

## Learning Objectives

After this lesson, you will be able to:

- Explain what a **composition root** is and where it sits in the application startup flow.
- Distinguish the responsibility of the **composition root** from the responsibility of **Abstract Factory**.
- Organize selecting one product family (`Light` or `Dark`) and wiring Java objects in a single centralized location.
- Pass dependencies through constructors so that business/UI classes do not directly instantiate concrete implementation classes.
- Recognize the limitations of manual wiring, especially when changing configuration or adding dependencies.

## 1. Problem: Scattered Initialization Code

Suppose a Java application has a settings screen containing a `Button` and a `Checkbox`. The program supports two UI families: `Light` and `Dark`. Each family must provide a consistent pair of products.

An uncentralized design lets each screen read configuration and choose which classes to instantiate on its own:

```java
// Anti-example: each screen decides concrete implementation classes itself.
class SettingsScreen {
    SettingsScreen(String theme) {
        if (theme.equals("dark")) {
            // The screen class is tightly coupled to concrete classes.
            button = new DarkButton();
            checkbox = new DarkCheckbox();
        } else {
            button = new LightButton();
            checkbox = new LightCheckbox();
        }
    }
    // ...
}
```

If `ProfileScreen`, `DashboardScreen`, and related services are added, the same `dark/light` selection snippet easily spreads to many places. When adding a `HighContrast` family, developers must find and update many conditional branches; some screens may forget to update or may instantiate products from two different families.

**Solution idea:** only the application startup point decides **which implementations** to use and how to **connect the objects together**. Screens receive the dependencies they need through their constructors. In the example, the part that centralizes this is `CompositionRoot`.

## 2. What Does the Composition Root Actually Do?

The **composition root** is the location near the application entry point where the program builds the object graph: choosing implementations, creating objects, wiring dependencies, and handing control over to the application. In a standalone Java program, it is typically invoked from `main()`. In a framework-based application, it may be expressed through dependency injection configuration or an application startup module.

For example, a very small object graph:

```text
CompositionRoot
  ├── select UiFactory: LightUiFactory or DarkUiFactory
  ├── ask UiFactory to create Button and Checkbox of the same family
  ├── new SettingsScreen(button, checkbox)
  └── new Application(settingsScreen)
          └── Application.run()
```

In this design, `SettingsScreen` knows only two **interfaces**: `Button` and `Checkbox`. It does not know which theme the user selected, does not call `new DarkButton()`, and does not choose a factory either.

Important distinctions to keep in mind:

| Component | Responsibility | What does it know? |
| --- | --- | --- |
| `CompositionRoot` | Select the family, create/obtain dependencies, and wire the object graph | Concrete factory classes and startup configuration |
| `UiFactory` (abstract factory) | Describe how to create **a set of related products** | `Button` and `Checkbox` interfaces |
| `LightUiFactory`, `DarkUiFactory` | Create concrete products belonging to **the same family** | `LightButton`/`LightCheckbox` or `DarkButton`/`DarkCheckbox` |
| `SettingsScreen` (client) | Perform screen display logic | Only the behaviors exposed by `Button` and `Checkbox` |
| `Application` | Orchestrate the application's execution flow | The already-wired screen |

The composition root **does not replace** Abstract Factory. The factory still contains `new LightButton()` or `new DarkCheckbox()` statements because that is the job of **creating products within a family**. The rule "one single place to wire" means **the decision of choosing implementations and connecting dependencies lives at the application boundary**, not that every `new` statement across the entire system must be crammed into a single class.

## 3. Creation Flow Diagram

```mermaid
flowchart TD
    M[main: read theme config] --> R[CompositionRoot.build]
    R --> Q{Theme?}
    Q -->|light| L[LightUiFactory]
    Q -->|dark| D[DarkUiFactory]
    L --> F[UiFactory]
    D --> F
    F --> B[createButton: Button]
    F --> C[createCheckbox: Checkbox]
    B --> S[SettingsScreen]
    C --> S
    S --> A[Application]
    A --> E[run: start application]
```

The transition from **selecting implementations** to **working with abstractions** takes place inside `CompositionRoot`: after selecting the factory, the `button` and `checkbox` variables have interface types `Button` and `Checkbox`. The rest of the application does not need to know which family the products belong to.

## 4. Complete Java Example: Initialization in One Place

The following example uses `render()` to produce strings printed to the console. It demonstrates the **creation flow and dependency injection** without requiring a GUI library. All of the code can live in a single file **`CompositionRootDemo.java`** and run on Java 8 or later.

```java
import java.util.Locale;
import java.util.Objects;

// 1. Abstract products: the application works against interfaces.
interface Button {
    String render();
}

interface Checkbox {
    String render(boolean checked);
}

// 2. Abstract Factory specifies the product suite of one family.
interface UiFactory {
    Button createButton();
    Checkbox createCheckbox();
}

// 3. Concrete products belonging to the Light family.
final class LightButton implements Button {
    @Override
    public String render() {
        return "[Light] Save Button (light background)";
    }
}

final class LightCheckbox implements Checkbox {
    @Override
    public String render(boolean checked) {
        return "[Light] Receive notifications: " + (checked ? "[x]" : "[ ]");
    }
}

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

// 4. Concrete products belonging to the Dark family.
final class DarkButton implements Button {
    @Override
    public String render() {
        return "[Dark] Save Button (dark background)";
    }
}

final class DarkCheckbox implements Checkbox {
    @Override
    public String render(boolean checked) {
        return "[Dark] Receive notifications: " + (checked ? "[x]" : "[ ]");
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

// 5. Client receives pre-created dependencies.
//    No "new DarkButton()" or "if (theme ...)" appears here.
final class SettingsScreen {
    private final Button saveButton;
    private final Checkbox notificationsCheckbox;

    SettingsScreen(Button saveButton, Checkbox notificationsCheckbox) {
        this.saveButton = Objects.requireNonNull(saveButton, "saveButton");
        this.notificationsCheckbox = Objects.requireNonNull(
            notificationsCheckbox, "notificationsCheckbox");
    }

    String render() {
        return notificationsCheckbox.render(true) + System.lineSeparator()
             + saveButton.render();
    }
}

// 6. Application only receives the already-assembled screen object.
final class Application {
    private final SettingsScreen settingsScreen;

    Application(SettingsScreen settingsScreen) {
        this.settingsScreen = Objects.requireNonNull(
            settingsScreen, "settingsScreen");
    }

    void run() {
        System.out.println(settingsScreen.render());
    }
}

// 7. Composition root: the single place that chooses implementations and wires the object graph.
final class CompositionRoot {
    private CompositionRoot() { }

    static Application build(String theme) {
        UiFactory uiFactory = selectUiFactory(theme);

        // One factory for the entire screen: avoids mixing product families.
        Button button = uiFactory.createButton();
        Checkbox checkbox = uiFactory.createCheckbox();

        SettingsScreen settingsScreen = new SettingsScreen(button, checkbox);
        return new Application(settingsScreen);
    }

    private static UiFactory selectUiFactory(String theme) {
        String normalizedTheme = Objects.requireNonNull(theme, "theme")
                .trim().toLowerCase(Locale.ROOT);

        switch (normalizedTheme) {
            case "light":
                return new LightUiFactory();
            case "dark":
                return new DarkUiFactory();
            default:
                throw new IllegalArgumentException("Unsupported theme: " + theme);
        }
    }
}

// 8. Entry point: reads the choice, calls composition root, runs the application.
public final class CompositionRootDemo {
    public static void main(String[] args) {
        String theme = args.length == 0 ? "light" : args[0];
        Application application = CompositionRoot.build(theme);
        application.run();
    }
}
```

### Running the Program

Save the code to `CompositionRootDemo.java`, open a terminal in the folder containing the file, and run:

```bash
javac -encoding UTF-8 CompositionRootDemo.java
java CompositionRootDemo light
java CompositionRootDemo dark
```

Output with `light`:

```text
[Light] Receive notifications: [x]
[Light] Save Button (light background)
```

Output with `dark`:

```text
[Dark] Receive notifications: [x]
[Dark] Save Button (dark background)
```

Passing no arguments selects `light`. Passing an unsupported value, such as `blue`, halts initialization with `IllegalArgumentException`, thereby avoiding creating the application in an undefined configuration state.

### Tracing the Flow When Running with `dark`

1. `main()` reads `args[0]` and calls `CompositionRoot.build("dark")`.
2. `selectUiFactory()` selects `new DarkUiFactory()` at the **composition root**.
3. `DarkUiFactory` creates `DarkButton` and `DarkCheckbox`; both are assigned to variables of interface types `Button`/`Checkbox`.
4. The composition root passes both dependencies into `new SettingsScreen(button, checkbox)`.
5. The composition root creates `new Application(settingsScreen)` and returns it to `main()`.
6. `main()` calls `application.run()`; the screen only calls `render()` on the interfaces it received.

The `SettingsScreen` class contains no conditionals depending on `dark` or `light`. Changing the configuration value at the input is enough to wire an object graph belonging to a different UI family.

## 5. Two Kinds of Dependencies: Creating Products and Wiring the Application

In the example, there are **two levels of object creation** that are easy to confuse:

**Level 1 — The factory creates products belonging to the same family.** `DarkUiFactory.createButton()` knows to `new DarkButton()`, and `DarkUiFactory.createCheckbox()` knows to `new DarkCheckbox()`. The factory encapsulates the creation rules for a related suite of products; if a product's internal construction changes, the client does not need to know.

**Level 2 — The composition root wires the parts of the application.** `CompositionRoot.build()` selects a `UiFactory`, retrieves products from it, passes them into `SettingsScreen`, and then passes the screen into `Application`. This is where the application decides which concrete object is supplied to which client and with what lifetime.

Separating these two levels gives each class a clear responsibility:

| When a change occurs | Part usually needing modification | Part usually left unchanged |
| --- | --- | --- |
| Change how `DarkButton` is created | `DarkUiFactory` or the `DarkButton` product | `SettingsScreen`, `Application` |
| Choose family based on new config | `CompositionRoot` and config-reading site | `SettingsScreen`, concrete products |
| Add a screen receiving `Button`, `Checkbox` | The new component and `CompositionRoot.build()` | `UiFactory` contract |
| Add a `HighContrast` family | New products, new factory, and factory-selection branch at root | Clients that only use interfaces |
| Add a `TextField` product type to all families | `UiFactory`, every concrete factory, every product family; root/client if needed for usage | Unrelated existing products |

The pattern helps isolate change, **but does not guarantee every change touches only a single file**. For example, adding a *product type* to the factory contract still requires updating existing concrete factories.

## 6. Why Does Constructor Injection Fit the Composition Root?

The following snippet is the core principle:

```java
SettingsScreen(Button saveButton, Checkbox notificationsCheckbox) {
    this.saveButton = Objects.requireNonNull(saveButton, "saveButton");
    this.notificationsCheckbox = Objects.requireNonNull(
        notificationsCheckbox, "notificationsCheckbox");
}
```

`SettingsScreen` **receives** its dependencies instead of **looking them up** or **creating** them. This provides:

- **Explicit dependencies in the constructor:** creating the screen requires supplying `Button` and `Checkbox`.
- **Testability:** tests can pass fake implementations that record `render()` calls without instantiating any real factory.
- **No scattered configuration branches:** the screen does not need to ask what the current theme is.
- **Lifetime control:** the composition root decides whether to reuse or recreate objects, instead of letting each class do so arbitrarily.

A quick example of faking a product in a test without modifying `SettingsScreen`:

```java
Button fakeButton = () -> "fake button";
Checkbox fakeCheckbox = checked -> "fake checkbox: " + checked;
SettingsScreen screen = new SettingsScreen(fakeButton, fakeCheckbox);

String output = screen.render();
// Can assert that output contains "fake button" and "fake checkbox: true".
```

Note: `Button` and `Checkbox` in this example are interfaces with a single abstract method, so lambdas can be used in Java 8. In a real project, tests can choose fakes/mocks matching the system's interface contracts.

## 7. What Does "One Composition Root for the Entire Application" Mean?

"A single place" means **an intentional assembly boundary**, not necessarily one giant method or a single Java file. In large applications, the composition root can be split into small configuration functions/modules, yet the decisions to choose implementations and wire classes remain centralized in the **startup/bootstrap region**, rather than letting clients pull objects from a hidden place or call `new` on implementations based on configuration.

Example of how to layer it as the application grows:

```text
main()
  └── CompositionRoot.build(config)
        ├── buildUiFactory(config.theme)
        ├── buildStorage(config.storage)
        ├── buildServices(storage)
        └── buildScreens(uiFactory, services)
              └── new Application(...)
```

The `build*` functions are internal details of the wiring area. They can be split across configuration classes/modules, while **screens and business services** still receive only prepared interfaces or data. In applications using a dependency injection container, the binding/registration declarations typically play this role, while the container assists in executing the object graph construction.

Another note: `CompositionRoot.build("dark")` builds an object graph for the `Dark` family at the time of invocation. **Changing the configuration value later does not automatically turn currently used objects into `Light`**. If the application needs to switch themes at runtime, a separate flow must be designed: recreate theme-dependent widgets/screens, update state according to the UI framework's mechanism, or use an abstraction capable of switching themes. Selecting a factory once should not be treated as an automatic UI-updating mechanism.

## 8. Common Mistakes

| Mistake | Why is it a problem? | How to fix |
| --- | --- | --- |
| Each screen calls `new LightButton()` or `new DarkButton()` | Concrete dependencies and configuration branches are scattered | Pass `Button`/`Checkbox` via constructor from the composition root |
| `SettingsScreen` reads an environment variable itself to pick the theme | UI logic becomes coupled to the configuration mechanism | Read configuration at the application boundary and select the factory at the root |
| Root directly calls `new DarkButton()` and `new LightCheckbox()` | Accidentally mixes products from different families, bypassing Abstract Factory's benefit | Select one `UiFactory` and obtain **all** products through that factory |
| Letting the client call `GlobalContainer.get(Button.class)` | Dependencies are hidden, making inspection and testing difficult | Declare dependencies in the constructor |
| Sharing a stateful `Checkbox` across unrelated screens | State can leak across screens | Choose an appropriate lifetime for each object at the root/factory |
| Silently falling back to a default factory when the theme is invalid | Configuration errors become hard to detect | Validate input, report a clear error, or define an intentional fallback rule |

## 9. Self-Check Questions

1. **Question:** Is `DarkUiFactory` allowed to use `new DarkButton()` if we say the composition root is the single place for wiring?  
   **Answer:** Yes. The factory is responsible for creating concrete products. The composition root is responsible for selecting the factory, creating application-level dependencies, and wiring them into clients.

2. **Question:** When adding `HighContrastUiFactory`, does `SettingsScreen` need an `if (theme.equals("high-contrast"))` branch?  
   **Answer:** No. The client still receives `Button` and `Checkbox`; add the new products and factory, then extend the selection in the composition root.

3. **Question:** Why is `SettingsScreen(Button, Checkbox)` usually easier to test than `SettingsScreen(String theme)` creating products itself?  
   **Answer:** Fakes/mocks can be passed through the constructor to test behavior without depending on theme selection or instantiating real implementations.

4. **Exercise:** Add `ProfileScreen(Button editButton)` to the program. Create `Button` from **the same `uiFactory` selected in `CompositionRoot.build()`** and pass it into `ProfileScreen`; do not put `new LightButton()` or a `theme` conditional into `ProfileScreen`.

5. **Extension exercise:** Describe how to switch from `dark` to `light` while the application is running. Which objects would you recreate?  
   **Hint:** With the current example, you can call `CompositionRoot.build("light")` to obtain a new `Application` containing `Light` products, then replace the active graph according to the application lifecycle; a real UI system needs an appropriate screen-updating mechanism.

## Conclusion

In the creation flow of an application applying **Abstract Factory**, the **composition root** is the place that centralizes the decisions of *which product family to use* and *which dependencies to give to which client*. Concrete factories remain responsible for creating products belonging to the same family. When a screen only receives `Button` and `Checkbox` via its constructor, it does not need to know `Light`, `Dark`, or startup configuration. This organization clarifies the object graph, preserves product-family consistency, and makes it easier to extend or test without spreading initialization logic across the application.
