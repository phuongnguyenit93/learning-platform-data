# Adding a Product Interface and Creation Method in AbstractFactory

> **Chapter:** Adding Product Types  
> **Module:** `SOFTWARE_DESIGN_DESIGN_PATTERN_CREATIONAL_ABSTRACT_FACTORY` — Learning about Abstract Factory in Design Patterns.  
> **Goal:** Know how to add **a new product type** to an object family, understand why the *product interface* and the `AbstractFactory` contract must be extended, and evaluate the impact on *concrete factories* and client code.

## 1. Context: from two product types to three

A cross-platform UI application provides two widget families:

- **Windows:** `WindowsButton` and `WindowsCheckbox`.
- **macOS:** `MacButton` and `MacCheckbox`.

Each screen uses a `GUIFactory` object to request products of the same family. Initially, the factory contract has only two methods:

```java
interface Button {
    void render();
}

interface Checkbox {
    void render();
}

interface GUIFactory {
    Button createButton();
    Checkbox createCheckbox();
}
```

As a result, the login screen can create a button and a checkbox without needing to know the OS-specific concrete classes:

```java
Button loginButton = factory.createButton();
Checkbox rememberMe = factory.createCheckbox();
```

A new requirement arrives: the screen needs to add a **username input field** (`TextField`), which must still match the style of the current operating system. If the screen's Button and Checkbox belong to the Windows family, TextField must also be `WindowsTextField`; similarly for the macOS family.

| UI Family | Button | Checkbox | New TextField |
| --- | --- | --- | --- |
| Windows | `WindowsButton` | `WindowsCheckbox` | `WindowsTextField` |
| macOS | `MacButton` | `MacCheckbox` | `MacTextField` |

This is the operation of **adding a product type** to each family. It differs from **adding a product family** (such as Linux):

| Extension Direction | Change in Matrix | Main Impact |
| --- | --- | --- |
| Adding Linux family | Add a **row** with `LinuxButton`, `LinuxCheckbox`… | Create a Linux factory and Linux products |
| Adding TextField type | Add a **column** with `WindowsTextField`, `MacTextField`… | Extend the factory contract and update **every existing factory** |

This difference explains an important trade-off of Abstract Factory: the pattern is very convenient when selecting an entire **product family**, whereas adding a **product type** can cause changes across many classes.

## 2. Step 1 — Define the new product interface

First, identify **the common operations that client code needs from TextField**, without putting Windows or macOS details into the contract.

```java
interface TextField {
    void render();
    void setText(String text);
    String getText();
}
```

Meaning of each method:

- `render()`: demonstrates the rendering capability of the input field.
- `setText(String)`: updates the string entered by the user.
- `getText()`: reads back the current value.

In a real application, the widget might need text-change events, focus handling, data validation, or accessibility attributes. This example keeps only three common operations to highlight the object creation structure.

You **do not** need to modify `Button` or `Checkbox` just because `TextField` is added. Each *product interface* represents one **product type**, while coordinating multiple types of the same family is the factory's responsibility.

### Identifying what is allowed to vary

The two implementations `WindowsTextField` and `MacTextField` can differ in rendering, skinning, focus, or OS integration. However, both must conform to `TextField` so that screen code can use a single common type.

This is the key abstraction boundary:

```text
Screen code -> TextField (shared contract)
                      ^
           +----------+----------+
           |                     |
    WindowsTextField         MacTextField
```

## 3. Step 2 — Create the new concrete product for each family

Once `TextField` exists, add an implementation for **each supported family**:

```java
final class WindowsTextField implements TextField {
    private String text = "";

    @Override
    public void render() {
        System.out.println("Windows TextField: " + text);
    }

    @Override
    public void setText(String text) {
        this.text = java.util.Objects.requireNonNull(text);
    }

    @Override
    public String getText() {
        return text;
    }
}

final class MacTextField implements TextField {
    private String text = "";

    @Override
    public void render() {
        System.out.println("macOS TextField: " + text);
    }

    @Override
    public void setText(String text) {
        this.text = java.util.Objects.requireNonNull(text);
    }

    @Override
    public String getText() {
        return text;
    }
}
```

Both classes implement `TextField`, so the client can use `setText()` and `getText()` through the interface. They differ in rendering to simulate platform style. The `System.out.println` statements are **only a simulation**, not a real GUI rendering library.

If a family currently supports Button and Checkbox but does not yet have TextField, that family is **incomplete** under the newly extended contract.

## 4. Step 3 — Add the creation method to AbstractFactory

Add `createTextField()` to the same interface that declares `createButton()` and `createCheckbox()`:

```java
interface GUIFactory {
    Button createButton();
    Checkbox createCheckbox();

    // New method: third product of the same UI family
    TextField createTextField();
}
```

This contract specifies that **every concrete factory conforming to `GUIFactory` must know how to create all three product types**. The method returns the `TextField` interface rather than a concrete type like `WindowsTextField`, so the client does not have to be OS-aware.

Next, extend each concrete factory:

```java
final class WindowsFactory implements GUIFactory {
    @Override
    public Button createButton() {
        return new WindowsButton();
    }

    @Override
    public Checkbox createCheckbox() {
        return new WindowsCheckbox();
    }

    @Override
    public TextField createTextField() {
        return new WindowsTextField();
    }
}

final class MacFactory implements GUIFactory {
    @Override
    public Button createButton() {
        return new MacButton();
    }

    @Override
    public Checkbox createCheckbox() {
        return new MacCheckbox();
    }

    @Override
    public TextField createTextField() {
        return new MacTextField();
    }
}
```

Points to check during review:

1. `WindowsFactory.createTextField()` returns `WindowsTextField`.
2. `MacFactory.createTextField()` returns `MacTextField`.
3. The factory **does not re-select the platform per method**: the factory object is chosen upfront, and every creation method on it belongs to the same family.
4. All implementations of `GUIFactory` in the codebase are updated.

If you accidentally return `new MacTextField()` from `WindowsFactory`, the code still compiles because both are `TextField`, yet **the same-family invariant is violated**. Therefore, in addition to return-type checks, you need tests for product-family consistency.

## 5. Step 4 — Use the new product in the client

The login screen holds the `GUIFactory` reference that the application selected once:

```java
final class LoginForm {
    private final Button loginButton;
    private final Checkbox rememberMe;
    private final TextField username;

    LoginForm(GUIFactory factory) {
        loginButton = factory.createButton();
        rememberMe = factory.createCheckbox();
        username = factory.createTextField();
    }

    void show() {
        username.setText("alice");
        username.render();
        rememberMe.render();
        loginButton.render();
    }
}
```

The client depends only on three **product interfaces** and one **factory interface**. When instantiating `new LoginForm(new WindowsFactory())`, all three products belong to the Windows family; when passing `new MacFactory()`, they belong to the macOS family.

A screen that does not yet need TextField can still call only the two old methods. **Not every client is required to use the new product**, but every implementation of the extended factory contract must provide a way to create it.

## 6. Complete compilable Java example

The example below gathers all components into **a single file** so you can verify the flow from factory to client. Nested classes are used solely to make the example self-contained; in a real project, interfaces and concrete classes usually reside in separate files.

Save the file as `AddingProductTypeDemo.java`:

```java
public class AddingProductTypeDemo {
    interface Button {
        void render();
    }

    interface Checkbox {
        void render();
    }

    // New product interface
    interface TextField {
        void render();
        void setText(String text);
        String getText();
    }

    // Abstract factory: add method for the new product type
    interface GUIFactory {
        Button createButton();
        Checkbox createCheckbox();
        TextField createTextField();
    }

    static final class WindowsButton implements Button {
        public void render() {
            System.out.println("Windows Button");
        }
    }

    static final class WindowsCheckbox implements Checkbox {
        public void render() {
            System.out.println("Windows Checkbox");
        }
    }

    static final class WindowsTextField implements TextField {
        private String text = "";

        public void render() {
            System.out.println("Windows TextField: " + text);
        }

        public void setText(String text) {
            this.text = java.util.Objects.requireNonNull(text);
        }

        public String getText() {
            return text;
        }
    }

    static final class MacButton implements Button {
        public void render() {
            System.out.println("macOS Button");
        }
    }

    static final class MacCheckbox implements Checkbox {
        public void render() {
            System.out.println("macOS Checkbox");
        }
    }

    static final class MacTextField implements TextField {
        private String text = "";

        public void render() {
            System.out.println("macOS TextField: " + text);
        }

        public void setText(String text) {
            this.text = java.util.Objects.requireNonNull(text);
        }

        public String getText() {
            return text;
        }
    }

    static final class WindowsFactory implements GUIFactory {
        public Button createButton() {
            return new WindowsButton();
        }

        public Checkbox createCheckbox() {
            return new WindowsCheckbox();
        }

        public TextField createTextField() {
            return new WindowsTextField();
        }
    }

    static final class MacFactory implements GUIFactory {
        public Button createButton() {
            return new MacButton();
        }

        public Checkbox createCheckbox() {
            return new MacCheckbox();
        }

        public TextField createTextField() {
            return new MacTextField();
        }
    }

    static final class LoginForm {
        private final Button loginButton;
        private final Checkbox rememberMe;
        private final TextField username;

        LoginForm(GUIFactory factory) {
            this.loginButton = factory.createButton();
            this.rememberMe = factory.createCheckbox();
            this.username = factory.createTextField();
        }

        void show() {
            username.setText("alice");
            username.render();
            rememberMe.render();
            loginButton.render();
        }
    }

    public static void main(String[] args) {
        System.out.println("=== Windows ===");
        new LoginForm(new WindowsFactory()).show();

        System.out.println("=== macOS ===");
        new LoginForm(new MacFactory()).show();
    }
}
```

Compile and run with the JDK:

```bash
javac AddingProductTypeDemo.java
java AddingProductTypeDemo
```

Expected output:

```text
=== Windows ===
Windows TextField: alice
Windows Checkbox
Windows Button
=== macOS ===
macOS TextField: alice
macOS Checkbox
macOS Button
```

Observe: inside `LoginForm`, there is no `if` branch selecting Windows/macOS and no direct instantiation of `WindowsTextField` or `MacTextField`. The concrete factory decides which variant is created.

## 7. Diagram of the product-creation contract change

```mermaid
classDiagram
    direction TB
    class GUIFactory {
        <<interface>>
        +createButton() Button
        +createCheckbox() Checkbox
        +createTextField() TextField
    }
    class WindowsFactory {
        +createButton() Button
        +createCheckbox() Checkbox
        +createTextField() TextField
    }
    class MacFactory {
        +createButton() Button
        +createCheckbox() Checkbox
        +createTextField() TextField
    }
    class TextField {
        <<interface>>
        +render() void
        +setText(String) void
        +getText() String
    }
    class WindowsTextField
    class MacTextField
    GUIFactory <|.. WindowsFactory
    GUIFactory <|.. MacFactory
    TextField <|.. WindowsTextField
    TextField <|.. MacTextField
    WindowsFactory ..> WindowsTextField : creates
    MacFactory ..> MacTextField : creates
```

The diagram highlights the new relationship: `createTextField()` is declared **once** in `GUIFactory`, but **every concrete factory** must implement how to create the TextField for its own family. The two existing product interfaces (`Button`, `Checkbox`) and their corresponding creation methods still exist.

## 8. Impact of changing the AbstractFactory contract

Adding an abstract method to `GUIFactory` is an **API contract** change, so you must consider its impact on implementing classes.

| Component | Change required? | Explanation |
| --- | --- | --- |
| `TextField` | Yes, newly created | Defines the shared operations |
| `WindowsTextField` and `MacTextField` | Yes, newly created | Product implementations for each family |
| `GUIFactory` | Yes | Add `createTextField()` |
| `WindowsFactory`, `MacFactory` | Yes | Implement the new method, returning the right family |
| `Button` and `Checkbox` | No | Requirements for the two existing product types are unchanged |
| Clients wanting to use TextField | Yes | Call the factory to obtain the new product |
| Clients only using Button/Checkbox | Not necessarily | Existing calls continue using the old contract |

### Compile-time impact

In Java, if `createTextField()` is declared as an **abstract method** on the interface, every concrete class that `implements GUIFactory` must provide an implementation. When recompiling an un-updated old factory, the compiler may report an error similar to:

```text
WindowsFactory is not abstract and does not override
abstract method createTextField() in GUIFactory
```

This is a useful signal for finding factories that have not completed the upgrade. However, it is also a risk for systems with plugins, libraries, or factories maintained by other teams: they must update their implementations to compile against the new interface. With older compiled binaries, calling the new method on an implementation that lacks the corresponding method can result in an `AbstractMethodError` at runtime. Therefore, adding an abstract method must not be treated as a change that is completely compatible with all external implementations.

### Should you use a `default` method to avoid modifying old factories?

An easy idea to think of is:

```java
interface GUIFactory {
    Button createButton();
    Checkbox createCheckbox();

    default TextField createTextField() {
        throw new UnsupportedOperationException(
                "TextField is not supported");
    }
}
```

This approach may allow old factories to compile without immediately implementing the new method, but it **weakens the contract's promise**: a client calling `createTextField()` can receive an exception instead of a valid product. If every UI family is required to have a TextField, the clearer approach is to require factories to provide it in full and test them.

In large systems that need gradual rollout or third-party compatibility, you can consider an extended interface such as `GUIFactoryWithTextField extends GUIFactory`, an adapter, or a capability-checking mechanism. In return, client code must handle the difference between factories that have and do not have the new product type. This is an **API-boundary design decision**, not a default requirement of Abstract Factory.

## 9. Testing after adding a product type

Confirming that the code compiles is not enough: if `WindowsFactory` mistakenly creates `MacTextField`, Java still accepts the `TextField` return type. Testing should cover both **product family structure** and **behavior of the new product**.

### Testing family correctness

Suppose the concrete classes in the Java example are placed in the same file as in Section 6. You can add the following check to `main` or a dedicated test method:

```java
GUIFactory windows = new WindowsFactory();
GUIFactory mac = new MacFactory();

if (!(windows.createButton() instanceof WindowsButton)
        || !(windows.createCheckbox() instanceof WindowsCheckbox)
        || !(windows.createTextField() instanceof WindowsTextField)) {
    throw new AssertionError("WindowsFactory creates mixed families");
}

if (!(mac.createButton() instanceof MacButton)
        || !(mac.createCheckbox() instanceof MacCheckbox)
        || !(mac.createTextField() instanceof MacTextField)) {
    throw new AssertionError("MacFactory creates mixed families");
}
```

This is a check intended for internal factory implementations, where concrete classes can be known. **Production client code should not need to use `instanceof`** to pick platform-specific logic; doing so defeats the purpose of decoupling from concrete classes.

### Testing the shared contract

TextFields across all families must preserve text values through the same operations:

```java
TextField[] fields = {
    new WindowsFactory().createTextField(),
    new MacFactory().createTextField()
};

for (TextField field : fields) {
    field.setText("user@example.com");
    if (!"user@example.com".equals(field.getText())) {
        throw new AssertionError("TextField contract violated");
    }
}
```

In a real GUI application, continue testing input handling, focus, field labels, keyboard navigation, disabled state, and platform-specific conventions. Those tests differ from factory-structure tests, yet all are necessary when shipping a feature to production.

### Review checklist when adding a product type

1. Is there a new *product interface* that accurately describes shared behavior without platform dependencies?
2. Does each supported family have a corresponding concrete product?
3. Does the creation method in `AbstractFactory` return the **shared interface**?
4. Have all concrete factories implemented the new method and do they create the **right family**?
5. Does the client obtain products through the supplied factory rather than calling `new` directly per platform?
6. Do systems using the factory interface from libraries/plugins need coordinated upgrades?
7. Do same-family tests and new-product contract tests cover every concrete factory?

## 10. Common mistakes

### Mistake 1 — Only creating the new classes and forgetting to declare them in the factory

Having `WindowsTextField` and `MacTextField` is not enough if the screen still has to write:

```java
TextField field = isWindows
        ? new WindowsTextField()
        : new MacTextField();
```

This puts the variant-selection decision back into the client. To preserve the Abstract Factory structure, add `createTextField()` to the factory contract and let the concrete factory decide.

### Mistake 2 — Returning a concrete class from the factory interface

```java
// Wrong abstraction level for a factory shared across multiple families:
WindowsTextField createTextField();
```

If the method above is placed in `GUIFactory`, it accidentally binds the entire factory to the Windows family. The proper contract must be:

```java
TextField createTextField();
```

A concrete factory may use a more specific covariant return type when validly overriding in Java, but **the shared interface** should still declare the abstract product type.

### Mistake 3 — Updating one factory and forgetting the other

`WindowsFactory` having `createTextField()` does not mean `MacFactory` is complete. With abstract methods, omissions can be caught on recompilation, whereas with `default` methods or adapters, runtime risks must be tested.

### Mistake 4 — Mistakenly creating a product from another family

```java
// Wrong for consistency, even though the TextField type matches:
public TextField createTextField() {
    return new MacTextField(); // placed inside WindowsFactory
}
```

A factory must create all products belonging to **the same family**, because that is the reason for using Abstract Factory in the first place.

### Mistake 5 — Growing the factory too large

If every new feature forces adding a method to one central interface, the number of product types can make the factory unwieldy. Group products that **truly have a family relationship and need to be selected together**. Independent products may be better suited to separate factories or a different object-creation strategy.

## 11. Practice: adding another product type

Suppose a new design requires adding `Slider` to adjust volume. Implement it step by step:

1. Create the `Slider` interface with `render()`, `setValue(int)`, and `getValue()`; enforce a value rule from 0 to 100.
2. Create `WindowsSlider` and `MacSlider` implementing the same interface, enforcing the value constraint themselves.
3. Add `Slider createSlider()` to `GUIFactory`.
4. Update `WindowsFactory` and `MacFactory` to return the matching same-family implementation.
5. In the Settings screen, obtain Slider from the existing factory instead of checking the operating system yourself.
6. Write tests for setting 0, 100, and out-of-range values for both families; verify that Slider belongs to the same family as Button and Checkbox.

**Reflection questions:**

- Why is simply adding `WindowsSlider` and `MacSlider` not enough for the client to use them via Abstract Factory?
- When adding `createSlider()`, which concrete factories are affected?
- Why does adding a new product type usually require more changes than adding a new family in an Abstract Factory architecture?
- When should a large factory be split into smaller factories?

## 12. Key points to remember

When adding **a product type** to Abstract Factory, trace all four links in the chain:

```text
New product interface (TextField)
              |
              v
Concrete products for each family
    WindowsTextField / MacTextField
              |
              v
AbstractFactory adds createTextField()
              |
              v
Every ConcreteFactory implements createTextField()
              |
              v
Client receives TextField from the selected factory
```

The relationships between the steps matter more than concrete class names: **the product interface** defines what the client can do with a widget type; **the creation method on AbstractFactory** commits every family to providing that widget; **the concrete factory** fulfills that commitment with a same-family variant. If any link is missing, the system risks failing to compile, lacking full support for the new product type, or losing consistency among objects.
