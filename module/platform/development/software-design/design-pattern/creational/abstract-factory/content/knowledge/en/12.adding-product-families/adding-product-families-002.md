# Fully Implementing the ConcreteProducts and ConcreteFactory of a New Family

In the module `SOFTWARE_DESIGN_DESIGN_PATTERN_CREATIONAL_ABSTRACT_FACTORY` — **Learning about the abstract factory in design patterns** — **adding a product family** is a key extension scenario of the **Abstract Factory** pattern. Once an application already has product types and a shared factory contract, you can add a new variant by implementing **all ConcreteProducts** belonging to that family and **one ConcreteFactory** capable of creating the entire product suite.

This lesson belongs to the **Adding Product Families** chapter. We will extend a graphical user interface (GUI) example that already supports Windows and macOS to add **Linux**, while keeping how the application uses those products unchanged.

## 1. Distinguishing Product Families from Product Types

Suppose a settings screen always needs two types of components:

- `Button` — the "Save settings" button.
- `Checkbox` — the "Receive notifications" checkbox.

**Product types** describe functionality (button, checkbox); **product families** describe compatible sets of implementations (Windows, macOS, Linux).

| Product type | Windows family | macOS family | Linux family (new) |
| --- | --- | --- | --- |
| `Button` | `WindowsButton` | `MacButton` | **`LinuxButton`** |
| `Checkbox` | `WindowsCheckbox` | `MacCheckbox` | **`LinuxCheckbox`** |
| Factory creating the suite | `WindowsFactory` | `MacFactory` | **`LinuxFactory`** |

A Linux screen must receive **both** `LinuxButton` **and** `LinuxCheckbox`. If `LinuxFactory` creates a `LinuxButton` but returns a `WindowsCheckbox`, the program may still compile, yet it breaks Abstract Factory's goal of consistency.

Here, the **abstract products** and **abstract factory** already have a stable contract:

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

To add Linux, we **do not need to add methods to** `GUIFactory`, nor **modify** the `Button` or `Checkbox` interfaces. Instead, we create Linux implementations that satisfy those exact contracts.

## 2. Classes to Add When Adding a Family

With two product types, the Linux family requires three classes:

1. **`LinuxButton implements Button`:** knows how to render and perform button behavior according to the Linux conventions chosen by the application.
2. **`LinuxCheckbox implements Checkbox`:** knows how to render and perform checkbox behavior within the same Linux family.
3. **`LinuxFactory implements GUIFactory`:** creates `LinuxButton` via `createButton()` and `LinuxCheckbox` via `createCheckbox()`.

```mermaid
classDiagram
    direction TB
    class GUIFactory {
        <<interface>>
        +createButton() Button
        +createCheckbox() Checkbox
    }
    class Button {
        <<interface>>
        +render(label) String
    }
    class Checkbox {
        <<interface>>
        +render(label, checked) String
    }
    class WindowsFactory
    class MacFactory
    class LinuxFactory {
        +createButton() Button
        +createCheckbox() Checkbox
    }
    class LinuxButton
    class LinuxCheckbox
    class SettingsScreen
    GUIFactory <|.. WindowsFactory
    GUIFactory <|.. MacFactory
    GUIFactory <|.. LinuxFactory
    Button <|.. LinuxButton
    Checkbox <|.. LinuxCheckbox
    LinuxFactory ..> LinuxButton : creates
    LinuxFactory ..> LinuxCheckbox : creates
    SettingsScreen --> GUIFactory : uses
```

The diagram expands only the **new Linux family**; the Windows/macOS product classes still exist and continue to be created by their respective factories. `SettingsScreen` receives only an object of type `GUIFactory`.

## 3. Complete Runnable Java Illustration

The following example simulates rendering using console strings. The labels `[Windows]`, `[macOS]`, and `[Linux]` let us observe **which family was selected**, rather than real native widgets. When building a real GUI, the ConcreteProducts use the appropriate toolkit or adapter.

Save all the code below to a file named `AddingLinuxFamilyDemo.java`:

```java
import java.util.Locale;

public class AddingLinuxFamilyDemo {

    // ===== 1. Existing abstract products =====
    interface Button {
        String render(String label);
    }

    interface Checkbox {
        String render(String label, boolean checked);
    }

    // ===== 2. Abstract factory: contract stays unchanged =====
    interface GUIFactory {
        Button createButton();
        Checkbox createCheckbox();
    }

    // ===== 3. Existing Windows family =====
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
                    + (checked ? " (checked)" : " (unchecked)");
        }
    }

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

    // ===== 4. Existing macOS family =====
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
                    + (checked ? " (checked)" : " (unchecked)");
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

    // ===== 5. New Linux family: first ConcreteProduct =====
    static final class LinuxButton implements Button {
        @Override
        public String render(String label) {
            return "[Linux] Button: " + label;
        }
    }

    // ===== 6. New Linux family: second ConcreteProduct =====
    static final class LinuxCheckbox implements Checkbox {
        @Override
        public String render(String label, boolean checked) {
            return "[Linux] Checkbox: " + label
                    + (checked ? " (checked)" : " (unchecked)");
        }
    }

    // ===== 7. New ConcreteFactory: provides the complete Linux family =====
    static final class LinuxFactory implements GUIFactory {
        @Override
        public Button createButton() {
            return new LinuxButton();
        }

        @Override
        public Checkbox createCheckbox() {
            return new LinuxCheckbox();
        }
    }

    // ===== 8. Client stays unchanged when the Linux family is added =====
    static final class SettingsScreen {
        private final GUIFactory factory;

        SettingsScreen(GUIFactory factory) {
            this.factory = factory;
        }

        void show() {
            Button saveButton = factory.createButton();
            Checkbox notifications = factory.createCheckbox();

            System.out.println(saveButton.render("Save settings"));
            System.out.println(
                    notifications.render("Receive notifications", true));
        }
    }

    // ===== 9. Choose the family at the application startup point =====
    static GUIFactory selectFactory(String platform) {
        switch (platform.toLowerCase(Locale.ROOT)) {
            case "windows":
                return new WindowsFactory();
            case "mac":
                return new MacFactory();
            case "linux":
                return new LinuxFactory();
            default:
                throw new IllegalArgumentException(
                        "Unsupported platform: " + platform);
        }
    }

    public static void main(String[] args) {
        String platform = args.length == 0 ? "windows" : args[0];
        GUIFactory factory = selectFactory(platform);
        new SettingsScreen(factory).show();
    }
}
```

Compile and run in the directory containing the file:

```bash
javac -encoding UTF-8 AddingLinuxFamilyDemo.java
java AddingLinuxFamilyDemo
java AddingLinuxFamilyDemo mac
java AddingLinuxFamilyDemo linux
```

With no arguments, the program selects Windows:

```text
[Windows] Button: Save settings
[Windows] Checkbox: Receive notifications (checked)
```

When selecting `mac`:

```text
[macOS] Button: Save settings
[macOS] Checkbox: Receive notifications (checked)
```

When selecting `linux`:

```text
[Linux] Button: Save settings
[Linux] Checkbox: Receive notifications (checked)
```

The point to notice is that **`SettingsScreen.show()` does not change** across the three runs: it keeps calling `factory.createButton()` and `factory.createCheckbox()`. The output lines change because a different **concrete factory** is passed into the client. The `selectFactory()` method is only the configuration/instantiation point of the example; in a real application, factory selection may be decided by dependency injection, configuration, or the application entry point.

## 4. Carrying Out the Extension Step by Step

### Step 1 — Lock Down the List of Required Product Types

Read the **current contract** of the abstract factory. For example, `GUIFactory` has:

| Method | Return type | Required ConcreteProduct for the Linux family |
| --- | --- | --- |
| `createButton()` | `Button` | `LinuxButton` |
| `createCheckbox()` | `Checkbox` | `LinuxCheckbox` |

A new family is considered **complete** in this example when it provides compatible implementations for **all** product-creation methods. If the abstract factory later adds `createSlider()`, `LinuxFactory` must also return a valid `Slider` implementation.

### Step 2 — Implement the ConcreteProducts Against the Same Contract

Each ConcreteProduct of the new family implements its corresponding abstract product. For example, `LinuxButton implements Button`, and `LinuxCheckbox implements Checkbox`. They may share helpers for colors, theme tokens, or interaction logic, but **the API visible to the client remains `Button` and `Checkbox`**.

When using a real UI toolkit, clarify what "Linux" means: GTK widgets, Qt, web UI on Linux, or a custom design system. "Linux" does not automatically prescribe a single component set. The console example here intentionally demonstrates only the family-selection mechanism.

### Step 3 — Implement the ConcreteFactory for All Product Types

`LinuxFactory` must implement all of `GUIFactory`:

```java
static final class LinuxFactory implements GUIFactory {
    @Override
    public Button createButton() {
        return new LinuxButton();
    }

    @Override
    public Checkbox createCheckbox() {
        return new LinuxCheckbox();
    }
}
```

If a required method is missing, Java will not allow `LinuxFactory` to be declared as a concrete class implementing `GUIFactory` and compile successfully. However, **the compiler does not guarantee that products belong to the same family**: returning `WindowsCheckbox` from `createCheckbox()` is still type-valid because it also implements `Checkbox`. Therefore, architectural rules must be verified in addition to compilation checks.

### Step 4 — Register or Select the Factory at Startup

An integration step that is often overlooked is **making the new family selectable**. In the example, we add the `linux` branch to `selectFactory()`. Only at this boundary does `LinuxFactory` need to be mentioned; screen-building code still uses `GUIFactory`.

Do not scatter `if (isLinux)` conditions across screens. Doing so pulls family-selection logic back into the client and makes adding the next variant harder.

### Step 5 — Verify Both the Product Suite and Existing Functionality

When adding a family, do not check only the new button. You need to prove that **all** Linux products appear together and that the Windows/macOS factories still work.

## 5. Testing What "Complete" Actually Means

A simple unit-level check (with the nested-class structure of the example file) can verify both the **concrete product types** and the **observable result**:

```java
// Can be placed in main for self-checking; no test library required.
GUIFactory linux = new LinuxFactory();

if (!(linux.createButton() instanceof LinuxButton)) {
    throw new AssertionError("LinuxFactory must create LinuxButton");
}
if (!(linux.createCheckbox() instanceof LinuxCheckbox)) {
    throw new AssertionError("LinuxFactory must create LinuxCheckbox");
}
if (!linux.createCheckbox()
        .render("Receive notifications", true)
        .contains("(checked)")) {
    throw new AssertionError("Checkbox must reflect the checked state");
}
```

In a real system, write tests suited to the project's framework while checking these cases:

| Check | Passing condition |
| --- | --- |
| All product types | The Linux factory creates both Button and Checkbox; neither returns `null` |
| Correct family | Both products from `LinuxFactory` belong to the Linux family |
| Working contract | `render()` returns appropriate content; checked/unchecked states are accurate |
| Independent client | `SettingsScreen` runs when passed a Windows, macOS, or Linux factory |
| No regression | Windows/macOS selections still produce the existing products |
| Real UI assurance | If a GUI exists, verify states, accessibility, and consistency visually or via automation |

Concrete type checks like `instanceof LinuxButton` are useful in a lesson to catch mixed families; in most business code, clients **should not** use `instanceof` to handle UI. That belongs to tests, configuration, and factories.

## 6. Common Pitfalls When Adding a New ConcreteFactory

**Pitfall 1: Adding only one ConcreteProduct.** `LinuxButton` exists, but `LinuxFactory.createCheckbox()` is unimplemented or returns `null`. The fix is to check every creation method in the abstract factory and complete a matching suite.

**Pitfall 2: Returning a product from the wrong family.**

```java
// Design mistake even though it compiles:
public Checkbox createCheckbox() {
    return new WindowsCheckbox();
}
```

The consequence is a Linux screen containing a Windows checkbox. Catch this via family-rule tests and reviewing the factory implementation.

**Pitfall 3: Unnecessarily modifying the abstract factory.** When only adding Linux, you do not need to add `createLinuxButton()` or `createLinuxCheckbox()` to `GUIFactory`. Such methods bake concrete family names into the shared contract and destroy interchangeability.

**Pitfall 4: Letting the client instantiate ConcreteProducts directly.**

```java
// Avoid in client code:
Button save = new LinuxButton();
Checkbox notify = new LinuxCheckbox();

// Obtain all components from the configured factory instead:
Button saveViaFactory = factory.createButton();
Checkbox notifyViaFactory = factory.createCheckbox();
```

Direct instantiation is appropriate **inside a factory** or at a configuration point, but placing it inside business screens couples the client to a concrete family and easily leads to mixed variants.

**Pitfall 5: Failing to integrate the new family into configuration.** The Linux classes are fully written, yet there is no way to select `LinuxFactory`, making the feature unreachable. Update the startup point, registry, or application configuration depending on the architecture.

**Pitfall 6: Assuming the same interface guarantees the same quality.** Linux products can implement the same interfaces yet be inconsistent in behavior, styling, or accessibility. The factory is responsible for creating the right family; actual quality still depends on the implementations and testing.

## 7. Why Is This Extension Style a Strength of Abstract Factory?

Suppose an application has `N` product types in a family. Adding a new family normally requires:

- Implementing **`N` ConcreteProducts** correspondingly (or reusing shared implementations when they truly fit).
- Adding **one ConcreteFactory** implementing all `N` creation methods.
- Adding configuration/registration so the application can select the new factory.

The **abstract products** and **abstract factory** can remain untouched, provided the contract satisfies the new family. Clients that depend only on interfaces usually do not need to be modified either.

Compare this with the opposite direction:

| Type of change | Primary areas affected |
| --- | --- |
| **Add a family** (Linux) | Linux ConcreteProducts, `LinuxFactory`, selection/registration point |
| **Add a type** (e.g., Slider) | New `Slider` interface, new `GUIFactory.createSlider()` method, all concrete factories and corresponding products |

This is why Abstract Factory fits systems where the **set of product types is fairly stable** but **multiple compatible families/variants** are needed. It supports extension along the family dimension, though it does not eliminate changes at the configuration point or automatically enforce compatibility rules at runtime.

## 8. Practice Exercises

**Exercise 1 — Add a Web family.** Starting from the sample above, create `WebButton`, `WebCheckbox`, and `WebFactory`. Add `web` to `selectFactory()`. Verify that `SettingsScreen` runs with the new family without modifying the screen-building code.

**Exercise 2 — Audit the product suite.** Intentionally change `LinuxFactory.createCheckbox()` to return `new WindowsCheckbox()`. Predict the compilation result and output, then apply the family-correctness check to detect the defect.

**Exercise 3 — Extend an existing system.** Suppose `GUIFactory` also has `Slider createSlider()`. List the exact new classes required for the Linux family and explain why this product type cannot be skipped.

**Reflection question:** If an application has seven component types and four product families, how does adding a fifth family differ from adding an eighth product type? Evaluate the number of implementations to add, the interfaces affected, and the product call sites that must change.

## Conclusion

To **fully implement the ConcreteProducts and ConcreteFactory of a new family**, first review **every product type** declared by the abstract factory; next, create the ConcreteProducts for the new family, write a ConcreteFactory returning those exact products, integrate the factory at the configuration point, and test the entire suite. In the Linux example, `LinuxButton`, `LinuxCheckbox`, and `LinuxFactory` form a complete set; `SettingsScreen` still knows only `Button`, `Checkbox`, and `GUIFactory`. That is how Abstract Factory keeps variants isolated and components within a family consistent with one another.
