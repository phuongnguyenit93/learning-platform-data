# Building `Application` to Accept `GUIFactory` and Coordinate Products

In **Abstract Factory**, declaring `GUIFactory` and implementing `ConcreteFactory` classes only solves the **object creation** part. The next step is bringing them into a real application: the `Application` class needs a button (`Button`) and a checkbox (`Checkbox`), must make them work together, and **should not decide for itself** to use `WindowsButton`, `MacButton`, or other concrete classes.

The approach is to let `Application` **receive a `GUIFactory` object from outside**, call the creation methods on that factory, and coordinate those products through their interfaces. The application's entry point selects the concrete factory matching the configuration. Consequently, the exact same `Application` can serve multiple UI families without rewriting orchestration logic.

This lesson belongs to the **Java Implementation** chapter of the `SOFTWARE_DESIGN_DESIGN_PATTERN_CREATIONAL_ABSTRACT_FACTORY` module, in the **Learning Abstract Factory in Design Patterns** track. The focus is on **building `Application` to accept `GUIFactory` and coordinate products**, with a standalone runnable Java example, lifecycle analysis, and testing methodology.

After this lesson, you will be able to:

- Declare an `Application(GUIFactory factory)` constructor and store/use the dependency via its abstraction.
- Create `Button` and `Checkbox` from **the same selected factory**.
- Wire button click events to checkbox state without knowing concrete classes.
- Place Windows/macOS selection logic in the startup point (*composition root*).
- Distinguish the responsibilities of `Application`, `GUIFactory`, concrete factories, and concrete products.
- Write unit tests for `Application`'s coordination behavior using a fake factory.

## 1. Defining each component's responsibility

Suppose the application has a "Toggle" button and a checkbox. When the user clicks the button, the checkbox state toggles from *unchecked* to *checked*, or vice versa. Whether the app runs on Windows or macOS, this interaction rule stays the same; only **how the controls are rendered** differs.

| Component | Responsibility | What it does not need to know |
| --- | --- | --- |
| `Application` | Requests products, wires events, and coordinates shared operations | Concrete class names like `WindowsButton`, `MacCheckbox`, etc. |
| `GUIFactory` | Declares how to request `Button` and `Checkbox` | Details of constructing each product |
| `WindowsFactory` | Creates `WindowsButton` and `WindowsCheckbox` | `Application`'s interaction flow |
| `MacFactory` | Creates `MacButton` and `MacCheckbox` | `Application`'s interaction flow |
| `Button` | Declares button operations, including click events | How a concrete factory selects a platform |
| `Checkbox` | Declares reading/updating checkbox state | How a concrete factory selects a platform |
| `Demo.main()` | Selects the platform configuration and supplies the factory to `Application` | Details of coordinating button and checkbox |

Key point: **`Application` is allowed to coordinate objects**, because that is its job. What must be avoided is letting `Application` **choose concrete constructors by platform** whenever UI elements are needed.

~~~mermaid
flowchart TD
    P["Platform configuration"] --> C["Composition root / Demo.main"]
    C --> WF["WindowsFactory"]
    C --> MF["MacFactory"]
    WF --> F["Selected GUIFactory"]
    MF --> F
    F --> A["Application(GUIFactory)"]
    A --> B["createButton() → Button"]
    A --> X["createCheckbox() → Checkbox"]
    B --> E["Click event"]
    E --> X
~~~

The diagram shows **one of the two** concrete factories being selected for an `Application` instance. It does not imply that both Windows and macOS are wired into a single instance together.

## 2. Initial code: Application both selects and coordinates

A common approach is branching directly inside the application class:

~~~java
final class Application {
    private Button button;
    private Checkbox checkbox;

    Application(Platform platform) {
        if (platform == Platform.WINDOWS) {
            button = new WindowsButton();
            checkbox = new WindowsCheckbox();
        } else if (platform == Platform.MACOS) {
            button = new MacButton();
            checkbox = new MacCheckbox();
        } else {
            throw new IllegalArgumentException("Unsupported platform");
        }

        button.onClick(() ->
                checkbox.setChecked(!checkbox.isChecked()));
    }
}
~~~

This condensed snippet shows two responsibilities placed inside a single constructor:

1. **Product family selection:** reading `Platform` and using `new` expressions to pick two concrete implementations.
2. **Product coordination:** wiring `Button`'s click event to `Checkbox`'s state.

When Linux is added, `Application`'s initialization branches must change even though the rule "clicking the button toggles the checkbox" remains unchanged. If multiple screens need components from one platform, selection logic can get duplicated in many places. Even mismatching `WindowsButton` with `MacCheckbox` would not necessarily be caught by the compiler.

In Abstract Factory, we move the **first responsibility** outside `Application` and keep the **second responsibility** inside the coordinator class.

## 3. Defining products and the factory contract

First, what behaviors does `Application` require from the products?

- `Button` allows registering an event handler, simulating a click, and returning a display string.
- `Checkbox` allows reading/setting its checked state and returning a display string.

The two product interfaces in this example:

~~~java
interface Button {
    void onClick(Runnable handler);
    void click();
    String render();
}

interface Checkbox {
    boolean isChecked();
    void setChecked(boolean checked);
    String render();
}
~~~

`Runnable` is a standard built-in Java functional interface. Registering a `Runnable` via `onClick(...)` is a concise way to simulate an event handler without a GUI library. In Swing, JavaFX, or another framework, event registration and dispatch follow the framework's own API.

The Abstract Factory declares **two methods creating related products**:

~~~java
interface GUIFactory {
    Button createButton();
    Checkbox createCheckbox();
}
~~~

The signature `Button createButton()` means: "Provide an object implementing `Button`." It does not say whether the product is Windows or macOS. Similarly, `Checkbox createCheckbox()` does not specify the concrete class created.

When the factory is `WindowsFactory`, both methods must create products from the Windows family; when it is `MacFactory`, both must create products from the macOS family. **This is a commitment of each concrete factory**, not something Java infers solely from the return types `Button` and `Checkbox`.

## 4. Application only accepts GUIFactory and wires interactions

The most important part can be written completely independent of all concrete product classes:

~~~java
import java.util.Objects;

final class Application {
    private final Button button;
    private final Checkbox checkbox;

    Application(GUIFactory factory) {
        Objects.requireNonNull(factory, "factory");

        this.button = Objects.requireNonNull(
                factory.createButton(), "button");
        this.checkbox = Objects.requireNonNull(
                factory.createCheckbox(), "checkbox");

        button.onClick(() ->
                checkbox.setChecked(!checkbox.isChecked()));
    }

    void runDemo() {
        System.out.println(button.render());
        System.out.println(checkbox.render());

        // Simulate a user clicking the button in the console example.
        button.click();
        System.out.println(checkbox.render());
    }
}
~~~

The constructor handles **three steps**:

1. **Accept the factory:** `Application(GUIFactory factory)` expresses the dependency through an interface and lets external code decide the variant.
2. **Obtain the product set:** the same `factory` creates both `button` and `checkbox`. `Application` holds them strictly as `Button` and `Checkbox`.
3. **Coordinate behavior:** attaches the `button.onClick(...)` handler; when the button is clicked, the handler reads the checkbox state and writes back its inverse.

From the code above, `Application` **never imports or references** `WindowsButton`, `WindowsCheckbox`, `MacButton`, or `MacCheckbox`. When the product family changes, the interaction logic remains untouched.

Using `Objects.requireNonNull` fails fast if a `null` factory or product is returned. This is a defensive check added in `Application`, not an automatic guarantee of Abstract Factory.

### Why create products inside the constructor?

In this example, each `Application` owns one button/checkbox pair for its entire lifetime. Therefore, creating them in the constructor and storing them in `final` fields is straightforward. If an application manages **multiple windows**, each needing distinct controls, it can retain the `GUIFactory` and call creation methods per window:

~~~java
final class WindowBuilder {
    private final GUIFactory factory;

    WindowBuilder(GUIFactory factory) {
        this.factory = factory;
    }

    void openNewWindow() {
        Button button = factory.createButton();
        Checkbox checkbox = factory.createCheckbox();
        // Wire behavior and place products into the new window.
    }
}
~~~

This is an **alternative lifecycle option**, not a replacement for the main runnable code. Abstract Factory does not prescribe whether products are created once, recreated every time, or cached; that decision depends on each product's lifecycle and contract.

## 5. Complete runnable Java example

The following example puts all components into **one file** `src/main/java/example/abstractfactory/Demo.java`. The code uses Java 8+; neither Swing nor JavaFX is needed to run it because `render()` returns strings and `click()` simulates events. Only `Demo` is `public`; the other types have package-private visibility. The snippets in earlier sections are explanatory and should not be pasted redundantly into this same file.

~~~java
package example.abstractfactory;

import java.util.Locale;
import java.util.Objects;

enum Platform {
    WINDOWS, MACOS
}

interface Button {
    void onClick(Runnable handler);
    void click();
    String render();
}

interface Checkbox {
    boolean isChecked();
    void setChecked(boolean checked);
    String render();
}

interface GUIFactory {
    Button createButton();
    Checkbox createCheckbox();
}

final class WindowsButton implements Button {
    private Runnable handler = () -> {};

    @Override
    public void onClick(Runnable handler) {
        this.handler = Objects.requireNonNull(handler, "handler");
    }

    @Override
    public void click() {
        handler.run();
    }

    @Override
    public String render() {
        return "[Windows Button: Toggle]";
    }
}

final class WindowsCheckbox implements Checkbox {
    private boolean checked;

    @Override
    public boolean isChecked() {
        return checked;
    }

    @Override
    public void setChecked(boolean checked) {
        this.checked = checked;
    }

    @Override
    public String render() {
        return "[Windows Checkbox: "
                + (checked ? "checked" : "unchecked") + "]";
    }
}

final class MacButton implements Button {
    private Runnable handler = () -> {};

    @Override
    public void onClick(Runnable handler) {
        this.handler = Objects.requireNonNull(handler, "handler");
    }

    @Override
    public void click() {
        handler.run();
    }

    @Override
    public String render() {
        return "(macOS Button: Toggle)";
    }
}

final class MacCheckbox implements Checkbox {
    private boolean checked;

    @Override
    public boolean isChecked() {
        return checked;
    }

    @Override
    public void setChecked(boolean checked) {
        this.checked = checked;
    }

    @Override
    public String render() {
        return "(macOS Checkbox: "
                + (checked ? "checked" : "unchecked") + ")";
    }
}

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

final class MacFactory implements GUIFactory {
    @Override
    public Button createButton() {
        return new MacButton();
    }

    @Override
    public Checkbox createCheckbox() {
        return new MacCheckbox();
    }
}

final class Application {
    private final Button button;
    private final Checkbox checkbox;

    Application(GUIFactory factory) {
        Objects.requireNonNull(factory, "factory");
        this.button = Objects.requireNonNull(
                factory.createButton(), "button");
        this.checkbox = Objects.requireNonNull(
                factory.createCheckbox(), "checkbox");

        button.onClick(() ->
                checkbox.setChecked(!checkbox.isChecked()));
    }

    void runDemo() {
        System.out.println(button.render());
        System.out.println(checkbox.render());
        button.click();
        System.out.println(checkbox.render());
    }
}

final class GUIFactorySelector {
    private GUIFactorySelector() {}

    static GUIFactory forPlatform(Platform platform) {
        Objects.requireNonNull(platform, "platform");
        switch (platform) {
            case WINDOWS:
                return new WindowsFactory();
            case MACOS:
                return new MacFactory();
            default:
                throw new IllegalArgumentException(
                        "Unsupported platform: " + platform);
        }
    }
}

public final class Demo {
    public static void main(String[] args) {
        Platform platform = args.length == 0
                ? Platform.WINDOWS
                : Platform.valueOf(
                        args[0].toUpperCase(Locale.ROOT));

        GUIFactory factory = GUIFactorySelector.forPlatform(platform);
        Application app = new Application(factory);
        app.runDemo();
    }
}
~~~

### Running the example

Place the file at the path shown above. From the root directory of the example project, you can compile and run with a compatible JDK:

~~~bash
javac -d out src/main/java/example/abstractfactory/Demo.java
java -cp out example.abstractfactory.Demo WINDOWS
java -cp out example.abstractfactory.Demo MACOS
~~~

These are **hands-on instructions**, not logs from an already-executed run.

With argument `WINDOWS`, expected output:

~~~text
[Windows Button: Toggle]
[Windows Checkbox: unchecked]
[Windows Checkbox: checked]
~~~

With `MACOS`, expected output:

~~~text
(macOS Button: Toggle)
(macOS Checkbox: unchecked)
(macOS Checkbox: checked)
~~~

Compare the two runs: the `render()` lines reflect products from different platforms, while **the logic where clicking the button toggles the checkbox state is the exact same code inside `Application`**.

### How are events coordinated?

~~~mermaid
sequenceDiagram
    participant M as Demo.main
    participant F as GUIFactory
    participant A as Application
    participant B as Button
    participant C as Checkbox
    M->>A: new Application(factory)
    A->>F: createButton()
    F-->>A: Button
    A->>F: createCheckbox()
    F-->>A: Checkbox
    A->>B: onClick(handler)
    M->>A: runDemo()
    A->>B: click()
    B-->>A: Run registered handler
    A->>C: isChecked()
    C-->>A: false
    A->>C: setChecked(true)
~~~

The diagram focuses on the first click. In this example, the handler is registered by `Application`; it accesses `checkbox` through its interface and never needs to know whether the checkbox was created by the Windows or macOS factory.

## 6. Composition root decides the concrete factory

`GUIFactorySelector.forPlatform(...)` can use a `switch` or be replaced by dependency injection configuration. Either way, **variant selection should sit at the application assembly boundary** rather than being repeated inside `Application`:

~~~java
GUIFactory factory =
        GUIFactorySelector.forPlatform(Platform.MACOS);

Application application = new Application(factory);
application.runDemo();
~~~

In the example:

1. `Demo.main()` knows which platform was requested.
2. `GUIFactorySelector` knows the mapping from platform to concrete factory.
3. `Application` knows the contracts of the factory and products, but does not know that mapping.

This assembly point is often called the *composition root*. Using a separate `GUIFactorySelector` class is an organizational choice; for a small app, direct selection inside `main()` can also be clear. There is no need to add an extra abstraction around every `new`.

### Why not call `GUIFactorySelector` inside Application?

If the constructor were `Application(Platform platform)` and internally called `GUIFactorySelector.forPlatform(platform)`, `Application` would still have to know **the source of variant selection** and call the selector component. That limits passing a fake factory in unit tests and blurs dependency boundaries.

The constructor `Application(GUIFactory factory)` clearly expresses **Dependency Inversion**: coordination code depends on an **abstraction**, and an external component decides which implementation to provide.

### Is the factory chosen once or per screen?

This depends on the scope of the variant:

- **One stable platform for the whole app:** the factory can be chosen once at startup and passed to screens.
- **A UI theme that changes at runtime:** products or screens may need to be recreated when switching themes; keeping the old factory does not update existing UI.
- **Multiple independent windows/sessions:** each session can receive a factory matching its own configuration.

In all three cases, the principle holds: **the coordinator receives dependencies matching its lifetime**, rather than repeating variant-selection branches on every operation.

## 7. Coordinating products and preserving family consistency

`Application` obtains both products from the same factory:

~~~java
Button button = factory.createButton();
Checkbox checkbox = factory.createCheckbox();
~~~

This is how we **reduce the risk** of mismatching products. For example, `WindowsFactory` must supply both `WindowsButton` and `WindowsCheckbox`. However, Java only checks that the return types are compatible with `Button` and `Checkbox`; **it does not prevent** the following implementation:

~~~java
final class BrokenWindowsFactory implements GUIFactory {
    @Override
    public Button createButton() {
        return new WindowsButton();
    }

    @Override
    public Checkbox createCheckbox() {
        return new MacCheckbox(); // Wrong family, still compiles
    }
}
~~~

To protect the same-family invariant, test every concrete factory or use contracts that explicitly verify compatibility in real systems. `Application` should not try to fix this with branches like `if (checkbox instanceof MacCheckbox)`, as that would pull concrete implementations back into the coordinator.

### Not every method in Application belongs in the factory

For example, the handler:

~~~java
button.onClick(() ->
        checkbox.setChecked(!checkbox.isChecked()));
~~~

This is **UI coordination logic**, not product creation logic. Putting it inside `WindowsFactory` and `MacFactory` would duplicate the exact same interaction rule per platform. Keep it in `Application` or an equivalent shared coordinator.

Conversely, if creating a button on a platform requires internal platform dependencies, that belongs in the concrete factory and product implementation, not pulled into `Application`.

## 8. Unit testing: verifying Application with a fake GUIFactory

A major benefit of constructor injection is testing **how `Application` wires interactions** without creating real UI components. We supply an observable fake factory:

~~~java
package example.abstractfactory;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class ApplicationTest {

    static final class FakeButton implements Button {
        Runnable handler;

        @Override
        public void onClick(Runnable handler) {
            this.handler = handler;
        }

        @Override
        public void click() {
            if (handler == null) {
                throw new IllegalStateException("No handler registered");
            }
            handler.run();
        }

        @Override
        public String render() {
            return "Fake button";
        }
    }

    static final class FakeCheckbox implements Checkbox {
        boolean checked;

        @Override
        public boolean isChecked() {
            return checked;
        }

        @Override
        public void setChecked(boolean checked) {
            this.checked = checked;
        }

        @Override
        public String render() {
            return "Fake checkbox";
        }
    }

    static final class FakeFactory implements GUIFactory {
        final FakeButton button = new FakeButton();
        final FakeCheckbox checkbox = new FakeCheckbox();
        int buttonCreations;
        int checkboxCreations;

        @Override
        public Button createButton() {
            buttonCreations++;
            return button;
        }

        @Override
        public Checkbox createCheckbox() {
            checkboxCreations++;
            return checkbox;
        }
    }

    @Test
    void createsProductsOnceAndTogglesCheckboxOnClick() {
        FakeFactory factory = new FakeFactory();

        new Application(factory);

        assertEquals(1, factory.buttonCreations);
        assertEquals(1, factory.checkboxCreations);
        assertFalse(factory.checkbox.isChecked());

        factory.button.click();
        assertTrue(factory.checkbox.isChecked());

        factory.button.click();
        assertFalse(factory.checkbox.isChecked());
    }

    @Test
    void rejectsNullFactoryAndNullProducts() {
        assertThrows(NullPointerException.class,
                () -> new Application(null));

        GUIFactory brokenFactory = new GUIFactory() {
            @Override
            public Button createButton() {
                return null;
            }

            @Override
            public Checkbox createCheckbox() {
                return new FakeCheckbox();
            }
        };

        assertThrows(NullPointerException.class,
                () -> new Application(brokenFactory));
    }
}
~~~

This illustrates the contents of `src/test/java/example/abstractfactory/ApplicationTest.java`. The tests use JUnit Jupiter (JUnit 5); the project needs the corresponding JUnit dependency and test engine configured. The test never starts Windows or macOS UI—it only verifies **`Application`'s responsibilities**:

1. It requests each product **once** in the constructor per this example's design.
2. It registers the click event on the button.
3. When the button is clicked, the checkbox state toggles correctly.
4. It rejects a `null` factory or `null` products.

**Limitation of this test:** creating products "once" is a **specific design choice of this `Application` version**, not a universal rule of Abstract Factory. If a real application creates products per window, the call-count assertions would differ.

Beyond `ApplicationTest`, you need a separate set of **contract tests for each concrete factory**: `WindowsFactory` must create the Windows family; `MacFactory` must create the macOS family. Unit testing `Application` with a fake factory **cannot replace** testing the family consistency of real concrete factories.

## 9. Common mistakes when Application uses a factory

| Symptom | Problem | Fix |
| --- | --- | --- |
| `Application` contains `switch(platform)` calling concrete constructors | Duplicates variant-selection responsibility | Move selection to the composition root and inject `GUIFactory` |
| `Application` calls `new WindowsFactory()` inside its constructor | Cannot swap variants via injection | Accept `GUIFactory` as a parameter |
| Button from factory A, checkbox from factory B | Can mix two families | Obtain the product set from **the same selected factory** |
| `Application` casts `(WindowsButton) factory.createButton()` | Reintroduces dependency on implementation | Use only the `Button` API; revisit the contract if behavior is missing |
| Factory handles the "click toggles checkbox" event itself | Mixes instantiation with shared behavior coordination | Keep event wiring in `Application` or a controller |
| Factory returns `null` | Crashes at usage site | Document and test the contract; validate early if needed |
| A singleton factory caches a stateful checkbox across multiple windows | Risks unintended shared state | Define product lifecycles and avoid improperly sharing mutable objects |
| Switching theme while keeping old products | UI is inconsistent with the new configuration | Define where products are recreated or updated |
| Testing `Application` always spins up real UI | Hard to isolate, slow, environment-dependent | Use a fake factory; put UI integration tests in a separate layer |

### Why not pass Button and Checkbox directly?

A constructor `Application(Button button, Checkbox checkbox)` can also be a sensible design, especially if the application only needs one pre-assembled product pair. However, when `Application` needs to **create additional components from the same family** or control creation timing, accepting `GUIFactory` expresses that responsibility more clearly.

Conversely, if all products are already created at the composition root and `Application` never creates more objects, injecting the products directly can be simpler. Do not add a factory just to add classes; choose the abstraction based on lifecycle management and product-grouping needs.

### Why not use one GUIFactory for everything?

Abstract Factory does not mean **every product type in the entire program** belongs in a single interface. `GUIFactory` should focus on products that vary together as a family. Unrelated objects, such as a database or logger, can have their own dependencies. If every factory has to implement dozens of methods that only a few platforms support, the contract may be too broad.

## 10. Extending Application when adding variants or products

**Adding a product family.** Suppose Linux is added with `LinuxButton` and `LinuxCheckbox`. You create `LinuxFactory implements GUIFactory` and update the factory selector. If product interfaces are unchanged and both new classes follow the contracts, **`Application` stays unchanged**.

**Adding a product type.** Suppose every platform needs a `Slider`. You add `Slider createSlider()` to `GUIFactory`, implement it in all concrete factories, and update `Application` if it is responsible for coordinating sliders. This is a change **along the product-type axis**, so its impact is broader.

**Products supported by only a few families.** If only desktop needs `NativeMenuBar`, do not blindly add `createNativeMenuBar()` to every `GUIFactory` and force Web to return `null`. Consider a separate capability interface or specialized factory; desktop clients request the appropriate dependency.

**Opening multiple windows.** Consider holding `GUIFactory` as a field and creating a fresh `Button`/`Checkbox` pair per window. Each pair needs its own event wiring; do not let a button in window B control the checkbox in window A.

**Integrating a dependency injection framework.** A DI framework can provide `WindowsFactory` or `MacFactory` bound to `GUIFactory` based on configuration. That changes **how the dependency is supplied**, not `Application`'s role. Define the scope of the factory and created products carefully to avoid wrongly sharing stateful objects.

## 11. Practice exercises

### Exercise 1 — Complete Application's constructor

Fill in the missing parts so `Application` does not depend on Windows/macOS classes:

~~~java
final class Application {
    private final Button button;
    private final Checkbox checkbox;

    Application(GUIFactory factory) {
        // TODO: obtain button and checkbox from factory
        // TODO: when button is clicked, toggle checkbox state
    }
}
~~~

Hint: use `factory.createButton()`, `factory.createCheckbox()`, and `button.onClick(...)`. With `final` fields, both fields must be assigned in the constructor.

### Exercise 2 — Add a variant

Create `LinuxButton`, `LinuxCheckbox`, and `LinuxFactory implements GUIFactory`. Add `LINUX` to `Platform` and the new mapping in `GUIFactorySelector`. Predict which lines in `Application` need edits: **none**, provided all contracts and interaction rules remain unchanged.

### Exercise 3 — Spot a cross-family bug

What is wrong with the following Windows factory?

~~~java
final class WindowsFactory implements GUIFactory {
    @Override
    public Button createButton() {
        return new WindowsButton();
    }

    @Override
    public Checkbox createCheckbox() {
        return new MacCheckbox();
    }
}
~~~

Explain why Java still compiles this and design a test that catches returning products from different families. You may observe `render()` behavior in this example or use a more suitable property/test mechanism in production code.

### Exercise 4 — Change the lifecycle

New requirement: an `Application` can open three windows, each with an independent checkbox. Is storing a single checkbox in the constructor still appropriate? Propose how to use `GUIFactory` per window and verify that clicking in one window does not affect another window.

### Exercise 5 — Testing with fakes

Extend `ApplicationTest` to record **how many times** the handler is invoked after three clicks, or verify that `Application` rejects invalid inputs according to your chosen contract. Avoid making tests depend on platform-specific formatting strings when the goal is only to test coordination logic.

## 12. Checklist before finishing Application

- [ ] `Application`'s constructor receives `GUIFactory` as a parameter or through an equivalent injection mechanism.
- [ ] `Application` does not directly instantiate `WindowsButton`, `MacButton`, or other concrete products.
- [ ] `Button` and `Checkbox` are obtained from the same factory matching one variant.
- [ ] `Application` coordinates products using methods on the **product interfaces**.
- [ ] The application entry point is where the concrete factory is selected from configuration.
- [ ] It is clear whether the factory/products are created once or per window/request.
- [ ] There is a clear rule for handling a `null` factory or `null` products if the contract permits encountering them.
- [ ] Unit tests for `Application`'s coordination logic are separated from tests for each concrete factory.
- [ ] Adding a new family leaves `Application`'s logic intact when contracts do not change.
- [ ] When adding a new product type, the impact on the factory interface and concrete factories is evaluated.

**Remember:** `Application` is **the client of Abstract Factory**. It accepts `GUIFactory`, obtains products via `createButton()` and `createCheckbox()`, and coordinates them through `Button` and `Checkbox`. Deciding between Windows and macOS belongs to **the composition root and concrete factories**, enabling the same application logic to work with multiple compatible product families.
