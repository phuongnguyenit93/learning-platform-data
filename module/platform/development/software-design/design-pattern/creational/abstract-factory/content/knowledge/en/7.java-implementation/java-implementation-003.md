# Declaring `GUIFactory` with `createButton()` and `createCheckbox()`

In the **Abstract Factory** design pattern, an application needs a way to create **multiple product types belonging to the same family** without calling code having to know the concrete class name of each product. In a GUI example, the two product types are **button** (`Button`) and **checkbox** (`Checkbox`); each type has versions for Windows or macOS. The `GUIFactory` interface is the contract for creating both products.

This lesson belongs to the **Java Implementation** chapter of the `SOFTWARE_DESIGN_DESIGN_PATTERN_CREATIONAL_ABSTRACT_FACTORY` module, in the **Learning Abstract Factory in Design Patterns** track. The focus is on **designing and properly declaring the `GUIFactory` interface**, understanding the return types of `createButton()` and `createCheckbox()`, and seeing how two Concrete Factories adhere to this contract in Java.

After this lesson, you will be able to:

- Declare the two **product interfaces** `Button` and `Checkbox`.
- Write `GUIFactory` with the two product creation methods using abstract return types.
- Explain why `GUIFactory` does not contain `new WindowsButton()` or OS-selection conditionals.
- Implement `WindowsFactory` and `MacFactory` returning products from the same family.
- Pass a `GUIFactory` into client code to avoid direct dependencies on implementations.
- Recognize the limits of interface contracts and the changes to consider when adding new products.

## 1. The problem to solve

Suppose the application must display buttons and checkboxes styled for the active platform.

| Platform | Button | Checkbox |
| --- | --- | --- |
| Windows | `WindowsButton` | `WindowsCheckbox` |
| macOS | `MacButton` | `MacCheckbox` |

The two dimensions in the table are:

1. **Product type:** `Button` and `Checkbox`.
2. **Product variant/family:** Windows and macOS.

If every screen instantiates objects itself like this, business logic must know the platform and concrete class names:

~~~java
Button button;
Checkbox checkbox;

if (platform == Platform.WINDOWS) {
    button = new WindowsButton();
    checkbox = new WindowsCheckbox();
} else {
    button = new MacButton();
    checkbox = new MacCheckbox();
}
~~~

When adding a new screen, developers easily duplicate this variant-selection block. When adding a third platform, many places may need edits. Even instantiating `WindowsButton` alongside `MacCheckbox` could still compile if both implement their respective product interfaces.

The idea of Abstract Factory is to move the responsibility of creating **the entire product family** into a factory object. Each screen simply receives a `GUIFactory` object and calls `createButton()` and `createCheckbox()`.

## 2. Declare the product interfaces first

`GUIFactory` must describe **what types of objects it creates**. Therefore, the two product abstractions must be declared before declaring the factory.

File `src/main/java/example/gui/Button.java`:

~~~java
package example.gui;

public interface Button {
    String render();
}
~~~

File `src/main/java/example/gui/Checkbox.java`:

~~~java
package example.gui;

public interface Checkbox {
    String render();
    boolean isChecked();
    void setChecked(boolean checked);
}
~~~

In this example:

- `Button` is the contract for all button variants. The `render()` method returns a string simulating presentation so it is easy to run in plain Java.
- `Checkbox` is the contract for all checkboxes. Besides `render()`, it exposes its checked state and a method to modify that state.
- The interfaces **make no mention** of Windows or macOS; they represent **product types**, not variants.

Having `render()` return a string is merely a simulation technique for this lesson; in Swing, JavaFX, or another GUI framework, products can have completely different drawing methods, UI components, or interactive behaviors. What matters is that two variants of the same product type implement **the same contract**.

## 3. Declaring `GUIFactory` — the core piece

File `src/main/java/example/gui/GUIFactory.java`:

~~~java
package example.gui;

public interface GUIFactory {
    Button createButton();
    Checkbox createCheckbox();
}
~~~

This is the minimal and complete declaration for creating two product types:

| Element | Meaning |
| --- | --- |
| `public interface GUIFactory` | Defines a platform-independent **Abstract Factory** |
| `Button createButton();` | Promises to provide an object fulfilling the `Button` contract |
| `Checkbox createCheckbox();` | Promises to provide an object fulfilling the `Checkbox` contract |
| No method body | Deciding **which concrete class to instantiate** belongs to classes implementing `GUIFactory` |
| No platform parameter | The variant is represented by the **selected factory** |

In Java, interface methods like these are `public abstract` by default; writing both keywords explicitly is unnecessary. The following two declarations are equivalent in visibility and responsibility here:

~~~java
Button createButton();
public abstract Button createButton();
~~~

The methods `createButton()` and `createCheckbox()` return **product interfaces**, not `WindowsButton` or `MacCheckbox`. As a result, a method in client code only needs to work with `Button` and `Checkbox`, regardless of whether the factory is `WindowsFactory` or `MacFactory`.

**Important:** the name `GUIFactory` is a design name, not a built-in Java type. The names `createButton()` and `createCheckbox()` are also our choice. What makes an Abstract Factory is **an abstraction declaring methods to create a group of related product types**; implementations are responsible for producing compatible variants.

### Why not write `createButton(Platform platform)`?

You could design a factory that takes `platform` in every method and uses a `switch` to choose the object. However, client code would then still have to pass the family decision every time it creates a product, and there would be a risk of passing two different platforms to `createButton()` and `createCheckbox()`.

In the version we are studying, the application **selects one concrete factory** at configuration time, then calls both methods on that same factory:

~~~java
GUIFactory factory = new WindowsFactory();
Button button = factory.createButton();
Checkbox checkbox = factory.createCheckbox();
~~~

The expected results are `WindowsButton` and `WindowsCheckbox`. Choosing `new MacFactory()` produces macOS products with the exact same creation calls.

A concrete factory can take parameters in **its constructor** (colors, fonts, theme, system configuration), while the signatures of the two creation methods on `GUIFactory` remain stable if no per-product parameters are needed.

## 4. Relationships between abstractions and implementations

~~~mermaid
classDiagram
    class GUIFactory {
      <<interface>>
      +createButton() Button
      +createCheckbox() Checkbox
    }
    class WindowsFactory
    class MacFactory
    class Button {
      <<interface>>
      +render() String
    }
    class Checkbox {
      <<interface>>
      +render() String
      +isChecked() boolean
      +setChecked(boolean)
    }
    class WindowsButton
    class MacButton
    class WindowsCheckbox
    class MacCheckbox
    GUIFactory <|.. WindowsFactory
    GUIFactory <|.. MacFactory
    Button <|.. WindowsButton
    Button <|.. MacButton
    Checkbox <|.. WindowsCheckbox
    Checkbox <|.. MacCheckbox
    GUIFactory ..> Button : createButton
    GUIFactory ..> Checkbox : createCheckbox
~~~

Read the diagram in two directions:

1. **By product type:** `WindowsButton` and `MacButton` are both `Button`. `WindowsCheckbox` and `MacCheckbox` are both `Checkbox`.
2. **By product family:** `WindowsFactory` creates both Windows products, whereas `MacFactory` creates both macOS products.

`GUIFactory`'s job is to require concrete factories to provide **both methods** `createButton()` and `createCheckbox()`. The rule of creating products belonging to the same family is a design commitment of each implementation; **a Java interface does not automatically verify compatibility between the two created objects**.

## 5. Implementing concrete products in Java

To clearly see the return values, below are simulated Windows and macOS product implementations. These classes can stay package-private since the factories reside in the same `example.gui` package.

File `src/main/java/example/gui/WindowsProducts.java`:

~~~java
package example.gui;

final class WindowsButton implements Button {
    @Override
    public String render() {
        return "[Windows Button: OK]";
    }
}

final class WindowsCheckbox implements Checkbox {
    private boolean checked;

    @Override
    public String render() {
        return "[Windows Checkbox: " + (checked ? "checked" : "unchecked") + "]";
    }

    @Override
    public boolean isChecked() {
        return checked;
    }

    @Override
    public void setChecked(boolean checked) {
        this.checked = checked;
    }
}
~~~

File `src/main/java/example/gui/MacProducts.java`:

~~~java
package example.gui;

final class MacButton implements Button {
    @Override
    public String render() {
        return "(macOS Button: OK)";
    }
}

final class MacCheckbox implements Checkbox {
    private boolean checked;

    @Override
    public String render() {
        return "(macOS Checkbox: " + (checked ? "checked" : "unchecked") + ")";
    }

    @Override
    public boolean isChecked() {
        return checked;
    }

    @Override
    public void setChecked(boolean checked) {
        this.checked = checked;
    }
}
~~~

Because neither file has a `public` class, Java allows placing two package-private classes in the same file. In larger projects, each class can be split into its own file for easier maintenance.

The `Button` and `Checkbox` implementations are distinguished by their `render()` strings for easy observation. The correctness of the problem **does not rely on specific string formats**; their purpose is to demonstrate that products of the same type can differ by platform.

## 6. Implementing the two Concrete Factories

Once `GUIFactory` and the concrete products exist, each concrete factory implements **both methods**.

File `src/main/java/example/gui/WindowsFactory.java`:

~~~java
package example.gui;

public final class WindowsFactory implements GUIFactory {
    @Override
    public Button createButton() {
        return new WindowsButton();
    }

    @Override
    public Checkbox createCheckbox() {
        return new WindowsCheckbox();
    }
}
~~~

File `src/main/java/example/gui/MacFactory.java`:

~~~java
package example.gui;

public final class MacFactory implements GUIFactory {
    @Override
    public Button createButton() {
        return new MacButton();
    }

    @Override
    public Checkbox createCheckbox() {
        return new MacCheckbox();
    }
}
~~~

Three key details:

**First, signatures must match the contract.** Both classes must provide `public Button createButton()` and `public Checkbox createCheckbox()`. The `@Override` annotation lets the compiler verify that the method accurately overrides the contract.

**Second, the methods return an abstraction.** Java allows `return new WindowsButton();` in a method whose return type is `Button` because `WindowsButton implements Button`. The same holds for `Checkbox`.

**Third, the factory is responsible for product-family consistency.** If a `WindowsFactory` returned `new MacCheckbox()`, the code would still compile because `MacCheckbox implements Checkbox`, yet it would violate the intent of `WindowsFactory`. This is a design or business-logic bug that must be caught by testing and review.

A common signature mistake:

~~~java
// Wrong: createCheckbox() is not implemented yet.
// This class will not compile unless declared abstract.
final class IncompleteFactory implements GUIFactory {
    @Override
    public Button createButton() {
        return new WindowsButton();
    }
}
~~~

The snippet above is shown **intentionally as an error example**. The compiler forces concrete classes to implement every abstract method of `GUIFactory`, preventing a product type from being forgotten when adding a new factory.

## 7. Using `GUIFactory` from client code

The application uses `GUIFactory` via constructor injection: `Screen` does not directly instantiate `WindowsButton` or `MacCheckbox`, nor does it contain platform-selection conditionals.

File `src/main/java/example/gui/Main.java`:

~~~java
package example.gui;

import java.util.Objects;

enum Platform {
    WINDOWS, MAC
}

final class FactorySelector {
    private FactorySelector() {}

    static GUIFactory forPlatform(Platform platform) {
        Objects.requireNonNull(platform, "platform");
        switch (platform) {
            case WINDOWS:
                return new WindowsFactory();
            case MAC:
                return new MacFactory();
            default:
                throw new IllegalArgumentException("Unsupported platform: " + platform);
        }
    }
}

final class Screen {
    private final Button button;
    private final Checkbox checkbox;

    Screen(GUIFactory factory) {
        Objects.requireNonNull(factory, "factory");
        this.button = Objects.requireNonNull(factory.createButton(), "button");
        this.checkbox = Objects.requireNonNull(factory.createCheckbox(), "checkbox");
    }

    void show() {
        System.out.println(button.render());
        checkbox.setChecked(true);
        System.out.println(checkbox.render());
    }
}

public final class Main {
    public static void main(String[] args) {
        Platform platform = Platform.WINDOWS;
        GUIFactory factory = FactorySelector.forPlatform(platform);
        Screen screen = new Screen(factory);
        screen.show();
    }
}
~~~

This is plain Java code compatible with Java 8+; the example has no external GUI library dependencies. Running `Main` with `Platform.WINDOWS` is expected to output:

~~~text
[Windows Button: OK]
[Windows Checkbox: checked]
~~~

Changing to `Platform.MAC` uses `MacFactory` and outputs:

~~~text
(macOS Button: OK)
(macOS Checkbox: checked)
~~~

The output strings merely reflect the simulated behavior of `render()`.

### Tracing the initialization flow

~~~mermaid
flowchart TD
    A["Main: select Platform"] --> B["FactorySelector.forPlatform(...)"]
    B --> C["A concrete GUIFactory"]
    C --> D["Screen(GUIFactory)"]
    D --> E["factory.createButton()"]
    D --> F["factory.createCheckbox()"]
    E --> G["Same-family Button"]
    F --> H["Same-family Checkbox"]
    G --> I["Screen.show()"]
    H --> I
~~~

`Main` or the application startup code is the **composition root**, where the concrete factory is selected from configuration. Afterward, `Screen` only knows `GUIFactory`, `Button`, and `Checkbox`. Using **the same factory instance** for both creation calls centralizes the family-selection rule in one place.

`Objects.requireNonNull(...)` in `Screen` provides clear error messages if client code receives a `null` factory or product. This is a defensive check added to the example, not an automatic rule provided by Abstract Factory itself.

## 8. What can the `createButton()` and `createCheckbox()` contract enforce?

An interface declaration creates certain compile-time constraints, but it cannot express every business rule.

| Rule | Checkable by a Java interface? | How to guarantee |
| --- | --- | --- |
| `createButton()` can be called through `GUIFactory` | Yes | Method signature in the interface |
| Result of `createButton()` is compatible with `Button` | Yes | Return type `Button` |
| `createCheckbox()` is compatible with `Checkbox` | Yes | Return type `Checkbox` |
| Concrete factory must provide both methods | Yes, for concrete classes | `implements GUIFactory` |
| Both products actually belong to the same family | No | Correct implementation and unit tests |
| Both methods never return `null` | No | Contract convention, runtime checks, and tests |
| Each call must create a new instance | No | Commit to and test only if required by the application |

For instance, return conventions can be stated in the Javadoc of `GUIFactory`:

~~~java
/**
 * Creates a Button and Checkbox belonging to the same UI family.
 * Each method returns a non-null object.
 * Object lifetime is determined by the implementation.
 */
public interface GUIFactory {
    Button createButton();
    Checkbox createCheckbox();
}
~~~

Javadoc clarifies **design intent**, though the Java compiler does not automatically turn "non-null" into a runtime check. If using `@NonNull` annotations from a static analysis library, enforcement depends on the tool and project configuration.

A simple JUnit test can illustrate the contract:

~~~java
// Code inside a @Test method, with appropriate JUnit imports.
GUIFactory factory = new WindowsFactory();

Button button = factory.createButton();
Checkbox checkbox = factory.createCheckbox();

assertNotNull(button);
assertNotNull(checkbox);
assertTrue(button instanceof WindowsButton);
assertTrue(checkbox instanceof WindowsCheckbox);
~~~

Concrete type checks are appropriate when the Windows → `WindowsButton`/`WindowsCheckbox` mapping is an explicit design commitment. If the system allows wrappers or decorators, prefer testing observable behavior and compatibility between the two products. This is only a **test snippet illustration**, not a complete test suite for the lesson.

## 9. Design options when extending `GUIFactory`

### 9.1. Adding a new product family

If Linux support is needed, you can add `LinuxButton`, `LinuxCheckbox`, and `LinuxFactory implements GUIFactory`. **The `GUIFactory` signature does not need to change** when only adding a new variant, because both methods still create `Button` and `Checkbox`. The concrete factory selector in `FactorySelector` needs to recognize the Linux platform.

### 9.2. Adding a new product type

Suppose the UI needs to add a `TextField`. Adding it:

~~~java
public interface GUIFactory {
    Button createButton();
    Checkbox createCheckbox();
    TextField createTextField();
}
~~~

requires all concrete factories implementing `GUIFactory` to provide a corresponding `createTextField()`, otherwise they will fail to compile. This is the **primary trade-off** of Abstract Factory: it is easy to add a *new product family*, but adding a *new product type* affects every factory.

The snippet above is an **illustrative extension**: `TextField` was not declared in the runnable code from earlier sections. Do not add that line to `GUIFactory.java` in the current example unless you also have the `TextField` interface and implementations.

### 9.3. Parameters when creating products

If each button needs a different label, you could design:

~~~java
public interface GUIFactory {
    Button createButton(String label);
    Checkbox createCheckbox(boolean initiallyChecked);
}
~~~

This is an **alternative contract**, not a version to merge directly into the code above. With this approach, all concrete factories and call sites must update their signatures. Parameters like `label` or `initiallyChecked` describe data for **each product**, while the Windows/macOS variant is still decided by the concrete factory instance.

### 9.4. A factory does not necessarily create a new instance every time

The name `createButton()` suggests object creation, yet the interface itself **does not require** calling `new` on every invocation. A concrete factory can return a shared product if that fits the contract and product lifecycle. However, stateful GUI objects such as `Checkbox` should generally not be shared across screens if they need independent state. In the example code, both factories create a new instance on each call.

### 9.5. Do not let the factory become a place for all business logic

`GUIFactory` should only be responsible for **providing products of the same family**. Do not put login logic, data persistence, navigation management, or general screen operations into it. When the abstraction bloats or factories can only support a small subset of methods, revisit the product-family boundaries and interface segregation.

## 10. Common mistakes when declaring `GUIFactory`

| Declaration or usage | Problem | Fix |
| --- | --- | --- |
| `WindowsButton createButton();` in `GUIFactory` | Interface depends directly on one platform | Return `Button` |
| `Object createCheckbox();` | Loses the product type contract; clients must cast | Return `Checkbox` |
| Declaring only `createButton()` | Factory does not yet provide the full needed product family | Add `createCheckbox()` |
| Calling `new WindowsButton()` inside `Screen` | Client code depends on an implementation again | Call `factory.createButton()` |
| Repeating `switch(platform)` on every screen | Scatters variant selection decisions | Choose the factory at the composition root |
| `WindowsFactory` returns `MacCheckbox` | Products belong to different families even though signatures match | Fix the implementation and add tests |
| Every creation method takes an independent `platform` argument | Can accidentally mix variants | Use a single pre-selected factory |
| Assuming the interface guarantees non-null results | Java does not enforce that invariant | Document it, add runtime checks, and write unit tests |

Distinguish two commonly confused concepts: **`GUIFactory` is an Abstract Factory**, meaning an interface containing methods to create **multiple related product types**. `createButton()` and `createCheckbox()` are the creation operations of Abstract Factory; simply naming methods `create...` does not turn the whole design into the **Factory Method** pattern. Factory Method is a separate pattern that typically uses inheritance to decide which object gets created.

## 11. Practice exercises

**Exercise 1 — Fill in the missing signatures.** Assume interfaces `Button` and `Checkbox` already exist. Fill in the blanks so `GUIFactory` creates both product types without depending on Windows/macOS:

~~~java
public interface GUIFactory {
    // TODO: Declare method to create Button.
    // TODO: Declare method to create Checkbox.
}
~~~

The core solution is `Button createButton();` and `Checkbox createCheckbox();`.

**Exercise 2 — Spot the signature flaw.** Which goal does the following snippet violate?

~~~java
public interface GUIFactory {
    WindowsButton createButton();
    Checkbox createCheckbox();
}
~~~

Hint: `WindowsButton` is a concrete class specific to one platform. It forces `MacFactory` to match a Windows-tied return type, contradicting the goal of abstracting product families.

**Exercise 3 — Add a concrete factory.** Suppose `LinuxFactory` must be supported. Create `LinuxButton implements Button`, `LinuxCheckbox implements Checkbox`, and `LinuxFactory implements GUIFactory`. Then add the Linux case to `FactorySelector`. Neither signature in `GUIFactory` needs to change.

**Exercise 4 — Identify responsibilities.** Given the flow `Main → FactorySelector → GUIFactory → Screen`, identify where to place (a) the platform-selection conditional; (b) `new WindowsCheckbox()`; (c) `checkbox.setChecked(true)`. Hint: respectively, the configuration/factory-selection point, `WindowsFactory`, and product-consuming client code.

## 12. Checklist before finalizing the declaration

- [ ] `Button` and `Checkbox` interfaces exist and express **two distinct product types**.
- [ ] `GUIFactory` is an interface using `Button` and `Checkbox` as return types.
- [ ] `Button createButton();` and `Checkbox createCheckbox();` are properly declared.
- [ ] `GUIFactory` does not mention concrete classes `WindowsButton`, `MacCheckbox`, or platforms in either method signature.
- [ ] Each concrete factory implements **both methods** and returns products from the same family.
- [ ] Client code receives a `GUIFactory` and does not select constructors by platform itself.
- [ ] Contracts for `null`, lifecycle, parameters, and verifying family consistency are clearly defined.
- [ ] You can distinguish **adding a new family** from **adding a new product type** when considering extensibility.

**Remember:** The core of this lesson is declaring `GUIFactory` as follows:

~~~java
public interface GUIFactory {
    Button createButton();
    Checkbox createCheckbox();
}
~~~

The two methods serve as unified **creation points for product types**; selecting Windows, macOS, or another variant belongs to the concrete factory supplied to client code. This is the foundation for implementing Abstract Factory in Java in accordance with depending on abstractions.
