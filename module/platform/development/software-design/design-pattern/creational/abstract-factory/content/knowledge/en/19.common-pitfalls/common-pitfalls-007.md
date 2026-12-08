# Casting, Using `instanceof`, or Querying Class Names to Select Behavior in the Client

## 1. Symptoms of the Pitfall

In **Abstract Factory** — a design pattern in the *Creational Design Patterns* group — the client requests related product types through an abstract factory and uses them through **product interfaces**. For instance, `GUIFactory` supplies `Button` and `Checkbox` from the same Windows or macOS family. The goal is for client code not to know class names like `WindowsButton`, `MacOSButton`, `WindowsCheckbox`, or `MacOSCheckbox`.

A common pitfall occurs when the program already uses a factory, yet the client still **inspects concrete types to decide what to do**:

```java
// Illustrates the anti-pattern; not a standalone code snippet.
Button button = factory.createButton();

if (button instanceof WindowsButton) {
    ((WindowsButton) button).drawWindows("Save");
} else if (button instanceof MacOSButton) {
    ((MacOSButton) button).drawMacOS("Save");
}
```

Or an even more fragile variant:

```java
String className = checkbox.getClass().getSimpleName();
if ("WindowsCheckbox".equals(className)) {
    // Windows handling.
} else if ("MacOSCheckbox".equals(className)) {
    // macOS handling.
}
```

These branches force the client to **know specific product families** despite receiving objects through interfaces. When adding a Linux family, the client will very likely need edits to add `LinuxButton` and `LinuxCheckbox` branches. At that point, Abstract Factory's benefit of swapping product families largely vanishes.

> **Principle:** The client should ask an abstraction for **behavior**, rather than asking an object “which class are you?” and deciding the behavior itself. Intentional type checks still exist, but they must have a clear reason and sit at the appropriate boundary.

## 2. Why Are All Three Type-Checking Techniques Problematic?

| Technique | Common intent | Risk when used to pick behavior in the client |
| --- | --- | --- |
| Downcasting: `(WindowsButton) button` | Access methods existing only on the concrete class. | Couples client to concrete class; wrong cast throws `ClassCastException`. |
| `instanceof` check | Branch before casting or pick a method per variant. | Client must know every family; adding a new family usually forces new branches and risks missed cases. |
| `getClass()`, `getSimpleName()`, or class name comparison | Use runtime class info to drive control flow. | Depends on names, implementation details, and wrapper/proxy classes; renaming or changing creation breaks branches. |

The three techniques may differ in **runtime safety**, yet share one weakness when used for this purpose: **selecting behavior based on implementation identity rather than the product's contract**.

### 2.1. `instanceof` Does Not Automatically Guarantee Good Design

`instanceof` can avoid a bad cast in a simple branch, yet does not ensure the client handles all variants. For example:

```java
if (button instanceof WindowsButton) {
    // ...
} else if (button instanceof MacOSButton) {
    // ...
}
// If LinuxButton is added and this branch is missed, behavior can be skipped.
```

In particular, a default `else` branch treating all unknown products as Windows or macOS will easily **do the wrong thing silently**. If type classification is unavoidable at a system boundary, at least define explicitly how unsupported cases are handled.

### 2.2. Casting Can Break Substitutability

If an API exposes `Button` yet the client must cast to `WindowsButton` to invoke vital behavior, the `Button` interface may be missing behavior the client genuinely needs. Another implementation satisfying `Button` still fails to work with the client because the client assumes a concrete class.

This puts pressure on the **Dependency Inversion Principle (DIP)** and **Open/Closed Principle (OCP)**: product-consuming code depends back on implementations and must be modified when adding variants. It also prevents substituting implementations behind a single contract from working as intended.

### 2.3. Comparing Class Names Is Even More Fragile

`getClass().getSimpleName()` returns the **runtime class name**, not a business code or a stable identification protocol. Checking class name strings can break when:

- A class is renamed or moved to an implementation with a different name.
- A product is wrapped in a decorator/proxy or supplied via an adapter class.
- A subclass or new implementation exists with the same behavior under a different name.
- Code uses `getClass() == WindowsButton.class`, matching **only that exact class** and rejecting subclasses.

Similarly, branching on `getClass().getName()` or package names does not remove coupling to class details. You can **log the class name for diagnostics**, but should not turn that name string into the client's primary behavior-selection rule.

## 3. Real-World Problem: One Screen, Two GUI Families

An application has a settings screen with two components:

- `Button` to save settings.
- `Checkbox` to enable notifications.

Windows and macOS have different representations:

| Product Family | Button | Checkbox |
| --- | --- | --- |
| Windows | `WindowsButton` | `WindowsCheckbox` |
| macOS | `MacOSButton` | `MacOSCheckbox` |

The requirement is that **one screen uses the same family for both button and checkbox**. `GUIFactory` has two methods `createButton()` and `createCheckbox()`; concrete factories choose each platform's product pair.

The pitfall occurs when the factory already selects the right family, yet screen code still probes each concrete class to execute two display operations. In this situation, the issue to fix lies in **the product contract and client**, not necessarily in how the factory chooses products.

## 4. Program Before Refactoring: Factory Exists, Client Still Probes Types

To see the bug clearly, save the following example in **`Before.java`**. All helper classes are nested inside `Before` so it can sit alongside the solution file `Main.java` without class name collisions in the same package.

```java
// Before.java
public class Before {
    // Contract is too thin: client has no common behavior to call.
    interface Button {}
    interface Checkbox {}

    interface GUIFactory {
        Button createButton();
        Checkbox createCheckbox();
    }

    static final class WindowsButton implements Button {
        String drawWindows(String text) {
            return "Windows Button: [" + text + "]";
        }
    }

    static final class WindowsCheckbox implements Checkbox {
        String drawWindows(String text, boolean checked) {
            return "Windows Checkbox: ["
                    + (checked ? "x" : " ") + "] " + text;
        }
    }

    static final class MacOSButton implements Button {
        String drawMacOS(String text) {
            return "macOS Button: (" + text + ")";
        }
    }

    static final class MacOSCheckbox implements Checkbox {
        String drawMacOS(String text, boolean checked) {
            return "macOS Checkbox: ("
                    + (checked ? "x" : " ") + ") " + text;
        }
    }

    static final class WindowsFactory implements GUIFactory {
        public Button createButton() {
            return new WindowsButton();
        }

        public Checkbox createCheckbox() {
            return new WindowsCheckbox();
        }
    }

    static final class MacOSFactory implements GUIFactory {
        public Button createButton() {
            return new MacOSButton();
        }

        public Checkbox createCheckbox() {
            return new MacOSCheckbox();
        }
    }

    // Client contains type checks, casts, and class name lookups.
    static final class SettingsScreen {
        private final Button button;
        private final Checkbox checkbox;

        SettingsScreen(GUIFactory factory) {
            button = factory.createButton();
            checkbox = factory.createCheckbox();
        }

        String render() {
            String buttonLine;
            if (button instanceof WindowsButton) {
                buttonLine = ((WindowsButton) button).drawWindows("Save");
            } else if (button instanceof MacOSButton) {
                buttonLine = ((MacOSButton) button).drawMacOS("Save");
            } else {
                throw new IllegalStateException("Unknown Button type");
            }

            String checkboxLine;
            String typeName = checkbox.getClass().getSimpleName();
            if ("WindowsCheckbox".equals(typeName)) {
                checkboxLine = ((WindowsCheckbox) checkbox)
                        .drawWindows("Receive updates", true);
            } else if ("MacOSCheckbox".equals(typeName)) {
                checkboxLine = ((MacOSCheckbox) checkbox)
                        .drawMacOS("Receive updates", true);
            } else {
                throw new IllegalStateException("Unknown Checkbox type");
            }
            return buttonLine + "\n" + checkboxLine;
        }
    }

    public static void main(String[] args) {
        String platform = args.length == 0 ? "windows" : args[0];
        GUIFactory factory;

        if ("windows".equalsIgnoreCase(platform)) {
            factory = new WindowsFactory();
        } else if ("macos".equalsIgnoreCase(platform)) {
            factory = new MacOSFactory();
        } else {
            System.err.println("Unsupported platform: " + platform);
            return;
        }

        System.out.println(new SettingsScreen(factory).render());
    }
}
```

Compile and run:

```bash
javac Before.java
java Before windows
java Before macos
```

Output for Windows:

```text
Windows Button: [Save]
Windows Checkbox: [x] Receive updates
```

Output for macOS:

```text
macOS Button: (Save)
macOS Checkbox: (x) Receive updates
```

**The program runs correctly for the two current families, yet the design is flawed.** When adding a `LinuxFactory` returning valid `LinuxButton` and `LinuxCheckbox`, `SettingsScreen.render()` will fall into the error branch because it does not know Linux classes. In particular, comparing `WindowsCheckbox`/`MacOSCheckbox` names can break when substituting a proxy or adapter without changing product semantics.

Looking at the code, three signs show the client lacks polymorphism:

1. `Button` and `Checkbox` are empty interfaces that do not declare the display behavior the client needs.
2. Concrete products have differently named methods (`drawWindows`/`drawMacOS`), forcing the client to know the class to call them.
3. `SettingsScreen` acts as its own dispatcher by product type, even though the factory already selected the product family at initialization.

## 5. Root Fix: Move Common Behavior into Abstract Products

The client genuinely wants to **render a Button** and **render a Checkbox**. Therefore, extend the product contracts around the functionality the client needs:

```java
interface Button {
    String render(String caption);
}

interface Checkbox {
    String render(String caption, boolean checked);
}
```

Each concrete product implements `render(...)` in its own way:

```java
final class WindowsButton implements Button {
    @Override
    public String render(String caption) {
        return "Windows Button: [" + caption + "]";
    }
}

final class MacOSButton implements Button {
    @Override
    public String render(String caption) {
        return "macOS Button: (" + caption + ")";
    }
}
```

Now the client simply calls:

```java
String buttonLine = button.render("Save");
String checkboxLine = checkbox.render("Receive updates", true);
```

**Java performs dynamic dispatch automatically**: the exact same call `render("Save")` on a variable of type `Button` invokes `WindowsButton`'s or `MacOSButton`'s method depending on the actual object. That polymorphism eliminates the client's need for `instanceof`.

Keep in mind: **do not relocate class-checking branches elsewhere without examining responsibility**. For example, writing a `ButtonRenderer` and still doing `if (button instanceof WindowsButton)` may merely move the anti-pattern. If the behavior truly belongs to the product, let the product implement it. If the behavior belongs to an independent business policy, consider an appropriate `Strategy` or service rather than stuffing every policy into UI interfaces.

## 6. Complete Java Solution After Refactoring

Save the entire program below as **`Main.java`**. The code uses Java 8+ with no framework dependencies. Interfaces and helper classes are top-level package-private types; only `Main` is `public`.

```java
// Main.java
import java.util.Objects;

// Abstract Products: common behavior the client needs.
interface Button {
    String render(String caption);
}

interface Checkbox {
    String render(String caption, boolean checked);
}

// Abstract Factory: each factory supplies two product types of the same family.
interface GUIFactory {
    Button createButton();
    Checkbox createCheckbox();
}

// Windows Concrete Products.
final class WindowsButton implements Button {
    @Override
    public String render(String caption) {
        return "Windows Button: [" + caption + "]";
    }
}

final class WindowsCheckbox implements Checkbox {
    @Override
    public String render(String caption, boolean checked) {
        return "Windows Checkbox: ["
                + (checked ? "x" : " ") + "] " + caption;
    }
}

// macOS Concrete Products.
final class MacOSButton implements Button {
    @Override
    public String render(String caption) {
        return "macOS Button: (" + caption + ")";
    }
}

final class MacOSCheckbox implements Checkbox {
    @Override
    public String render(String caption, boolean checked) {
        return "macOS Checkbox: ("
                + (checked ? "x" : " ") + ") " + caption;
    }
}

// Concrete Factories: responsible for keeping the family consistent.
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

final class MacOSFactory implements GUIFactory {
    @Override
    public Button createButton() {
        return new MacOSButton();
    }

    @Override
    public Checkbox createCheckbox() {
        return new MacOSCheckbox();
    }
}

// Client: receives the factory and uses the abstract products properly.
final class SettingsScreen {
    private final Button button;
    private final Checkbox checkbox;

    SettingsScreen(GUIFactory factory) {
        Objects.requireNonNull(factory, "factory");
        button = Objects.requireNonNull(factory.createButton(), "button");
        checkbox = Objects.requireNonNull(factory.createCheckbox(), "checkbox");
    }

    String render() {
        return button.render("Save") + "\n"
                + checkbox.render("Receive updates", true);
    }
}

// Composition root: picks the factory at the application boundary.
public class Main {
    public static void main(String[] args) {
        String platform = args.length == 0 ? "windows" : args[0];
        GUIFactory factory;

        if ("windows".equalsIgnoreCase(platform)) {
            factory = new WindowsFactory();
        } else if ("macos".equalsIgnoreCase(platform)) {
            factory = new MacOSFactory();
        } else {
            System.err.println("Unsupported platform: " + platform);
            return;
        }

        System.out.println(new SettingsScreen(factory).render());
    }
}
```

### 6.1. Running and Comparing Results

```bash
javac Before.java Main.java
java Before windows
java Main windows
java Before macos
java Main macos
```

`java Main windows` prints:

```text
Windows Button: [Save]
Windows Checkbox: [x] Receive updates
```

`java Main macos` prints:

```text
macOS Button: (Save)
macOS Checkbox: (x) Receive updates
```

Outputs for both valid cases **match the pre-refactor program**, while `SettingsScreen` no longer has `instanceof`, concrete casts, or class-name queries to pick behavior. The goal of refactoring is to **preserve external behavior while improving dependency direction in the code**.

### 6.2. Which Roles Changed?

| Component | Before refactoring | After refactoring |
| --- | --- | --- |
| `GUIFactory` | Already chose family and created concrete products. | Continues doing that exact responsibility, unaware of how the client renders. |
| `Button`, `Checkbox` | Empty interfaces, expressing no behavior. | Declare `render(...)` needed by the client. |
| Concrete Products | Had separate platform-named methods. | Each implementation provides the same method per the shared contract. |
| `SettingsScreen` | Checked concrete types and cast to invoke behavior. | Calls `Button.render(...)` and `Checkbox.render(...)` directly. |
| `Main` | Picked a concrete factory from configuration. | Still picks the factory at the composition root. |

Having `Main` know `WindowsFactory` and `MacOSFactory` is appropriate: **the assembly site** needs to choose implementations. What causes trouble is **the business client** knowing `WindowsButton`/`MacOSButton` explicitly and branching on returned object types.

## 7. Dependencies Before and After

### Before: Client Knows Concrete Products Directly

```mermaid
flowchart TD
    Main["Main / Before"] -->|"picks"| Factory["GUIFactory"]
    Factory --> W["WindowsFactory"]
    Factory --> M["MacOSFactory"]
    Screen["SettingsScreen"] --> Factory
    Screen -->|"instanceof / cast"| WB["WindowsButton"]
    Screen -->|"instanceof / cast"| MB["MacOSButton"]
    Screen -->|"getClass().getSimpleName()"| WC["WindowsCheckbox"]
    Screen -->|"getClass().getSimpleName()"| MC["MacOSCheckbox"]
```

The simplified diagram highlights that `SettingsScreen` depends simultaneously on **the factory abstraction** and **the concrete products**. Therefore, merely creating a `GUIFactory` is not enough to achieve a design true to Abstract Factory.

### After: Client Depends Only on Interfaces

```mermaid
classDiagram
    direction TB
    class GUIFactory {
        <<interface>>
        +createButton() Button
        +createCheckbox() Checkbox
    }
    class Button {
        <<interface>>
        +render(String caption) String
    }
    class Checkbox {
        <<interface>>
        +render(String caption, boolean checked) String
    }
    class WindowsFactory
    class MacOSFactory
    class WindowsButton
    class WindowsCheckbox
    class MacOSButton
    class MacOSCheckbox
    class SettingsScreen
    class Main

    GUIFactory <|.. WindowsFactory
    GUIFactory <|.. MacOSFactory
    Button <|.. WindowsButton
    Button <|.. MacOSButton
    Checkbox <|.. WindowsCheckbox
    Checkbox <|.. MacOSCheckbox

    WindowsFactory ..> WindowsButton : creates
    WindowsFactory ..> WindowsCheckbox : creates
    MacOSFactory ..> MacOSButton : creates
    MacOSFactory ..> MacOSCheckbox : creates
    SettingsScreen ..> GUIFactory : receives
    SettingsScreen --> Button : uses
    SettingsScreen --> Checkbox : uses
    Main ..> WindowsFactory : selects
    Main ..> MacOSFactory : selects
```

In the after diagram, when substituting another concrete factory implementing `GUIFactory` and other concrete products implementing `Button`/`Checkbox`, the client still calls `render(...)` under the existing contract. **No static dependency arrows exist from `SettingsScreen` to Windows/macOS products.**

### 7.1. Family Consistency and Polymorphism Are Two Separate Requirements

Fixing type checks in the client **does not automatically guarantee** the factory always supplies products of the same family. For instance, if `WindowsFactory.createCheckbox()` returns `MacOSCheckbox`, both products can still execute `render(...)` successfully, yet the screen mixes styles.

Thus two separate checks are needed:

1. **In the client:** calls target abstractions, containing no branches on concrete products.
2. **In concrete factories:** creation methods supply products of the promised same family.

Both conditions are necessary to achieve Abstract Factory's goal.

## 8. When Behavior Does Not Truly Belong in the Product Interface

Do not mechanically apply “see `instanceof`, immediately add a method to the interface.” Determine **who owns the behavior**.

### Scenario A: Common Behavior of All Products

For example, all buttons need `render("Save")`. Putting `render` on `Button` and letting each concrete product implement it is reasonable.

### Scenario B: Business Policy Independent of UI Variants

Suppose the rule “should the Save button be enabled?” depends on user permissions, order state, or form data. That policy can live in a separate service/`Strategy`, and the client passes the computed state to `Button`. Do not force `WindowsButton` and `MacOSButton` themselves to query authorization or call repositories just to remove one conditional branch.

```java
// Conceptual example: policy independent of Windows/macOS classes.
interface SavePolicy {
    boolean canSave(UserContext user, FormState form);
}

// The client can query SavePolicy and pass the result to the product.
// UserContext and FormState are illustrative domain types;
// this snippet is not part of the Main.java program in Section 6.
```

### Scenario C: Only Some Products Have a Special Capability

For example, only certain implementations support haptic feedback. Do not add `vibrate()` to `Button` if most products lack this capability. Options include:

- Extract a dedicated capability interface (`HapticFeedback`) and expose it only at the proper boundary.
- Use a platform-matching adapter/service selected when wiring the application.
- Re-examine whether that behavior truly belongs to a UI product or to an operating-system service.

`instanceof HapticFeedback` at an integration boundary can be an **intentional** capability check, whereas scattering it across every client still couples logic to implementation types. What matters is placing the decision where the rule is owned and publishing a clear contract.

### Scenario D: Handling a Closed Set of Variants

In a different problem, data types may form **a closed set of variants** (such as cases of a `sealed` hierarchy in modern Java) where the primary task is analyzing them. In that case, branching by type with pattern matching or `switch` in a dedicated processing layer can have solid design rationale. In exchange, adding a new variant impacts that processing layer.

Abstract Factory usually fits **extensible** product families where clients want to consume shared product capabilities. Do not treat the existence of pattern matching as a default excuse for clients to branch on concrete products.

## 9. When Are `instanceof` or Type Info Reasonable?

Not every type check is a bug. Examine **where it sits, what its purpose is, and whether it causes business coupling**.

| Situation | Can it be reasonable? | Explanation |
| --- | --- | --- |
| Unit test for `WindowsFactory` verifying it returns `WindowsButton`. | Yes. | Tests of a specific implementation are allowed to verify the product-family contract. |
| Logging the class name for incident diagnostics. | Yes. | The class name does not drive business behavior. |
| Adapter receiving objects from a legacy library lacking suitable interfaces. | Conditionally. | Classify types once at the boundary, convert to internal interface models, and let clients use polymorphism. |
| Processing a data structure with a closed variant set needing type-specific handling. | Conditionally. | Accept the update cost when adding variants and isolate logic in a dedicated place. |
| Every screen doing `if (button instanceof WindowsButton)` to choose rendering. | Usually no. | Client couples directly to concrete products, losing family-swapping benefits. |
| `getClass().getSimpleName()` to decide sending payments or rendering UI. | Usually no. | Class names are not stable business protocols; fragile under refactoring/proxies. |

A cast at an **integration boundary** does not mean the whole design is broken; the question is whether, past the boundary, clients still have to know concrete classes to perform ordinary behavior.

## 10. Verifying Behavior and Architectural Constraints

You can verify both the factory and client using plain Java without JUnit. Save the following snippet in **`RefactorCheck.java`** beside `Main.java`:

```java
// RefactorCheck.java
public class RefactorCheck {
    public static void main(String[] args) {
        GUIFactory windows = new WindowsFactory();
        GUIFactory macos = new MacOSFactory();

        // Verify product-family constraint.
        if (!(windows.createButton() instanceof WindowsButton)
                || !(windows.createCheckbox() instanceof WindowsCheckbox)) {
            throw new AssertionError("Windows factory mixed families");
        }
        if (!(macos.createButton() instanceof MacOSButton)
                || !(macos.createCheckbox() instanceof MacOSCheckbox)) {
            throw new AssertionError("macOS factory mixed families");
        }

        // Verify client works with two different implementations.
        assertEqual(
                "Windows Button: [Save]\n"
                        + "Windows Checkbox: [x] Receive updates",
                new SettingsScreen(windows).render());

        assertEqual(
                "macOS Button: (Save)\n"
                        + "macOS Checkbox: (x) Receive updates",
                new SettingsScreen(macos).render());

        // Fake factory: no need to know real GUI classes.
        GUIFactory fake = new GUIFactory() {
            public Button createButton() {
                return caption -> "Fake button: " + caption;
            }

            public Checkbox createCheckbox() {
                return (caption, checked) ->
                        "Fake checkbox: " + caption + "=" + checked;
            }
        };
        assertEqual(
                "Fake button: Save\nFake checkbox: Receive updates=true",
                new SettingsScreen(fake).render());

        System.out.println("Refactor checks: PASS");
    }

    private static void assertEqual(String expected, String actual) {
        if (!expected.equals(actual)) {
            throw new AssertionError(
                    "Expected <" + expected + "> but was <" + actual + ">");
        }
    }
}
```

Run:

```bash
javac Main.java RefactorCheck.java
java RefactorCheck
```

Expected output:

```text
Refactor checks: PASS
```

The test **does use `instanceof` to verify concrete factories**. This does not contradict the lesson's goal because the test is verifying **specific product families**, whereas the business client `SettingsScreen` contains no `instanceof` branches and works even with an arbitrary fake factory.

To verify architectural dependencies, inspect `SettingsScreen` code to confirm it references only `GUIFactory`, `Button`, and `Checkbox`. Verifying correct output is necessary yet **not sufficient**: the `Before` program also produced correct output on both platforms while remaining tightly coupled to concrete classes.

## 11. Code Review Checklist

When you see a client casting or querying product types, check in order:

1. **What does the client actually want to do?** Is there common behavior every product can provide, such as `render(...)`?
2. **Do product interfaces describe all needed behavior?** Is the client casting because the contract is incomplete, or because the task truly targets a special capability?
3. **Did the concrete factory pick the right family?** Never use client code to compensate for a factory creating the wrong product.
4. **Are type-checking branches duplicated across clients?** If so, polymorphism or an appropriate abstraction is likely missing.
5. **Are class names being used as business codes?** If domain identification is needed, model it as explicit data/contracts.
6. **Can the branches handle a new implementation?** Would adding a Linux family force edits to `SettingsScreen`?
7. **Does this decision belong to the product, a policy, or the integration layer?** Place behavior where its axis of change belongs.
8. **Which tests verify success?** Are there output checks, family-contract checks, and fake-factory substitutability checks?

### Self-Assessment Exercises

**Exercise 1 — Add the Linux family.** Write `LinuxButton`, `LinuxCheckbox`, and `LinuxFactory` implementing the existing interfaces. Update factory selection in `Main` to support `linux`. Does `SettingsScreen` code need to change?

*Suggested answer:* No. `SettingsScreen` calls only `render(...)` on the two interfaces. Only add the concrete products/factory and register the choice at the composition root. This directly tests the benefit of polymorphism.

**Exercise 2 — Distinguish tests from clients.** Why can `instanceof WindowsButton` be reasonable inside `RefactorCheck` yet inappropriate inside `SettingsScreen.render()`?

*Suggested answer:* The test verifies a concrete factory's exact contract; the client performs everyday business logic and must work with any valid implementation without knowing concrete classes.

**Exercise 3 — Class names in logs.** A piece of code logs `logger.info(button.getClass().getSimpleName())` while still calling `button.render(...)` to display. Does it necessarily have to be rewritten?

*Suggested answer:* Not necessarily. If the class name is used only for diagnostics and does not control behavior, it is not the concrete-type branching pitfall. Keep in mind runtime name limitations when used for logs or telemetry.

**Exercise 4 — Behavior present on only some products.** Suppose only one button style supports haptic vibration. Should a mandatory `vibrate()` be added to `Button` across all themes?

*Suggested answer:* Probably not. Consider a capability interface, adapter, or specialized service. A good abstraction does not force every product to support a behavior meaningless to it.

**Exercise 5 — Factory mixing families.** Change `WindowsFactory.createCheckbox()` to `new MacOSCheckbox()`. Can the refactored program still run? Why is it still wrong?

*Suggested answer:* It can run because the return type is a valid `Checkbox`. Yet the factory breaks its promise to deliver a uniform Windows product set. Factory contracts must be tested separately from proper polymorphic calls in the client.

## 12. Key Takeaways

**Using Abstract Factory to create products while the client still casts, uses `instanceof`, or compares class names to choose handling signals that the design has fallen short of its goal.** The factory solves only the creation and selection of **product families**; for the client to remain independent of implementations, abstract products must also declare **appropriate behaviors** and concrete products must implement them.

Let responsibility guide the fix: **move common behavior into product interfaces**, **move independent policies into suitable abstractions**, or **keep type classification at integration boundaries when genuinely needed**. After refactoring, the client should keep working when any valid concrete factory is swapped in, and tests must verify both family consistency and product substitutability.
