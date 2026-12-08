# Passing AbstractFactory into the Client via Constructor Injection

In the `SOFTWARE_DESIGN_DESIGN_PATTERN_CREATIONAL_ABSTRACT_FACTORY` module (*Learning about the Abstract Factory design pattern*), **Abstract Factory** allows a client to create a suite of related objects without depending directly on concrete classes. However, an important practical question remains: **how does the client obtain the appropriate factory?**

In the **Creation Flow** chapter, this lesson presents how to **pass AbstractFactory into the client via constructor injection**. We will trace the path from selecting a variant at the application startup point to the moment the client asks the factory to create products, using a complete Java example and analyzing the related design choices.

## 1. Problem: The Client Needs Products but Should Not Choose the Variant Itself

Suppose an application has a settings screen (`SettingsScreen`) containing a save button (`Button`) and a notification checkbox (`Checkbox`). The application supports two themes: **Light** and **Dark**. Products belonging to the same theme must be consistent with each other:

| Product type | Light family | Dark family |
| --- | --- | --- |
| `Button` | `LightButton` | `DarkButton` |
| `Checkbox` | `LightCheckbox` | `DarkCheckbox` |
| Factory | `LightUiFactory` | `DarkUiFactory` |

The screen knows **it needs a Button and a Checkbox**, but does not need to know which class creates them. Therefore, the client works only against the `UiFactory` contract:

```java
interface UiFactory {
    Button createButton();
    Checkbox createCheckbox();
}
```

The remaining question is: where do we decide whether to use `LightUiFactory` or `DarkUiFactory`? We place this decision in the **composition root** — the place that gathers and wires dependencies when the application initializes, typically `main()`, a bootstrap class, or dependency injection configuration.

The composition root creates a concrete factory and **passes that object into the client's constructor**. The client holds a reference of type `UiFactory` and uses it when it needs products.

## 2. What Is Constructor Injection in Abstract Factory?

**Constructor injection** means an object receives its required dependencies through the parameters of its constructor. With Abstract Factory, that dependency is **a factory typed as an interface**:

```java
final class SettingsScreen {
    private final UiFactory factory;

    SettingsScreen(UiFactory factory) {
        this.factory = java.util.Objects.requireNonNull(factory, "factory");
    }

    void show() {
        Button button = factory.createButton();
        Checkbox checkbox = factory.createCheckbox();
        // Display button and checkbox...
    }
}
```

In the snippet above:

- `SettingsScreen` **receives** a `UiFactory` through its constructor; it does not instantiate `LightUiFactory` or `DarkUiFactory`.
- The `private final` field ensures the assigned factory reference cannot be reassigned after the screen object is constructed. This **does not mean the factory or products are immutable**.
- `Objects.requireNonNull(...)` catches a missing dependency immediately when constructing the screen, rather than waiting until `show()` is called to hit a `NullPointerException`.
- When UI elements are needed, the client calls methods on the **same factory**. The concrete factory decides which products to create.

This is a combination of **Dependency Injection (DI)** and **Abstract Factory**. DI solves *supplying dependencies to the client*; Abstract Factory solves *creating a family of products through a unified contract*. The two concepts complement each other and are not synonymous.

## 3. Creation Flow from Application to Products

We can divide the flow into two phases: **wiring dependencies** and **using dependencies**.

```mermaid
flowchart TD
    A["main() reads theme config"] --> B{"Theme?"}
    B -->|light| C["new LightUiFactory()"]
    B -->|dark| D["new DarkUiFactory()"]
    C --> E["new SettingsScreen(factory)"]
    D --> E
    E --> F["SettingsScreen.show()"]
    F --> G["factory.createButton()"]
    F --> H["factory.createCheckbox()"]
    G --> I["Button of the selected theme"]
    H --> J["Checkbox of the same theme"]
```

An interaction diagram for the case where the user selects Dark:

```mermaid
sequenceDiagram
    participant Main as main / composition root
    participant Client as SettingsScreen
    participant Factory as DarkUiFactory
    Main->>Factory: new DarkUiFactory()
    Main->>Client: new SettingsScreen(factory)
    Note over Client: Store UiFactory reference
    Main->>Client: show()
    Client->>Factory: createButton()
    Factory-->>Client: DarkButton
    Client->>Factory: createCheckbox()
    Factory-->>Client: DarkCheckbox
    Note over Client: Use both products through interfaces
```

The sequence is meaningful:

1. **Select family:** `main()` reads the theme from configuration or input arguments.
2. **Create factory:** `main()` instantiates `LightUiFactory` or `DarkUiFactory`.
3. **Inject dependency:** `main()` calls `new SettingsScreen(factory)`; the constructor accepts only the `UiFactory` type.
4. **Request products:** `SettingsScreen` calls `factory.createButton()` and `factory.createCheckbox()`.
5. **Use products:** the client works with `Button` and `Checkbox`, without needing to cast or check the theme.

An important distinction: **constructor injection does not require creating products immediately inside the constructor**. In the example, the constructor only stores the factory; products are created when `show()` runs. If a screen needs components upfront, it can also call the factory in the constructor, though initialization cost and UI lifecycle should be weighed.

## 4. Complete Java Example

The example uses `render()` returning simulated strings to clearly show product variants; this is not real GUI widget rendering code. The goal is to verify the flow of injecting the factory and creating a matching-theme suite of products.

Save as `ConstructorInjectionAbstractFactoryDemo.java`:

```java
import java.util.Locale;
import java.util.Objects;

public class ConstructorInjectionAbstractFactoryDemo {

    // 1. Abstract products: what the client actually needs.
    interface Button {
        String render(String label);
    }

    interface Checkbox {
        String render(String label, boolean checked);
    }

    // 2. Abstract factory: contract to create an entire product family.
    interface UiFactory {
        Button createButton();
        Checkbox createCheckbox();
    }

    // 3. Concrete products of the Light family.
    static final class LightButton implements Button {
        @Override
        public String render(String label) {
            return "[Light] Button: " + label;
        }
    }

    static final class LightCheckbox implements Checkbox {
        @Override
        public String render(String label, boolean checked) {
            return "[Light] Checkbox: " + label
                    + (checked ? " [checked]" : " [unchecked]");
        }
    }

    // 4. Concrete products of the Dark family.
    static final class DarkButton implements Button {
        @Override
        public String render(String label) {
            return "[Dark] Button: " + label;
        }
    }

    static final class DarkCheckbox implements Checkbox {
        @Override
        public String render(String label, boolean checked) {
            return "[Dark] Checkbox: " + label
                    + (checked ? " [checked]" : " [unchecked]");
        }
    }

    // 5. Each concrete factory creates all products of the right family.
    static final class LightUiFactory implements UiFactory {
        @Override
        public Button createButton() {
            return new LightButton();
        }

        @Override
        public Checkbox createCheckbox() {
            return new LightCheckbox();
        }
    }

    static final class DarkUiFactory implements UiFactory {
        @Override
        public Button createButton() {
            return new DarkButton();
        }

        @Override
        public Checkbox createCheckbox() {
            return new DarkCheckbox();
        }
    }

    // 6. Client: depends only on the UiFactory interface.
    static final class SettingsScreen {
        private final UiFactory factory;

        // This is constructor injection.
        SettingsScreen(UiFactory factory) {
            this.factory = Objects.requireNonNull(factory, "factory");
        }

        void show() {
            Button saveButton = factory.createButton();
            Checkbox notifications = factory.createCheckbox();

            System.out.println(saveButton.render("Save settings"));
            System.out.println(
                    notifications.render("Receive notifications", true));
        }
    }

    // 7. Composition root: knows concrete factory classes.
    static UiFactory selectFactory(String theme) {
        switch (theme.toLowerCase(Locale.ROOT)) {
            case "light":
                return new LightUiFactory();
            case "dark":
                return new DarkUiFactory();
            default:
                throw new IllegalArgumentException(
                        "Unsupported theme: " + theme);
        }
    }

    public static void main(String[] args) {
        String theme = args.length == 0 ? "light" : args[0];

        // Create an appropriate factory at the initialization point.
        UiFactory factory = selectFactory(theme);

        // Pass the factory into the client, then use the client.
        SettingsScreen screen = new SettingsScreen(factory);
        screen.show();
    }
}
```

Compile and run (in the directory containing the file):

```bash
javac -encoding UTF-8 ConstructorInjectionAbstractFactoryDemo.java
java ConstructorInjectionAbstractFactoryDemo
java ConstructorInjectionAbstractFactoryDemo dark
```

When no arguments are passed, `main()` selects Light:

```text
[Light] Button: Save settings
[Light] Checkbox: Receive notifications [checked]
```

When `dark` is passed, the exact same `SettingsScreen` receives a different factory:

```text
[Dark] Button: Save settings
[Dark] Checkbox: Receive notifications [checked]
```

**Observation:** the two runs require no edits to `SettingsScreen` or the interfaces. The theme-selection conditional appears only in `selectFactory()`, while the screen continues working with `UiFactory`, `Button`, and `Checkbox`. If a new theme needs to be added later, we can add that theme's concrete products and concrete factory, then add the option to select it in the composition root.

## 5. Why Pass via Constructor?

Compare three ways a client can obtain a factory:

| Way of obtaining factory | Example | Consequence |
| --- | --- | --- |
| **Constructor injection** | `new SettingsScreen(factory)` | Required dependency is explicit when constructing the client; easy to swap the factory in tests |
| Client creates it itself | `private final UiFactory factory = new DarkUiFactory();` | Client depends directly on Dark; hard to reuse with Light or new themes |
| Global lookup | `FactoryRegistry.getCurrentFactory()` | Dependency is hidden; prone to global state or difficulty isolating tests |

Constructor injection is especially suitable when **a client strictly requires a factory to function**, and the factory is decided upfront at the initialization layer. The `final` field clearly expresses that the factory is part of the client's configuration at construction time.

An example to avoid in `SettingsScreen`:

```java
// Code illustrating how a client becomes bound to a concrete factory:
final class SettingsScreen {
    private final UiFactory factory = new DarkUiFactory();
    // ...
}
```

Here `SettingsScreen` has decided on the Dark theme itself. To switch to Light, we must edit the client or introduce a theme-selection conditional into the client; that is a responsibility the composition root should take on.

Another mistake is **passing the wrong dependency type**:

```java
// Couples the client tightly to Dark:
SettingsScreen(DarkUiFactory factory) { /* ... */ }

// Preserves interchangeability:
SettingsScreen(UiFactory factory) { /* ... */ }
```

Using the interface type in the constructor allows the client to accept any concrete factory that obeys the contract. This is the idea of the **Dependency Inversion Principle** at the dependency level between client and factory.

## 6. Separating Where the Factory Is Chosen from Where Products Are Used

In an application with multiple screens, `main()` can pass **the same factory reference** to multiple clients:

```java
UiFactory factory = selectFactory("dark");

SettingsScreen settings = new SettingsScreen(factory);
// ProfileScreen profile = new ProfileScreen(factory);
// CheckoutScreen checkout = new CheckoutScreen(factory);

settings.show();
```

The lines with `ProfileScreen` and `CheckoutScreen` are only examples for a multi-client architecture; these two classes are not part of the complete program in section 4. If clients create products through the same properly configured factory, they will receive the same **product family**, matching the application's theme.

Points to note:

- **Same factory does not mean same product object.** In the sample code, each call to `createButton()` creates a new `Button`. If products should be reused, the factory must implement an appropriate caching or scope mechanism.
- **A factory can be stateless or stateful.** A factory holding theme configuration, graphics resources, or connections needs proper lifecycle management. Constructor injection does not automatically manage resources or thread synchronization.
- **Switching themes at runtime requires a separate mechanism.** Because `SettingsScreen` holds a `final` reference, changing the factory in `main()` does not automatically replace products that were already created. The application can recreate screens with the new factory or use the UI framework's dynamic theming mechanism.

In an application using a DI container (such as Spring), the container can supply `UiFactory` to the client's constructor based on configuration. However, **no DI library is required** to apply constructor injection: the statement `new SettingsScreen(factory)` already performs this technique.

## 7. Testing the Client with a Fake Factory

A practical advantage of constructor injection is being able to replace the real factory with a factory built for testing. Instead of instantiating Light/Dark classes, we can pass in a `RecordingFactory` to verify that the client requested all required products.

The following snippet can be placed **inside** the `ConstructorInjectionAbstractFactoryDemo` class in section 4:

```java
static final class RecordingFactory implements UiFactory {
    int buttonCalls;
    int checkboxCalls;

    @Override
    public Button createButton() {
        buttonCalls++;
        return label -> "[Test] Button: " + label;
    }

    @Override
    public Checkbox createCheckbox() {
        checkboxCalls++;
        return (label, checked) ->
                "[Test] Checkbox: " + label + " = " + checked;
    }
}

static void verifyClientRequestsBothProducts() {
    RecordingFactory fake = new RecordingFactory();
    SettingsScreen screen = new SettingsScreen(fake);
    screen.show();

    if (fake.buttonCalls != 1 || fake.checkboxCalls != 1) {
        throw new AssertionError(
                "SettingsScreen must request each product type once");
    }
}
```

To run the check, call `verifyClientRequestsBothProducts()` from `main()` after the main run. **The client stays unchanged**: only a different implementation of `UiFactory` is configured. In a real project, JUnit or a mocking framework can be used to write separate tests while also testing that the real factories create the right Light/Dark families. A fake factory verifies **how the client interacts with the factory**, and does not replace verifying the compatibility of the real concrete products.

## 8. Common Mistakes in the Creation Flow

**1. Forgetting to pass the factory to the client.** A constructor that does not accept the dependency or receives `null` causes the application to fail when used. Declare the parameter as required, check for `null` right in the constructor, and ensure the composition root always provides the factory.

**2. Instantiating from multiple concrete factories in the same screen.**

```java
// Wrong idea: Button and Checkbox are created from two families.
Button button = new DarkUiFactory().createButton();
Checkbox checkbox = new LightUiFactory().createCheckbox();
```

Both should be requested through the factory passed into the same client.

**3. Putting theme-selection conditionals inside each client.** If multiple screens contain `if (darkMode)` to create concrete products, adding a new theme forces modifying many screens. Centralize the choice in the composition root or a shared configuration mechanism.

**4. Confusing constructor injection of a factory with passing products directly.** A constructor taking `UiFactory` allows the client to actively create **multiple product types when needed**. Conversely, passing pre-built `Button` and `Checkbox` via the constructor injects **product objects**, which may fit other situations but does not illustrate a client using Abstract Factory to create products.

**5. Assuming `final` enables automatic theme switching.** `final` only prevents reassigning the factory reference after constructing the client; it does not automatically refresh the UI. If runtime theme switching is required, explicitly design a mechanism to update screens and preserve user state.

## 9. Hands-on Exercises

**Exercise 1 — Add a High Contrast family.** Write `HighContrastButton`, `HighContrastCheckbox`, and `HighContrastUiFactory`. Add a `contrast` option in `selectFactory()`. Verify that `SettingsScreen` requires no edits.

**Exercise 2 — Add a second client.** Create `ProfileScreen` that also accepts `UiFactory` via its constructor and uses the factory to create a button and checkbox. Pass the same `factory` into both screens from `main()`. Verify both use the right family when changing the `light`/`dark` argument.

**Exercise 3 — Observe lifecycle.** Modify `SettingsScreen` so `show()` is called twice. Track how many `Button` and `Checkbox` instances are created; then consider creating the products once in the constructor. Explain when each approach fits a screen's lifecycle.

**Self-assessment questions:** When should a concrete factory be chosen? Who should be responsible for that? Should the client's constructor accept an interface type or a concrete type? Once injected, which methods does the client call to obtain products without depending on the theme?

## Conclusion

In the **creation flow** of Abstract Factory, the composition root selects **one concrete factory**, passes it into the client via **constructor injection**, and then the client uses the **factory interface** to request related products. This keeps the client's dependencies explicit, separates the family-selection decision from product-usage logic, enables testing with a fake factory, and keeps components belonging to the same family. Constructor injection is the technique for wiring dependencies; how products are created and kept consistent remains the responsibility of Abstract Factory and its concrete implementations.
