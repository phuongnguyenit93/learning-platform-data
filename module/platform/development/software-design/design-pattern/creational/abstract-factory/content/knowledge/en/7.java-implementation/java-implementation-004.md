# Implementing the `LightButton`, `LightCheckbox`, and `LightGUIFactory` Family

## 1. Practice goal

In the **Abstract Factory** module under *Creational Design Patterns*, a factory does not merely create an arbitrary object—it can provide **multiple related product types**. This lesson implements a **Light**-styled UI family in Java, consisting of:

- `LightButton`: a button styled for the light theme.
- `LightCheckbox`: a checkbox styled for the light theme.
- `LightGUIFactory`: a factory capable of creating **both product types** above together.

The goal is not only to write these classes with valid Java syntax. You should understand why `LightButton` and `LightCheckbox` are considered **the same family**, the roles of the `Button`, `Checkbox`, and `GUIFactory` interfaces, and how the client uses this product set without directly instantiating Light classes.

Practical scenario: an application has a settings screen with a `Save` button and an `Enable auto-save` checkbox. When the user selects the light theme, **both components** must follow rendering rules compatible with the Light theme.

> The example uses character strings to simulate UI rendering and runs with plain JDK. These are **not real Swing/JavaFX windows**. Moving to a real GUI library changes the product implementations, while the responsibility boundaries of Abstract Factory remain similar.

## 2. Identifying pattern components

| Role | Class/Interface | Responsibility |
| --- | --- | --- |
| **Abstract Product** | `Button` | Declares shared behavior needed by the client to display a button. |
| **Abstract Product** | `Checkbox` | Declares shared behavior needed by the client to display a checkbox. |
| **Concrete Product** | `LightButton` | Implements `Button` in the Light style. |
| **Concrete Product** | `LightCheckbox` | Implements `Checkbox` in the Light style. |
| **Abstract Factory** | `GUIFactory` | Declares methods that supply `Button` and `Checkbox`. |
| **Concrete Factory** | `LightGUIFactory` | Supplies the matching pair of products from the Light family. |
| **Client** | `SettingsPanel` | Requests products through `GUIFactory` and uses them via interfaces. |
| **Composition root** | `Main` | Selects the concrete factory and passes it to the client. |

Relationship diagram:

```mermaid
classDiagram
    direction TB
    class Button {
        <<interface>>
        +render(String caption) String
    }
    class Checkbox {
        <<interface>>
        +render(String caption, boolean checked) String
    }
    class GUIFactory {
        <<interface>>
        +createButton() Button
        +createCheckbox() Checkbox
    }
    class LightButton {
        +render(String caption) String
    }
    class LightCheckbox {
        +render(String caption, boolean checked) String
    }
    class LightGUIFactory {
        +createButton() Button
        +createCheckbox() Checkbox
    }
    class SettingsPanel {
        -saveButton Button
        -autoSaveCheckbox Checkbox
        +show() void
    }
    class Main

    Button <|.. LightButton
    Checkbox <|.. LightCheckbox
    GUIFactory <|.. LightGUIFactory
    LightGUIFactory ..> LightButton : creates
    LightGUIFactory ..> LightCheckbox : creates
    SettingsPanel --> GUIFactory : receives
    SettingsPanel --> Button : uses
    SettingsPanel --> Checkbox : uses
    Main ..> LightGUIFactory : selects
    Main ..> SettingsPanel : creates
```

**Product type** and **product family** are two distinct concepts:

- `LightButton` and a `DarkButton` *if added later* belong to the same `Button` **type**, yet belong to two different **families**.
- `LightButton` and `LightCheckbox` belong to the same **Light family**, even though they are two distinct product types.

This is why the factory declares **two methods**, `createButton()` and `createCheckbox()`: it is responsible for supplying **a set of related products** to the client.

## 3. Complete implementation in a single Java file

To copy and run right away, create a `Main.java` file with the following contents. The code uses standard Java and requires no Maven, Gradle, or external libraries.

```java
// Main.java
import java.util.Objects;

// 1. Abstract Products: shared contracts across themes.
interface Button {
    String render(String caption);
}

interface Checkbox {
    String render(String caption, boolean checked);
}

// 2. Abstract Factory: creates a family consisting of Button and Checkbox.
interface GUIFactory {
    Button createButton();

    Checkbox createCheckbox();
}

// 3. Concrete Product: Light-styled button.
final class LightButton implements Button {
    @Override
    public String render(String caption) {
        return "[Light] Button: [ " + caption + " ]";
    }
}

// 4. Concrete Product: Light-styled checkbox.
final class LightCheckbox implements Checkbox {
    @Override
    public String render(String caption, boolean checked) {
        String mark = checked ? "x" : " ";
        return "[Light] Checkbox: [" + mark + "] " + caption;
    }
}

// 5. Concrete Factory: supplies both products from the Light family.
final class LightGUIFactory implements GUIFactory {
    @Override
    public Button createButton() {
        return new LightButton();
    }

    @Override
    public Checkbox createCheckbox() {
        return new LightCheckbox();
    }
}

// 6. Client: does not directly depend on LightButton/LightCheckbox.
final class SettingsPanel {
    private final Button saveButton;
    private final Checkbox autoSaveCheckbox;

    SettingsPanel(GUIFactory factory) {
        Objects.requireNonNull(factory, "factory");
        this.saveButton = factory.createButton();
        this.autoSaveCheckbox = factory.createCheckbox();
    }

    void show() {
        System.out.println(saveButton.render("Save"));
        System.out.println(
                autoSaveCheckbox.render("Enable auto-save", true));
    }
}

// 7. Composition root: where the application selects the concrete factory.
public class Main {
    public static void main(String[] args) {
        GUIFactory factory = new LightGUIFactory();
        SettingsPanel panel = new SettingsPanel(factory);
        panel.show();
    }
}
```

### 3.1. Running the program

A JDK with `javac` and `java` is required. Save the code into `Main.java`, open a terminal in the directory containing the file, and run:

```bash
javac Main.java
java Main
```

Expected output:

```text
[Light] Button: [ Save ]
[Light] Checkbox: [x] Enable auto-save
```

The program executes end-to-end as follows:

1. `Main` instantiates `LightGUIFactory` and holds the reference as `GUIFactory`.
2. `Main` passes the factory to `SettingsPanel`'s constructor.
3. `SettingsPanel` calls `factory.createButton()` and receives an actual `LightButton` object.
4. `SettingsPanel` calls `factory.createCheckbox()` and receives an actual `LightCheckbox` object.
5. `SettingsPanel.show()` calls `render()` on both product interfaces; the concrete product methods produce the Light display strings.

Using the `Button` and `Checkbox` types in the client does not "lose" the Light implementation. When a method is invoked, Java executes the appropriate implementation on the actual object.

## 4. Examining each Light class closely

### 4.1. Why `LightButton implements Button`?

`LightButton` implements the `Button` contract:

```java
interface Button {
    String render(String caption);
}

final class LightButton implements Button {
    @Override
    public String render(String caption) {
        return "[Light] Button: [ " + caption + " ]";
    }
}
```

`Button` describes **the capability the client needs**: pass in a caption and obtain the button's representation. It does not prescribe theme, size, or UI library.

`LightButton` provides the Light-specific rendering. In a real UI framework, the method or product class might build a component with a light background, dark text, and suitable border. In this example, the `[Light]` prefix and `[ ... ]` brackets serve as a simple representation to make the theme choice clearly visible.

If a Dark theme is added later, `SettingsPanel` can still call `Button.render()`; only the supplied concrete product class will differ.

### 4.2. Why `LightCheckbox implements Checkbox`?

`LightCheckbox` is responsible for rendering a checkbox with its state:

```java
final class LightCheckbox implements Checkbox {
    @Override
    public String render(String caption, boolean checked) {
        String mark = checked ? "x" : " ";
        return "[Light] Checkbox: [" + mark + "] " + caption;
    }
}
```

- When `checked = true`, the checkbox is represented with `[x]`.
- When `checked = false`, the checkbox is represented with `[ ]`.
- The `[Light]` prefix distinguishes the family when running the simulation program.

`Checkbox` and `Button` both have a `render()` method, but with different parameters because the two component types have different responsibilities. Abstract Factory **does not require all product types to share the same interface**; it requires the factory to be able to supply multiple related product types.

### 4.3. Role of `LightGUIFactory`

`LightGUIFactory` implements the `GUIFactory` contract:

```java
final class LightGUIFactory implements GUIFactory {
    @Override
    public Button createButton() {
        return new LightButton();
    }

    @Override
    public Checkbox createCheckbox() {
        return new LightCheckbox();
    }
}
```

These two `new` expressions determine which variants are created. If client code needs another `Button`, it does not need to know `LightButton`'s constructor; the client simply requests one via `createButton()`. Even though the `GUIFactory` interface returns the general types `Button` and `Checkbox`, the concrete factory remains responsible for supplying **a same-family pair**.

In the sample code, each call to `createButton()` or `createCheckbox()` creates a new object. That is an **implementation decision**, not a constraint of Abstract Factory. For immutable products, a factory can return a cached object; for products with per-screen state, creating a new one is usually more appropriate.

### 4.4. Why does the client receive `GUIFactory` via its constructor?

`SettingsPanel` stores the two products created by the factory:

```java
SettingsPanel(GUIFactory factory) {
    Objects.requireNonNull(factory, "factory");
    this.saveButton = factory.createButton();
    this.autoSaveCheckbox = factory.createCheckbox();
}
```

The client **does not write**:

```java
// Hardcodes products into the client; not used in the main example.
this.saveButton = new LightButton();
this.autoSaveCheckbox = new LightCheckbox();
```

Depending on the interface provides two concrete benefits:

1. **Swapping product families:** a factory for another theme can be passed into the exact same `SettingsPanel` constructor without modifying `show()` logic.
2. **Independent testing:** a mock or fake factory can return simple products to test the client. No real theme or real GUI system is needed to verify how products are used.

`Objects.requireNonNull` only checks that the `factory` parameter is non-null. It does not check the products returned by the factory. In production code, the contract should clarify whether the factory is allowed to return `null`; in most cases it should supply a valid product or fail explicitly.

## 5. How is the Light family kept consistent?

A factory for the Light family must satisfy two requirements simultaneously:

| `GUIFactory` method | Return type | Expected concrete product |
| --- | --- | --- |
| `createButton()` | `Button` | `LightButton` |
| `createCheckbox()` | `Checkbox` | `LightCheckbox` |

The Java contract guarantees the **product type**: `createButton()` must return something implementing `Button` and `createCheckbox()` must return something implementing `Checkbox`. However, Java **does not automatically guarantee the family** through those two return types alone.

For example, if a developer accidentally modifies `LightGUIFactory.createCheckbox()` to return a `DarkCheckbox` class (assuming it implements `Checkbox`), the program still compiles. Yet the client receives a Light button and a Dark checkbox, violating the consistent-UI rule.

Therefore, family consistency relies on:

- **Concrete factory responsibility:** the methods in `LightGUIFactory` must choose the Light variants.
- **Client usage:** obtaining both `Button` and `Checkbox` from **the same passed-in factory**.
- **Contract tests:** verifying that each concrete factory returns the variants it advertises.

A factory named `LightGUIFactory` that creates a Light button while returning other products from a different family **fails to fulfill its role**, even though it still implements the `GUIFactory` interface.

## 6. Call flow via sequence diagram

```mermaid
sequenceDiagram
    participant Main
    participant Factory as LightGUIFactory
    participant Panel as SettingsPanel
    participant Button as LightButton
    participant Checkbox as LightCheckbox
    Main->>Factory: new LightGUIFactory()
    Main->>Panel: new SettingsPanel(factory)
    Panel->>Factory: createButton()
    Factory->>Button: new LightButton()
    Button-->>Panel: Button
    Panel->>Factory: createCheckbox()
    Factory->>Checkbox: new LightCheckbox()
    Checkbox-->>Panel: Checkbox
    Main->>Panel: show()
    Panel->>Button: render("Save")
    Button-->>Panel: "[Light] Button: [ Save ]"
    Panel->>Checkbox: render("Enable auto-save", true)
    Checkbox-->>Panel: "[Light] Checkbox: [x] Enable auto-save"
```

The factory creates the products when `SettingsPanel` is instantiated; afterward, `show()` simply uses the stored products. If the application needs to change themes at runtime, it must proactively recreate the products or construct another `SettingsPanel` from the corresponding factory. Simply reassigning an external factory variable does not alter objects already held by the client.

## 7. Verifying results with plain Java

Beyond reading two console lines, you can verify **both the product types** and **rendering behavior** of the Light family. Save a second file named `LightFamilyCheck.java` in the same directory as `Main.java`:

```java
// LightFamilyCheck.java
public class LightFamilyCheck {
    public static void main(String[] args) {
        GUIFactory factory = new LightGUIFactory();

        Button button = factory.createButton();
        Checkbox checkbox = factory.createCheckbox();

        if (!(button instanceof LightButton)) {
            throw new AssertionError("Expected LightButton");
        }

        if (!(checkbox instanceof LightCheckbox)) {
            throw new AssertionError("Expected LightCheckbox");
        }

        if (!"[Light] Button: [ Save ]".equals(button.render("Save"))) {
            throw new AssertionError("Unexpected LightButton output");
        }

        if (!"[Light] Checkbox: [x] Enable auto-save"
                .equals(checkbox.render("Enable auto-save", true))) {
            throw new AssertionError("Unexpected checked state");
        }

        if (!"[Light] Checkbox: [ ] Enable auto-save"
                .equals(checkbox.render("Enable auto-save", false))) {
            throw new AssertionError("Unexpected unchecked state");
        }

        System.out.println("Light family: PASS");
    }
}
```

Compile and run:

```bash
javac Main.java LightFamilyCheck.java
java LightFamilyCheck
```

Expected output when all conditions pass:

```text
Light family: PASS
```

If any condition fails, the program throws `AssertionError` and does not print the PASS message. This is a **manual verification script**, independent of JUnit and not requiring the `-ea` flag (since it calls `throw new AssertionError(...)` directly). In a real project, these checks can be moved into JUnit unit tests with a shared contract test suite for each factory.

Note: `instanceof` checks are appropriate when **testing a concrete factory implementation**. Application logic inside `SettingsPanel` should not need such type checks; if a client frequently branches on concrete products, the separation provided by Abstract Factory is weakened.

## 8. Extending with a new theme while keeping the client unchanged

Suppose the application adds a Dark theme. We will additionally create:

- `DarkButton implements Button`;
- `DarkCheckbox implements Checkbox`;
- `DarkGUIFactory implements GUIFactory`, where `createButton()` returns `DarkButton` and `createCheckbox()` returns `DarkCheckbox`.

Once those three classes exist, the application startup code can select:

```java
// Illustrates an application that has also implemented DarkGUIFactory.
GUIFactory factory = useDarkTheme
        ? new DarkGUIFactory()
        : new LightGUIFactory();
SettingsPanel panel = new SettingsPanel(factory);
panel.show();
```

This is an **illustrative extension snippet**, not part of the runnable program in section 3 since `DarkGUIFactory` and `useDarkTheme` are not yet defined. The key point to notice: `SettingsPanel` continues requesting `Button` and `Checkbox` through the same interfaces; **it does not need Light/Dark selection branches**.

Conversely, if you want to add **a new product type**, such as `Slider`, you must extend `GUIFactory` with a slider creation method and implement it in all concrete factories. Abstract Factory makes adding **a new family** convenient, while adding **a new product type** typically affects the entire factory hierarchy.

## 9. Common mistakes when implementing the Light family

### 9.1. Putting `new LightButton()` directly in the client

If `SettingsPanel` instantiates `LightButton` itself, it becomes locked to the Light theme. Passing a factory into the constructor is only useful when the client actually obtains products from that factory and programs against the shared interfaces.

### 9.2. `LightGUIFactory` creates `LightButton` but forgets `LightCheckbox`

If `GUIFactory` declares both `createButton()` and `createCheckbox()`, a concrete class must implement **both** methods (unless declared abstract). Omitting a method causes a compilation error. This is Java's mechanism for ensuring a factory provides all **product types** required by the contract.

### 9.3. Creating the right product type from the wrong family

`LightGUIFactory.createCheckbox()` must not return `DarkCheckbox` (if such a class exists). Java may not report a type error because both are `Checkbox`. This is a **family-consistency bug**, which must be caught by inspecting the factory implementation and running contract tests.

### 9.4. Assuming a factory must be a singleton

Abstract Factory does not require factories or products to be singletons. `LightGUIFactory` in the example holds no state and creates new products on each call. In real systems, decide on object reuse based on state, resources, UI lifecycle, and thread safety—not based on the design pattern's name.

### 9.5. Putting Light-specific customization logic into the shared interface

Do not force `Button` to declare methods that only make sense for the Light theme, such as `setLightBorderColor()`. Product interfaces should describe **behavior the client needs and all families can satisfy**; details of rendering the light theme belong encapsulated inside `LightButton`.

### 9.6. Confusing the factory with the product

`LightGUIFactory` is not a `Button` or a `Checkbox`. It **supplies products** through `createButton()` and `createCheckbox()`. `LightButton` and `LightCheckbox` are the objects the client actually uses; `SettingsPanel` is the client, and `Main` selects and wires the factory at startup.

## 10. Self-practice

1. Modify `SettingsPanel.show()` to also call `autoSaveCheckbox.render("Enable auto-save", false)`. Predict the output before running; explain why changing the checkbox state does not affect selecting the Light family.
2. Create an additional `Cancel` button by calling `factory.createButton()`. Explain why both buttons are `LightButton` when given the Light factory, even though they are two separate objects.
3. Try replacing checkbox creation in `LightGUIFactory` with a concrete checkbox from another family (after defining that family). Does the compiler report an error? What kind of test catches the problem?
4. Implement the full Dark family yourself and edit **only the factory selection point** in `Main` to switch the theme for the entire screen. Verify that `SettingsPanel` requires no edits.
5. Explain the difference between "`GUIFactory` asks to create a `Checkbox`" and "`LightGUIFactory` decides to provide a `LightCheckbox`."

### Hints for checking your answers

- When passing `false`, `LightCheckbox` prints `[ ]` instead of `[x]`.
- Calling `createButton()` twice with the current implementation creates two distinct `LightButton` instances; both still belong to the Light family.
- A concrete product from another family can still implement `Checkbox` and pass Java type checking; **matching the type does not automatically mean matching the family**.
- Swapping the concrete factory at initialization is enough to switch families if the new factory supplies the proper products and the client depends only on abstractions.

With `LightButton`, `LightCheckbox`, and `LightGUIFactory`, the essence of Abstract Factory becomes clear: **the client requests generic product types, while a concrete factory is responsible for supplying a complete set of products from the same family**. Encapsulating the Light-family choice in a single place makes Java code easier to extend with themes and verify for consistency.
