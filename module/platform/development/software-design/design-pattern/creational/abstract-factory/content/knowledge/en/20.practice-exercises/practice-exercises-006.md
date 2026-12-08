# Refactoring a Program with Multiple Creation Branches to Abstract Factory

## 1. Exercise Objectives and Context

**Abstract Factory** is a *Creational Design Pattern* that provides **multiple related types of compatible products** without coupling client code directly to concrete product classes. This exercise asks you to **refactor a working Java program**: the initial program contains repeated `if/else` branches selecting and instantiating objects directly inside the screens.

Suppose a task-management application supports two UI themes:

- **Windows**: buttons, checkboxes, and dialogs all have Windows rendering.
- **macOS**: buttons, checkboxes, and dialogs all have macOS rendering.

Two screens share the following component types:

| Client | Required Product Types | Mandatory Rule |
| --- | --- | --- |
| `SettingsScreen` | `Button` and `Checkbox` | Save button and Auto-save checkbox match the selected OS style. |
| `ConfirmScreen` | `Button` and `Dialog` | Confirm button and confirmation dialog match the selected OS style. |

Currently each client inspects `platform` itself and calls concrete constructors. When adding a new platform, the development team has to hunt down scattered selection branches.

**Your task:** replace those repeated product creation branches with `GUIFactory` and concrete factories. The refactored program must preserve the **observable behavior** of both screens and create complete product sets matching the platform.

### Expected Learning Outcomes

After this lesson, you can:

1. Recognize `if/else` branches that choose a **product family**, as distinct from ordinary business-logic branches.
2. Extract `Button`, `Checkbox`, and `Dialog` as **Abstract Products** and consolidate their creation rules into an **Abstract Factory**.
3. Implement `WindowsFactory` and `MacOSFactory`, each creating all three product types of the same family.
4. Have `SettingsScreen` and `ConfirmScreen` receive a `GUIFactory` through their constructors.
5. Move Windows/macOS selection into `Main`, acting as the *composition root*.
6. Compare before/after output, identify family-mixing risks, and assess where edits are needed when extending.

> This exercise uses `String` to simulate UI presentation; it does not open Swing/JavaFX windows. The goal is to observe product creation structure. JDK 8+ is needed to compile the examples with `javac` and run them with `java`.

## 2. Initial Program: Repeated Creation Branches

Save all of the code below into **`Before.java`**. Classes are nested inside `Before` so learners can keep this file alongside the solution file `Main.java` without class name collisions when compiling.

```java
// Before.java
public class Before {
    // Existing product contracts.
    interface Button {
        String render(String label);
    }

    interface Checkbox {
        String render(String label, boolean checked);
    }

    interface Dialog {
        String show(String message);
    }

    // Windows concrete products.
    static final class WindowsButton implements Button {
        @Override
        public String render(String label) {
            return "Windows/Button [" + label + "]";
        }
    }

    static final class WindowsCheckbox implements Checkbox {
        @Override
        public String render(String label, boolean checked) {
            return "Windows/Checkbox ["
                    + (checked ? "x" : " ") + "] " + label;
        }
    }

    static final class WindowsDialog implements Dialog {
        @Override
        public String show(String message) {
            return "Windows/Dialog {" + message + "}";
        }
    }

    // macOS concrete products.
    static final class MacOSButton implements Button {
        @Override
        public String render(String label) {
            return "macOS/Button (" + label + ")";
        }
    }

    static final class MacOSCheckbox implements Checkbox {
        @Override
        public String render(String label, boolean checked) {
            return "macOS/Checkbox ("
                    + (checked ? "x" : " ") + ") " + label;
        }
    }

    static final class MacOSDialog implements Dialog {
        @Override
        public String show(String message) {
            return "macOS/Dialog <" + message + ">";
        }
    }

    // Client 1: decides and creates two products itself.
    static final class SettingsScreen {
        private final Button saveButton;
        private final Checkbox autoSaveCheckbox;

        SettingsScreen(String platform) {
            if ("windows".equalsIgnoreCase(platform)) {
                saveButton = new WindowsButton();
                autoSaveCheckbox = new WindowsCheckbox();
            } else if ("macos".equalsIgnoreCase(platform)) {
                saveButton = new MacOSButton();
                autoSaveCheckbox = new MacOSCheckbox();
            } else {
                throw new IllegalArgumentException(
                        "Unsupported platform: " + platform);
            }
        }

        void show() {
            System.out.println(saveButton.render("Save"));
            System.out.println(
                    autoSaveCheckbox.render("Auto-save", true));
        }
    }

    // Client 2: duplicates platform selection logic.
    static final class ConfirmScreen {
        private final Button confirmButton;
        private final Dialog confirmDialog;

        ConfirmScreen(String platform) {
            if ("windows".equalsIgnoreCase(platform)) {
                confirmButton = new WindowsButton();
                confirmDialog = new WindowsDialog();
            } else if ("macos".equalsIgnoreCase(platform)) {
                confirmButton = new MacOSButton();
                confirmDialog = new MacOSDialog();
            } else {
                throw new IllegalArgumentException(
                        "Unsupported platform: " + platform);
            }
        }

        void show() {
            System.out.println(confirmButton.render("Confirm"));
            System.out.println(
                    confirmDialog.show("Delete this item?"));
        }
    }

    public static void main(String[] args) {
        String platform = args.length == 0 ? "windows" : args[0];
        new SettingsScreen(platform).show();
        new ConfirmScreen(platform).show();
    }
}
```

### 2.1. Recording Behavior Before Modifying

Run the initial program separately:

```bash
javac Before.java
java Before windows
```

Expected output for Windows:

```text
Windows/Button [Save]
Windows/Checkbox [x] Auto-save
Windows/Button [Confirm]
Windows/Dialog {Delete this item?}
```

Run with macOS:

```bash
java Before macos
```

Expected output:

```text
macOS/Button (Save)
macOS/Checkbox (x) Auto-save
macOS/Button (Confirm)
macOS/Dialog <Delete this item?>
```

These two output blocks are the **observable contract** of the exercise: after refactoring, preserve the exact text, order, and line count for valid inputs. Use the same inputs to compare before and after results.

If the platform is unsupported, the old program throws `IllegalArgumentException` when constructing `SettingsScreen`. The refactored version should continue **rejecting invalid values**, though it may improve how errors are reported at the program boundary.

### 2.2. Analyzing Problems in the Old Code

Both clients contain the same branching sequence:

```text
platform == "windows" ?
    new Windows...()
platform == "macos" ?
    new MacOS...()
otherwise:
    throw error
```

The branches in the constructors **do not determine screen behavior**; they only decide **which concrete product classes are created**. This is a strong signal to extract product creation into a factory.

Consequences of the old design:

- **Duplicated selection logic:** `SettingsScreen` and `ConfirmScreen` both parse the `platform` string.
- **Clients coupled to concrete products:** both screens know `WindowsButton`, `MacOSButton`, and other platform-specific classes.
- **Easy to create inconsistent product sets:** one branch could mistakenly pair a Windows button with a macOS checkbox while still passing the compiler because return types match the interfaces.
- **Hard to add a new family:** adding Linux may require updating multiple screens and other product creation sites.
- **Hard to test in isolation:** a screen cannot easily accept mock products because it instantiates real platform objects itself.

Simplified dependency diagram before refactoring:

```mermaid
flowchart TB
    Main["Before.main"] --> Settings["SettingsScreen"]
    Main --> Confirm["ConfirmScreen"]
    Settings --> WBtn["WindowsButton"]
    Settings --> WCheck["WindowsCheckbox"]
    Settings --> MBtn["MacOSButton"]
    Settings --> MCheck["MacOSCheckbox"]
    Confirm --> WBtn
    Confirm --> WDialog["WindowsDialog"]
    Confirm --> MBtn
    Confirm --> MDialog["MacOSDialog"]
```

Here, multiple arrows from clients point directly to concrete products. The refactoring goal is to redirect those dependencies toward **stable abstractions**.

## 3. Practice Tasks Before Viewing the Solution

Implement the following four stages yourself. You can pause after each stage, review your code, and verify against the criteria.

### Stage A — Identify Product Families

Create a table listing the three **product types** `Button`, `Checkbox`, `Dialog` and the two **families** Windows/macOS. Verify that each family column has all three concrete products.

| Product Type | Windows | macOS |
| --- | --- | --- |
| `Button` | `WindowsButton` | `MacOSButton` |
| `Checkbox` | `WindowsCheckbox` | `MacOSCheckbox` |
| `Dialog` | `WindowsDialog` | `MacOSDialog` |

Then answer: “If a screen uses `WindowsButton` together with `MacOSDialog`, will the program still compile? Why does that design fail the requirement?”

### Stage B — Design the Abstract Factory

Define the new interface:

```java
interface GUIFactory {
    Button createButton();
    Checkbox createCheckbox();
    Dialog createDialog();
}
```

Next, implement both classes:

```java
// Complete method bodies according to the right product family.
final class WindowsFactory implements GUIFactory { /* TODO */ }
final class MacOSFactory implements GUIFactory { /* TODO */ }
```

Requirement: `WindowsFactory` supplies only Windows products; `MacOSFactory` supplies only macOS products. Methods return **interface** types (`Button`, `Checkbox`, `Dialog`) rather than forcing clients to receive concrete classes.

### Stage C — Remove Creation Branches from Clients

Update both clients' constructors to accept `GUIFactory`:

```java
SettingsScreen(GUIFactory factory) {
    saveButton = factory.createButton();
    autoSaveCheckbox = factory.createCheckbox();
}

ConfirmScreen(GUIFactory factory) {
    confirmButton = factory.createButton();
    confirmDialog = factory.createDialog();
}
```

**Completion condition:** no `platform` comparisons, `new Windows...()`, or `new MacOS...()` calls remain inside either client. Their `show()` methods and product contracts stay unchanged.

### Stage D — Select the Factory in One Place

In `Main`, read the platform name and select **one** concrete factory, then pass **that same factory instance** to both screens:

```java
// Sketch. Implement chooseFactory at the composition root.
GUIFactory factory = chooseFactory(platform);
new SettingsScreen(factory).show();
new ConfirmScreen(factory).show();
```

One configuration branch at the composition root is appropriate: this location needs to know concrete factories to assemble the application. This exercise **does not demand eliminating every `if` statement from the entire program**; the goal is removing duplicated concrete-product selection branches inside clients.

## 4. Desired Structure Diagram After Refactoring

```mermaid
classDiagram
    direction TB
    class GUIFactory {
        <<interface>>
        +createButton() Button
        +createCheckbox() Checkbox
        +createDialog() Dialog
    }
    class Button {
        <<interface>>
        +render(String label) String
    }
    class Checkbox {
        <<interface>>
        +render(String label, boolean checked) String
    }
    class Dialog {
        <<interface>>
        +show(String message) String
    }
    class WindowsFactory
    class MacOSFactory
    class WindowsButton
    class WindowsCheckbox
    class WindowsDialog
    class MacOSButton
    class MacOSCheckbox
    class MacOSDialog
    class SettingsScreen
    class ConfirmScreen

    GUIFactory <|.. WindowsFactory
    GUIFactory <|.. MacOSFactory
    Button <|.. WindowsButton
    Button <|.. MacOSButton
    Checkbox <|.. WindowsCheckbox
    Checkbox <|.. MacOSCheckbox
    Dialog <|.. WindowsDialog
    Dialog <|.. MacOSDialog
    WindowsFactory ..> WindowsButton : creates
    WindowsFactory ..> WindowsCheckbox : creates
    WindowsFactory ..> WindowsDialog : creates
    MacOSFactory ..> MacOSButton : creates
    MacOSFactory ..> MacOSCheckbox : creates
    MacOSFactory ..> MacOSDialog : creates
    SettingsScreen ..> GUIFactory : constructor
    ConfirmScreen ..> GUIFactory : constructor
    SettingsScreen --> Button : uses
    SettingsScreen --> Checkbox : uses
    ConfirmScreen --> Button : uses
    ConfirmScreen --> Dialog : uses
```

The diagram shows:

- `GUIFactory` **declares** the product types required by clients.
- `WindowsFactory`/`MacOSFactory` **implement** the contract, know how to create concrete products, and maintain family consistency.
- `SettingsScreen`/`ConfirmScreen` only **request and use** interfaces; they do not depend directly on Windows/macOS classes.
- `Main` is where concrete factories are known and chosen from configuration (omitted from the class diagram to stay focused).

Dashed lines with hollow triangles indicate a class **implementing an interface** (*realization*); dashed lines with open arrows indicate creation/usage dependencies; solid lines from clients to product interfaces indicate product references stored in fields.

## 5. Reference Solution: Refactored Java Code

Try completing the exercise yourself before reading this section. For comparison, save the code below into **`Main.java`** in the folder containing `Before.java`. The interfaces and helper classes in `Main.java` are non-`public` top-level types, so they do not collide with the nested classes of `Before`.

```java
// Main.java
import java.util.Objects;

// 1. Abstract Products: clients need only these contracts.
interface Button {
    String render(String label);
}

interface Checkbox {
    String render(String label, boolean checked);
}

interface Dialog {
    String show(String message);
}

// 2. Abstract Factory: contract for creating an entire GUI family.
interface GUIFactory {
    Button createButton();
    Checkbox createCheckbox();
    Dialog createDialog();
}

// 3. Concrete Products belonging to the Windows family.
final class WindowsButton implements Button {
    @Override
    public String render(String label) {
        return "Windows/Button [" + label + "]";
    }
}

final class WindowsCheckbox implements Checkbox {
    @Override
    public String render(String label, boolean checked) {
        return "Windows/Checkbox ["
                + (checked ? "x" : " ") + "] " + label;
    }
}

final class WindowsDialog implements Dialog {
    @Override
    public String show(String message) {
        return "Windows/Dialog {" + message + "}";
    }
}

// 4. Concrete Products belonging to the macOS family.
final class MacOSButton implements Button {
    @Override
    public String render(String label) {
        return "macOS/Button (" + label + ")";
    }
}

final class MacOSCheckbox implements Checkbox {
    @Override
    public String render(String label, boolean checked) {
        return "macOS/Checkbox ("
                + (checked ? "x" : " ") + ") " + label;
    }
}

final class MacOSDialog implements Dialog {
    @Override
    public String show(String message) {
        return "macOS/Dialog <" + message + ">";
    }
}

// 5. Concrete Factories: each factory always provides one family.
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
    public Dialog createDialog() {
        return new WindowsDialog();
    }
}

final class MacOSFactory implements GUIFactory {
    @Override
    public Button createButton() {
        return new MacOSButton();
    }

    @Override
    public Checkbox createCheckbox() {
        return new MacOSCheckbox();
    }

    @Override
    public Dialog createDialog() {
        return new MacOSDialog();
    }
}

// 6. Client 1: receives only GUIFactory and uses abstract products.
final class SettingsScreen {
    private final Button saveButton;
    private final Checkbox autoSaveCheckbox;

    SettingsScreen(GUIFactory factory) {
        Objects.requireNonNull(factory, "factory");
        saveButton = factory.createButton();
        autoSaveCheckbox = factory.createCheckbox();
    }

    void show() {
        System.out.println(saveButton.render("Save"));
        System.out.println(
                autoSaveCheckbox.render("Auto-save", true));
    }
}

// 7. Client 2: no longer duplicates platform selection conditionals.
final class ConfirmScreen {
    private final Button confirmButton;
    private final Dialog confirmDialog;

    ConfirmScreen(GUIFactory factory) {
        Objects.requireNonNull(factory, "factory");
        confirmButton = factory.createButton();
        confirmDialog = factory.createDialog();
    }

    void show() {
        System.out.println(confirmButton.render("Confirm"));
        System.out.println(
                confirmDialog.show("Delete this item?"));
    }
}

// 8. Composition root: selects one factory and wires clients together.
public class Main {
    public static void main(String[] args) {
        String platform = args.length == 0 ? "windows" : args[0];
        GUIFactory factory;

        try {
            factory = chooseFactory(platform);
        } catch (IllegalArgumentException error) {
            System.err.println(error.getMessage());
            System.err.println("Usage: java Main [windows|macos]");
            return;
        }

        new SettingsScreen(factory).show();
        new ConfirmScreen(factory).show();
    }

    // Package-private so it can be tested directly during practice.
    static GUIFactory chooseFactory(String platform) {
        if ("windows".equalsIgnoreCase(platform)) {
            return new WindowsFactory();
        }
        if ("macos".equalsIgnoreCase(platform)) {
            return new MacOSFactory();
        }
        throw new IllegalArgumentException(
                "Unsupported platform: " + platform);
    }
}
```

### 5.1. Compiling and Verifying Output

From the directory containing both files:

```bash
javac Before.java Main.java
java Main windows
java Main macos
```

For Windows, the refactored program must print:

```text
Windows/Button [Save]
Windows/Checkbox [x] Auto-save
Windows/Button [Confirm]
Windows/Dialog {Delete this item?}
```

For macOS:

```text
macOS/Button (Save)
macOS/Checkbox (x) Auto-save
macOS/Button (Confirm)
macOS/Dialog <Delete this item?>
```

These two outputs must match `java Before windows` and `java Before macos` respectively. Renaming classes or restructuring constructors **must not alter the display contract** of the problem.

Unsupported case:

```bash
java Main linux
```

The reference program prints to stderr:

```text
Unsupported platform: linux
Usage: java Main [windows|macos]
```

In this case `Main` exits before creating any screen. That is an improvement in boundary error reporting; valid Windows/macOS input handling and outputs remain unchanged.

## 6. Structural Comparison: Before and After

| Question | Before Refactoring | After Refactoring |
| --- | --- | --- |
| Who checks the platform name? | Each client checks `platform` itself. | `Main.chooseFactory()` checks in one place. |
| Who calls `new WindowsButton()`? | `SettingsScreen` and `ConfirmScreen`. | `WindowsFactory`. |
| Who calls `new MacOSDialog()`? | `ConfirmScreen`. | `MacOSFactory`. |
| Do clients know concrete classes? | Yes, directly in their constructors. | No; they know only `GUIFactory` and product interfaces. |
| Who ensures same-family product creation? | Each client coordinates `new` calls itself. | One concrete factory supplies a complete family of products. |
| Where must edits happen to add Linux? | Potentially across multiple clients. | Add concrete products/factory and update factory selection; clients stay untouched. |
| Can fake products be supplied when testing clients? | Difficult, since clients instantiate products directly. | Can pass a fake `GUIFactory`. |

Importantly, the program **still has to choose a configuration somewhere**. Abstract Factory moves the decision from clients to the configuration/composition layer; it does not magically guess Windows or macOS. A short `if` branch at the composition root is normal.

### 6.1. Tracing the Product Creation Flow

With `java Main macos`:

```mermaid
sequenceDiagram
    participant Main
    participant Factory as MacOSFactory
    participant Settings as SettingsScreen
    participant Confirm as ConfirmScreen
    participant Button as MacOSButton
    participant Checkbox as MacOSCheckbox
    participant Dialog as MacOSDialog
    Main->>Factory: chooseFactory("macos")
    Main->>Settings: new SettingsScreen(factory)
    Settings->>Factory: createButton()
    Factory->>Button: new MacOSButton()
    Button-->>Settings: Button
    Settings->>Factory: createCheckbox()
    Factory->>Checkbox: new MacOSCheckbox()
    Checkbox-->>Settings: Checkbox
    Main->>Confirm: new ConfirmScreen(factory)
    Confirm->>Factory: createButton()
    Factory->>Button: new MacOSButton()
    Button-->>Confirm: Button
    Confirm->>Factory: createDialog()
    Factory->>Dialog: new MacOSDialog()
    Dialog-->>Confirm: Dialog
```

The factory in the example is stateless, and each `createButton()` call invokes `new` to create a fresh instance. Both screens share **the same factory object**, yet **do not share Button instances**. Abstract Factory does not require products to be recreated every time or require the factory to be a singleton; that is an implementation decision based on product lifecycle.

## 7. Minimal Automated Checks for the Solution

Instead of relying purely on console inspection, you can verify each factory's consistency. Place the following file beside `Main.java`, named **`RefactorCheck.java`**. This is reference code in the lesson; create the file yourself while practicing.

```java
// RefactorCheck.java
public class RefactorCheck {
    public static void main(String[] args) {
        checkFamily(
                new WindowsFactory(),
                "Windows/Button [Save]",
                "Windows/Checkbox [x] Auto-save",
                "Windows/Dialog {Delete this item?}");

        checkFamily(
                new MacOSFactory(),
                "macOS/Button (Save)",
                "macOS/Checkbox (x) Auto-save",
                "macOS/Dialog <Delete this item?>");

        if (!(Main.chooseFactory("WINDOWS") instanceof WindowsFactory)) {
            throw new AssertionError("Case-insensitive Windows selection failed");
        }
        if (!(Main.chooseFactory("MaCoS") instanceof MacOSFactory)) {
            throw new AssertionError("Case-insensitive macOS selection failed");
        }

        boolean rejected = false;
        try {
            Main.chooseFactory("linux");
        } catch (IllegalArgumentException expected) {
            rejected = true;
        }
        if (!rejected) {
            throw new AssertionError("Unknown platform must be rejected");
        }

        System.out.println("Refactor checks: PASS");
    }

    private static void checkFamily(
            GUIFactory factory,
            String expectedButton,
            String expectedCheckbox,
            String expectedDialog) {

        Button button = factory.createButton();
        Checkbox checkbox = factory.createCheckbox();
        Dialog dialog = factory.createDialog();

        check(expectedButton, button.render("Save"));
        check(expectedCheckbox, checkbox.render("Auto-save", true));
        check(expectedDialog, dialog.show("Delete this item?"));
    }

    private static void check(String expected, String actual) {
        if (!expected.equals(actual)) {
            throw new AssertionError(
                    "Expected <" + expected + "> but was <" + actual + ">");
        }
    }
}
```

Run command:

```bash
javac Main.java RefactorCheck.java
java RefactorCheck
```

When all checks pass:

```text
Refactor checks: PASS
```

These checks confirm that factories return products with **matching family behavior** and `Main` selects factories according to configuration. A larger test suite could check the output of both screens or use JUnit. Compiling cleanly in Java **does not by itself prove** consistency among products in a family.

Note: verifying concrete factories in tests may mention `WindowsFactory`/`MacOSFactory` directly. That does not contradict the requirement that business clients know only abstractions.

## 8. Common Mistakes During Refactoring

### Mistake A — Moving the Branches Into Another Client-Like Helper

```java
// This merely relocates logic without encapsulating the product family.
class AppSetup {
    Button createButton(String platform) {
        if ("windows".equalsIgnoreCase(platform)) {
            return new WindowsButton();
        }
        return new MacOSButton();
    }
}
```

This snippet handles only **one product type**, ignores the rule to create `Checkbox` and `Dialog` from the same family, and does not clearly reject invalid platforms. You need a `GUIFactory` contract covering all related product types, or another design that enforces the required consistency.

### Mistake B — Client Still Instantiates Some Products Directly

```java
// Bug: half the products come from the factory, the rest are hardcoded Windows.
SettingsScreen(GUIFactory factory) {
    saveButton = factory.createButton();
    autoSaveCheckbox = new WindowsCheckbox();
}
```

With `MacOSFactory`, the screen becomes a macOS/Windows hybrid. Fix this by obtaining **both** through the same factory.

### Mistake C — Concrete Factory Creates the Wrong Family

```java
// Bug illustration snippet, not in the valid solution.
final class BrokenMacOSFactory implements GUIFactory {
    public Button createButton() { return new MacOSButton(); }
    public Checkbox createCheckbox() { return new WindowsCheckbox(); }
    public Dialog createDialog() { return new MacOSDialog(); }
}
```

This class still satisfies **Java return types**, yet returns a Windows checkbox, violating the macOS family rule. Verify compatibility by checking the entire product group, not merely whether the program compiles.

### Mistake D — Creating One Giant Factory for Everything

`GUIFactory` in this exercise only needs related GUI product types. Do not arbitrarily add `createInvoiceExporter()` or `createEmailSender()` if invoice formats and email channels have no compatibility rules tied to Windows/macOS. Abstract Factory should focus on **a meaningful product family**, not become a dumping ground for every `new` call.

### Mistake E — Keeping Both Creation Paths

Once clients receive `GUIFactory` and call `create...` methods, the old `platform` branches inside clients become redundant. Leaving them behind can cause behavior between the two creation paths to diverge later. Remove the old path once you confirm all callers have migrated to the new factory.

## 9. Completion Assessment (10 Points)

| Criterion | Max Score | Passing Indicator |
| --- | ---: | --- |
| **Correctly identify product families** | 2 | Identifies three product types and two families, explains why same-theme products must work together. |
| **Abstract Factory design** | 2 | `GUIFactory` declares all three methods; each concrete factory creates matching-family products. |
| **Decouple clients** | 2 | `SettingsScreen` and `ConfirmScreen` no longer contain platform selection branches or `new` concrete products. |
| **Centralized assembly** | 1 | `Main` chooses the factory in one place and passes it to both clients. |
| **Preserve before/after behavior** | 2 | Windows/macOS outputs match; unknown platform values are rejected. |
| **Explain trade-offs** | 1 | Notes that adding a new family affects concrete products/factories, whereas adding a new product type forces expanding the factory contract. |
| **Total** | **10** | |

This rubric is for self-assessment during study, not an official GoF standard. An alternatively structured solution is still valid if it satisfies all constraints, preserves behavior, and clearly explains responsibility boundaries.

## 10. Extension Exercises After Completion

### Extension 1 — Add the Linux Family

Write `LinuxButton`, `LinuxCheckbox`, `LinuxDialog`, and `LinuxFactory`, then add the `linux` option in `Main.chooseFactory()`. Verify that:

- Both clients remain unchanged.
- All three product types returned by the Linux factory carry Linux styling.
- No Linux selection branch creeps back into `SettingsScreen` or `ConfirmScreen`.

### Extension 2 — Add a `Menu` Product Type

Suppose both Windows and macOS have a menu bar. Create `Menu` and two platform-specific concrete products; add `Menu createMenu()` to `GUIFactory` and implement it across **all** existing concrete factories.

Why does this step require more edits than adding Linux? Because you are expanding the **number of product types** in the Abstract Factory contract, forcing every concrete factory to be updated. That is the characteristic trade-off of the pattern.

### Extension 3 — Allow Selecting the Platform via Configuration

Replace reading `platform` from command-line arguments with a configuration value supplied externally or by a DI container. Keep the `GUIFactory` contract and both clients unchanged. If using Spring, you can register and inject a `GUIFactory` bean in a configuration class; the responsibility of creating same-family products remains with the factory.

### Extension 4 — Testing a Family-Mixing Bug

Intentionally replace `MacOSFactory.createCheckbox()` with `return new WindowsCheckbox();`. The code may still compile; use `RefactorCheck` to detect the discrepancy. Then fix it and explain why **type safety** does not automatically guarantee **family consistency**.

## 11. Self-Check Questions

**Q1.** Why isn't putting `if (platform)` inside a single `createButton()` helper enough to complete the refactoring to Abstract Factory?

*Guidance:* The problem requires coordinating three **product types** within one **family**. Abstract Factory must publish a contract creating `Button`, `Checkbox`, and `Dialog`; each concrete factory is responsible for building a platform-consistent set.

**Q2.** What do clients still depend on after refactoring?

*Guidance:* Clients still depend on the **abstraction** `GUIFactory` and the `Button`, `Checkbox`, or `Dialog` interfaces. The improvement is that clients no longer depend directly on Windows/macOS classes.

**Q3.** Why isn't an `if` statement inside `Main.chooseFactory()` considered a failure of the refactoring?

*Guidance:* At the composition root, the program must choose an implementation from configuration. The refactoring centralizes that choice so clients neither instantiate concrete products themselves nor repeat platform-selection branches.

**Q4.** If `SettingsScreen` and `ConfirmScreen` need new products after construction, does the design change?

*Guidance:* You can store `GUIFactory` in a field and call creation methods on demand rather than creating every product in the constructor. In that case, evaluate product lifecycle and state as well. Abstract Factory does not mandate creating all products at the exact same moment.

**Q5.** Besides comparing console output, what signs tell you the refactoring succeeded?

*Guidance:* Inspect source dependencies (clients know interfaces only), confirm no duplicated product creation branches remain, verify concrete factories uphold family consistency, confirm adding a new family does not touch clients, and confirm clients can be tested with a fake factory.

## 12. Exercise Conclusion

Refactoring to Abstract Factory is not just renaming object-creation classes. The refactored structure must clearly reflect **one product-family selection decision moved to the composition root**, while **each concrete factory takes responsibility for supplying a full compatible set of products**. Both `SettingsScreen` and `ConfirmScreen` can continue calling existing methods on `Button`, `Checkbox`, and `Dialog` without needing to know whether Windows or macOS is active.

When evaluating your solution, check simultaneously that **behavior is unchanged, clients' static dependencies are reduced, and product-family consistency is preserved**. That is the true intended outcome of refactoring multiple creation branches to Abstract Factory.
