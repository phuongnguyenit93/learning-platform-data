# Role of ConcreteFactory in Implementing a Specific Product Family

## 1. What Part of the Work Does ConcreteFactory Solve?

In **Abstract Factory** (a creational design pattern), an application works with multiple **product families**: each family consists of related product types designed to be used consistently together. For example, an application's UI has two component types, `Button` and `Checkbox`, each with two versions: Windows and macOS.

| Product Role | Windows Family | macOS Family |
| --- | --- | --- |
| Button (`Button`) | `WindowsButton` | `MacButton` |
| Checkbox (`Checkbox`) | `WindowsCheckbox` | `MacCheckbox` |

**AbstractFactory** declares that the system can request `createButton()` and `createCheckbox()`. However, this contract does not specify which concrete classes will be instantiated.

**ConcreteFactory** is the component that **implements all creation methods of AbstractFactory for a defined product family**. In the example above:

- `WindowsFactory` creates `WindowsButton` and `WindowsCheckbox`.
- `MacFactory` creates `MacButton` and `MacCheckbox`.

As a result, the client only needs to receive an object of type `UIFactory`, call the creation methods, and use the products through the `Button`/`Checkbox` interfaces. The decision to use Windows or macOS products is encapsulated inside the concrete factory.

## 2. Four Main Responsibilities of ConcreteFactory

### 2.1. Properly Implement the AbstractFactory Contract

Suppose the shared contract is:

```java
interface UIFactory {
    Button createButton();
    Checkbox createCheckbox();
}
```

A concrete factory implements **both** methods. Each method must return an object satisfying the corresponding product interface:

```java
final class WindowsFactory implements UIFactory {
    @Override
    public Button createButton() {
        return new WindowsButton();
    }

    @Override
    public Checkbox createCheckbox() {
        return new WindowsCheckbox();
    }
}
```

Here, `WindowsFactory` is the place that knows which constructors `WindowsButton` and `WindowsCheckbox` use. The return types remain `Button` and `Checkbox`, because that is what the contract promises to the client.

### 2.2. Map Each Product Role to a Concrete Class of the *Same Family*

A concrete factory does not just pick an implementation class for *one* method. It defines **the complete mapping** for the family it represents:

| Call via `UIFactory` | `WindowsFactory` returns | `MacFactory` returns |
| --- | --- | --- |
| `createButton()` | `WindowsButton` | `MacButton` |
| `createCheckbox()` | `WindowsCheckbox` | `MacCheckbox` |

This consistency is a **design invariant**: if the client uses one factory for an entire screen, the created components will belong to the same variant.

Note: Java verifies that `createCheckbox()` returns a `Checkbox`, but **does not automatically check** whether `WindowsFactory` is mistakenly returning a `MacCheckbox`. The concrete factory and its tests must uphold the same-family rule.

### 2.3. Centralize Instantiation Details and Shared Configuration

A concrete factory can manage family-specific values, such as a color palette, platform parameters, object builders, or required resources. Instead of the client repeatedly passing the same configuration to multiple constructors, the factory can hold that configuration and apply it consistently when creating each product.

For example, `WindowsFactory("blue")` can create both `WindowsButton("blue")` and `WindowsCheckbox("blue")`. The client does not need to know which constructor requires a color parameter or how the Windows theme is applied.

However, *a concrete factory does not necessarily have to call `new` itself*. It can delegate to a builder, retrieve objects from a cache, or create them via another API. Whether reusing objects is appropriate depends on the lifecycle and state contract of the products.

### 2.4. Separate Product Creation Decisions from Consuming Code

The concrete factory **knows the concrete classes**; the client **knows the interfaces**. The startup code (composition root) is where it is decided whether to supply `WindowsFactory` or `MacFactory` to the client.

This allows swapping product families by changing the supplied factory, as long as the products of those families satisfy the same behavioral contract.

## 3. Position in Structure and Collaboration Flow

```mermaid
classDiagram
    direction LR
    class UIFactory {
        <<interface>>
        +createButton() Button
        +createCheckbox() Checkbox
    }
    class Button {
        <<interface>>
        +render() String
    }
    class Checkbox {
        <<interface>>
        +render() String
    }
    class WindowsFactory {
        +createButton() Button
        +createCheckbox() Checkbox
    }
    class MacFactory {
        +createButton() Button
        +createCheckbox() Checkbox
    }
    class WindowsButton
    class WindowsCheckbox
    class MacButton
    class MacCheckbox
    class SettingsScreen

    UIFactory <|.. WindowsFactory
    UIFactory <|.. MacFactory
    Button <|.. WindowsButton
    Button <|.. MacButton
    Checkbox <|.. WindowsCheckbox
    Checkbox <|.. MacCheckbox
    WindowsFactory ..> WindowsButton : creates
    WindowsFactory ..> WindowsCheckbox : creates
    MacFactory ..> MacButton : creates
    MacFactory ..> MacCheckbox : creates
    SettingsScreen ..> UIFactory : uses
    SettingsScreen ..> Button : uses
    SettingsScreen ..> Checkbox : uses
```

The diagram shows that each concrete factory has **two distinct relationships**:

1. **Implements** `UIFactory`: must provide all declared creation methods.
2. **Depends on the concrete products of its family**: knows exactly which classes to instantiate and how to instantiate them.

The client does not need to depend directly on `WindowsFactory`, `WindowsButton`, or `MacCheckbox`. The place where the concrete factory is chosen usually belongs to startup code, configuration, or dependency injection.

Typical flow when the application selects Windows:

```mermaid
sequenceDiagram
    participant Bootstrap as Startup Code
    participant Screen as SettingsScreen
    participant Factory as WindowsFactory
    participant Button as WindowsButton
    participant Check as WindowsCheckbox

    Bootstrap->>Factory: new WindowsFactory("blue")
    Bootstrap->>Screen: new SettingsScreen(factory)
    Screen->>Factory: createButton()
    Factory->>Button: new WindowsButton("blue")
    Button-->>Factory: button
    Factory-->>Screen: Button
    Screen->>Factory: createCheckbox()
    Factory->>Check: new WindowsCheckbox("blue")
    Check-->>Factory: checkbox
    Factory-->>Screen: Checkbox
    Screen->>Button: render()
    Screen->>Check: render()
```

An important detail: at the moment `SettingsScreen` calls `createButton()`, the actual object receiving the call is `WindowsFactory`. This is **polymorphism**: the same call through `UIFactory`, yet the concrete implementation decides which product is created.

## 4. Complete Java Example: Two Concrete Factories for Two UI Families

The following code uses two families: Windows and macOS. Each concrete factory holds an accent color value (`accent`) and uses that value when creating **both product types**. `render()` returns a string for easy observation; a real application can replace it with actual UI drawing operations.

```java
// Save in file ConcreteFactoryDemo.java
public class ConcreteFactoryDemo {

    // Two AbstractProducts: behaviors that the screen needs
    interface Button {
        String render();
    }

    interface Checkbox {
        String render();
    }

    // AbstractFactory: shared contract for all families
    interface UIFactory {
        Button createButton();
        Checkbox createCheckbox();
    }

    // ConcreteProducts belonging to the Windows family
    static final class WindowsButton implements Button {
        private final String accent;

        WindowsButton(String accent) {
            this.accent = accent;
        }

        @Override
        public String render() {
            return "Windows button [" + accent + "]";
        }
    }

    static final class WindowsCheckbox implements Checkbox {
        private final String accent;

        WindowsCheckbox(String accent) {
            this.accent = accent;
        }

        @Override
        public String render() {
            return "Windows checkbox [" + accent + "]";
        }
    }

    // ConcreteProducts belonging to the macOS family
    static final class MacButton implements Button {
        private final String accent;

        MacButton(String accent) {
            this.accent = accent;
        }

        @Override
        public String render() {
            return "macOS button [" + accent + "]";
        }
    }

    static final class MacCheckbox implements Checkbox {
        private final String accent;

        MacCheckbox(String accent) {
            this.accent = accent;
        }

        @Override
        public String render() {
            return "macOS checkbox [" + accent + "]";
        }
    }

    // ConcreteFactory #1: selects and configures the Windows family
    static final class WindowsFactory implements UIFactory {
        private final String accent;

        WindowsFactory(String accent) {
            this.accent = accent;
        }

        @Override
        public Button createButton() {
            return new WindowsButton(accent);
        }

        @Override
        public Checkbox createCheckbox() {
            return new WindowsCheckbox(accent);
        }
    }

    // ConcreteFactory #2: selects and configures the macOS family
    static final class MacFactory implements UIFactory {
        private final String accent;

        MacFactory(String accent) {
            this.accent = accent;
        }

        @Override
        public Button createButton() {
            return new MacButton(accent);
        }

        @Override
        public Checkbox createCheckbox() {
            return new MacCheckbox(accent);
        }
    }

    // Client uses abstract types, unaware of concrete classes
    static final class SettingsScreen {
        private final Button saveButton;
        private final Checkbox autoSaveCheckbox;

        SettingsScreen(UIFactory factory) {
            saveButton = factory.createButton();
            autoSaveCheckbox = factory.createCheckbox();
        }

        void show() {
            System.out.println(saveButton.render());
            System.out.println(autoSaveCheckbox.render());
        }
    }

    // Where the product family is decided: startup code
    static UIFactory selectFactory(String platform) {
        if ("windows".equals(platform)) {
            return new WindowsFactory("blue");
        }
        if ("mac".equals(platform)) {
            return new MacFactory("graphite");
        }
        throw new IllegalArgumentException("Unsupported platform: " + platform);
    }

    public static void main(String[] args) {
        SettingsScreen windowsScreen =
                new SettingsScreen(selectFactory("windows"));
        windowsScreen.show();

        SettingsScreen macScreen =
                new SettingsScreen(selectFactory("mac"));
        macScreen.show();
    }
}
```

Compile and run:

```bash
javac ConcreteFactoryDemo.java
java ConcreteFactoryDemo
```

Expected output:

```text
Windows button [blue]
Windows checkbox [blue]
macOS button [graphite]
macOS checkbox [graphite]
```

Reading the example through **concrete factory responsibilities**:

- `WindowsFactory` and `MacFactory` both implement `UIFactory`, but each method selects a different concrete product.
- Each factory holds `accent` and applies that value to both `Button` and `Checkbox`, giving the whole family the same configuration.
- `SettingsScreen` only calls `factory.createButton()` and `factory.createCheckbox()`. When switching from Windows to macOS, neither the screen's constructor nor its calls need to be modified.
- The `selectFactory()` function knows the names of the concrete factories but resides outside `SettingsScreen`. This is the appropriate place to connect application configuration to concrete instantiation classes.

## 5. What Happens If ConcreteFactory Is Implemented Incorrectly?

### Mistake 1: Returning Products from Two Different Families

```java
final class MixedFactory implements UIFactory {
    @Override
    public Button createButton() {
        return new WindowsButton("blue");
    }

    @Override
    public Checkbox createCheckbox() {
        return new MacCheckbox("graphite"); // Convention violation: mixes two families
    }
}
```

**The code above compiles**, because the two return values are still `Button` and `Checkbox`. However, it violates the goal of providing a consistent product family. In practice, the consequences could be mismatched UI styles, incompatible component libraries, or mixed resource configurations.

### Mistake 2: Not Supporting All Promised Methods

```java
@Override
public Checkbox createCheckbox() {
    throw new UnsupportedOperationException("No checkbox");
}
```

If every client of `UIFactory` is allowed to call `createCheckbox()`, this concrete factory can no longer reliably substitute other implementations. You should review the interface boundaries or the set of product families instead of creating an implementation that only supports part of the contract.

### Mistake 3: Placing Concrete Product Selection Logic Inside the Client

```java
// Client has to understand how each family is created:
Button button = isWindows
        ? new WindowsButton("blue")
        : new MacButton("graphite");
```

When similar logic is repeated for `Checkbox`, `Menu`, `Dialog`..., the risk of selecting the wrong variant increases. Placing the concrete class mapping inside a concrete factory helps manage changes in one clear location.

### Mistake 4: Confusing Family Selection with Individual Product Creation

`WindowsFactory` only knows how to supply the Windows family; it **does not necessarily** have to detect the OS itself, read global configuration, or decide when to switch to macOS. Usually, startup code should decide which concrete factory to use and then provide it to the client.

Once a screen already holds the created products, changing a `factory` variable elsewhere **does not automatically transform** the old products into the new family. To switch a currently displayed UI, the application must have a mechanism to recreate or update the appropriate components.

## 6. Adding a New Family vs. Adding a New Product Type

The following two types of changes affect ConcreteFactory differently:

| Change | Main Work | Impact on Existing ConcreteFactories |
| --- | --- | --- |
| **Add Linux family** | Create `LinuxButton`, `LinuxCheckbox`, `LinuxFactory`; add the new choice to startup code | Usually no need to modify `WindowsFactory`/`MacFactory`. |
| **Add Slider product type** | Add `Slider` interface, add `createSlider()` to `UIFactory` and corresponding concrete products | Must update **every concrete factory** to implement the new method. |

This is the classic trade-off of Abstract Factory: it is easy to add a **product family** if the roles are stable, whereas adding a **new product role** requires simultaneous changes across existing factories.

If the requirements of different platforms vary so much that they cannot provide the same set of roles, a single large `UIFactory` may be an inappropriate abstraction; consider splitting interfaces by practical responsibility groups.

## 7. How to Verify a ConcreteFactory

Because a concrete factory is where the commitment to select the right family is made, it can be verified against its **product mapping table**. For example (the classes used are the nested classes in `ConcreteFactoryDemo` above):

```java
ConcreteFactoryDemo.UIFactory factory =
        new ConcreteFactoryDemo.WindowsFactory("blue");

assert factory.createButton()
        instanceof ConcreteFactoryDemo.WindowsButton;
assert factory.createCheckbox()
        instanceof ConcreteFactoryDemo.WindowsCheckbox;
```

Here `instanceof` is used in **test code to verify the mapping**, not in business client code to branch behavior. If using Java's `assert` statement, `-ea` must be enabled when running tests. In a real system, tests should also confirm that the created products have compatible configurations and work together as expected.

A checklist when reviewing ConcreteFactory code:

1. Does the factory implement **all** methods of AbstractFactory?
2. Does each method return the right product **role** and the right **family**?
3. Are shared configuration values or resources passed consistently?
4. Does the client receive the factory via its interface without needing to know concrete products?
5. When adding a new family, can the corresponding factory be added without modifying product-consuming logic?

## Key Takeaways

**ConcreteFactory implements a specific product family** by implementing all methods of `AbstractFactory`, mapping each method to the appropriate `ConcreteProduct`, and maintaining consistency among the supplied products. It centralizes decisions about **which classes to create and how to configure them**; product-consuming code works through `AbstractProduct`. When the concrete factory is selected at the startup boundary, swapping product families usually does not require changing the client.
