# Designing Collaborating Products Through Shared Contracts Instead of Casting to Concrete Classes

In the `SOFTWARE_DESIGN_DESIGN_PATTERN_CREATIONAL_ABSTRACT_FACTORY` module (*Learning Abstract Factory in Design Patterns*), **Abstract Factory** helps create objects belonging to a unified **product family**. However, an important question arises when products **need to work together**: how do they communicate without depending on each other's concrete implementation classes?

This lesson belongs to the **Compatibility Guarantees** chapter. We will design two UI product types, `Button` and `Dialog`, so that a button can ask a dialog to display a message **through the shared `Dialog` contract**, rather than casting to `WindowsDialog` or `MacDialog`. In doing so, we clearly distinguish **type compatibility**, **behavioral compatibility**, and **same-family consistency**.

## 1. Scenario: Button needs to collaborate with Dialog

Suppose an application has a settings screen. When the user clicks the **Save** button, the application needs to show a confirmation dialog. The UI supports two families: **Windows** and **macOS**.

| Product Type | Windows Family | macOS Family |
| --- | --- | --- |
| Button | `WindowsButton` | `MacButton` |
| Dialog | `WindowsDialog` | `MacDialog` |
| Factory creating the whole set | `WindowsFactory` | `MacFactory` |

The application's requirements have two parts:

1. **Same family:** if the factory is configured for Windows, both button and dialog should have Windows styling; for macOS, both follow macOS.
2. **Collaboration via contract:** to request a confirmation prompt, a button only needs to know that the object it receives **can perform `Dialog`'s operation**. The button does not need to know which class the dialog belongs to.

In this example, interactive behavior is simulated with returned strings; this is not a real click event or native dialog. The dependency principle still applies to real GUIs, where callbacks or controllers typically coordinate widgets.

## 2. Design flaw: casting a product to a family-specific concrete class

Look at a problematic snippet:

```java
// Anti-example: assumes WindowsDialog is passed.
class WindowsButtonWithCast implements Button {
    @Override
    public String click(String label, Dialog dialog, String question) {
        WindowsDialog concreteDialog = (WindowsDialog) dialog;
        return "[Windows] Button: " + label + "\n"
                + concreteDialog.showConfirmation(question);
    }
}
```

Although the parameter is declared as `Dialog`, the line `(WindowsDialog) dialog` brings a **dependency on a concrete class** back into the button code. If the passed object is actually a `MacDialog`, the cast can throw `ClassCastException` at runtime.

An even riskier approach is checking the type of each variant:

```java
// Style that forces Button to know Dialog families.
if (dialog instanceof WindowsDialog) {
    // Windows handling...
} else if (dialog instanceof MacDialog) {
    // macOS handling...
}
```

When adding a Linux family, developers must modify the buttons themselves or every place with branches like these. That goes against the goal of decoupling **abstract products** from concrete implementation classes.

What needs fixing is not “casting more carefully,” but designing a **shared contract expressive enough for the collaboration**.

## 3. Designing two abstract products that can collaborate

We define `Dialog` to expose the capability buttons actually need, and have `Button` accept a `Dialog` object:

```java
interface Dialog {
    String showConfirmation(String question);
}

interface Button {
    String click(String label, Dialog dialog, String question);
}
```

`WindowsButton` can then call `dialog.showConfirmation(question)` directly without knowing the dialog's class name. `MacButton` uses the exact same contract. Each `Dialog` can choose how to display itself for its own platform.

This creates two layers of abstraction:

- **Collaborating-product abstraction:** `Button` depends on `Dialog` (an interface), not on `WindowsDialog` or `MacDialog`.
- **Creation abstraction:** the client receives a `GUIFactory` and calls `createButton()` and `createDialog()` to obtain a product bundle from the same factory.

```mermaid
classDiagram
    direction TB
    class GUIFactory {
        <<interface>>
        +createButton() Button
        +createDialog() Dialog
    }
    class Button {
        <<interface>>
        +click(label, dialog, question) String
    }
    class Dialog {
        <<interface>>
        +showConfirmation(question) String
    }
    class WindowsFactory
    class MacFactory
    class WindowsButton
    class WindowsDialog
    class MacButton
    class MacDialog
    class SettingsScreen

    GUIFactory <|.. WindowsFactory
    GUIFactory <|.. MacFactory
    Button <|.. WindowsButton
    Button <|.. MacButton
    Dialog <|.. WindowsDialog
    Dialog <|.. MacDialog
    Button --> Dialog : collaborates via interface
    WindowsFactory ..> WindowsButton : creates
    WindowsFactory ..> WindowsDialog : creates
    MacFactory ..> MacButton : creates
    MacFactory ..> MacDialog : creates
    SettingsScreen --> GUIFactory : uses
```

The diagram highlights a key detail: **the `Button → Dialog` arrow points to the interface**. There is no `WindowsButton → WindowsDialog` dependency in the button's contract. Concrete factories still know concrete products because **instantiating them is the factory's responsibility**.

## 4. Complete Java example

Save the code below into `CollaboratingProductsDemo.java`. The program lets you choose `windows` or `mac` and includes a check showing that a button can invoke a fake dialog implementing only the shared contract.

```java
import java.util.Locale;
import java.util.Objects;

public class CollaboratingProductsDemo {

    // 1. Abstract products: describe collaboration capabilities.
    interface Dialog {
        String showConfirmation(String question);
    }

    interface Button {
        String click(String label, Dialog dialog, String question);
    }

    // 2. Abstract factory: creates all product types of a family.
    interface GUIFactory {
        Button createButton();
        Dialog createDialog();
    }

    // 3. Windows family concrete products.
    static final class WindowsDialog implements Dialog {
        @Override
        public String showConfirmation(String question) {
            return "[Windows] Dialog: " + question;
        }
    }

    static final class WindowsButton implements Button {
        @Override
        public String click(String label, Dialog dialog, String question) {
            Objects.requireNonNull(dialog, "dialog");
            return "[Windows] Button: " + label + "\n"
                    + dialog.showConfirmation(question);
        }
    }

    // 4. macOS family concrete products.
    static final class MacDialog implements Dialog {
        @Override
        public String showConfirmation(String question) {
            return "[macOS] Dialog: " + question;
        }
    }

    static final class MacButton implements Button {
        @Override
        public String click(String label, Dialog dialog, String question) {
            Objects.requireNonNull(dialog, "dialog");
            return "[macOS] Button: " + label + "\n"
                    + dialog.showConfirmation(question);
        }
    }

    // 5. Concrete factories create products of the right family.
    static final class WindowsFactory implements GUIFactory {
        @Override
        public Button createButton() {
            return new WindowsButton();
        }

        @Override
        public Dialog createDialog() {
            return new WindowsDialog();
        }
    }

    static final class MacFactory implements GUIFactory {
        @Override
        public Button createButton() {
            return new MacButton();
        }

        @Override
        public Dialog createDialog() {
            return new MacDialog();
        }
    }

    // 6. Client knows only GUIFactory, Button, and Dialog.
    static final class SettingsScreen {
        private final GUIFactory factory;

        SettingsScreen(GUIFactory factory) {
            this.factory = Objects.requireNonNull(factory, "factory");
        }

        String previewSave() {
            Button save = factory.createButton();
            Dialog confirmation = factory.createDialog();

            return save.click(
                    "Save settings",
                    confirmation,
                    "Do you want to save your changes?");
        }
    }

    // 7. Application initialization point chooses one factory.
    static GUIFactory selectFactory(String platform) {
        String key = Objects.requireNonNull(platform, "platform")
                .trim().toLowerCase(Locale.ROOT);

        switch (key) {
            case "windows":
                return new WindowsFactory();
            case "mac":
            case "macos":
                return new MacFactory();
            default:
                throw new IllegalArgumentException(
                        "Unsupported platform: " + platform);
        }
    }

    // 8. Verify collaboration using another Dialog.
    static void verifyCommonContract() {
        final String[] receivedQuestion = {null};

        // Fake dialog that is neither WindowsDialog nor MacDialog.
        Dialog fakeDialog = question -> {
            receivedQuestion[0] = question;
            return "[Fake] Dialog: " + question;
        };

        Button button = new WindowsButton();
        String result = button.click(
                "Check", fakeDialog, "Continue?");

        if (!"Continue?".equals(receivedQuestion[0])
                || !result.contains("[Fake] Dialog: Continue?")) {
            throw new AssertionError(
                    "Button did not collaborate properly through Dialog interface");
        }
    }

    // 9. Verify factories do not mix the two product families.
    static void verifyFactoryFamilies() {
        GUIFactory windows = new WindowsFactory();
        GUIFactory mac = new MacFactory();

        if (!(windows.createButton() instanceof WindowsButton)
                || !(windows.createDialog() instanceof WindowsDialog)) {
            throw new AssertionError("WindowsFactory returned wrong family");
        }

        if (!(mac.createButton() instanceof MacButton)
                || !(mac.createDialog() instanceof MacDialog)) {
            throw new AssertionError("MacFactory returned wrong family");
        }
    }

    public static void main(String[] args) {
        verifyCommonContract();
        verifyFactoryFamilies();

        String platform = args.length == 0 ? "windows" : args[0];
        GUIFactory factory = selectFactory(platform);
        SettingsScreen screen = new SettingsScreen(factory);
        System.out.println(screen.previewSave());
    }
}
```

Compile and run from the directory containing the file:

```bash
javac -encoding UTF-8 CollaboratingProductsDemo.java
java CollaboratingProductsDemo windows
java CollaboratingProductsDemo mac
```

When `windows` is chosen, the program prints:

```text
[Windows] Button: Save settings
[Windows] Dialog: Do you want to save your changes?
```

When `mac` is chosen, the program prints:

```text
[macOS] Button: Save settings
[macOS] Dialog: Do you want to save your changes?
```

The two checks in `main()` print nothing extra if they succeed; they throw `AssertionError` when a rule violation is detected. In both runs, `SettingsScreen` obtains both products from **the same `GUIFactory`**, and `Button.click()` calls `Dialog.showConfirmation()` **without casting**.

Returning a “combined” string from the button serves only to make the collaboration easy to observe. In a real GUI, a button might emit an event, a controller receives the event and asks a dialog to open; both approaches can keep dependencies on **interfaces** instead of concrete classes.

## 5. Distinguishing three levels of “compatibility”

A common misconception is assuming that products implementing the same interfaces **automatically** form a matching family. In reality, you must distinguish:

| Level | Verification Example | What Is Guaranteed |
| --- | --- | --- |
| **Type compatibility** | `WindowsButton.click(Dialog, ...)` accepts an object implementing `Dialog` | Java checks the method signature at compile time |
| **Behavioral compatibility** | `showConfirmation()` actually displays/handles a confirmation prompt per contract | Requires semantic conventions and behavioral tests |
| **Same-family consistency** | `WindowsFactory` returns `WindowsButton` and `WindowsDialog` | Depends on factory implementation and family-rule testing |

The following snippet **compiles and runs** because both products satisfy their interfaces:

```java
Button button = new WindowsButton();
Dialog dialog = new MacDialog();
System.out.println(
        button.click("Save", dialog, "Confirm?"));
```

However, the output mixes the `[Windows] Button` and `[macOS] Dialog` labels. That is **not a Java type-system error**; it is a **product-family composition error**. Abstract Factory helps centralize choosing same-family products, but interfaces alone **do not prevent** someone from intentionally or accidentally mixing them manually.

Therefore, to preserve consistency:

- The client obtains **all related products** from the same factory.
- Concrete factories instantiate the right variant for each method.
- Factory tests catch returning the wrong product or missing a product type.
- Rules around color, state, communication, and accessibility are verified beyond type checking.

Do not use concrete casts inside the client to “force” the same family. They introduce new dependencies and can fail at runtime.

## 6. What happens when adding a new family?

Suppose we need to add Linux. If collaboration already uses the shared `Button` and `Dialog`, we simply create `LinuxButton`, `LinuxDialog`, and `LinuxFactory`, then register the factory at the selection point. `LinuxButton` calls `dialog.showConfirmation(question)` through the interface like other buttons; there is no need to touch Windows or macOS code to add an `instanceof LinuxDialog` branch.

```mermaid
sequenceDiagram
    participant Client as SettingsScreen
    participant Factory as LinuxFactory
    participant Button as LinuxButton
    participant Dialog as LinuxDialog
    Client->>Factory: createButton()
    Factory-->>Client: Button (LinuxButton)
    Client->>Factory: createDialog()
    Factory-->>Client: Dialog (LinuxDialog)
    Client->>Button: click(label, dialog, question)
    Button->>Dialog: showConfirmation(question)
    Dialog-->>Button: display result
    Button-->>Client: combined result
```

**Condition:** the `Dialog.showConfirmation()` contract already covers the behavior needed for the Linux family. If a platform has fundamentally different capabilities, consider how to represent them in the abstraction or split a specialized interface. Never force all products to know another platform's details.

With a new family, extensions are typically concentrated in **concrete products**, a **concrete factory**, and **selection configuration**. By contrast, adding a new **product type** (such as `Slider`) usually requires extending the factory interface and every concrete factory. Those are the two different axes of change in Abstract Factory.

## 7. When a shared contract is not enough for collaboration

Suppose `WindowsDialog` has a specific method `showWithWindowsAnimation()`, while `MacDialog` only has `showWithMacAnimation()`. If `Button` must cast to call each method, that is a sign the contract does not accurately describe the collaboration goal.

Consider these directions:

| Real Need | Design Direction |
| --- | --- |
| Every dialog needs to “show confirmation” | Define `showConfirmation()` in `Dialog` and let each concrete dialog implement it |
| Only shared data needs passing (message, button label, warning level) | Create a shared request/value object, such as `ConfirmationRequest`, instead of passing platform-specific classes |
| Only some dialogs have special capabilities | Consider narrow capability interfaces, adapters, or dedicated policies; avoid stuffing every platform-specific behavior into the common interface |
| The interaction flow belongs to business logic, not the button | Have a controller/service coordinate `Button` and `Dialog` via interfaces instead of putting business logic inside widgets |
| Products must follow stricter same-family constraints | Restrict object creation paths, supply the factory via DI, and test combinations; use stronger types if truly needed |

The **Interface Segregation Principle** suggests each interface should expose only the capabilities its consumers actually need. Adding `showWithWindowsAnimation()` to `Dialog` just to avoid a cast may be inappropriate if other families cannot or should not implement that behavior.

Therefore, fixing a cast bug should start with the question **“what information or behavior do the two products need to exchange?”** The contract should express that answer in a platform-independent way.

## 8. Verifying collaboration and consistency

In the complete example, the two checks address **two distinct failure modes**:

### Check 1 — Collaboration through the interface

`verifyCommonContract()` passes a fake `Dialog` created with a lambda into `WindowsButton`. It is not a `WindowsDialog`, yet it still receives the question and returns a result. If a `(WindowsDialog) dialog` cast remained in the button, this test would fail with `ClassCastException` instead of succeeding.

This check proves **the button relies on Dialog's shared capability**, not that every cross-family widget pair looks visually consistent.

### Check 2 — Factory creates same-family products

`verifyFactoryFamilies()` verifies that `WindowsFactory` returns both Windows products and `MacFactory` returns both macOS products. If a factory mistakenly returns a dialog from another family, this test catches it.

Using `instanceof` **inside factory tests** can be appropriate because the test needs to know concrete classes to confirm composition. Inside **business client code**, `instanceof` against family names is usually a sign of a leaky abstraction.

### Check 3 — Behavior in a real application

For a real GUI, you must also verify: whether callbacks fire at the right time, whether dialogs open/close properly, whether cancel/confirm handling works, whether visual styling is cohesive, and whether keyboard, focus, and accessibility states meet requirements. A shared interface only guarantees **methods can be called**; it does not replace semantic and integration testing.

## 9. Common mistakes and how to fix them

1. **Concrete casts inside a product:** `(WindowsDialog) dialog` couples the button to another concrete class. Fix by calling a shared method on `Dialog`.
2. **Creating products outside the factory:** client calls `new WindowsDialog()` while getting `MacButton` from a factory. Fix by creating both through the configured factory.
3. **Assuming compiling means same family:** `WindowsButton` and `MacDialog` both satisfy their contracts yet can mix styles. Add concrete factory tests.
4. **Putting every platform feature into the shared interface:** the interface bloats, forcing some families to throw `UnsupportedOperationException`. Split capabilities or coordinate through an appropriate abstraction.
5. **Pushing business workflows into widgets:** a button directly calls a persistence API or makes authorization decisions. Keep business logic in controllers/services and let widgets handle UI tasks.
6. **Relying on casts to validate family correctness:** a cast only checks one concrete type at runtime, not a design mechanism keeping clients platform-independent. Enforce family composition at the factory and restrict product creation paths.

## 10. Practice exercises

**Exercise 1 — Remove the cast.** Write a `MacButtonWithCast` that accepts `Dialog` and casts it to `MacDialog`. Pass a fake dialog implementing the same interface and observe the error. Then replace the cast with `dialog.showConfirmation(question)` and retry.

**Exercise 2 — Add a Linux family.** Implement `LinuxButton`, `LinuxDialog`, and `LinuxFactory`. Update `selectFactory()`, then run the settings screen with Linux. Check whether `Button.click()` or `Dialog.showConfirmation()` signatures need any changes.

**Exercise 3 — Catch family mixing.** Intentionally modify `MacFactory.createDialog()` to return `WindowsDialog`. Does the code compile? Which check catches the bug? Why can `verifyCommonContract()` still pass in this situation?

**Exercise 4 — Design a data contract.** Upgrade confirmation requests to include `title`, `message`, and severity level. Design a platform-independent `ConfirmationRequest` and change `showConfirmation()` to accept it. Do not add a `WindowsConfirmationRequest` class just to support a cast in the button.

**Self-assessment questions:** Why can `Button`, depending only on the `Dialog` interface, still collaborate with new implementations? Why does an interface alone not guarantee two products belong to the same family? Should concrete type checks live in business client code or in factory tests and factory implementation code?

## Conclusion

To design **products that collaborate through shared contracts** in Abstract Factory, clearly define the capabilities that **abstract products** need to exchange and have them call one another via interfaces without casting to concrete classes. Then create the full set of related products from **the same concrete factory** and verify both **behavioral contracts** and **family consistency** separately. This organization lets you add new variants without introducing casts, platform-specific branches, or unnecessary modifications in clients.
