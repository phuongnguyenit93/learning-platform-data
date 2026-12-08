# Building a Running Example with `GUIFactory`, `Button`, and `Checkbox`

## 1. Problem: multiple themes, one shared set of components

Suppose we are building a Java application that runs on **Windows** and **macOS**. The application's settings screen has two components:

- `Button`: a **Save** button to save settings.
- `Checkbox`: an **Enable auto-save** checkbox to toggle automatic saving.

Both platforms need buttons and checkboxes, yet each platform has its own rendering rules. If each component is instantiated arbitrarily, the program might accidentally mix a Windows-style button with a macOS-style checkbox, resulting in an inconsistent UI.

**Abstract Factory** solves this problem by placing the creation of **an entire family of related products** behind a unified factory interface. In this example:

| Design pattern role | Java component | Responsibility |
| --- | --- | --- |
| Abstract Product | `Button`, `Checkbox` | Declares the operations used by the application, independent of platform. |
| Concrete Product | `WindowsButton`, `WindowsCheckbox` | Implements components belonging to the Windows family. |
| Concrete Product | `MacOSButton`, `MacOSCheckbox` | Implements components belonging to the macOS family. |
| Abstract Factory | `GUIFactory` | Declares creation methods for each product type. |
| Concrete Factory | `WindowsFactory`, `MacOSFactory` | Creates the full set of products for one platform. |
| Client | `Application` | Works only with `GUIFactory`, `Button`, and `Checkbox`. |
| Composition Root | `Main` | Selects the factory matching the runtime configuration. |

> **Simulation scope:** This example uses `System.out.println` to represent differences in UI style. It is a model illustrating how Java code is organized and **does not create a real GUI window**. When using Swing, JavaFX, or another UI library, the `render` implementation is replaced with code that builds the corresponding graphical components; the Abstract Factory structure remains the same.

## 2. Component diagram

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
        +render(String caption)
    }
    class Checkbox {
        <<interface>>
        +render(String caption, boolean checked)
    }
    class WindowsFactory
    class MacOSFactory
    class WindowsButton
    class WindowsCheckbox
    class MacOSButton
    class MacOSCheckbox
    class Application

    GUIFactory <|.. WindowsFactory
    GUIFactory <|.. MacOSFactory
    Button <|.. WindowsButton
    Button <|.. MacOSButton
    Checkbox <|.. WindowsCheckbox
    Checkbox <|.. MacOSCheckbox
    WindowsFactory ..> WindowsButton : creates
    WindowsFactory ..> WindowsCheckbox : creates
    MacOSFactory ..> MacOSButton : creates
    MacOSFactory ..> MacOSCheckbox : creates
    Application --> GUIFactory : receives
    Application --> Button : uses
    Application --> Checkbox : uses
```

The core idea lies in the pair of methods `createButton()` and `createCheckbox()`: they belong to **the same `GUIFactory`**. Each concrete factory is responsible for supplying two visually compatible products.

## 3. Complete Java implementation

To make it easy to copy and run immediately, all the code below is placed in **a single `Main.java` file**. Java allows only one top-level `public` class in this file; the remaining interfaces and classes use default package-private access. In a real project, each type can be placed in its own file within appropriate packages.

```java
// Main.java

// 1. Two Abstract Products: the application only knows these contracts.
interface Button {
    void render(String caption);
}

interface Checkbox {
    void render(String caption, boolean checked);
}

// 2. Abstract Factory: defines a family of GUI products.
interface GUIFactory {
    Button createButton();

    Checkbox createCheckbox();
}

// 3. Windows product family.
final class WindowsButton implements Button {
    @Override
    public void render(String caption) {
        System.out.println("Windows | Button   | [ " + caption + " ]");
    }
}

final class WindowsCheckbox implements Checkbox {
    @Override
    public void render(String caption, boolean checked) {
        System.out.println("Windows | Checkbox | [" + (checked ? "x" : " ") + "] " + caption);
    }
}

// 4. macOS product family.
final class MacOSButton implements Button {
    @Override
    public void render(String caption) {
        System.out.println("macOS   | Button   | ( " + caption + " )");
    }
}

final class MacOSCheckbox implements Checkbox {
    @Override
    public void render(String caption, boolean checked) {
        System.out.println("macOS   | Checkbox | (" + (checked ? "x" : " ") + ") " + caption);
    }
}

// 5. Each Concrete Factory creates only products from one family.
final class WindowsFactory implements GUIFactory {
    @Override
    public Button createButton() {
        return new WindowsButton();
    }

    @Override
    public Checkbox createCheckbox() {
        return new WindowsCheckbox();
    }
}

final class MacOSFactory implements GUIFactory {
    @Override
    public Button createButton() {
        return new MacOSButton();
    }

    @Override
    public Checkbox createCheckbox() {
        return new MacOSCheckbox();
    }
}

// 6. The client does not need to know WindowsButton or MacOSCheckbox.
final class Application {
    private final Button saveButton;
    private final Checkbox autoSaveCheckbox;

    Application(GUIFactory factory) {
        this.saveButton = factory.createButton();
        this.autoSaveCheckbox = factory.createCheckbox();
    }

    void renderSettings() {
        saveButton.render("Save");
        autoSaveCheckbox.render("Enable auto-save", true);
    }
}

// 7. Entry point selects the GUI family from command-line arguments.
public class Main {
    public static void main(String[] args) {
        String platform = args.length > 0 ? args[0] : "windows";
        GUIFactory factory;

        if ("windows".equalsIgnoreCase(platform)) {
            factory = new WindowsFactory();
        } else if ("macos".equalsIgnoreCase(platform)) {
            factory = new MacOSFactory();
        } else {
            System.err.println("Unsupported platform: " + platform);
            System.err.println("Usage: java Main [windows|macos]");
            return;
        }

        Application application = new Application(factory);
        application.renderSettings();
    }
}
```

### Running the example

You need a **JDK** installed with `javac` and `java` available in the terminal. Save the code as `Main.java`, open a terminal in the folder containing the file, and run:

```bash
javac Main.java
java Main windows
```

Expected output:

```text
Windows | Button   | [ Save ]
Windows | Checkbox | [x] Enable auto-save
```

Run with the macOS family:

```bash
java Main macos
```

Expected output:

```text
macOS   | Button   | ( Save )
macOS   | Checkbox | (x) Enable auto-save
```

If no argument is passed, the program defaults to `windows`. An invalid argument, such as `linux`, prints usage instructions and exits; the example does not currently provide a Linux family.

## 4. Tracing the flow from `Main` to products

When invoking `java Main macos`, the program executes step by step:

1. `Main` reads the `macos` configuration and instantiates **one** `MacOSFactory`.
2. `Main` passes this factory to `Application`'s constructor typed as `GUIFactory`.
3. `Application` calls `factory.createButton()` and receives a `MacOSButton`, storing it in a `Button` variable.
4. `Application` calls `factory.createCheckbox()` and receives a `MacOSCheckbox`, storing it in a `Checkbox` variable.
5. `renderSettings()` invokes the methods on the product contracts; Java dispatches the calls to the macOS implementations.

```mermaid
sequenceDiagram
    participant Main
    participant Factory as GUIFactory (MacOSFactory)
    participant App as Application
    participant Btn as MacOSButton
    participant Cbx as MacOSCheckbox
    Main->>Factory: new MacOSFactory()
    Main->>App: new Application(factory)
    App->>Factory: createButton()
    Factory-->>App: Button (MacOSButton)
    App->>Factory: createCheckbox()
    Factory-->>App: Checkbox (MacOSCheckbox)
    Main->>App: renderSettings()
    App->>Btn: render("Save")
    App->>Cbx: render("Enable auto-save", true)
```

Two details are significant from a design standpoint:

- **Depending on abstractions:** `Application` declares `Button` and `Checkbox` fields and accepts a `GUIFactory`; there is no `new WindowsButton()` or `new MacOSCheckbox()` in client code. Product selection is pushed to the boundary of the system (`Main`).
- **Family consistency:** if given `WindowsFactory`, the application receives both `WindowsButton` and `WindowsCheckbox`; if given `MacOSFactory`, both belong to the macOS family. This consistency relies on Concrete Factories implementing the contract properly: Java itself does not prevent a factory author from intentionally returning a product from the wrong family.

`Application` currently obtains products from the factory in its constructor to retain them for ongoing use. Another application might store the `GUIFactory` and call creation methods whenever additional buttons/checkboxes are needed. Both approaches are valid as long as objects maintain the required lifecycle.

## 5. Why use `GUIFactory` instead of instantiating objects directly?

Suppose `Application` instantiated components itself as follows:

```java
// Illustrates a platform-dependent design, not part of the complete example.
Button button = new WindowsButton();
Checkbox checkbox = new MacOSCheckbox(); // Two styles are mixed.
```

In that case, `Application` would have to know concrete classes, pick the platform for each component individually, and easily produce an inconsistent GUI set. As more screens or platform variants are added, selection branches can appear in many places.

With Abstract Factory, each group of related product classes sits behind a factory. Only the entry point or configuration component needs to select `WindowsFactory` or `MacOSFactory`; the UI presentation logic continues sharing the same `Application` class.

This differs from **Factory Method** in design focus: Factory Method typically centers on a single method creating one type of product, whereas Abstract Factory describes **multiple methods creating product types that work together as a family**. In this example, both `Button` and `Checkbox` must change together according to the platform.

## 6. Extensibility and the cost of flexibility

### Adding the Linux product family

If the application needs to support Linux, we add `LinuxButton`, `LinuxCheckbox`, and `LinuxFactory`:

```java
// Extension example (requires the Button, Checkbox, GUIFactory interfaces above).
final class LinuxButton implements Button {
    @Override
    public void render(String caption) {
        System.out.println("Linux   | Button   | < " + caption + " >");
    }
}

final class LinuxCheckbox implements Checkbox {
    @Override
    public void render(String caption, boolean checked) {
        System.out.println("Linux   | Checkbox | <" + (checked ? "x" : " ") + "> " + caption);
    }
}

final class LinuxFactory implements GUIFactory {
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

Then add the `linux` option to the factory selection in `Main`. **`Application` does not need to be modified**, because it only uses the interfaces. This is a strength when adding **new product families**.

### Adding a new component type: `Slider`

When product requirements expand horizontally—for example, every platform needs a `Slider`—the contract must be extended:

```java
interface Slider {
    void render(int value);
}

// Add to existing GUIFactory:
// Slider createSlider();
```

Every existing factory (`WindowsFactory`, `MacOSFactory`, and `LinuxFactory` if added) must implement `createSlider()` along with a corresponding Concrete Product. In Java, updating `GUIFactory` while missing any implementing class causes a compilation error. This is the common trade-off: **adding a new family is relatively easy, while adding a new product type requires modifying multiple factories**.

## 7. Notes when applying in real projects

| Situation | How to handle |
| --- | --- |
| The project has multiple UI families or product suites that must be used together consistently. | Create interfaces for each product type and a factory for each family. |
| The UI needs to be selected from runtime configuration. | Choose the factory in `Main`, a configuration component, or dependency setup; pass the factory to the client via its constructor. |
| The client needs to be tested independently of platform classes. | Pass a fake `GUIFactory` returning fake `Button`/`Checkbox` implementations to record `render` calls. |
| A factory mistakenly constructs a product from a different family. | Verify the mappings in each concrete factory; add tests ensuring each factory returns the matching pair of products. |
| There is only a single product type with no family coordination needed. | Consider using direct constructors or Factory Method to avoid unnecessary structural overhead. |
| You want to switch UI families while `Application` is running. | Create a new `Application` from the new factory, or design a mechanism to replace the products; because this example stores products in the constructor, changing an external factory variable does not automatically update already-created UI components. |

Abstract Factory should not be misunderstood as a way to automatically build attractive UIs or enforce all UI rules through the type system. The pattern helps **organize and control where related products are created**, while the correctness of each factory, object lifecycles, and UI quality still depend on the implementation.

## 8. Self-check exercises

Try making three small changes to the complete example:

1. Run `java Main windows` and then `java Main macos`: confirm that only the selected factory changes while `Application.renderSettings()` stays unchanged.
2. Change `checked` from `true` to `false`: verify that both `Checkbox` implementations still use their respective family's state symbols.
3. Implement `LinuxFactory` as shown in the extension section and add a `linux` branch in `Main`: verify that both the button and checkbox use the Linux style.

Once you understand why `Application` does not need to know `WindowsButton` or `MacOSCheckbox`, as well as why one factory must create **a complete `Button`–`Checkbox` pair**, you have grasped how to implement Abstract Factory in Java for problems involving multiple compatible product families.
