# Role of Client When Working with Factories and Products Only Through Abstractions

In **Abstract Factory**, the Client is the component that needs to use a **family of related products**, without directly deciding which concrete classes are instantiated. The Client receives an **abstract factory**, calls product creation methods, and continues working with the returned products through **product interfaces**. Consequently, the same business flow can operate across multiple different product families.

This lesson belongs to the chapter **Structure and Collaboration** of the module **Learning Abstract Factory in Design Patterns**. The focus is on the Client's role in dependency relationships, runtime calls, and practical limits when saying that the Client "knows only abstractions."

## 1. Who Is the Client in the Abstract Factory Structure?

For example, consider a settings screen with two types of widgets:

- `Button`: displays a Save button and performs an action when clicked.
- `Checkbox`: displays a Receive notifications option, allowing the user to turn it on or off.

The system provides two **product families**: Windows and macOS. The settings screen needs the same functionality on both platforms, while each family handles widget rendering and integration.

| Role | Illustrative Object | Main Responsibility |
| --- | --- | --- |
| **Abstract Factory** | `WidgetFactory` | Declares `createButton()`, `createCheckbox()` returning product interfaces. |
| **Concrete Factory** | `WindowsWidgetFactory`, `MacWidgetFactory` | Selects and instantiates products belonging to the same family. |
| **Abstract Product** | `Button`, `Checkbox` | Defines the behaviors the Client is allowed to use. |
| **Concrete Product** | `WindowsButton`, `MacCheckbox`, ... | Implements the behaviors for the corresponding platform. |
| **Client** | `SettingsScreen` | Uses the factory to obtain products and coordinates products in the business flow. |
| **Composition root** | `main`, application bootstrap, or DI configuration | Decides which concrete factory is supplied to the Client. |

**Important distinction:** Client **is not synonymous with end user**. In design pattern diagrams, the Client is the code that consumes the interfaces; the end user is the person clicking buttons or toggling options on the screen organized by the Client.

The Client still has its own logic: attaching the Save action, checking checkbox state, coordinating the sequence of operations. Abstract Factory only changes **how the Client receives products** and **how much the Client must know about implementations**.

## 2. Two Layers of Abstraction the Client Must Depend On

Suppose we write:

```java
interface Button {
    void render();
    void setOnClick(Runnable action);
    void click();
}

interface Checkbox {
    void render();
    void setChecked(boolean checked);
    boolean isChecked();
}

interface WidgetFactory {
    Button createButton();
    Checkbox createCheckbox();
}
```

A well-directed Client:

```java
final class SettingsScreen {
    private final Button saveButton;
    private final Checkbox notifications;

    SettingsScreen(WidgetFactory factory) {
        saveButton = factory.createButton();
        notifications = factory.createCheckbox();
    }
}
```

Only **one** factory is passed into the constructor, from which the Client obtains both products. All three types mentioned in `SettingsScreen` are abstractions:

1. `WidgetFactory` answers **which product types to obtain**.
2. `Button` answers **what the Client can ask a button to do**.
3. `Checkbox` answers **what the Client can ask a checkbox to do**.

These are two levels of separation: **abstracting how products are created** (factory) and **abstracting how products are used** (product). Applying only one level is not enough. For example, a factory returning `WindowsButton` still leaves the Client coupled to Windows; conversely, a Client storing `Button` yet calling `new WindowsButton()` directly still decides the implementation family itself.

## 3. Compile-Time Dependencies vs. Runtime Objects

Look at the following structural diagram:

```mermaid
classDiagram
    direction LR
    class WidgetFactory {
        <<interface>>
        +createButton() Button
        +createCheckbox() Checkbox
    }
    class Button {
        <<interface>>
        +render() void
        +setOnClick(Runnable) void
        +click() void
    }
    class Checkbox {
        <<interface>>
        +render() void
        +setChecked(boolean) void
        +isChecked() boolean
    }
    class SettingsScreen {
        -saveButton: Button
        -notifications: Checkbox
        +SettingsScreen(WidgetFactory)
    }
    class WindowsWidgetFactory
    class MacWidgetFactory
    class WindowsButton
    class MacButton
    class WindowsCheckbox
    class MacCheckbox

    SettingsScreen ..> WidgetFactory : receives
    SettingsScreen --> Button : uses
    SettingsScreen --> Checkbox : uses
    WindowsWidgetFactory ..|> WidgetFactory
    MacWidgetFactory ..|> WidgetFactory
    WindowsButton ..|> Button
    MacButton ..|> Button
    WindowsCheckbox ..|> Checkbox
    MacCheckbox ..|> Checkbox
    WindowsWidgetFactory ..> WindowsButton : creates
    WindowsWidgetFactory ..> WindowsCheckbox : creates
    MacWidgetFactory ..> MacButton : creates
    MacWidgetFactory ..> MacCheckbox : creates
```

At **compile time**, `SettingsScreen` only needs to know the signatures of `WidgetFactory`, `Button`, and `Checkbox`. It does not need to import `WindowsButton`, `MacCheckbox`, or any concrete factory.

At **runtime**, a variable of type `WidgetFactory` points to a concrete object such as `MacWidgetFactory`. The `createButton()` call uses polymorphism to run the corresponding implementation and returns a `MacButton`, yet the Client continues holding it in a variable of type `Button`.

This **does not mean** the program has no concrete classes. Concrete classes still exist inside concrete factories, in dependency configuration, and in the running system. What "working only through abstractions" means is that **Client code does not tie contracts or business conditions to them**.

## 4. Collaboration Sequence When a Screen Is Built

When opening the settings screen on macOS:

1. The composition root detects the environment and creates `MacWidgetFactory`.
2. The composition root passes that factory to `SettingsScreen`.
3. The Client calls `factory.createButton()` and `factory.createCheckbox()`.
4. The concrete factory creates `MacButton` and `MacCheckbox`, then returns them under the `Button` and `Checkbox` types.
5. The Client attaches a callback to the button and uses the checkbox through its promised methods.
6. The user interacts; Client code coordinates business logic without asking which OS the widgets belong to.

```mermaid
sequenceDiagram
    participant Root as Composition root
    participant Client as SettingsScreen
    participant Factory as WidgetFactory (Mac impl)
    participant Button as Button (Mac impl)
    participant Check as Checkbox (Mac impl)
    Root->>Factory: new MacWidgetFactory()
    Root->>Client: new SettingsScreen(factory)
    Client->>Factory: createButton()
    Factory-->>Client: Button
    Client->>Factory: createCheckbox()
    Factory-->>Client: Checkbox
    Client->>Button: setOnClick(saveAction)
    Client->>Check: setChecked(true)
    Client->>Button: click()
    Button-->>Client: invoke saveAction
    Client->>Check: isChecked()
    Check-->>Client: true
```

Note: the diagram shows calls from the Client's perspective and uses `click()` to simulate a user event. In a real UI framework, the platform's event system might emit a click signal and invoke the callback without Client code directly calling `click()`.

Having the **Client obtain both products from the same factory** centralizes the responsibility of creating a same-family set. However, the `WidgetFactory` interface does not automatically prove that every concrete factory creates the right family; implementations still need to be verified.

## 5. Complete Java 17 Example: Client Independent of Product Families

The following example runs in plain Java, using the console for illustration. The Windows/macOS implementations differ in displayed text, yet both adhere to `Button` and `Checkbox`. The `SettingsScreen` Client **does not reference any implementation class**.

Save as `Demo.java`:

```java
import java.util.Objects;

public final class Demo {
    private Demo() {}

    // Contracts that the Client is allowed to use
    public interface Button {
        void render();
        void setOnClick(Runnable action);
        void click();
    }

    public interface Checkbox {
        void render();
        void setChecked(boolean checked);
        boolean isChecked();
    }

    public interface WidgetFactory {
        Button createButton();
        Checkbox createCheckbox();
    }

    // Client holds only interfaces, no branching by OS
    public static final class SettingsScreen {
        private final Button saveButton;
        private final Checkbox notifications;
        private int saves;

        public SettingsScreen(WidgetFactory factory) {
            Objects.requireNonNull(factory, "factory");
            saveButton = Objects.requireNonNull(factory.createButton());
            notifications = Objects.requireNonNull(factory.createCheckbox());

            saveButton.setOnClick(() -> {
                saves++;
                System.out.println(
                    "Da luu; thong bao = " + notifications.isChecked()
                );
            });
        }

        public void render() {
            notifications.render();
            saveButton.render();
        }

        public void chooseNotifications(boolean checked) {
            notifications.setChecked(checked);
        }

        public void save() {
            saveButton.click(); // Simulate user clicking the button
        }

        public int saveCount() {
            return saves;
        }

        public boolean notificationsEnabled() {
            return notifications.isChecked();
        }
    }

    // Products belonging to the Windows family
    private static final class WindowsButton implements Button {
        private Runnable onClick = () -> {};

        @Override
        public void render() {
            System.out.println("[Windows] Nut Luu");
        }

        @Override
        public void setOnClick(Runnable action) {
            onClick = Objects.requireNonNull(action);
        }

        @Override
        public void click() {
            onClick.run();
        }
    }

    private static final class WindowsCheckbox implements Checkbox {
        private boolean checked;

        @Override
        public void render() {
            System.out.println("[Windows] Thong bao = " + checked);
        }

        @Override
        public void setChecked(boolean checked) {
            this.checked = checked;
        }

        @Override
        public boolean isChecked() {
            return checked;
        }
    }

    // Products belonging to the macOS family
    private static final class MacButton implements Button {
        private Runnable onClick = () -> {};

        @Override
        public void render() {
            System.out.println("[macOS] Nut Luu");
        }

        @Override
        public void setOnClick(Runnable action) {
            onClick = Objects.requireNonNull(action);
        }

        @Override
        public void click() {
            onClick.run();
        }
    }

    private static final class MacCheckbox implements Checkbox {
        private boolean checked;

        @Override
        public void render() {
            System.out.println("[macOS] Thong bao = " + checked);
        }

        @Override
        public void setChecked(boolean checked) {
            this.checked = checked;
        }

        @Override
        public boolean isChecked() {
            return checked;
        }
    }

    // Concrete factories: where the whole family is decided and instantiated
    private static final class WindowsWidgetFactory implements WidgetFactory {
        @Override
        public Button createButton() {
            return new WindowsButton();
        }

        @Override
        public Checkbox createCheckbox() {
            return new WindowsCheckbox();
        }
    }

    private static final class MacWidgetFactory implements WidgetFactory {
        @Override
        public Button createButton() {
            return new MacButton();
        }

        @Override
        public Checkbox createCheckbox() {
            return new MacCheckbox();
        }
    }

    // Composition root selects the family once for the screen
    public enum Platform { WINDOWS, MAC }

    public static WidgetFactory factoryFor(Platform platform) {
        return switch (Objects.requireNonNull(platform, "platform")) {
            case WINDOWS -> new WindowsWidgetFactory();
            case MAC -> new MacWidgetFactory();
        };
    }

    public static void main(String[] args) {
        Platform platform = args.length > 0
                && args[0].equalsIgnoreCase("mac")
            ? Platform.MAC
            : Platform.WINDOWS;

        WidgetFactory factory = factoryFor(platform);
        SettingsScreen screen = new SettingsScreen(factory);
        screen.render();
        screen.chooseNotifications(true);
        screen.save();
        System.out.println("So lan luu = " + screen.saveCount());
    }
}
```

Compile and run:

```bash
javac Demo.java
java Demo windows
java Demo mac
```

Expected output when running `java Demo mac`:

```text
[macOS] Thong bao = false
[macOS] Nut Luu
Da luu; thong bao = true
So lan luu = 1
```

Running with Windows produces `[Windows]` prefixes on the two render lines, while the steps for choosing notifications and saving have the exact same meaning. `SettingsScreen` is not modified at all when swapping the factory.

### 5.1. Pinpointing Exactly What the Client Does

In the code above, the Client:

- **Receives** `WidgetFactory` via constructor injection.
- **Requests creation** of two product interfaces from **the same factory**.
- **Stores references** under the types `Button` and `Checkbox`.
- **Attaches an event** to the button and connects that event to the checkbox state.
- **Coordinates business logic** along the screen's interaction sequence.

The Client does not pick native widgets, does not decide which class implements `Button`, does not cast to `MacButton`, and does not check `instanceof WindowsCheckbox`.

### 5.2. Which Code Knows About Concrete Classes?

Only the concrete factories and the factory selection point know:

```java
// Inside concrete factory
return new MacButton();

// Inside composition root / configuration point
WidgetFactory factory = Demo.factoryFor(Demo.Platform.MAC);
```

Choosing `Platform.MAC` is an **application configuration decision**, not a business rule of `SettingsScreen`. This separation allows the same Client code to be reused.

## 6. Testing the Client with a Fake Factory

When the Client depends only on abstractions, tests do not need to spin up real widgets or platform UI libraries. We can create **fake products** to observe whether the Client drives the expected behavior.

JUnit 5 example (`SettingsScreenTest.java` placed alongside `Demo.java`, with JUnit Jupiter configured in the project):

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class SettingsScreenTest {
    static final class FakeButton implements Demo.Button {
        private Runnable action = () -> {};
        int clicks;

        @Override
        public void render() {}

        @Override
        public void setOnClick(Runnable action) {
            this.action = action;
        }

        @Override
        public void click() {
            clicks++;
            action.run();
        }
    }

    static final class FakeCheckbox implements Demo.Checkbox {
        boolean checked;

        @Override
        public void render() {}

        @Override
        public void setChecked(boolean checked) {
            this.checked = checked;
        }

        @Override
        public boolean isChecked() {
            return checked;
        }
    }

    static final class FakeFactory implements Demo.WidgetFactory {
        final FakeButton button = new FakeButton();
        final FakeCheckbox checkbox = new FakeCheckbox();
        int buttonCreates;
        int checkboxCreates;

        @Override
        public Demo.Button createButton() {
            buttonCreates++;
            return button;
        }

        @Override
        public Demo.Checkbox createCheckbox() {
            checkboxCreates++;
            return checkbox;
        }
    }

    @Test
    void clientUsesProductsThroughInterfaces() {
        FakeFactory factory = new FakeFactory();
        Demo.SettingsScreen screen = new Demo.SettingsScreen(factory);

        screen.chooseNotifications(true);
        screen.save();
        screen.save();

        assertTrue(factory.checkbox.checked);
        assertEquals(2, factory.button.clicks);
        assertEquals(2, screen.saveCount());
        assertTrue(screen.notificationsEnabled());
    }

    @Test
    void screenObtainsEachRequiredProductFromFactory() {
        FakeFactory factory = new FakeFactory();
        new Demo.SettingsScreen(factory);

        assertEquals(1, factory.buttonCreates);
        assertEquals(1, factory.checkboxCreates);
    }

    @Test
    void swappingConcreteFactoryDoesNotChangeSaveContract() {
        for (Demo.Platform platform : Demo.Platform.values()) {
            Demo.SettingsScreen screen =
                new Demo.SettingsScreen(Demo.factoryFor(platform));

            assertFalse(screen.notificationsEnabled());
            screen.chooseNotifications(true);
            screen.save();

            assertTrue(screen.notificationsEnabled());
            assertEquals(1, screen.saveCount());
        }
    }
}
```

The first test checks **Client behavior**: changing state and clicking Save. The second test confirms factory usage per the example design; it is useful when object counts are a requirement, though **one should not turn `create...` call order or creation counts without business meaning into rigid constraints**. The last test checks the same contract across both real families.

In application code, a fake is simply another implementation of the abstraction, requiring no awareness of `FakeButton` inside `SettingsScreen`. This is also a benefit of the **Dependency Inversion Principle**: high-level logic depends on stable contracts rather than underlying details.

## 7. What Is the Client Responsible For, and What Is It Not Responsible For?

| Client Should Do | Client Should Delegate to Another Component |
| --- | --- |
| Coordinate business flow, events, and state needed by the screen | Choose which concrete product matches the OS |
| Call `factory.create...` for the product types it needs | Write `new WindowsButton()` or `new MacCheckbox()` |
| Operate through `Button`, `Checkbox` with defined semantics | Read internal fields or call native widget APIs |
| Receive a pre-configured factory via constructor | Scatter `if (platform == ...)` branches across every screen event |
| Handle business errors or product responses per contract | Manually reconcile technical differences between two product families |

The Client can still decide **which product types it needs**: a screen needing one button and two checkboxes can perfectly well call `createButton()` once and `createCheckbox()` twice. Abstract Factory does not require creating all types on every use; it provides **related creation capabilities** within the same family.

The Client can also hold business state outside the products. For instance, the screen reads `notifications.isChecked()` to save a setting; it does not need to know which field `MacCheckbox` uses to store state.

## 8. Easily Confused Dependency Boundaries

### 8.1. Client Receives Factory via Abstraction Yet Still Casts Products

```java
WidgetFactory factory = /* injected from configuration */;
Button button = factory.createButton();

// Should not appear in shared Client:
WindowsButton concrete = (WindowsButton) button;
```

If the runtime factory actually creates `MacButton`, the cast can throw `ClassCastException`. Even if it does not fail immediately, the Client has locked itself to one variant. If a behavior is genuinely needed for all buttons, design it into `Button` with shared rules. If it belongs to only one platform, put it in an adapter or specialized API instead of dragging the entire cross-platform Client back to concrete implementations.

### 8.2. Factory Returns `Object` or Concrete Types

```java
interface WeakFactory {
    Object createButton();
    Object createCheckbox();
}
```

The Client must cast and guess the returned product. Using `Button` and `Checkbox` as **return types** lets Java's type system verify at compile time which behaviors the Client is allowed to invoke.

If the abstract factory returns `WindowsButton`, the creation contract itself exposes the Windows family. A concrete factory can use valid **covariant return types** in Java, yet shared Client code should still hold variables through `WidgetFactory` so it only sees the `Button` type.

### 8.3. Client Creates Two Factories Itself and Mixes Products

```java
Button button = windowsFactory.createButton();
Checkbox checkbox = macFactory.createCheckbox();
```

The snippet above may be valid at the interface level, yet it breaks the purpose of a **same-family product set**. Good design passes **one chosen factory** to the Client. If you need to prevent invalid assembly in a public API, the Client's constructor should take a factory or family handle, avoiding taking multiple loose concrete products that any caller could mix together.

### 8.4. Client Checks `instanceof` to Decide Logic Itself

```java
if (button instanceof MacButton) {
    // macOS branch inside a shared screen
}
```

This sign usually indicates that the shared contract lacks a necessary behavior, or that platform-specific logic was placed in the wrong spot. Although `instanceof` is not always wrong, using it routinely to branch on concrete products forces Client edits whenever a new family is added.

### 8.5. Client Instantiates Factories Directly Everywhere

```java
// Placed directly inside a shared screen:
WidgetFactory factory = new WindowsWidgetFactory();
```

The factory is an abstraction, yet the Client has hardcoded the family choice. Moving `new WindowsWidgetFactory()` to the composition root or DI configuration and injecting `WidgetFactory` keeps the Client truly platform-independent.

## 9. How Do Swapping Families and Extending Product Types Affect the Client?

**Adding a product family** such as Linux:

1. Write `LinuxButton implements Button` and `LinuxCheckbox implements Checkbox`.
2. Write `LinuxWidgetFactory implements WidgetFactory`.
3. Update the factory selection point so the Linux family can be created.

`SettingsScreen` does not need edits as long as the two product interfaces still guarantee the same behaviors. This is the extension direction that Abstract Factory supports very well.

**Adding a product type** such as `TextField`:

1. Design `TextField` around the behaviors the Client needs (input, reading text, validation if appropriate).
2. Add `createTextField()` to `WidgetFactory`.
3. Update **every concrete factory** and add the concrete product for each family.
4. Change only the Clients that actually need the new product type.

Adding a product type generally costs more changes because each family must supply that type. This is an important architectural trade-off; Abstract Factory fits best when **the set of product types is relatively stable while the number of implementation families may grow**.

## 10. Limits of Saying "The Client Depends Only on Abstractions"

**Abstractions do not automatically guarantee semantic compatibility.** `MacCheckbox` and `WindowsCheckbox` can both implement `isChecked()`, yet a buggy implementation can still return the wrong result. Shared contract tests should be run on every family.

**It does not mean every class in the application is abstract.** Concrete factories still need to create real objects; the DI container or composition root still needs to know which classes exist. The boundary to protect is **shared code and the Client's business logic**.

**It does not eliminate lifecycle and error management.** If widgets need to be closed or release resources, product contracts or factory scopes must express this. The Client cannot assume every factory always returns a fresh product or always returns a singleton unless the contract states so.

**It does not replace good interface design.** If `Button` forces every button type to implement `setWindowsStyle(...)`, the Client remains tied to a platform despite using an interface. The contract should describe shared behavior that every implementation can perform with the same meaning.

**It does not force the Client to call the factory itself in every system.** A composition root might pre-create a set of products and pass them via an abstraction such as `WidgetSet` to the Client. In that case, the Client still works through product interfaces; creation responsibility has simply moved to another layer. The common form in Abstract Factory is for the Client to receive the factory, while the core principle is keeping concrete product details out of the Client.

## 11. Collaboration Review Checklist

When reading code that uses Abstract Factory, ask these questions:

1. Which **types** does the Client hold for the factory and products?
2. Are there any `new Windows...`, `new Mac...`, `instanceof`, or platform casts inside the shared Client?
3. Does the Client obtain related products from **one configured factory** or combine multiple factories itself?
4. Where is the concrete factory decided? Is that decision in the composition root or repeated across screens?
5. Do the product interfaces describe enough behavior for the Client without exposing native APIs?
6. Can a new family replace an old one without modifying the Client's business logic?
7. Can the same behavioral tests run with multiple factories?
8. Are rules for lifecycle, errors, null, and inter-product consistency defined?

## 12. Hands-On Exercises

**Exercise 1 — Identify dependencies:** Inspect the following code and point out where Client independence is lost:

```java
final class ReportScreen {
    private final PdfHeader header;
    private final PdfTable table;

    ReportScreen(ReportFactory factory) {
        header = (PdfHeader) factory.createHeader();
        table = (PdfTable) factory.createTable();
    }
}
```

Change these to `Header` and `Table` interfaces and make `ReportFactory` return those interfaces directly. Explain what happens in the original version when `HtmlReportFactory` is passed in.

**Exercise 2 — Draw the collaboration sequence:** An application supports `DarkThemeFactory` and `LightThemeFactory`, each with `Menu` and `Dialog`. Draw a sequence diagram from when the composition root chooses a theme and passes `ThemeFactory` to `Dashboard`, to when the dashboard calls `createMenu()` and `createDialog()` and uses the products through their interfaces. Clearly mark where concrete classes are known.

**Exercise 3 — Test substitutability:** Write `FakeReportFactory` returning `FakeHeader` and `FakeTable` to verify that `ReportScreen` builds a report with the right data without any dependency on PDF, HTML, or native renderers. Then add an XML family and evaluate whether the Client needs any changes.

**Key Takeaway:** In Abstract Factory, **the Client depends on the factory interface to obtain objects and on product interfaces to operate on those objects**. Concrete factories decide the actual product set, while the composition root selects the appropriate concrete factory. Separating these three responsibilities cleanly allows swapping an entire product family while keeping the Client's business flow unchanged, making the code easier to test and extend.
