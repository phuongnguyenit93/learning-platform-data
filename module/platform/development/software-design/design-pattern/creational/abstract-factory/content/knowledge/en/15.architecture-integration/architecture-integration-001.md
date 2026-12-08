# Placing Interfaces and Implementation Classes in a Package Structure with Clear Dependency Direction

In **Abstract Factory**, declaring a `Factory` interface and multiple implementation classes solves only part of the problem. When integrating the pattern into an application, you also have to decide **which package the interface lives in, where each product family belongs, and which classes are allowed to depend on which**. Placing package boundaries incorrectly can force business classes to import a concrete factory, defeating the Abstract Factory benefit of swapping an entire product family.

This lesson belongs to the **Architecture Integration** chapter in the learning module on **Abstract Factory in the Creational Design Pattern family**. The goal is to design a package structure clear enough to add or swap a product family with minimal impact on the code that uses it.

## 1. The Integration Problem: Swapping an Entire Object Family While Keeping Consumer Code Unchanged

Suppose a dashboard application supports two themes: `light` and `dark`. Each theme requires a **compatible product set**: `Button` and `Checkbox`.

- `DashboardRenderer` only needs to know how to create and display `Button` and `Checkbox`; it does not need to know `LightButton` or `DarkCheckbox`.
- `LightUiFactory` must create **both** `LightButton` and `LightCheckbox`; `DarkUiFactory` must create **both** `DarkButton` and `DarkCheckbox`.
- The application startup code selects a factory based on configuration, then passes that factory into `DashboardRenderer`.

If `DashboardRenderer` directly calls `new LightButton(...)`, imports `LightUiFactory`, or uses `if/else` to choose a theme, it becomes tightly coupled to the implementation mechanism. When switching themes, the classes consuming the products are also at risk of needing modifications.

In Abstract Factory, there are two main kinds of contracts:

| Component | Role | Example |
| --- | --- | --- |
| **Abstract products** | Declare the behavior that the client can use | `Button`, `Checkbox` |
| **Abstract factory** | Declare how to create a product suite | `UiFactory` |
| **Concrete products** | Implement behavior per family | `LightButton`, `DarkCheckbox` |
| **Concrete factories** | Create the exact products belonging to the same family | `LightUiFactory`, `DarkUiFactory` |
| **Client** | Uses the contracts without knowing concrete classes | `DashboardRenderer` |
| **Composition root** | Selects and wires objects at startup | `Main` |

## 2. The Most Important Principle: Dependency Direction Points Toward the Contract

The notation `A → B` in the diagram below means **the source code of A knows about B through imports, types, or direct calls** (compile-time dependency). This is not a runtime call-sequence diagram.

```mermaid
flowchart TB
    Root["bootstrap.Main<br/>Composition root"]
    Client["app.DashboardRenderer<br/>Client"]
    Light["ui.theme.light<br/>LightUiFactory and products"]
    Dark["ui.theme.dark<br/>DarkUiFactory and products"]
    Api["ui.api<br/>UiFactory, Button, Checkbox"]

    Root --> Client
    Root --> Light
    Root --> Dark
    Root --> Api
    Client --> Api
    Light --> Api
    Dark --> Api
```

The diagram expresses four rules:

1. **Contracts are independent of implementations:** `ui.api` does not import classes from `ui.theme.light` or `ui.theme.dark`.
2. **Client depends on contracts:** `app.DashboardRenderer` uses only the types `UiFactory`, `Button`, and `Checkbox`.
3. **Implementation families depend on contracts:** each concrete factory implements `UiFactory`, and concrete products implement their corresponding product interfaces. Implementation families do not depend on one another.
4. **Only the assembly area knows concrete implementations:** `bootstrap.Main` may import `LightUiFactory` and `DarkUiFactory` to select one and pass an instance into the client.

This principle aligns with the **Dependency Inversion Principle (DIP)**: high-level policy or operations depend on stable abstractions; implementation details also depend on those abstractions. The fact that the client invokes a `LightButton` object **at runtime** does not create a dependency on the `LightButton` class **in the client's source code**, as long as the client only holds references of type `Button`.

> Packages only express boundaries organizationally. Java does not automatically forbid a class in `app` from importing `LightButton` if that class is `public` and on the classpath. To turn the convention into a verifiable constraint, you need to restrict visibility, split build modules, or add architectural tests.

## 3. Recommended Package Structure

The example uses Java 17, with root package `com.example.dashboard`:

```text
src/main/java/com/example/dashboard/
├── app/
│   └── DashboardRenderer.java
├── ui/
│   ├── api/
│   │   ├── Button.java
│   │   ├── Checkbox.java
│   │   └── UiFactory.java
│   └── theme/
│       ├── light/
│       │   └── LightUiFactory.java
│       └── dark/
│           └── DarkUiFactory.java
└── bootstrap/
    └── Main.java
```

In this short example, each factory file also contains two concrete products with **package-private** visibility. In a real project, `LightButton.java`, `LightCheckbox.java`, etc. can be split into separate files **within the same package** without changing the dependency rules.

Role of each area:

| Package | What does it contain? | What is it allowed to know? |
| --- | --- | --- |
| `ui.api` | Interfaces for the factory and products | Necessary foundational types; knows no concrete themes |
| `app` | Processing flows that use the products | `ui.api`; does not import `ui.theme.*` |
| `ui.theme.light` | Factory and products for the light theme | `ui.api`, internal libraries of the light theme |
| `ui.theme.dark` | Factory and products for the dark theme | `ui.api`, internal libraries of the dark theme |
| `bootstrap` | Initializes configuration, selects implementations, wires dependencies | `app`, `ui.api`, concrete factories needed for assembly |

Placing `UiFactory` close to **the side that consumes the contract** is important. If the project architecture is organized by feature or hexagonal architecture, it can be placed in `app.port.UiFactory` or an independent contract module instead of the name `ui.api`. Package names may vary; **the dependency direction must stay the same**.

## 4. Complete Java Example: Placing Interfaces, Implementations, and Assembly Properly

### 4.1. Declaring Product and Factory Contracts

`ui/api/Button.java`:

```java
package com.example.dashboard.ui.api;

public interface Button {
    String render();
}
```

`ui/api/Checkbox.java`:

```java
package com.example.dashboard.ui.api;

public interface Checkbox {
    String render();
}
```

`ui/api/UiFactory.java`:

```java
package com.example.dashboard.ui.api;

public interface UiFactory {
    Button createButton(String label);

    Checkbox createCheckbox(String label, boolean checked);
}
```

`UiFactory` returns **abstract types**, not `LightButton` or `DarkCheckbox`. As a result, the method signatures can be used by the client without knowing which product family is selected.

### 4.2. Implementing the Light Product Family

`ui/theme/light/LightUiFactory.java`:

```java
package com.example.dashboard.ui.theme.light;

import com.example.dashboard.ui.api.Button;
import com.example.dashboard.ui.api.Checkbox;
import com.example.dashboard.ui.api.UiFactory;

public final class LightUiFactory implements UiFactory {
    @Override
    public Button createButton(String label) {
        return new LightButton(label);
    }

    @Override
    public Checkbox createCheckbox(String label, boolean checked) {
        return new LightCheckbox(label, checked);
    }
}

final class LightButton implements Button {
    private final String label;

    LightButton(String label) {
        this.label = label;
    }

    @Override
    public String render() {
        return "LIGHT | Button: " + label;
    }
}

final class LightCheckbox implements Checkbox {
    private final String label;
    private final boolean checked;

    LightCheckbox(String label, boolean checked) {
        this.label = label;
        this.checked = checked;
    }

    @Override
    public String render() {
        return "LIGHT | Checkbox: " + label + " (" + checked + ")";
    }
}
```

`LightButton` and `LightCheckbox` do not have the `public` modifier, so code from other packages cannot instantiate these two classes directly. `LightUiFactory` is the only public entry point of the `light` family in this example.

### 4.3. Implementing the Dark Product Family

`ui/theme/dark/DarkUiFactory.java`:

```java
package com.example.dashboard.ui.theme.dark;

import com.example.dashboard.ui.api.Button;
import com.example.dashboard.ui.api.Checkbox;
import com.example.dashboard.ui.api.UiFactory;

public final class DarkUiFactory implements UiFactory {
    @Override
    public Button createButton(String label) {
        return new DarkButton(label);
    }

    @Override
    public Checkbox createCheckbox(String label, boolean checked) {
        return new DarkCheckbox(label, checked);
    }
}

final class DarkButton implements Button {
    private final String label;

    DarkButton(String label) {
        this.label = label;
    }

    @Override
    public String render() {
        return "DARK | Button: " + label;
    }
}

final class DarkCheckbox implements Checkbox {
    private final String label;
    private final boolean checked;

    DarkCheckbox(String label, boolean checked) {
        this.label = label;
        this.checked = checked;
    }

    @Override
    public String render() {
        return "DARK | Checkbox: " + label + " (" + checked + ")";
    }
}
```

Each concrete factory creates products of **the same theme**. This is the core difference between Abstract Factory and merely grouping discrete constructors or static factory methods.

### 4.4. Client Depends Only on Interfaces

`app/DashboardRenderer.java`:

```java
package com.example.dashboard.app;

import com.example.dashboard.ui.api.Button;
import com.example.dashboard.ui.api.Checkbox;
import com.example.dashboard.ui.api.UiFactory;

public final class DashboardRenderer {
    private final UiFactory uiFactory;

    public DashboardRenderer(UiFactory uiFactory) {
        this.uiFactory = uiFactory;
    }

    public String render() {
        Button saveButton = uiFactory.createButton("Save");
        Checkbox notifications = uiFactory.createCheckbox("Notifications", true);
        return saveButton.render() + "\n" + notifications.render();
    }
}
```

`DashboardRenderer` receives the factory via **constructor injection**. It neither chooses `light`/`dark` nor instantiates concrete products with `new`. Therefore, the same class can work with both product families.

### 4.5. Composition Root Is the Only Place Selecting the Implementation Family

`bootstrap/Main.java`:

```java
package com.example.dashboard.bootstrap;

import com.example.dashboard.app.DashboardRenderer;
import com.example.dashboard.ui.api.UiFactory;
import com.example.dashboard.ui.theme.dark.DarkUiFactory;
import com.example.dashboard.ui.theme.light.LightUiFactory;
import java.util.Locale;

public final class Main {
    public static void main(String[] args) {
        String theme = args.length > 0
                ? args[0].toLowerCase(Locale.ROOT)
                : "light";

        UiFactory factory = switch (theme) {
            case "light" -> new LightUiFactory();
            case "dark" -> new DarkUiFactory();
            default -> throw new IllegalArgumentException("Unsupported theme: " + theme);
        };

        DashboardRenderer renderer = new DashboardRenderer(factory);
        System.out.println(renderer.render());
    }
}
```

With argument `light`, the output is:

```text
LIGHT | Button: Save
LIGHT | Checkbox: Notifications (true)
```

With argument `dark`, the output is:

```text
DARK | Button: Save
DARK | Checkbox: Notifications (true)
```

Here `render()` simply returns a string to clarify behavior and dependency direction; in a real application, concrete products can create UI framework components, access a widget toolkit, or return objects. The package principles remain unchanged.

**Check the imports to see the difference:** `DashboardRenderer` only imports `ui.api`, whereas `Main` is where concrete factories are imported. That is architectural intent, not a coincidence of file layout.

## 5. Extending Product Families While Preserving Compatibility

Suppose the application adds a `high-contrast` theme:

1. Create package `ui.theme.highcontrast`, implementing `HighContrastUiFactory`, `HighContrastButton`, and `HighContrastCheckbox` in accordance with the `ui.api` contract.
2. Add the `high-contrast` choice to configuration/assembly in `bootstrap` (or the equivalent dependency injection configuration).
3. Keep `DashboardRenderer` and client classes that depend only on `UiFactory`, `Button`, and `Checkbox` unchanged.

This is the extension direction that Abstract Factory supports well: **adding a new product family when the set of product types is relatively stable**. Conversely, if you add a new product type such as `Slider` to `UiFactory`, you usually have to update the factory interface and **all** concrete factories, while implementing `LightSlider`, `DarkSlider`, and so on. That is a trade-off to weigh before designing an overly large factory.

Do not let a factory mix products from two themes (for example `LightButton` with `DarkCheckbox`) if the requirement is to swap a consistent suite. Maintaining the *same-family* relationship is the responsibility of the concrete factory.

## 6. From Packages to Enforceable Module Boundaries

As a project grows, clear packages are the first step; build modules can enforce the rules more strictly:

| Example module | Contains | Compile-time dependencies |
| --- | --- | --- |
| `ui-contract` | `ui.api` | Does not depend on `theme-*` or `app-core` |
| `app-core` | `app` | `ui-contract` |
| `theme-light` | `ui.theme.light` | `ui-contract` |
| `theme-dark` | `ui.theme.dark` | `ui-contract` |
| `launcher` | `bootstrap` | `app-core`, `ui-contract`, `theme-light`, `theme-dark` |

The arrows above represent **compile-time** module dependency relationships; build tools like Maven or Gradle let you declare them explicitly. If `app-core` has no dependency on `theme-light`, an accidental import of `LightUiFactory` in the client causes a compile error rather than merely violating a documentation convention.

In an application using Spring or a dependency injection container, `bootstrap` can be a `@Configuration` class declaring the `UiFactory` bean for the selected theme. The wiring mechanism changes, but **the client still receives `UiFactory`** without importing concrete factories. If using auto-discovery, you also need to ensure only one matching factory is selected per configuration, avoiding multiple beans of the same type causing ambiguity.

You can add architectural tests using ArchUnit (illustrated with JUnit 5 and ArchUnit already configured as test dependencies):

```java
package com.example.dashboard;

import com.tngtech.archunit.junit.AnalyzeClasses;
import com.tngtech.archunit.junit.ArchTest;
import com.tngtech.archunit.lang.ArchRule;

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

@AnalyzeClasses(packages = "com.example.dashboard")
class PackageDependencyTest {
    @ArchTest
    static final ArchRule app_does_not_import_concrete_themes =
            noClasses().that().resideInAPackage("..app..")
                    .should().dependOnClassesThat()
                    .resideInAnyPackage("..ui.theme..");
}
```

This rule aims to detect when `app` code begins depending on a concrete theme. When multiple layers exist, you can add rules preventing `ui.api` from depending back on `app`, preventing `theme.light` from importing `theme.dark`, and detecting dependency cycles.

## 7. Signs of Misplaced Packages and How to Fix Them

| Sign | Consequence | How to adjust |
| --- | --- | --- |
| `UiFactory` is declared right inside `ui.theme.light` | Any client wanting the contract must depend on an implementation package | Move the contract to a neutral package/module like `ui.api` or a client port |
| `DashboardRenderer` imports `LightUiFactory`, `DarkButton` | Swapping product families requires editing the client | Inject `UiFactory`; client interacts only through product interfaces |
| `switch (theme)` appears across multiple services | Selection logic is duplicated and prone to creating inconsistent product sets | Select the concrete factory only in the composition root |
| `LightUiFactory` calls `new DarkCheckbox(...)` | One factory returns products from different families | Keep all light-theme products inside `ui.theme.light` |
| `ui.api` imports classes from `ui.theme.*` | The contract depends backward on details, easily forming cycles | Keep the contract independent; push implementation logic down to concrete packages |
| All interfaces, clients, and concrete classes sit in one `factory` package | Hard to see boundaries and control dependencies | Separate into `api`, client, each implementation family, and `bootstrap` |
| Every factory is crammed into one giant interface | Adding a new product forces changes across many families | Group only **products that truly need to vary together**; split factories by responsibility group if needed |

There is no single package name that fits every project. In clean/hexagonal architecture, the contract may belong to the application layer; in a UI library application, the contract may live in a `ui-api` module. The deciding criterion is that **high-level code knows only the contracts it needs**, and only the assembly area must know how to instantiate concrete implementations.

## 8. Review Checklist for Abstract Factory Structure

- [ ] `Button`, `Checkbox`, and `UiFactory` are placed in a contract package that does not depend on concrete themes.
- [ ] The client uses `UiFactory` and product interfaces; it does not call `new` on concrete products and contains no theme-selection conditionals.
- [ ] Each concrete factory creates a compatible suite of products belonging to the right family.
- [ ] Implementations are grouped by family (`light`, `dark`, ...), with no cross-imports between them.
- [ ] The composition root is clearly identified: responsible for selecting the factory and injecting it into the client.
- [ ] Package visibility or module dependencies prevent external code from accidentally depending on unnecessary details.
- [ ] There is a way to verify dependency direction as the project grows: build modules, import checks, or ArchUnit.

**Conclusion:** In Abstract Factory, `api` is the boundary between consumer code and implementation families. Both the client and concrete factories depend on this boundary; the composition root is where assembly choices are made. When the right dependency direction is maintained, an application can swap an entire family of objects without propagating changes to the classes using them.
