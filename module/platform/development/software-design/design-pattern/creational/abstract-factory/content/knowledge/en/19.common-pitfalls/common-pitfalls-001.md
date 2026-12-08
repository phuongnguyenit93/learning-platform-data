# Returning Concrete Classes from a Factory Keeps the Client Coupled to Implementation Details

In **Abstract Factory**, the main goal is to let the client create and use **a family of related products** through abstract contracts. However, a common mistake is that the factory still exposes concrete product classes, such as `WindowsButton` or `MacCheckbox`, as return types. In that case, even though a “factory” exists, the client still knows about and depends on implementation details.

This lesson belongs to the **Common Pitfalls** chapter of the **Learning About Abstract Factory in Design Patterns** module. We will analyze the symptoms, causes, consequences, fixes, and exceptions to properly understand the pitfall where **a factory returns concrete classes, causing the client to remain coupled to implementation details**.

## 1. Why Is This a Bug in Abstract Factory?

Suppose an application displays a settings screen with two product types:

- **Button**: displays the Save button and executes an action when the user clicks it.
- **Checkbox**: displays and manages the “Receive notifications” option.

The application must support two **product families**: Windows and macOS. Each family has its own `Button` and `Checkbox`, yet the client needs the same behavior on both operating systems.

A proper Abstract Factory design typically has two contract layers:

1. **Product interfaces** (`Button`, `Checkbox`) describe what the client can do with each product type.
2. **Abstract factory interface** (`UiFactory`) describes how to obtain those product types. Factory methods return **product interfaces**.

Concrete factories (`WindowsUiFactory`, `MacUiFactory`) decide which concrete products to instantiate. The settings screen holds only `UiFactory`, `Button`, and `Checkbox`.

> **Rule:** A concrete factory is allowed to know the concrete class to instantiate; the client using the product does not need to know what that class is.

## 2. Counterexample: Having a Factory While Still Locking the Client to Windows

Consider the following organization (assuming the `WindowsButton` and `WindowsCheckbox` classes are already defined):

```java
final class WindowsUiFactory {
    WindowsButton createButton() {
        return new WindowsButton();
    }

    WindowsCheckbox createCheckbox() {
        return new WindowsCheckbox();
    }
}

final class SettingsScreen {
    private final WindowsButton saveButton;
    private final WindowsCheckbox notifications;

    SettingsScreen(WindowsUiFactory factory) {
        saveButton = factory.createButton();
        notifications = factory.createCheckbox();
    }
}
```

This is an object-creation helper class, but it has not yet established the dependency boundary that Abstract Factory intends:

- `SettingsScreen` must import/know three classes dedicated solely to Windows.
- To swap in macOS, we have to change the constructor parameter type, the two fields, or write platform-specific branches.
- When testing the screen with fake/stub products, concrete field types make substitution harder; in Java, the `final` classes in this example cannot even be subclassed to create stubs.
- Windows and macOS products may provide the same behavior, yet the client has no **common product contract** to work against.

An even more problematic variant is placing concrete types directly inside the “abstract” factory:

```java
interface UiFactory {
    WindowsButton createButton();       // Locks the contract to Windows
    WindowsCheckbox createCheckbox();   // Locks the contract to Windows
}
```

Then `MacUiFactory` cannot return `MacButton` and `MacCheckbox` of different types while still implementing those exact two methods. We have baked the platform choice into a contract meant to be shared across all platforms.

## 3. Root Cause Analysis

### 3.1. Confusing Centralizing `new` Calls with Dependency Inversion

Moving `new WindowsButton()` from the screen into `WindowsUiFactory` only addresses **where instantiation happens**. If factory methods and client variables still carry the `WindowsButton` type, the platform coupling remains.

Abstract Factory requires both conditions:

- The client receives a factory through a **common interface**.
- The client receives and stores each product through a **product interface**.

Relocating the `new` statement without changing the type boundary fails to achieve this goal.

### 3.2. Designing Contracts from Implementation Class Names

If you start with “We have `WindowsButton` and `WindowsCheckbox`, so the factory returns these two classes,” the public API mirrors the platform structure. Instead, start by asking: “What behaviors does the screen need on buttons and checkboxes?”

For example:

| Client needs | Contract to use | Details hidden inside concrete product |
| --- | --- | --- |
| Display the button and handle clicks | `Button.render()`, `Button.setOnClick(...)` | Drawing API, border styles, OS-specific effects |
| Read and toggle selection | `Checkbox.isChecked()`, `Checkbox.setChecked(...)` | Native controls, state formatting, UI synchronization |
| Obtain a consistent widget set | `UiFactory.createButton()`, `UiFactory.createCheckbox()` | Choosing `WindowsButton` vs. `MacButton` |

### 3.3. Confusing “Product Family” with “Product Type”

- **Product types** are `Button`, `Checkbox`, `TextField` — each type has its own behavior.
- **Product families** are Windows, macOS, Linux — each family has variants for those product types.

A common mistake is putting `WindowsButton` into the shared factory signature, allowing the **family** dimension to pollute the **type** dimension. `UiFactory` should say “create a Button,” while `WindowsUiFactory` is responsible for deciding which Windows button gets instantiated.

## 4. Dependency Diagram Before and After

```mermaid
flowchart TB
    subgraph Before["Design locked to implementation"]
        C1["SettingsScreen"] --> WF["WindowsUiFactory"]
        C1 --> WB["WindowsButton"]
        C1 --> WC["WindowsCheckbox"]
        WF --> WB
        WF --> WC
    end
    subgraph After["Contract-based design"]
        C2["SettingsScreen"] --> AF["UiFactory (interface)"]
        C2 --> B["Button (interface)"]
        C2 --> CB["Checkbox (interface)"]
        W["WindowsUiFactory"] -. "implements" .-> AF
        M["MacUiFactory"] -. "implements" .-> AF
        W --> WB2["WindowsButton"]
        W --> WC2["WindowsCheckbox"]
        M --> MB["MacButton"]
        M --> MC["MacCheckbox"]
        WB2 -. "implements" .-> B
        MB -. "implements" .-> B
        WC2 -. "implements" .-> CB
        MC -. "implements" .-> CB
    end
```

In the fixed version, `SettingsScreen` references only interfaces. Each concrete factory still uses `new` and explicitly knows its concrete products; that part is the appropriate responsibility of the creation layer.

## 5. The Fix: Make the Factory Return Product Interfaces

### 5.1. Define Behavioral Contracts First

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

interface UiFactory {
    Button createButton();
    Checkbox createCheckbox();
}
```

Here `UiFactory` contains neither `Windows` nor `Mac` in its method names or return types. Nor is there any need to return `Object` and cast: Java already provides full type safety via the two explicit product interfaces.

### 5.2. Runnable Java Example for Two Product Families

Put the entire example below into a file named `Demo.java`:

```java
import java.util.Objects;

// Product interfaces: behavior the client actually needs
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

// Abstract factory: abstract return types
interface UiFactory {
    Button createButton();
    Checkbox createCheckbox();
}

// Windows family
final class WindowsButton implements Button {
    private Runnable action = () -> {};

    @Override
    public void render() {
        System.out.println("[Windows] Save Button");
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

final class WindowsCheckbox implements Checkbox {
    private boolean checked;

    @Override
    public void render() {
        System.out.println("[Windows] Checkbox = " + checked);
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

// macOS family
final class MacButton implements Button {
    private Runnable action = () -> {};

    @Override
    public void render() {
        System.out.println("[macOS] Save Button");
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

final class MacCheckbox implements Checkbox {
    private boolean checked;

    @Override
    public void render() {
        System.out.println("[macOS] Checkbox = " + checked);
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

// Concrete factories: know concrete classes and create same-family products
final class WindowsUiFactory implements UiFactory {
    @Override
    public Button createButton() {
        return new WindowsButton();
    }

    @Override
    public Checkbox createCheckbox() {
        return new WindowsCheckbox();
    }
}

final class MacUiFactory implements UiFactory {
    @Override
    public Button createButton() {
        return new MacButton();
    }

    @Override
    public Checkbox createCheckbox() {
        return new MacCheckbox();
    }
}

// Client: does not reference WindowsButton or MacButton
final class SettingsScreen {
    private final Button saveButton;
    private final Checkbox notifications;

    SettingsScreen(UiFactory factory) {
        this.saveButton = factory.createButton();
        this.notifications = factory.createCheckbox();
        saveButton.setOnClick(() ->
            System.out.println("Saved; receive notifications = " + notifications.isChecked()));
    }

    void simulate() {
        notifications.setChecked(true);
        notifications.render();
        saveButton.render();
        saveButton.click();
    }
}

// Composition root: platform variant selection happens only here
public class Demo {
    public static void main(String[] args) {
        UiFactory factory =
            args.length > 0 && args[0].equalsIgnoreCase("mac")
                ? new MacUiFactory()
                : new WindowsUiFactory();

        new SettingsScreen(factory).simulate();
    }
}
```

Compile and run:

```bash
javac Demo.java
java Demo mac
java Demo windows
```

Sample output for `java Demo mac`:

```text
[macOS] Checkbox = true
[macOS] Save Button
Saved; receive notifications = true
```

For Windows, the output lines carry the `[Windows]` prefix; the settings-saving logic remains identical. The client does not change when switching platforms because it relies strictly on the common behaviors of `Button` and `Checkbox`.

**Scope note:** This is a console-based Java simulation. In a real UI, `render()` may build native widgets and the framework dispatches click events to callbacks; `click()` in this example simply demonstrates behavior without requiring a graphics library.

## 6. What If the Factory Returns an Interface, but the Client Still Casts?

Changing the factory return type is only half the job. If the client continues casting to a concrete class, the coupling still persists:

```java
UiFactory factory = new MacUiFactory();
Button button = factory.createButton();

// Wrong: the client assumes the product is always WindowsButton.
WindowsButton windowsButton = (WindowsButton) button;
// Runtime will throw ClassCastException on this cast line.
```

Similarly, the snippet below signals that the client knows too much about the platform:

```java
if (button instanceof WindowsButton) {
    // Windows-specific logic inside a shared client
} else if (button instanceof MacButton) {
    // macOS-specific logic inside a shared client
}
```

The right approach depends on the **actual requirement**:

1. If it is common behavior for all buttons, add the behavior at the `Button` level with platform-neutral semantics, after verifying that every variant can reasonably support it.
2. If it is a platform-specific feature, place the logic in the concrete product, an adapter, or a specialized injected platform service. Do not force every product type to implement meaningless methods.
3. If the screen is genuinely Windows-only, document that scope explicitly; there is no need to pretend it is a cross-platform shared client.

Return types like `Object`, string tags like `"WindowsButton"`, or `Map<String, Object>` do not fix the issue either. They merely push type decisions and error checking onto the client, often sacrificing compile-time type checking as well.

## 7. An Easily Confused Case: Covariant Return Types

Java allows an overriding method to return a **subtype** of the interface's return type:

```java
interface UiFactory {
    Button createButton();
}

final class WindowsUiFactory implements UiFactory {
    @Override
    public WindowsButton createButton() {
        return new WindowsButton();
    }
}
```

Assuming `WindowsButton implements Button`, the snippet above is **valid in Java**. The distinction to make is:

- If the client holds a variable of type `UiFactory factory`, the expression `factory.createButton()` has static type `Button`. The client can maintain its abstract dependency.
- If the client holds a variable of type `WindowsUiFactory factory` and calls `WindowsButton`-specific APIs, the abstraction boundary is broken once again.

Therefore, **you cannot conclude that having a concrete return type on a concrete factory makes the entire Abstract Factory wrong**. The risk arises when the shared contract or the client directly exposes or depends on concrete types. To keep the API clear and avoid encouraging reverse dependencies, the example in Section 5 declares both concrete factories as returning `Button` and `Checkbox`.

## 8. Consequences for Extensibility and Testability

| Scenario | Factory exposes concrete type | Factory returns product interface |
| --- | --- | --- |
| Adding a Linux family | Client may need changes to constructors, fields, and conditional branches. | Add `LinuxButton`, `LinuxCheckbox`, and `LinuxUiFactory`; shared screen stays untouched if behavior is unchanged. |
| Writing unit tests for the screen | Must use or construct objects compatible with concrete classes; may pull in platform APIs. | Can pass a `FakeUiFactory` returning `FakeButton` and `FakeCheckbox` under the same contract. |
| Changing underlying UI technology | Concrete types easily leak across many call sites. | Implementation layer and factory selection site absorb most changes. |
| Ensuring same-family products | Clients often pick or mix variants themselves. | Each concrete factory centralizes creating a complete same-family set. |
| Adding a new product type | Scope of change is hard to control if the API is fragmented. | Still requires extending the factory interface and corresponding concrete factories; this is a trade-off of the pattern. |

Testing example without needing a real Windows widget:

```java
final class FakeButton implements Button {
    Runnable action = () -> {};
    boolean clicked;

    public void render() {}
    public void setOnClick(Runnable action) { this.action = action; }
    public void click() { clicked = true; action.run(); }
}

final class FakeCheckbox implements Checkbox {
    private boolean checked;

    public void render() {}
    public void setChecked(boolean value) { checked = value; }
    public boolean isChecked() { return checked; }
}

final class FakeUiFactory implements UiFactory {
    final FakeButton button = new FakeButton();
    final FakeCheckbox checkbox = new FakeCheckbox();

    public Button createButton() { return button; }
    public Checkbox createCheckbox() { return checkbox; }
}

// In a test using the interfaces/SettingsScreen above:
// FakeUiFactory fake = new FakeUiFactory();
// new SettingsScreen(fake).simulate();
// assert fake.button.clicked;
// assert fake.checkbox.isChecked();
```

By depending on interfaces, tests verify the **usage flow** without needing to spin up native UI. In production systems, JUnit and explicit assertions can be used instead of the illustrative `assert` statements (which require enabling `-ea` when running Java).

## 9. Step-by-Step Remediation in an Existing Project

Suppose the codebase currently has `WindowsUiFactory.createButton()` returning `WindowsButton` and many clients storing the `WindowsButton` type. You can refactor step by step:

1. **Inventory behaviors used by clients:** find all calls to `createButton()`, `createCheckbox()`, casts, and platform-specific method calls.
2. **Extract shared contracts:** create `Button` and `Checkbox` with the methods actually needed by shared clients. Verify consistent semantics across families.
3. **Have concrete products implement the interfaces:** `WindowsButton implements Button`, `MacButton implements Button`, and similarly for checkboxes.
4. **Update the factory contract:** use `UiFactory.createButton(): Button` and `createCheckbox(): Checkbox`; each concrete factory implements methods creating products of the same family.
5. **Change client dependency types:** accept `UiFactory` in the constructor; store `Button` and `Checkbox` in fields. Remove unnecessary `new` calls and `instanceof`/casts from shared logic.
6. **Move family selection to the composition root:** the application startup site or dependency injection configuration decides which concrete factory to pass in.
7. **Test with at least two families and a fake factory:** verify both shared behavior and product-family consistency. If too many clients require edits, review whether the contract is leaking platform-specific requirements.

A practical indicator during code review: **shared clients do not need to import `WindowsButton`, `MacCheckbox`, `WindowsUiFactory`, or `MacUiFactory`**. The intentional exception is the composition root, where selecting an implementation is required.

## 10. When Is Returning a Concrete Class Still Reasonable?

Not every object-creation method needs Abstract Factory. Returning a concrete type can be appropriate when:

- The API intentionally provides **a specialized product** and clients are permitted to use its specialized behavior.
- The application has only one implementation, has no need to swap product families, and abstraction provides no clear benefit.
- A concrete factory overrides a method using a **covariant return**, while shared clients still operate through `UiFactory` and the product interfaces.

The issue covered in this lesson arises when **the stated goal is to support multiple interchangeable product families**, yet the factory contract or client exposes concrete classes. In that case, the design misses the very reason for using Abstract Factory.

## 11. Self-Check Questions and Exercise

**Scenario A:** `UiFactory.createButton()` returns `WindowsButton`. Can `MacUiFactory` be implemented to return a `MacButton` that does not extend `WindowsButton`?

**Answer:** No, because `MacButton` is not a valid subtype of `WindowsButton`. The contract must be changed to `Button createButton()`, with both classes implementing `Button`.

**Scenario B:** Interface `UiFactory` returns `Button`, yet the client writes `(WindowsButton) factory.createButton()`. Has the bug been fixed?

**Answer:** Not yet. The client still depends on a concrete class and can encounter a `ClassCastException` when given a macOS factory.

**Scenario C:** `WindowsUiFactory` overrides `createButton()` to return `WindowsButton` while `UiFactory` returns `Button`. Is this definitely a bug?

**Answer:** Not necessarily. Java permits covariant return types. You need to examine **which type the client depends on** and whether the client uses Windows-specific details.

**Exercise:** Extend `UiFactory` to also create a `TextField` for entering a username. Design `TextField` around text entry and reading its content, implement `WindowsTextField` and `MacTextField`, and then add `createTextField()` to both factories. Verify that `SettingsScreen` can use `TextField` without importing any platform-specific variant. Explain why **adding a new product type** forces both concrete factories to change, whereas **adding a new product family** typically leaves shared clients unchanged.

**Takeaway:** Abstract Factory reduces implementation coupling only when **both the factory and its products are used through their appropriate contracts**. The concrete factory is responsible for choosing and instantiating concrete classes; the client only requests and operates on products through interfaces. Do not let return signatures or cast operations inadvertently bring platform details back into the client.
