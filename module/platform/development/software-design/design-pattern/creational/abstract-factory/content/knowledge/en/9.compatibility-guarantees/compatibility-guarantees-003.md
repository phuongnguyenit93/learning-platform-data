# Restricting APIs and Constructors to Reduce Accidental Family Mixing

In **Abstract Factory**, each concrete factory typically creates a **compatible family of products**. For example, `WindowsUiFactory` creates Windows-styled buttons and checkboxes, while `MacUiFactory` creates macOS-styled buttons and checkboxes. However, simply writing `createButton()` and `createCheckbox()` methods is not enough to prevent a client from accidentally mixing products from the two families.

This lesson belongs to the **Compatibility Guarantees** chapter of the **Learning Abstract Factory in Design Patterns** module. Its focus is on **restricting the API surface and constructor visibility** so that call sites cannot easily create, replace, or cross-pair products arbitrarily. This is a structural control technique to reduce bugs, not a promise that Java will automatically detect every incompatibility.

## 1. What is product-family mixing and why is it dangerous?

Suppose an application has two product types:

- `Button`: renders a button and responds to click actions.
- `Checkbox`: renders a toggle option and manages checked state.

And two implementation families:

| Product Family | Button | Checkbox |
| --- | --- | --- |
| Windows | `WindowsButton` | `WindowsCheckbox` |
| macOS | `MacButton` | `MacCheckbox` |

Both buttons implement the `Button` interface; both checkboxes implement the `Checkbox` interface. **Interface compatibility** lets the client call the same methods, whereas **intra-family compatibility** may also encompass UI conventions, measurement units, protocol versions, resource management, or event-dispatch mechanisms.

For instance, a screen using `WindowsButton` alongside `MacCheckbox` may still compile, but:

- The components have inconsistent colors, sizes, or shortcut-key handling.
- In a real toolkit, each widget may depend on its own native event loop or context.
- In a non-UI example, a `SqlTransaction` and a `SqlStatement` created from two different connections can break transaction boundaries.

**Design goal:** at every usage boundary, the client receives a **consistently configured product bundle**, while family selection lives in a single place with clear responsibility.

## 2. What does Abstract Factory guarantee?

A typical factory interface:

```java
interface UiFactory {
    Button createButton();
    Checkbox createCheckbox();
}
```

Both methods return **product interfaces**, so the client does not need to care about concrete classes. A concrete factory can select one family:

```java
final class WindowsUiFactory implements UiFactory {
    public Button createButton() { return new WindowsButton(); }
    public Checkbox createCheckbox() { return new WindowsCheckbox(); }
}
```

If the client **only invokes methods on the single factory provided to it**, the returned products will belong to the same family **when the concrete factory is implemented correctly**.

However, the `UiFactory` interface itself does not establish a type-level constraint that `createButton()` and `createCheckbox()` necessarily return the same family. A buggy implementation could still return a Windows product from the first method and a macOS product from the second.

Therefore, three layers of assurance must be distinguished:

1. **API design:** restricting paths so clients cannot easily pick individual products independently.
2. **Factory implementation:** ensuring each concrete factory actually creates products belonging to its own family.
3. **Testing and integration checks:** verifying behavioral, lifecycle, and runtime compatibility rules that shared types cannot fully express.

## 3. Counterexample: Public constructors allow cross-pairing

Suppose the product interfaces already exist, but the client is allowed to assemble the screen itself:

```java
interface Button {
    void click();
}

interface Checkbox {
    boolean isChecked();
}

final class SettingsScreen {
    private final Button saveButton;
    private final Checkbox notifications;

    public SettingsScreen(Button saveButton, Checkbox notifications) {
        this.saveButton = saveButton;
        this.notifications = notifications;
    }
}
```

When two concrete factories appear together in the client, the following call is type-valid:

```java
UiFactory windows = new WindowsUiFactory();
UiFactory mac = new MacUiFactory();

SettingsScreen screen = new SettingsScreen(
    windows.createButton(),  // Windows button
    mac.createCheckbox()     // macOS checkbox
);
```

The problem does not lie in `Button` and `Checkbox` being interfaces. The problem is that **`SettingsScreen`'s API accepts two separate products**, giving any client the power to pick and pair them.

An equally risky path is making concrete product constructors public:

```java
public WindowsButton() { /* ... */ }
public MacCheckbox() { /* ... */ }
```

The client can then bypass the factory altogether. The factory still exists, but it is no longer the single place unifying the product-family decision.

Another form is an API with independent setters:

```java
screen.setButton(windows.createButton());
screen.setCheckbox(mac.createCheckbox());
```

Even if the screen was constructed properly at the start, these setters can break consistency later. Unless partial replacement is a genuine business requirement, avoid exposing such mutators in the public API.

## 4. Design mindset: Reduce paths for creating invalid product bundles

One approach is to **let the client select the family once**, while the library creates the related components through the same factory:

```text
Caller
  │
  ├── chooses Platform.WINDOWS or Platform.MAC once
  ▼
UiKit.forPlatform(platform)   ← controlled public entry point
  │
  └── holds an internal UiFactory
         ├── createButton()
         └── createCheckbox()
                   │
                   ▼
          SettingsScreen(UiKit)
          receives a consistent bundle
```

Instead of `SettingsScreen(Button, Checkbox)`, we have the client pass a **family handle** (`UiKit` in this example) and let the screen request both components through that handle. This makes the screen's constructor express its requirement clearly: “I need **a widget family**,” rather than “I need two arbitrary widgets.”

Corresponding design decisions:

| API Surface | Design Prone to Mixing | Design Restricting Mixing |
| --- | --- | --- |
| Screen construction | Public `SettingsScreen(Button, Checkbox)` | Public `SettingsScreen(UiKit)` |
| Family selection | Two independent platform parameters for button and checkbox | Choose one `Platform` for the whole set |
| Concrete products | `public` constructors | Implementation classes and constructors hidden behind the factory |
| Concrete factories | Caller freely combines multiple factories | One configuration point produces the family handle |
| Replacing products | Public setters for individual components | No setters exposed unless specifically required |
| Lifecycle | Caller arbitrarily reuses stateful objects | Factory/kit dictates when to create fresh instances vs. share |

**Reducing the API surface** here means not offering operations the client does not need, especially operations that easily break the invariants of a product bundle.

## 5. Complete Java example: Select the family once and hide constructors

The following Java 17 example models a screen with a Save button and a checkbox. The concrete products and concrete factories are declared `private` inside the enclosing demo class; external callers cannot instantiate them directly. `UiKit` has only a `private` constructor and is obtained through the controlled factory method `forPlatform(...)`.

Save the code as `Demo.java`:

```java
import java.util.Objects;

public final class Demo {
    private Demo() {}

    public enum Platform {
        WINDOWS, MAC
    }

    // Product interfaces
    public interface Button {
        String appearance();
        void setOnClick(Runnable action);
        void click();
    }

    public interface Checkbox {
        String appearance();
        void toggle();
        boolean isChecked();
    }

    // Abstract factory used only inside the library
    private interface UiFactory {
        Button createButton();
        Checkbox createCheckbox();
    }

    // Family handle: callers cannot combine two factories on their own
    public static final class UiKit {
        private final UiFactory factory;

        private UiKit(UiFactory factory) {
            this.factory = Objects.requireNonNull(factory);
        }

        public static UiKit forPlatform(Platform platform) {
            return switch (Objects.requireNonNull(platform)) {
                case WINDOWS -> new UiKit(new WindowsFactory());
                case MAC -> new UiKit(new MacFactory());
            };
        }

        // Only internal components may obtain individual products
        private Button createButton() {
            return factory.createButton();
        }

        private Checkbox createCheckbox() {
            return factory.createCheckbox();
        }
    }

    // Public API accepting exactly one family handle
    public static final class SettingsScreen {
        private final Button saveButton;
        private final Checkbox notifications;
        private int saveCount;

        public SettingsScreen(UiKit kit) {
            Objects.requireNonNull(kit);
            this.saveButton = kit.createButton();
            this.notifications = kit.createCheckbox();
            saveButton.setOnClick(() -> saveCount++);
        }

        public String preview() {
            return saveButton.appearance() + " | " + notifications.appearance();
        }

        public void toggleNotifications() {
            notifications.toggle();
        }

        public void clickSave() {
            saveButton.click();
        }

        public boolean notificationsEnabled() {
            return notifications.isChecked();
        }

        public int saveCount() {
            return saveCount;
        }
    }

    // Windows family products: hidden classes/constructors
    private static final class WindowsButton implements Button {
        private Runnable action = () -> {};

        private WindowsButton() {}

        @Override
        public String appearance() {
            return "WindowsButton";
        }

        @Override
        public void setOnClick(Runnable action) {
            this.action = Objects.requireNonNull(action);
        }

        @Override
        public void click() {
            action.run();
        }
    }

    private static final class WindowsCheckbox implements Checkbox {
        private boolean checked;

        private WindowsCheckbox() {}

        @Override
        public String appearance() {
            return "WindowsCheckbox";
        }

        @Override
        public void toggle() {
            checked = !checked;
        }

        @Override
        public boolean isChecked() {
            return checked;
        }
    }

    // macOS family products: hidden classes/constructors
    private static final class MacButton implements Button {
        private Runnable action = () -> {};

        private MacButton() {}

        @Override
        public String appearance() {
            return "MacButton";
        }

        @Override
        public void setOnClick(Runnable action) {
            this.action = Objects.requireNonNull(action);
        }

        @Override
        public void click() {
            action.run();
        }
    }

    private static final class MacCheckbox implements Checkbox {
        private boolean checked;

        private MacCheckbox() {}

        @Override
        public String appearance() {
            return "MacCheckbox";
        }

        @Override
        public void toggle() {
            checked = !checked;
        }

        @Override
        public boolean isChecked() {
            return checked;
        }
    }

    // Concrete factories create products of the right family
    private static final class WindowsFactory implements UiFactory {
        private WindowsFactory() {}

        @Override
        public Button createButton() {
            return new WindowsButton();
        }

        @Override
        public Checkbox createCheckbox() {
            return new WindowsCheckbox();
        }
    }

    private static final class MacFactory implements UiFactory {
        private MacFactory() {}

        @Override
        public Button createButton() {
            return new MacButton();
        }

        @Override
        public Checkbox createCheckbox() {
            return new MacCheckbox();
        }
    }

    public static void main(String[] args) {
        Platform platform =
            args.length > 0 && args[0].equalsIgnoreCase("mac")
                ? Platform.MAC
                : Platform.WINDOWS;

        UiKit kit = UiKit.forPlatform(platform);
        SettingsScreen screen = new SettingsScreen(kit);
        System.out.println(screen.preview());

        screen.toggleNotifications();
        screen.clickSave();
        System.out.println(
            "notifications=" + screen.notificationsEnabled()
                + ", saves=" + screen.saveCount()
        );
    }
}
```

Run from the directory containing the file:

```bash
javac Demo.java
java Demo windows
java Demo mac
```

With `java Demo mac`, illustrative output:

```text
MacButton | MacCheckbox
notifications=true, saves=1
```

With `java Demo windows`, the first line is `WindowsButton | WindowsCheckbox`; the state and save count remain the same.

At the illustration level, `appearance()` simply returns the widget type name so we can clearly see the family selection. In a real UI, concrete classes would draw native widgets, attach events, and manage context; user-facing behaviors must still satisfy the shared interfaces.

### 5.1. Why is it hard for callers to mix products?

- `SettingsScreen` exposes only a constructor taking **one** `UiKit`; there is no constructor accepting separate `Button` and `Checkbox`.
- `UiKit.forPlatform(...)` is the only public way to obtain a family handle; `UiKit` is `final`, its constructor is `private`, and its factory field cannot be reassigned after construction.
- `WindowsFactory`, `MacFactory`, and the concrete products are `private` classes with no public constructors for external code to invoke.
- Both `UiKit.createButton()` and `UiKit.createCheckbox()` are `private`; callers cannot pull out individual products and reassemble them from two different kits. `SettingsScreen`, as a nested class inside the same enclosing class, can still access them under Java's **nestmate private access** rules.

The following snippet **will not compile** in another client class:

```java
// Invalid: concrete products are private inside Demo.
new Demo.WindowsButton();
new Demo.MacCheckbox();

// Invalid: there is no constructor taking two products.
new Demo.SettingsScreen(buttonFromWindows, checkboxFromMac);
```

This control sits on the **public API**. Code inside `Demo` still has access to create or mix objects if a developer writes a bug, which is why factory tests and code reviews remain essential.

## 6. Choosing appropriate constructor and visibility restrictions

Java offers multiple access levels, each protecting a different scope:

| Restriction Approach | Effect | Limitation to Understand |
| --- | --- | --- |
| `private` constructor | Only code with private access (e.g., same nest) can invoke it directly | Does not replace behavioral testing or factory correctness |
| `private` nested concrete classes | Completely hides implementation class names from the API outside the enclosing class | Any logic within the same nest still has access |
| Package-private classes/constructors | Blocks code from other packages under normal access checks | Any class in the same package can still instantiate them; same-package is not an absolute boundary |
| `final` on the family handle | Prevents subclasses from substituting or breaking invariants via inheritance | Does not prevent bugs inside the implementation itself |
| Non-public factory interface | Clients can only select through a controlled entry point | Harder to support external plugins if third parties must implement factories |
| Accepting one `UiKit` instead of two products | Reduces cross-pairing at the constructor | Does not prove the internal factory always creates the right family |

In a Java library with a well-structured package/module layout, public interfaces can live in an API package while concrete classes live in an `internal` or `impl` package. With JPMS, only `exports` the necessary API packages; do not export implementation packages. This organization reduces the chance of external modules depending on implementation details, though access enforcement still depends on module configuration and reflection mechanisms; it is not a standalone security boundary.

**Note:** Hiding constructors does not necessarily mean using singletons. In the example, a single `UiKit` can be used to create multiple `SettingsScreen` instances, yet each time the factory still creates **fresh** `Button` and `Checkbox` objects. If stateful products are shared indiscriminately, multiple screens can interfere with one another.

## 7. API rules that help maintain a family's invariants

### 7.1. Choose the family at the composition root

Select `UiKit` based on platform or configuration at application startup and inject it where needed. Avoid scattering `if (os == ...)` conditions around individual screens; a single family-selection point makes configuration changes easier to govern.

If multiple screens need a shared theme, you can pass **the same kit**, but distinguish between **sharing a factory** (usually reasonable) and **sharing stateful widgets** (which must be designed carefully).

### 7.2. Do not accept separate products when the client does not need them

The constructor `SettingsScreen(UiKit)` makes the product-family relationship obvious. Conversely, two parameters `Button` and `Checkbox` do not indicate that they must be compatible. If separate products must be supplied for integration reasons, design an object holding a pre-validated product bundle, or check compatibility at that boundary.

### 7.3. Avoid setters that mutate a single family member

With `setButton()` and `setCheckbox()` APIs, a client can swap individual components at runtime. If the products share an event loop or context, swapping just one can break invariants.

If switching themes or platforms at runtime is genuinely required, design a **bundle-level** method such as `replaceKit(newKit)`, and specify clearly how old widgets are disposed of, how the whole set is recreated, and how required state is transferred. In a real application, this process may need transactions or rollback if creating the new bundle fails.

### 7.4. Do not let factory methods accept per-method variant parameters

The following API inadvertently hands family-mixing power back to the caller:

```java
Button createButton(Platform buttonPlatform);
Checkbox createCheckbox(Platform checkboxPlatform);
```

If a factory represents **one family**, its product-creation methods should not accept another family-selection parameter. Instead, create the factory/kit from `Platform` once, then call `createButton()` and `createCheckbox()` on that same object.

### 7.5. Control the completeness of the product family

When adding a `Dialog` product type, you must add the `createDialog()` contract to the abstract factory and implement it in **every** concrete factory. This is Abstract Factory's trade-off: adding a new family is fairly smooth when product types are stable, whereas adding a new product type requires updating every factory.

Do not silently use `WindowsDialog` as a fallback for `MacFactory` just because `MacDialog` does not exist yet. If a family does not support a feature yet, express capability support explicitly in the API or reject the invalid configuration.

## 8. Distinguishing compile-time constraints from runtime checks

Restricting constructors prevents certain errors at compile time, yet some constraints cannot be expressed solely through the two product interfaces `Button` and `Checkbox`.

For example, if the system allows plugins to implement `UiFactory`, an implementation can get it wrong:

```java
final class BrokenMacFactory implements UiFactory {
    public Button createButton() {
        return new MacButton();
    }

    public Checkbox createCheckbox() {
        return new WindowsCheckbox(); // Wrong family despite valid type.
    }
}
```

This is **hypothetical internal-scope code** because the concrete classes in Section 5's example are private. It shows what happens when a factory has access to the implementations but implements them incorrectly. Java's type system only knows `WindowsCheckbox implements Checkbox`; it does not infer “button and checkbox both belong to the macOS family.”

There are three supplementary strategies, depending on requirements:

1. **Close the set of allowed factories:** hide concrete factories and only expose `UiKit.forPlatform(...)` for library-managed families, as in the example above. This is the simplest choice when the set of variants is relatively fixed.
2. **Verify family metadata at runtime:** if a plugin architecture requires external factories, validate the family ID, version, context, or relevant capabilities at the boundary. A family ID is only one signal; products claiming the same ID can still be genuinely incompatible.
3. **Encode constraints in types:** for complex APIs, generic family markers or sealed hierarchies can express more relationships between products. This increases complexity, requires avoiding unchecked casts, and still does not replace integration testing.

Do not add a family ID to every `Button` and `Checkbox` by default if clients have no need to inspect the family. Doing so can leak platform details into shared contracts just to catch an error that could have been prevented right at the constructor or composition root.

## 9. Testing compatibility guarantees and API restrictions

Ideally, combine two types of checks:

- **Compile-time API checks:** external client code cannot access concrete products, cannot invoke the `UiKit` constructor, and has no public way to pass Windows + macOS widgets into the same `SettingsScreen`.
- **Behavioral/integration tests:** selecting Windows produces two Windows products; selecting macOS produces two macOS products; shared operations work, and state across screens remains independent when required.

For the `Demo` code in Section 5, the following JUnit 5 example verifies the observable outcomes:

```java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class UiKitTest {
    @Test
    void windowsKitCreatesMatchingProducts() {
        Demo.UiKit kit = Demo.UiKit.forPlatform(Demo.Platform.WINDOWS);
        Demo.SettingsScreen screen = new Demo.SettingsScreen(kit);

        assertEquals("WindowsButton | WindowsCheckbox", screen.preview());
    }

    @Test
    void macKitCreatesMatchingProducts() {
        Demo.UiKit kit = Demo.UiKit.forPlatform(Demo.Platform.MAC);
        Demo.SettingsScreen screen = new Demo.SettingsScreen(kit);

        assertEquals("MacButton | MacCheckbox", screen.preview());
    }

    @Test
    void sharingKitDoesNotShareScreenState() {
        Demo.UiKit kit = Demo.UiKit.forPlatform(Demo.Platform.MAC);
        Demo.SettingsScreen first = new Demo.SettingsScreen(kit);
        Demo.SettingsScreen second = new Demo.SettingsScreen(kit);

        first.toggleNotifications();
        first.clickSave();

        assertTrue(first.notificationsEnabled());
        assertEquals(1, first.saveCount());
        assertFalse(second.notificationsEnabled());
        assertEquals(0, second.saveCount());
    }

    @Test
    void nullPlatformIsRejected() {
        assertThrows(
            NullPointerException.class,
            () -> Demo.UiKit.forPlatform(null)
        );
    }
}
```

Because `appearance()` is only an illustrative label, string assertions here visually confirm that the two products come from the same family. In a real project, verify compatibility using meaningful observable contracts: shared context, compatible protocols, event behavior, or integrated rendering output. Do not couple long-lived business tests to class names or log formats.

To verify that **forbidden APIs cannot be called**, set up dedicated compilation tests or a consumer test module; do not mix intentionally non-compiling code into the regular unit test suite. Ensure compilation failure occurs specifically because of visibility restrictions, not syntax errors.

## 10. Common mistakes when restricting APIs

| Mistake | Why It Fails to Solve the Problem | How to Fix |
| --- | --- | --- |
| Hiding product constructors while keeping `SettingsScreen(Button, Checkbox)` public | Callers can still pair products from two different factories. | Accept only a family handle or a pre-validated product bundle. |
| Using `UiFactory` but letting clients instantiate factories everywhere | Each screen can accidentally pick a different family. | Move family selection to the configuration root and inject from there. |
| Giving `UiKit` a public `setFactory(...)` | The factory can be swapped between `create...` calls, or the family changed while old widgets remain. | Keep the factory immutable; replace the product bundle via a controlled operation. |
| Relying only on `Objects.requireNonNull(...)` | Null checks do not verify whether two objects share a family. | Restrict loose-pairing APIs and perform real compatibility checks if needed. |
| Factory creates a singleton widget with shared state | Multiple screens can interfere with each other despite sharing a family. | Define product lifecycles and create fresh instances when independent state is needed. |
| Making every class/constructor `private` regardless of need | Blocks required extension points or plugins. | Only close off paths that create invalid bundles; keep APIs open where extensibility is needed. |
| Treating a matching family ID as sufficient | Matching labels do not prove version, context, or behavioral compatibility. | Verify contracts and concrete integration conditions. |

## 11. What if third-party extensibility is needed?

Hiding all concrete factories works well for a library with a **closed set of families** like Windows and macOS. But if the platform supports plugins, external developers may need to add `LinuxUiFactory`, `WebUiFactory`, or custom product families. In that case, two needs must be balanced:

- **Extensibility:** provide an extension point for plugins to declare a **complete factory** covering all required product types.
- **Consistency:** register the factory in a validated registry; clients still receive only a family handle pointing to an accepted factory rather than assembling individual products.

You can keep `UiFactory` in a plugin-facing API package while `SettingsScreen` still accepts only `UiKit`. The registry manages registration, selection, and factory validation; whether plugins may be swapped at runtime depends on lifecycle contracts. Do not make every concrete product constructor in the core application public just to accommodate plugins.

In systems with complex two-dimensional variation (such as UI theme **and** protocol version), a single factory may not express full compatibility on its own. Explicitly model the configuration axes or compatibility rules rather than expecting a family name alone to resolve every relationship.

## 12. Review checklist and practice exercises

When reviewing a pull request that applies Abstract Factory, ask:

1. Where does the client select the product family? Is the decision centralized and easy to trace?
2. Does the client's constructor accept one factory/family handle or multiple individual products?
3. Are there public constructors, setters, or `createProduct(platform)` methods that allow bypassing the family-selection decision?
4. Does each concrete factory return all required product types with the right family, context, and lifecycle?
5. Is there any risk that two product-creation calls use a factory that changed mid-flight?
6. Do tests verify both intra-family consistency and the behavior the client relies on?
7. If plugins exist, is the extension point at the **complete factory** level, or does it ask clients to wire products individually?

**Exercise 1 — Spot the bug:** A `ReportScreen` takes a separate `Formatter` and `Exporter`; the caller passes `CsvFormatter` with `PdfExporter`. If this pair does not support the same intermediate format, the screen may fail at runtime. Design a `ReportFactory` that creates a compatible pair and change the constructor to accept a factory or a `ReportKit`. Explain how to restrict public constructors and setters to prevent mixing again later.

**Exercise 2 — Extend:** Starting from `Demo.java`, add `Dialog` to each family. Add `Dialog createDialog()` to `UiFactory`, implement `WindowsDialog` and `MacDialog`, and have `SettingsScreen` obtain the dialog from the same `UiKit`. Write a test proving `UiKit.forPlatform(MAC)` creates all three macOS product types.

**Exercise 3 — Design trade-offs:** Suppose the application allows external plugins to register a `UiFactory`. Discuss why the entire factory interface cannot remain `private`; propose a registry that validates a factory before issuing a handle to clients. List at least two compatibility rules to check beyond comparing family names.

**Takeaway:** Abstract Factory centralizes how a product family is created, while **API and constructor design** determines how easily clients can break that consistency. Choose the family once, pass the factory or family handle as a single unit, hide unnecessary loose-creation/pairing paths, and test the constraints that the type system cannot prove on its own. The goal is to make correct usage natural and family-mixing bugs harder to introduce.
