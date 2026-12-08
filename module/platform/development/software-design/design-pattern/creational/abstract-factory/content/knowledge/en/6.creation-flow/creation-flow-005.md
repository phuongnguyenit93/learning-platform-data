# Identifying Remaining Concrete Class Dependencies After Applying the Design Pattern

In the `SOFTWARE_DESIGN_DESIGN_PATTERN_CREATIONAL_ABSTRACT_FACTORY` module — **Learning about the Abstract Factory design pattern** — creating the `GUIFactory` interface and concrete factories is only the first step. After applying **Abstract Factory**, we need to audit whether business code still knows about and depends on **concrete products** or **concrete factories**. Remaining dependencies can still force changes across many screens when swapping product families, even when the project already has all the interfaces in place.

This lesson belongs to the **Creation Flow** chapter and focuses on answering three questions: **where do concrete class dependencies live, which dependencies are legitimate, and how do we fix misplaced dependencies?** We will trace the flow of selecting a factory → passing the factory to the client → creating products → using products, illustrated with Java and verification steps after refactoring.

## 1. Distinguishing Interface Dependencies from Concrete Class Dependencies

Suppose a desktop application supports two UI families, Windows and macOS, with each family consisting of:

| Product type | Windows family | macOS family |
| --- | --- | --- |
| `Button` | `WindowsButton` | `MacButton` |
| `Checkbox` | `WindowsCheckbox` | `MacCheckbox` |
| Factory | `WindowsFactory` | `MacFactory` |

The **abstract products** describe shared behavior; the **abstract factory** describes how to request the creation of each product type:

```java
interface Button {
    String render(String label);
}

interface Checkbox {
    String render(String label, boolean checked);
}

interface GUIFactory {
    Button createButton();
    Checkbox createCheckbox();
}
```

A client uses the two product interfaces and one factory interface as follows:

```java
final class SettingsScreen {
    private final GUIFactory factory;

    SettingsScreen(GUIFactory factory) {
        this.factory = java.util.Objects.requireNonNull(factory);
    }

    String render() {
        Button save = factory.createButton();
        Checkbox notify = factory.createCheckbox();
        return save.render("Save") + " | "
                + notify.render("Receive notifications", true);
    }
}
```

In this code, `SettingsScreen` does not call `new WindowsButton()`, does not check `instanceof MacCheckbox`, and does not take a `WindowsFactory` argument. Therefore, **the same client class** can accept different compatible factories without modifying its code.

By contrast, a client like the following **still depends on a concrete class** even though `GUIFactory` exists:

```java
// Illustrating usage that needs refactoring; assumes the classes already exist.
final class SettingsScreenWithLeak {
    private final GUIFactory factory;

    SettingsScreenWithLeak(GUIFactory factory) {
        this.factory = factory;
    }

    String render() {
        Button save = factory.createButton();
        Checkbox notify = new WindowsCheckbox(); // Remaining dependency
        return save.render("Save") + " | "
                + notify.render("Receive notifications", true);
    }
}
```

When `MacFactory` is passed in, the button may be a `MacButton`, yet the checkbox is always a `WindowsCheckbox`. The problem is not a lack of interfaces: **the client bypassed the factory at one object-creation point**.

## 2. Where Concrete Dependencies Are Allowed to Exist

Abstract Factory **does not eliminate every reference to concrete classes from the codebase**. Something still has to know to instantiate `WindowsFactory`, and `WindowsFactory` itself has to know to instantiate `WindowsButton`. What matters is **placing dependencies at the right boundaries**.

| Location | Can it know concrete classes? | Explanation |
| --- | --- | --- |
| **Composition root** (`main`, bootstrap, DI config) | Yes | Chooses `WindowsFactory` or `MacFactory` based on configuration |
| **Concrete factory** | Yes | `WindowsFactory` must know `WindowsButton` and `WindowsCheckbox` |
| **Concrete product** and platform adapters | Yes | Implements widget or toolkit details |
| **Business client** (`SettingsScreen`) | Should avoid | Should depend on `GUIFactory`, `Button`, `Checkbox` |
| **Abstract factory / abstract product** | Should avoid | Shared contracts should not return or require Windows/macOS types |
| **Factory test suite** | Can | Verifies the factory returns the right concrete variants |
| **DI/registry configuration** | Can | Binds interfaces to implementations at the configuration boundary |

```mermaid
flowchart TD
    R["Composition root"] -->|selects concrete factory| W["WindowsFactory"]
    R -->|or selects| M["MacFactory"]
    R -->|injects GUIFactory| C["SettingsScreen"]
    C -->|depends only on| F["GUIFactory"]
    C --> B["Button interface"]
    C --> X["Checkbox interface"]
    W -. implements .-> F
    M -. implements .-> F
    W --> WP["WindowsButton / WindowsCheckbox"]
    M --> MP["MacButton / MacCheckbox"]
    WP -. implements .-> B
    MP -. implements .-> B
```

The diagram depicts **dependencies between components**; it does not imply that both Windows and macOS are instantiated in a single run. `main` may know multiple implementations in order to choose among them, whereas a specific `SettingsScreen` receives only one factory at initialization time.

A useful practical rule: **concrete variant class names should be concentrated in the dependency-wiring site, factory/product implementations, and appropriate tests**. Seeing those class names in those places is not automatically a bug.

## 3. Five Signs That the Abstraction Is Leaking

### Sign 1 — The client still calls `new` on a concrete product

```java
Button save = factory.createButton();
Checkbox notify = new WindowsCheckbox(); // Mixed with direct instantiation
```

**Fix:** use `factory.createCheckbox()` to receive a product belonging to the same family as `save`.

### Sign 2 — A constructor or field uses a concrete factory type

```java
// Client locked to Windows:
final class WindowsOnlyScreen {
    private final WindowsFactory factory;

    WindowsOnlyScreen(WindowsFactory factory) {
        this.factory = factory;
    }
}
```

Change the field and constructor parameter to `GUIFactory` if the screen actually works across all families. When the constructor requires `WindowsFactory`, the client cannot accept `MacFactory`, even though both classes implement `GUIFactory`.

### Sign 3 — The client has `if`, `switch`, or `instanceof` on the variant

```java
// If a similar branch appears in every business method:
if (platform.equals("mac")) {
    return new MacButton().render("Save");
}
return new WindowsButton().render("Save");
```

This is a decision of *selecting a family to instantiate objects*. If multiple clients perform the same selection, move it to the composition root and pass `GUIFactory` into the client. Distinguish this from `if` statements for real business rules (for instance, whether the user is permitted to save): such business conditionals do not necessarily need to be removed.

### Sign 4 — The client casts to call a product-specific method

```java
Button button = factory.createButton();
// Fragile example if the current factory does not create WindowsButton:
WindowsButton windows = (WindowsButton) button;
```

The cast can throw `ClassCastException` when `MacFactory` is passed in. If that capability is **shared behavior** the client needs, consider adding it to the `Button` contract. If the behavior is truly Windows-only, design an appropriate platform boundary instead of forcing the client to misuse a shared interface.

### Sign 5 — A shared interface accidentally includes a variant name

```java
// Contract that forces a Windows dependency on every client:
interface GUIFactoryWithLeak {
    WindowsButton createButton();
    Checkbox createCheckbox();
}
```

Even `MacFactory` is forced to return type `WindowsButton`. The proper contract should be `Button createButton()`. An abstract interface returning a concrete class is a sign to inspect; not every concrete return type is wrong, but it defeats the goal of swapping **product families** in this example.

## 4. Complete Java Example: Client Works Only Through Interfaces

The example below simulates the UI with strings for easy observation; these are not real native widgets. Save as `ConcreteDependencyAuditDemo.java`:

```java
import java.util.Locale;
import java.util.Objects;

public class ConcreteDependencyAuditDemo {

    // Abstract products agreed upon across families.
    interface Button {
        String render(String label);
    }

    interface Checkbox {
        String render(String label, boolean checked);
    }

    // Abstract factory: does not mention Windows or macOS.
    interface GUIFactory {
        Button createButton();
        Checkbox createCheckbox();
    }

    // Concrete products of the Windows family.
    static final class WindowsButton implements Button {
        @Override
        public String render(String label) {
            return "[Windows] Button: " + label;
        }
    }

    static final class WindowsCheckbox implements Checkbox {
        @Override
        public String render(String label, boolean checked) {
            return "[Windows] Checkbox: " + label
                    + (checked ? " [checked]" : " [unchecked]");
        }
    }

    // Concrete products of the macOS family.
    static final class MacButton implements Button {
        @Override
        public String render(String label) {
            return "[macOS] Button: " + label;
        }
    }

    static final class MacCheckbox implements Checkbox {
        @Override
        public String render(String label, boolean checked) {
            return "[macOS] Checkbox: " + label
                    + (checked ? " [checked]" : " [unchecked]");
        }
    }

    // Concrete factories: this is where concrete products are created.
    static final class WindowsFactory implements GUIFactory {
        @Override
        public Button createButton() {
            return new WindowsButton();
        }

        @Override
        public Checkbox createCheckbox() {
            return new WindowsCheckbox();
        }
    }

    static final class MacFactory implements GUIFactory {
        @Override
        public Button createButton() {
            return new MacButton();
        }

        @Override
        public Checkbox createCheckbox() {
            return new MacCheckbox();
        }
    }

    // Client: does not import, new, or cast to concrete products.
    static final class SettingsScreen {
        private final GUIFactory factory;

        SettingsScreen(GUIFactory factory) {
            this.factory = Objects.requireNonNull(factory, "factory");
        }

        String render() {
            Button save = factory.createButton();
            Checkbox notifications = factory.createCheckbox();
            return save.render("Save settings")
                    + " | "
                    + notifications.render("Receive notifications", true);
        }
    }

    // Composition root is where the variant is chosen from configuration.
    static GUIFactory selectFactory(String platform) {
        String normalized = Objects.requireNonNull(platform, "platform")
                .trim().toLowerCase(Locale.ROOT);

        switch (normalized) {
            case "windows":
                return new WindowsFactory();
            case "mac":
            case "macos":
                return new MacFactory();
            default:
                throw new IllegalArgumentException(
                        "Unsupported platform: " + platform);
        }
    }

    public static void main(String[] args) {
        String platform = args.length == 0 ? "windows" : args[0];
        GUIFactory factory = selectFactory(platform);
        SettingsScreen screen = new SettingsScreen(factory);
        System.out.println(screen.render());
    }
}
```

Compile and run in the folder containing the file:

```bash
javac -encoding UTF-8 ConcreteDependencyAuditDemo.java
java ConcreteDependencyAuditDemo windows
java ConcreteDependencyAuditDemo mac
```

Output with `windows`:

```text
[Windows] Button: Save settings | [Windows] Checkbox: Receive notifications [checked]
```

Output with `mac`:

```text
[macOS] Button: Save settings | [macOS] Checkbox: Receive notifications [checked]
```

From the source code, we can observe:

- `SettingsScreen` declares only `GUIFactory`, `Button`, and `Checkbox`; neither `WindowsButton` nor `MacButton` appears.
- `WindowsFactory` and `MacFactory` contain `new` calls for their corresponding products. These are **intentional dependencies**.
- `selectFactory()` has a `switch` to pick the concrete factory. This is a **configuration point**, unlike repeating a `switch` inside every business operation.
- The two runs change only the input argument. The `SettingsScreen.render()` logic stays unchanged and uses the product suite from the factory passed through its constructor.

## 5. Procedure for Auditing Remaining Dependencies in a Project

To audit a codebase migrated to Abstract Factory, we need to **define boundaries**, **find usages of concrete classes**, and **classify them by responsibility**.

### Step 1 — Identify Clients and Contracts

List clients that can use multiple families, such as `SettingsScreen`, `ProfileScreen`, or `SettingsController`. For each client, clearly identify which interfaces are allowed to appear in constructor signatures, fields, and local variables: in this example, `GUIFactory`, `Button`, and `Checkbox`.

Do not draw conclusions merely because the project has a `GUIFactory.java` file. What needs checking is **whether clients actually go through that contract**.

### Step 2 — Search for References to Concrete Classes

Use your IDE's *Find Usages* feature or search the source code. Illustrative example using `rg` when the project has a `src` directory:

```bash
rg -n 'WindowsButton|MacButton|WindowsCheckbox|MacCheckbox' src
rg -n 'new WindowsFactory|new MacFactory|instanceof Windows|instanceof Mac' src
rg -n 'WindowsFactory|MacFactory' src
```

These commands are merely **search suggestions** for a project with class names like the example; replace the class names and directory with actual ones. The results are **places to inspect**, not a guaranteed bug list. Class names inside concrete factories, the composition root, and tests may be completely legitimate.

Also check forms that do not show up in simple search patterns: concrete `import` statements, concrete-typed variables/fields/constructors, casts, overloads accepting concrete classes, constructor references (`WindowsButton::new`), string-based reflection, registries, or service locators.

### Step 3 — Evaluate Each Finding Against Boundaries

| Location found | Assessment | Action to take |
| --- | --- | --- |
| `WindowsFactory.createButton()` calls `new WindowsButton()` | Proper responsibility | Keep as is |
| `main()` calls `new WindowsFactory()` | Legitimate at composition root | Keep or replace with DI configuration |
| `SettingsScreen` calls `new WindowsCheckbox()` | Client knows concrete product | Use `factory.createCheckbox()` |
| `ProfileScreen` takes parameter `MacFactory` | Client bound to macOS family | Switch to `GUIFactory` if multiple families can be used |
| `SettingsController` has `if (platform)` to create widgets | Family-selection rule duplicated | Select factory before constructing the client |
| `GUIFactory.createButton()` returns `WindowsButton` | Shared contract leaks variant | Return `Button` |
| `instanceof WindowsButton` check in `WindowsFactoryTest` | May be legitimate | Keep to verify the same-family rule |

**Note:** when a screen truly serves only Windows and uses Windows-specific features, depending on a Windows API may be a reasonable decision. Do not force every dependency behind a single interface if the functionality has no shared contract. Evaluate based on the client's **interchangeability goal**.

### Step 4 — Fix at the Right Level

- If the client **creates products itself**, move creation into the concrete factory and call the method on `GUIFactory`.
- If the client **selects the family itself**, move the selection conditional to the composition root or configuration mechanism and inject an appropriate factory.
- If the client **casts products**, identify the shared behavior to promote into the abstract product or isolate platform-specific features behind a clear platform boundary.
- If an interface **contains concrete types**, adjust the contract to express shared capabilities; audit call sites using the old contract since this can be an API change.

Do not fix this by changing every type to `Object` and casting elsewhere. That only hides dependencies and sacrifices static type checking.

### Step 5 — Prove the Client Is Truly Independent

Verify both code and behavior:

1. **Read client code:** no `new`, `instanceof`, casts, or family-selection branches remain for products within the Abstract Factory scope.
2. **Read signatures:** client constructors take `GUIFactory`, and variables use `Button` and `Checkbox` rather than concrete names.
3. **Run with each factory:** the same client works with both `WindowsFactory` and `MacFactory`.
4. **Cross-check product families:** both products created by each factory belong to the right family; no mixing of Windows/macOS.
5. **Test a new family:** add a third concrete factory without modifying the client. The configuration point may need to register the new option.

## 6. Tests That Help Detect Hidden Dependencies

A practical way to prove the client uses **abstractions** is to pass a **fake factory** into its constructor. A fake returns neither Windows nor macOS classes, so if the client tries to cast or rely on concrete classes, the failure will surface.

Add the following class **inside** `ConcreteDependencyAuditDemo` from the section 4 example:

```java
static final class RecordingFactory implements GUIFactory {
    int buttonCalls;
    int checkboxCalls;

    @Override
    public Button createButton() {
        buttonCalls++;
        return label -> "[Fake] Button: " + label;
    }

    @Override
    public Checkbox createCheckbox() {
        checkboxCalls++;
        return (label, checked) ->
                "[Fake] Checkbox: " + label + " = " + checked;
    }
}

static void verifyClientUsesOnlyFactory() {
    RecordingFactory fake = new RecordingFactory();
    SettingsScreen client = new SettingsScreen(fake);
    String output = client.render();

    if (fake.buttonCalls != 1 || fake.checkboxCalls != 1) {
        throw new AssertionError("Client has not used the factory for all products");
    }
    if (!output.contains("[Fake] Button")
            || !output.contains("[Fake] Checkbox")) {
        throw new AssertionError("Client does not use products supplied by the factory");
    }
}
```

Call `verifyClientUsesOnlyFactory()` from `main()` if you want to run the extra snippet. That is a check on **how the client requests and uses products**. It does not replace testing whether concrete factories create the right family. For instance, `MacFactory.createCheckbox()` returning `WindowsCheckbox` can still satisfy the `Checkbox` return type; the **no family mixing** rule must be tested separately at the factory level.

Another scenario to check further is **concrete classes referenced by string** in reflection or configuration. Fake factories and static class-name searches may miss some cases. Inspect actual startup paths and verify factory selection in an integration environment.

## 7. Common Misconceptions During Auditing

**"Having `new` violates Abstract Factory."** False. `new WindowsButton()` inside `WindowsFactory` is normal. The mistake usually lies in a **business client** directly instantiating a concrete product and bypassing the factory.

**"Just delete concrete class imports."** Not enough. Dependencies can also exist in method signatures, casts, variant-selection branches, reflection, or service locators. You must trace the **object creation flow**.

**"Once interfaces exist, the factory is guaranteed to create the right family."** Interfaces check type compatibility, not same-family style or semantics. A concrete factory can still mistakenly return a different concrete product.

**"There must not be a `switch` anywhere."** Choosing `WindowsFactory` or `MacFactory` once at a configuration point is reasonable. The issue is duplicating that choice inside every business operation.

**"Constructor injection solves every dependency."** Injecting `GUIFactory` is not enough if the client still calls `new WindowsCheckbox()` in some branch. Ensure **every creation path for related products** uses the appropriate abstraction.

**"The client can switch themes automatically when the factory changes."** If the client has already created Light widgets, changing a factory variable elsewhere does not turn those widgets into Dark. When runtime theme switching is needed, there must be a mechanism to update or recreate the UI and preserve user state.

## 8. Hands-on Exercises

**Exercise 1 — Find hidden dependencies.** Inspect the following snippet and list the spots not yet decoupled from concrete classes:

```java
class ReportScreen {
    private final GUIFactory factory;

    ReportScreen(GUIFactory factory) {
        this.factory = factory;
    }

    void show() {
        Button button = factory.createButton();
        Checkbox checkbox = new WindowsCheckbox();
        if (button instanceof MacButton) {
            System.out.println("macOS");
        }
    }
}
```

Suggested answer: directly instantiating `WindowsCheckbox` and checking `instanceof MacButton` inside the client are two concrete dependencies. Refactor so both products come from `GUIFactory`, and keep platform-detection logic out of the screen unless it serves genuine business logic.

**Exercise 2 — Add a family.** Create `LinuxButton`, `LinuxCheckbox`, and `LinuxFactory` for the complete example. Add the `linux` option in `selectFactory()`. Verify that `SettingsScreen` needs no new `if` branch or any Linux class name.

**Exercise 3 — Test with a fake.** Insert `verifyClientUsesOnlyFactory()` into the example. Run it first, then intentionally replace `factory.createCheckbox()` with `new WindowsCheckbox()`. Analyze why the fake call count detects the remaining dependency.

**Exercise 4 — Classify dependencies.** In a project where `Main.java`, `WindowsFactory.java`, `SettingsScreen.java`, and `WindowsFactoryTest.java` all mention `WindowsButton`, which occurrences are expected and which are suspicious? Explain based on **each component's responsibility**, not just keyword frequency.

**Self-assessment questions:** After applying Abstract Factory, why do concrete classes still remain in the composition root and concrete factories? What signs indicate client logic still depends on a variant? Is a successful compile enough to guarantee a factory returns a matching-family product suite?

## Conclusion

To identify where concrete class dependencies remain after applying **Abstract Factory**, start from the **client**, follow the entire object creation path, and check whether the client calls `new`, casts, checks concrete types, or selects families itself. Concrete dependencies inside **concrete factories**, the **composition root**, and certain tests are usually intentional; clients meant to swap families should continue working against `GUIFactory` and abstract products. Finally, use source code audits, fake factories, and family-swapping tests to confirm that **changing a variant does not require editing client logic**.
