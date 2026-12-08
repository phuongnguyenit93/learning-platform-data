# Replacing Concrete Class Dependencies with Constructor Injection in Clients

## 1. Problem to Refactor

In the **Abstract Factory** design pattern, clients should request same-family products through an **abstract factory** and work only with **product interfaces**. However, an application often begins by directly instantiating concrete objects:

~~~java
class SettingsPanel {
    private final LightButton saveButton = new LightButton();
    private final LightCheckbox notifications = new LightCheckbox();
}
~~~

This style is sufficient if the application only has the Light theme. When Dark needs to be supported, the client starts accumulating `if` or `switch` branches to choose `LightButton`, `DarkButton`, `LightCheckbox`, and `DarkCheckbox`. The more product types and variants there are, the more places need editing.

**Refactoring goal:** Move the decision of selecting a product family out to the **application assembly point** (*composition root*), then **pass a factory through the client's constructor**. The client uses `UiFactory`, `Button`, and `Checkbox` instead of calling `new` on concrete product classes itself.

This lesson belongs to the **Refactoring** chapter of the Abstract Factory module and focuses on *constructor injection*:

- Recognize when a client depends on concrete classes.
- Create small abstractions for the factory and products.
- Move concrete factory selection to the composition root.
- Convert the client to accept a mandatory factory via its constructor.
- Preserve existing behavior while changing structure and enable adding a new product family.
- Test outcomes, dependency boundaries, and error scenarios.

Constructor injection is one way to perform **dependency injection (DI)**: dependencies are supplied from outside when instantiating the client, rather than the client choosing and creating them itself. This technique can be implemented entirely in plain Java without any DI framework.

## 2. Identifying Dependencies Before Modifying Code

Suppose the settings screen `SettingsPanel` displays a Button and a Checkbox. The application has two UI families:

| Product type | Light family | Dark family | Abstraction the client should use |
| --- | --- | --- | --- |
| Save button | `LightButton` | `DarkButton` | `Button` |
| Enable notifications box | `LightCheckbox` | `DarkCheckbox` | `Checkbox` |
| Product creator | `LightUiFactory` | `DarkUiFactory` | `UiFactory` |

The following code reflects an inconvenient way to scale:

~~~java
class SettingsPanel {
    String render(String theme) {
        if ("dark".equals(theme)) {
            DarkButton button = new DarkButton();
            DarkCheckbox checkbox = new DarkCheckbox();
            return button.render() + " | " + checkbox.render();
        }

        LightButton button = new LightButton();
        LightCheckbox checkbox = new LightCheckbox();
        return button.render() + " | " + checkbox.render();
    }
}
~~~

Here, `SettingsPanel` knows all four product classes and decides the family itself based on a configuration string. Adding a High Contrast family forces modifying screen logic. Adding another product type like `Slider` also requires updating the object creation branches.

In the rest of this lesson, we refactor **a working Light-only version** and then extend it to Dark. That approach separates two tasks: **preserving behavior** after refactoring and **extending family selection**.

### 2.1. Before and After Structure

~~~mermaid
flowchart LR
    subgraph Before["Before refactoring"]
        C1["SettingsPanel"] --> LB["new LightButton()"]
        C1 --> LC["new LightCheckbox()"]
    end
    subgraph After["After refactoring"]
        Root["Bootstrap / composition root"] -->|"new LightUiFactory or DarkUiFactory"| Concrete["ConcreteFactory"]
        Root -->|"pass UiFactory via constructor"| C2["SettingsPanel"]
        C2 -->|"createButton / createCheckbox"| F["UiFactory"]
        Concrete -.->|"implements"| F
        F --> B["Button interface"]
        F --> K["Checkbox interface"]
    end
~~~

The "After refactoring" diagram depicts object **roles**. In Java, calling `factory.createButton()` executes on the corresponding concrete factory, returning the product to the client via the `Button` interface; the interface itself does not instantiate objects.

## 3. Code Before Refactoring: Client Instantiates Concrete Classes Directly

Place the example below in `BeforeInjection.java`. This is a standalone runnable program in Java 17+.

~~~java
public final class BeforeInjection {

    static final class LightButton {
        String render() {
            return "LightButton";
        }
    }

    static final class LightCheckbox {
        private boolean checked;

        void setChecked(boolean checked) {
            this.checked = checked;
        }

        boolean isChecked() {
            return checked;
        }

        String render() {
            return "LightCheckbox";
        }
    }

    static final class SettingsPanel {
        // Client selects and creates Light products itself.
        private final LightButton saveButton = new LightButton();
        private final LightCheckbox notifications = new LightCheckbox();

        void setNotificationsEnabled(boolean enabled) {
            notifications.setChecked(enabled);
        }

        String render() {
            return saveButton.render()
                + " | " + notifications.render()
                + " | notifications=" + notifications.isChecked();
        }
    }

    public static void main(String[] args) {
        SettingsPanel panel = new SettingsPanel();
        panel.setNotificationsEnabled(true);
        System.out.println(panel.render());
    }
}
~~~

Run:

~~~bash
javac BeforeInjection.java
java BeforeInjection
~~~

Expected output:

~~~text
LightButton | LightCheckbox | notifications=true
~~~

This is the **behavioral baseline** to preserve after refactoring. Setting `true` on the Checkbox and the corresponding output must remain unchanged when Light is still chosen.

### 3.1. Why Does the Current Dependency Cause Trouble?

The client currently mixes three responsibilities:

1. **Choosing implementation:** deciding to use `LightButton` and `LightCheckbox`.
2. **Creating objects:** calling the constructor of each concrete product.
3. **Executing functionality:** enabling notifications and rendering the screen.

In Abstract Factory, the first two responsibilities belong to configuration and the concrete factory; the third responsibility remains with the client. Separating these responsibilities changes dependency relationships and makes it easier to extend by product family.

## 4. Safe Refactoring Steps

### Step 1 — Define Contracts of the Product Interfaces

Identify the operations `SettingsPanel` actually needs: Button has `render()`; Checkbox has `render()`, `setChecked(boolean)`, and `isChecked()`.

~~~java
interface Button {
    String render();
}

interface Checkbox {
    String render();
    void setChecked(boolean checked);
    boolean isChecked();
}
~~~

Concrete products then implement the corresponding interfaces. If existing implementations already share an interface with sufficient contracts, reuse that interface instead of creating a new one solely for DI.

**Do not push the entire API of concrete products onto the interface.** Keep only the operations the client needs to avoid creating bloated abstractions. Details such as colors, CSS codes, or custom renderers can stay in concrete products.

### Step 2 — Define the Abstract Factory

~~~java
interface UiFactory {
    Button createButton();
    Checkbox createCheckbox();
}
~~~

`UiFactory` expresses a promise: each factory can create **both product types belonging to the same family**. It contains no `if` selecting Light/Dark and does not need to know command-line configuration.

### Step 3 — Move Product Selection Logic into Concrete Factories

~~~java
final class LightUiFactory implements UiFactory {
    @Override
    public Button createButton() {
        return new LightButton();
    }

    @Override
    public Checkbox createCheckbox() {
        return new LightCheckbox();
    }
}
~~~

`DarkUiFactory` fulfills the same contract but returns `DarkButton` and `DarkCheckbox`. Concrete factories are where **concrete product classes** are allowed to be known; clients do not need to know them.

### Step 4 — Inject the Factory via the Client's Constructor

Replace the concrete fields and direct `new` calls:

~~~java
// Before
private final LightButton saveButton = new LightButton();
private final LightCheckbox notifications = new LightCheckbox();
~~~

with:

~~~java
// After: client depends only on abstractions.
private final Button saveButton;
private final Checkbox notifications;

SettingsPanel(UiFactory factory) {
    java.util.Objects.requireNonNull(factory, "factory");
    saveButton = java.util.Objects.requireNonNull(
        factory.createButton(), "createButton returned null"
    );
    notifications = java.util.Objects.requireNonNull(
        factory.createCheckbox(), "createCheckbox returned null"
    );
}
~~~

The constructor guarantees that a successfully constructed `SettingsPanel` always has both products. `null` checks surface configuration errors at instantiation time rather than letting a `NullPointerException` happen later during rendering.

**This is eager creation:** the client accepts the factory via its constructor and immediately calls the factory methods to create products. If the application only needs products when the screen opens, it can store `UiFactory` as a field and call factory methods when needed. Whether eager or lazy, the decision of choosing the concrete factory remains outside the client.

### Step 5 — Wire the Factory at the Composition Root

~~~java
UiFactory factory = new DarkUiFactory();
SettingsPanel panel = new SettingsPanel(factory);
~~~

The composition root is the only place in this example that knows configuration and concrete factories. To switch Light to Dark, you only change **the object passed in**, without editing `SettingsPanel` logic.

### Step 6 — Verify Behavior and Remove Legacy Branches

Re-run the Light scenario recorded before refactoring and compare outputs. Next, run the Dark scenario, verifying that Button/Checkbox belong to the same family and behave properly. Once all callers are migrated to the new constructor, delete old constructors that instantiated concrete products themselves and theme-selection branches with duplicate responsibility.

## 5. Java Code After Refactoring: Complete Example

Place all code below into `AfterInjection.java`. The illustration compiles standalone on JDK 17+. The `theme()` property is added to make the product **family** explicit in the example and support consistency checks.

~~~java
import java.util.Locale;
import java.util.Objects;

public final class AfterInjection {

    enum Theme {
        LIGHT, DARK
    }

    // Abstract products
    interface UiProduct {
        Theme theme();
        String render();
    }

    interface Button extends UiProduct {}

    interface Checkbox extends UiProduct {
        void setChecked(boolean checked);
        boolean isChecked();
    }

    // Light product family
    record LightButton() implements Button {
        @Override
        public Theme theme() {
            return Theme.LIGHT;
        }

        @Override
        public String render() {
            return "LightButton";
        }
    }

    static final class LightCheckbox implements Checkbox {
        private boolean checked;

        @Override
        public Theme theme() {
            return Theme.LIGHT;
        }

        @Override
        public void setChecked(boolean checked) {
            this.checked = checked;
        }

        @Override
        public boolean isChecked() {
            return checked;
        }

        @Override
        public String render() {
            return "LightCheckbox";
        }
    }

    // Dark product family
    record DarkButton() implements Button {
        @Override
        public Theme theme() {
            return Theme.DARK;
        }

        @Override
        public String render() {
            return "DarkButton";
        }
    }

    static final class DarkCheckbox implements Checkbox {
        private boolean checked;

        @Override
        public Theme theme() {
            return Theme.DARK;
        }

        @Override
        public void setChecked(boolean checked) {
            this.checked = checked;
        }

        @Override
        public boolean isChecked() {
            return checked;
        }

        @Override
        public String render() {
            return "DarkCheckbox";
        }
    }

    // Abstract factory
    interface UiFactory {
        Button createButton();
        Checkbox createCheckbox();
    }

    // Concrete factories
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

    // Client: no references to concrete products/factories
    static final class SettingsPanel {
        private final Button saveButton;
        private final Checkbox notifications;

        SettingsPanel(UiFactory factory) {
            Objects.requireNonNull(factory, "factory");
            saveButton = Objects.requireNonNull(
                factory.createButton(), "createButton returned null"
            );
            notifications = Objects.requireNonNull(
                factory.createCheckbox(), "createCheckbox returned null"
            );
        }

        void setNotificationsEnabled(boolean enabled) {
            notifications.setChecked(enabled);
        }

        boolean notificationsEnabled() {
            return notifications.isChecked();
        }

        Theme buttonTheme() {
            return saveButton.theme();
        }

        Theme checkboxTheme() {
            return notifications.theme();
        }

        String render() {
            return saveButton.render()
                + " | " + notifications.render()
                + " | notifications=" + notifications.isChecked();
        }
    }

    // Composition root: chooses and injects concrete factory
    public static void main(String[] args) {
        String family = args.length == 0
            ? "light"
            : args[0].toLowerCase(Locale.ROOT);

        UiFactory factory = switch (family) {
            case "light" -> new LightUiFactory();
            case "dark" -> new DarkUiFactory();
            default -> throw new IllegalArgumentException(
                "Unsupported family: " + family
            );
        };

        SettingsPanel panel = new SettingsPanel(factory);
        panel.setNotificationsEnabled(true);
        System.out.println(panel.render());
    }
}
~~~

Run:

~~~bash
javac AfterInjection.java
java AfterInjection light
java AfterInjection dark
~~~

Expected output:

~~~text
LightButton | LightCheckbox | notifications=true
DarkButton | DarkCheckbox | notifications=true
~~~

Each line above belongs to **a separate run** with either the Light or Dark argument. The Light run preserves the exact same output content as `BeforeInjection`; the Dark run goes through **the same client**, differing only in the concrete factory chosen by `main()`.

### 5.1. Distinguishing Injecting a Factory from Injecting Products

The constructor above accepts **`UiFactory`**, and then the client calls `createButton()` and `createCheckbox()`. Another option is injecting `Button` and `Checkbox` directly:

~~~java
SettingsPanel(Button button, Checkbox checkbox) {
    this.saveButton = Objects.requireNonNull(button);
    this.notifications = Objects.requireNonNull(checkbox);
}
~~~

Injecting individual products can be appropriate when the client only needs pre-assembled dependencies. However, the task of this lesson is to switch the client to **constructor injection of a factory** so the client can proactively create **same-family products** at the timing and quantity it requires.

If `LightButton` and `DarkCheckbox` are injected separately from two different sources, family selection becomes scattered and consistency is easily violated. Choosing between injecting a factory or injecting a complete **product bundle** depends on lifecycle rules and how the client uses products.

## 6. Call Flow After Switching to Constructor Injection

~~~mermaid
sequenceDiagram
    autonumber
    participant Root as Composition root
    participant Factory as DarkUiFactory
    participant Client as SettingsPanel
    participant Button as DarkButton
    participant Checkbox as DarkCheckbox

    Root->>Factory: new DarkUiFactory()
    Root->>Client: new SettingsPanel(factory: UiFactory)
    activate Client
    Client->>Factory: createButton()
    Factory->>Button: new DarkButton()
    Button-->>Factory: instance
    Factory-->>Client: Button
    Client->>Factory: createCheckbox()
    Factory->>Checkbox: new DarkCheckbox()
    Checkbox-->>Factory: instance
    Factory-->>Client: Checkbox
    deactivate Client
    Root->>Client: setNotificationsEnabled(true)
    Client->>Checkbox: setChecked(true)
    Root->>Client: render()
    Client->>Button: render()
    Client->>Checkbox: render()
    Client-->>Root: "DarkButton | DarkCheckbox | notifications=true"
~~~

In this sequence:

- `main()` selects `DarkUiFactory` based on input. **The client does not select the family.**
- The constructor accepts a reference of type `UiFactory`, yet at runtime that reference points to `DarkUiFactory`.
- Both factory method calls are **dynamically dispatched** to `DarkUiFactory` and return `DarkButton`, `DarkCheckbox`.
- Products are stored under types `Button` and `Checkbox`. When the client calls `render()`, Java executes the method on the corresponding concrete product.

**Constructor injection does not mean a DI framework automatically creates the right family.** With manual Java, the composition root is responsible for choosing and supplying dependencies; with Spring or other frameworks, that responsibility is typically expressed through bean/binding configuration.

## 7. Tests to Protect the Refactoring

A successful refactoring needs to prove two things: **existing behavior is preserved** when using Light, and the client works with a new family **without modifying logic**. A third check can be added: the client actually relies on the factory injected by the caller.

The JUnit 5 example below sits in `AfterInjectionTest.java`, in the same package as `AfterInjection.java`. Configure the `junit-jupiter` dependency (including `junit-jupiter-params`) in the test project.

### 7.1. Running the Same Contract Across Each Family

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.List;
import java.util.function.Supplier;
import java.util.stream.Stream;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.MethodSource;

class AfterInjectionTest {

    record FamilyCase(
        String name,
        AfterInjection.Theme expectedTheme,
        Supplier<AfterInjection.UiFactory> createFactory,
        String expectedOutput
    ) {
        @Override
        public String toString() {
            return name;
        }
    }

    static Stream<FamilyCase> families() {
        return Stream.of(
            new FamilyCase(
                "Light",
                AfterInjection.Theme.LIGHT,
                AfterInjection.LightUiFactory::new,
                "LightButton | LightCheckbox | notifications=true"
            ),
            new FamilyCase(
                "Dark",
                AfterInjection.Theme.DARK,
                AfterInjection.DarkUiFactory::new,
                "DarkButton | DarkCheckbox | notifications=true"
            )
        );
    }

    @ParameterizedTest(name = "{0} - constructor injection")
    @MethodSource("families")
    void one_client_works_with_each_family(FamilyCase c) {
        AfterInjection.SettingsPanel panel =
            new AfterInjection.SettingsPanel(c.createFactory().get());

        assertEquals(c.expectedTheme(), panel.buttonTheme());
        assertEquals(c.expectedTheme(), panel.checkboxTheme());

        panel.setNotificationsEnabled(true);
        assertTrue(panel.notificationsEnabled());
        assertEquals(c.expectedOutput(), panel.render());

        panel.setNotificationsEnabled(false);
        assertFalse(panel.notificationsEnabled());
    }

    @Test
    void rejects_missing_factory() {
        NullPointerException error = assertThrows(
            NullPointerException.class,
            () -> new AfterInjection.SettingsPanel(null)
        );

        assertEquals("factory", error.getMessage());
    }

    @Test
    void client_uses_factory_it_was_given() {
        List<String> calls = new ArrayList<>();

        AfterInjection.UiFactory recordingFactory =
            new AfterInjection.UiFactory() {

                @Override
                public AfterInjection.Button createButton() {
                    calls.add("createButton");
                    return new AfterInjection.Button() {
                        @Override
                        public AfterInjection.Theme theme() {
                            return AfterInjection.Theme.LIGHT;
                        }

                        @Override
                        public String render() {
                            return "FakeButton";
                        }
                    };
                }

                @Override
                public AfterInjection.Checkbox createCheckbox() {
                    calls.add("createCheckbox");
                    return new AfterInjection.Checkbox() {
                        private boolean checked;

                        @Override
                        public AfterInjection.Theme theme() {
                            return AfterInjection.Theme.LIGHT;
                        }

                        @Override
                        public void setChecked(boolean value) {
                            checked = value;
                        }

                        @Override
                        public boolean isChecked() {
                            return checked;
                        }

                        @Override
                        public String render() {
                            return "FakeCheckbox";
                        }
                    };
                }
            };

        AfterInjection.SettingsPanel panel =
            new AfterInjection.SettingsPanel(recordingFactory);

        assertEquals(
            List.of("createButton", "createCheckbox"),
            calls
        );

        panel.setNotificationsEnabled(true);

        assertEquals(
            "FakeButton | FakeCheckbox | notifications=true",
            panel.render()
        );
    }
}
~~~

The sample tests have a total of **4 test executions**: two parameterized runs (Light and Dark), one test rejecting a `null` factory, and one test confirming the injected factory is actually called.

The recording factory test does not need to know `LightButton` or `DarkButton`. If the client accidentally reverts to `new LightButton()` and `new LightCheckbox()`, the output `FakeButton | FakeCheckbox` will not appear as expected. This is a useful behavioral check for **the dependency path** after refactoring.

### 7.2. Which Assertions Really Matter?

| ID | What to prove | Failure symptom |
| --- | --- | --- |
| **RF-01** | With the Light factory, behavior matches before refactoring | Output changes or Checkbox does not hold state |
| **RF-02** | With the Dark factory, the client needs no edits | Output is not Dark or Light products leak in |
| **RF-03** | Client uses the factory passed by the caller | Recording factory records no calls |
| **RF-04** | Client requests all required product types | Missing `createButton()` or `createCheckbox()` |
| **RF-05** | Invalid factory input is rejected early | Constructor accepts `null` and failure happens later |
| **RF-06** | Factory's products match the expected family | `buttonTheme()` or `checkboxTheme()` differs from Light/Dark oracle |

Expectations must come from **an independent specification or fixture**, not from the very product under test. For instance, comparing `assertEquals(panel.buttonTheme(), panel.checkboxTheme())` only confirms the two products declare the same family; if both declare the wrong family, the test would still pass. `expectedTheme` in the fixture catches that case.

## 8. Error-Prone Situations During Migration

### 8.1. Injecting a Concrete Factory Instead of the Abstract Factory

~~~java
// Avoids hardcoding product `new` calls, but still ties client to Light family.
SettingsPanel(LightUiFactory factory) {
    this.saveButton = factory.createButton();
    this.notifications = factory.createCheckbox();
}
~~~

This constructor only accepts `LightUiFactory`; using `DarkUiFactory` forces changing the parameter type or writing another constructor. The parameter type should be `UiFactory` so the client does not depend on a concrete family.

### 8.2. Default Constructor Instantiating a Concrete Factory Itself

~~~java
// Still hardcodes Light right inside the client.
SettingsPanel() {
    this(new LightUiFactory());
}
~~~

This can be a short-term transition step when many old callers are not yet updated, but if kept long term, the client still knows `LightUiFactory` and it is hard to ensure every creation path uses the official configuration. Update callers to the constructor taking `UiFactory`, then remove the default constructor.

### 8.3. Putting a Service Locator Inside the Client

~~~java
SettingsPanel() {
    UiFactory factory = GlobalRegistry.resolve(UiFactory.class);
    this.saveButton = factory.createButton();
    this.notifications = factory.createCheckbox();
}
~~~

The client no longer calls `new LightUiFactory()` directly, yet still **looks up its own dependency** via a global registry. Dependency relationships are hidden, test setup has to configure global state, and tests can easily interfere with each other.

With constructor injection, required dependencies are expressed explicitly in the constructor signature: `SettingsPanel(UiFactory factory)`.

### 8.4. Choosing One Family for Button and Another for Checkbox

~~~java
UiFactory light = new LightUiFactory();
UiFactory dark = new DarkUiFactory();

Button button = light.createButton();
Checkbox checkbox = dark.createCheckbox();
~~~

The products still satisfy the interfaces, yet do not belong to the same family. In this exercise, a client receives **one factory** and uses that factory to create both Button and Checkbox. If a system has multiple independent factories, product coordination rules across those factories must be defined explicitly.

### 8.5. Injecting a Factory While Continuing to Use Concrete Classes in Logic

~~~java
Button button = factory.createButton();

if (button instanceof LightButton) {
    // Light-specific logic inside client.
}
~~~

Even though instantiation has been separated, the client still depends on the implementation. If the behavior is common to all Buttons, move it onto the `Button` interface. If it is a specialized capability, design an additional abstraction or move handling to the responsible component, rather than having the client branch by concrete class.

### 8.6. Ignoring the Lifecycle of the Factory and Products

Constructor injection **does not automatically solve ownership**. In the example, Button and Checkbox are objects that do not need closing. With database sessions, connections, writers, or other resources, you must specify who owns the resource and when it is closed.

- If the factory merely borrows from a connection pool provided by bootstrap, `SettingsPanel` should not close the pool.
- If the factory returns a product handle with `close()`, determine which caller or session owns that handle.
- If the factory is replaced while the screen is active, old products **do not automatically transform into new products**. You must rebuild dependencies or provide a safe reconfiguration flow.

## 9. Preserving Old Behavior Across Real-World Migration Steps

Refactoring production code usually involves multiple callers and tests. You can proceed through small checkpoints:

| Phase | Edit | Verification to have |
| --- | --- | --- |
| **0. Lock behavior** | Record outputs, UI actions, Light family invariants | Existing regression tests green |
| **1. Create abstractions** | Create/standardize `Button`, `Checkbox`, `UiFactory` | Concrete products/factories compile and fulfill contracts |
| **2. Inject into client** | Replace concrete fields with interfaces; add `SettingsPanel(UiFactory)` | Client runs with Light, preserving initial behavior |
| **3. Update callers** | Composition root creates `LightUiFactory` and passes via constructor | No callers create the client without the dependency |
| **4. Add Dark family** | Add Dark products/factory, register at composition root | Same tests run for Dark; both products share the same family |
| **5. Remove old paths** | Delete `new` product calls in client, default constructor, or duplicate theme branches | No concrete product/factory dependencies left in client |

Organizing checkpoints helps catch bugs early. A change in dependency structure should be verified with existing behavior, whereas adding a new theme should have its own test cases to avoid confusing regressions with new-feature implementation errors.

**Do not delete or modify components outside your controlled scope.** When refactoring a real system, before deleting an old constructor, find all callers and migrate them to the new signature.

## 10. How Does Constructor Injection Impact Extensibility?

After refactoring, to add a High Contrast family (when both Button and Checkbox already have stable interfaces):

~~~java
final class HighContrastUiFactory implements UiFactory {
    @Override
    public Button createButton() {
        return new HighContrastButton();
    }

    @Override
    public Checkbox createCheckbox() {
        return new HighContrastCheckbox();
    }
}
~~~

The snippet above is an extension outline: `HighContrastButton` and `HighContrastCheckbox` need to be defined according to the abstract product contracts. The factory selection point in the composition root gains a new configuration entry; the client still receives `UiFactory`.

However, if the new requirement is **adding a `Slider` product type to all families**, `UiFactory` must be extended with `createSlider()` and all existing concrete factories updated. Constructor injection **decouples clients from concrete classes**, without eliminating the cost of extending the abstract factory contract.

One design evaluation criterion is: **does the client still need to change for a new concrete family, even when the client's business behavior hasn't changed?** If the answer is yes, look for where concrete classes or family selection logic are still leaking into the client.

## 11. Comparing Constructor Injection with Other Dependency Supply Techniques

| Dependency supply method | Example | Characteristics |
| --- | --- | --- |
| **Constructor injection** | `new SettingsPanel(uiFactory)` | Mandatory dependency, explicit right upon object creation |
| **Method injection** | `panel.show(uiFactory)` | Factory only needed for one operation; caller must pass it every time |
| **Setter injection** | `panel.setFactory(uiFactory)` | Can swap dependency after creation; easy to have unconfigured state if uncontrolled |
| **Service Locator** | `Registry.resolve(UiFactory.class)` in client | Dependency relationship hidden behind global lookup |
| **Hardcoding concrete class** | `new LightUiFactory()` in client | Hard to swap families and hard to isolate in tests |

Constructor injection is usually suitable when the factory is a **mandatory dependency** throughout the client's lifetime. If the client executes only a short command and the factory is a parameter to that command, method injection can also be reasonable. There is no rule that every dependency in every project must be injected via constructor.

### 11.1. No DI Container Needed for This Problem

`new SettingsPanel(new LightUiFactory())` at bootstrap is already constructor injection, because **outside the client** decides which factory to create. Spring or Guice only automate the configuration/assembly step; depending on interfaces and establishing ownership conventions remain part of application design.

### 11.2. Checking Scope When a Factory Has State

A factory may be stateless and reused; or it may hold configuration, tenant context, or session state. If it holds state or resources, determine whether the factory is created **per request**, **per session**, or **application-wide**. Passing the same stateful factory instance into multiple clients does not automatically guarantee thread safety.

With the current design, `SettingsPanel` only uses the factory in its constructor and retains the created products. To swap families later, the system can **construct a new SettingsPanel with the new factory**. Avoid mutating a factory reference inside a client still holding old products without a synchronization strategy.

## 12. Practice Exercise

A report export system has two families:

- `PdfExportFactory` creates `PdfHeader` and `PdfTable`.
- `HtmlExportFactory` creates `HtmlHeader` and `HtmlTable`.

Initial code:

~~~java
class ReportPage {
    private final PdfHeader header = new PdfHeader();
    private final PdfTable table = new PdfTable();

    String export() {
        return header.render() + table.render();
    }
}
~~~

**Requirements:**

1. Define `Header`, `Table`, and `ExportFactory`, where the factory has `createHeader()` and `createTable()`.
2. Create `PdfExportFactory` and `HtmlExportFactory`, each returning products of the same family.
3. Change `ReportPage` to accept `ExportFactory` via its constructor, storing products under interface types.
4. At the composition root, select PDF or HTML based on configuration and pass the factory to `ReportPage`.
5. Write a test using a fake factory to confirm `ReportPage` actually uses the injected dependency.
6. Write a test using both real factories, confirming products belong to the same family and output matches the expected format.
7. Point out why leaving `new PdfHeader()` inside `ReportPage` means the refactoring is incomplete.

**Design hint:**

~~~java
interface ExportFactory {
    Header createHeader();
    Table createTable();
}

class ReportPage {
    private final Header header;
    private final Table table;

    ReportPage(ExportFactory factory) {
        java.util.Objects.requireNonNull(factory);
        this.header = java.util.Objects.requireNonNull(
            factory.createHeader()
        );
        this.table = java.util.Objects.requireNonNull(
            factory.createTable()
        );
    }

    String export() {
        return header.render() + table.render();
    }
}
~~~

The hint assumes the two product interfaces `Header` and `Table` already declare `render()`; the rest of the exercise is implementing the two families and tests. Do not edit the body of `ReportPage.export()` to add an `if (pdf)` branch: the goal is to keep client logic independent of concrete families.

## 13. Post-Refactoring Review Checklist

- [ ] Client constructor accepts `UiFactory` or equivalent abstraction, **not a fixed concrete factory**.
- [ ] Client does not directly `new` concrete products.
- [ ] Client does not read configuration itself to pick Light/Dark; composition root handles family selection.
- [ ] Concrete factories create all products with matching interfaces and same family.
- [ ] Products are stored and used via interfaces; no casting to concrete classes in the client.
- [ ] Factory is a mandatory dependency, validated when initializing the client.
- [ ] Callers of old constructors have been updated; obsolete legacy branches are removed.
- [ ] Regression tests for existing families remain green.
- [ ] The same test suite runs across multiple concrete factories with independent expectations.
- [ ] Where a factory uses resources or holds state, usage scope and closing ownership are defined.
- [ ] Adding a new concrete family only requires concrete products, a concrete factory, selection configuration, and tests, assuming product interfaces do not change.

## 14. Key Takeaways

When a client calls `new LightButton()` itself, it simultaneously executes business logic and decides which product class to create. **Constructor injection of Abstract Factory** moves that decision outside: the composition root picks the concrete factory, the client receives `UiFactory`, then calls factory methods and uses products through interfaces.

This structure makes dependencies explicit, enables testing with fake factories, and allows swapping Light for Dark without modifying screen logic. To refactor safely, lock down initial behavior, migrate one dependency boundary at a time, verify with tests, and uphold consistency across the entire product family.
