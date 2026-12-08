# Designing Separate Interfaces for Each Product Type Based on Required User Behavior

In **Abstract Factory**, an application typically needs multiple **product types** working together, such as a `Button` and a `Checkbox` from the same UI suite. Each product type has its own behavior, while each **product family** provides the corresponding implementations (for example, Windows and macOS).

This lesson belongs to the **Interface Design** chapter of the **Learning Abstract Factory in Design Patterns** topic. The focus is on identifying what users of the system need to do with each product type, then turning those needs into clear contracts so business code does not depend on concrete classes.

## 1. Distinguishing Product Types, Product Families, and Behavior

Suppose a settings application has two components:

- A **Save** button: needs to be displayed, accept an action when clicked, and trigger a click event.
- A **Receive notifications** checkbox: needs to be displayed, allow toggling the checked/unchecked state, and expose its current state.

The application runs on Windows or macOS; each operating system renders the two components differently, yet still must fulfill the same operations used by the settings screen.

| Concept | Example | Role |
| --- | --- | --- |
| Product type | `Button`, `Checkbox` | Defines the **behavior** that product-consuming code is allowed to invoke. |
| Product family | Windows, macOS | Groups concrete products designed to work consistently together. |
| Concrete product | `WindowsButton`, `MacCheckbox` | Implements the contract of a product type for a specific family. |
| Abstract Factory | `WidgetFactory` | Declares how to create **each product type** with interface return types. |
| Concrete Factory | `WindowsWidgetFactory`, `MacWidgetFactory` | Creates concrete products belonging to the same family. |
| Client | `SettingsScreen` | Uses `Button` and `Checkbox` through their contracts, without needing to know the platform. |

**Key point:** create one interface for `Button` and one interface for `Checkbox`—do **not** create a `WindowsProduct` containing every operation of all components, and do not create a `WindowsButton` interface just because another operating system is added.

## 2. Start from Required Behavior, Not from Implementation Classes

When designing a product type, analyze the **usage flow** first:

1. **Who uses the product?** End users interact with the UI; `SettingsScreen` is the client calling the product's methods.
2. **What does the client need to do?** Display a button, attach an event handler, receive clicks; or display a checkbox, change, and read its checked state.
3. **Which behaviors make sense for all variants?** Both a Windows button and a macOS button can be displayed and clicked. How they are drawn, sounds, or animations are per-platform details.
4. **Which behaviors belong to only one product type?** Reading the checked state belongs to `Checkbox`; `Button` should not be forced to implement it.
5. **What are the return values and side effects?** `isChecked()` returns the state; `toggle()` flips the state; `click()` triggers the registered callback.

The mapping from requirements to contracts can be laid out as follows:

| Screen requirement | Responsible interface | Proposed method | Shared guarantee |
| --- | --- | --- | --- |
| Display the Save button | `Button` | `render()` | Every variant can display the button. |
| Handle the Save action | `Button` | `setOnClick(Runnable)` and `click()` | When a click event occurs, execute the registered action. |
| Display the notification option | `Checkbox` | `render()` | Every variant represents its checked state. |
| Change the option | `Checkbox` | `toggle()` | Each call flips the state exactly once. |
| Save the option state | `Checkbox` | `isChecked()` | Returns the current state without modifying it. |

In a real UI framework, click events are dispatched by the UI system to the handler. The `click()` method in the example below simulates that event to illustrate the contract and let the example run in plain Java; it is not a rule that every framework must have a `click()` method.

## 3. Declaring Contracts by Product Type

The two product interfaces contain only the behaviors truly common to every variant of **that specific product type**:

```java
interface Button {
    void render();
    void setOnClick(Runnable action);
    void click();
}

interface Checkbox {
    void render();
    void toggle();
    boolean isChecked();
}
```

This choice has three important consequences:

- **Separation of responsibilities:** `Button` does not need `isChecked()`; `Checkbox` does not need `setOnClick(...)` if the screen does not yet use its change event. If tracking checkbox changes is needed later, adding `setOnChange(...)` with a clear convention can be considered.
- **Same semantics across variants:** `WindowsCheckbox.toggle()` and `MacCheckbox.toggle()` must both flip the state. Visual differences must not alter the meaning of the behavior.
- **Hiding platform details:** interfaces do not contain `drawWindowsBorder()`, `useMacAnimation()`, or types understood by only one operating system.

Once the product types exist, the Abstract Factory defines how to create a compatible suite:

```java
interface WidgetFactory {
    Button createButton();
    Checkbox createCheckbox();
}
```

The return types are product interfaces, so the client does not need to cast to `WindowsButton` or `MacCheckbox`. The factory is responsible only for **instantiating products**; product behavior still lives in `Button` and `Checkbox`.

## 4. Relationship Diagram

```mermaid
classDiagram
    direction LR
    class Button {
        <<interface>>
        +render() void
        +setOnClick(Runnable) void
        +click() void
    }
    class Checkbox {
        <<interface>>
        +render() void
        +toggle() void
        +isChecked() boolean
    }
    class WidgetFactory {
        <<interface>>
        +createButton() Button
        +createCheckbox() Checkbox
    }
    class WindowsWidgetFactory
    class MacWidgetFactory
    class WindowsButton
    class WindowsCheckbox
    class MacButton
    class MacCheckbox
    class SettingsScreen

    WindowsButton ..|> Button
    MacButton ..|> Button
    WindowsCheckbox ..|> Checkbox
    MacCheckbox ..|> Checkbox
    WindowsWidgetFactory ..|> WidgetFactory
    MacWidgetFactory ..|> WidgetFactory
    WindowsWidgetFactory ..> WindowsButton : creates
    WindowsWidgetFactory ..> WindowsCheckbox : creates
    MacWidgetFactory ..> MacButton : creates
    MacWidgetFactory ..> MacCheckbox : creates
    SettingsScreen ..> WidgetFactory : receives
    SettingsScreen ..> Button : uses
    SettingsScreen ..> Checkbox : uses
```

Viewed horizontally, `Button` and `Checkbox` separate **behavior**. Viewed by the Windows/macOS families, each concrete factory selects a **consistent implementation suite**. These two axes of separation form the foundation of Abstract Factory.

## 5. Complete Java Example

This example builds a settings UI that runs on two platforms. To keep the example independent of any GUI library, `render()` prints information to the console; in a real application, concrete classes connect to the platform's API.

Save all of the following code as `Demo.java`:

```java
// 1. Contracts per product type
interface Button {
    void render();
    void setOnClick(Runnable action);
    void click();
}

interface Checkbox {
    void render();
    void toggle();
    boolean isChecked();
}

// 2. Contract for creating a product family
interface WidgetFactory {
    Button createButton();
    Checkbox createCheckbox();
}

// 3. Products of the Windows family
final class WindowsButton implements Button {
    private Runnable action = () -> {};

    @Override
    public void render() {
        System.out.println("[Windows] Button: Luu");
    }

    @Override
    public void setOnClick(Runnable action) {
        this.action = java.util.Objects.requireNonNull(action);
    }

    @Override
    public void click() {
        System.out.println("[Windows] Nhan nut Luu");
        action.run();
    }
}

final class WindowsCheckbox implements Checkbox {
    private boolean checked;

    @Override
    public void render() {
        System.out.println("[Windows] Checkbox thong bao = " + checked);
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

// 4. Products of the macOS family
final class MacButton implements Button {
    private Runnable action = () -> {};

    @Override
    public void render() {
        System.out.println("[macOS] Button: Luu");
    }

    @Override
    public void setOnClick(Runnable action) {
        this.action = java.util.Objects.requireNonNull(action);
    }

    @Override
    public void click() {
        System.out.println("[macOS] Nhan nut Luu");
        action.run();
    }
}

final class MacCheckbox implements Checkbox {
    private boolean checked;

    @Override
    public void render() {
        System.out.println("[macOS] Checkbox thong bao = " + checked);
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

// 5. Each factory returns products belonging to the same family
final class WindowsWidgetFactory implements WidgetFactory {
    @Override
    public Button createButton() {
        return new WindowsButton();
    }

    @Override
    public Checkbox createCheckbox() {
        return new WindowsCheckbox();
    }
}

final class MacWidgetFactory implements WidgetFactory {
    @Override
    public Button createButton() {
        return new MacButton();
    }

    @Override
    public Checkbox createCheckbox() {
        return new MacCheckbox();
    }
}

// 6. Client works only with interfaces
final class SettingsScreen {
    private final Button saveButton;
    private final Checkbox notificationCheckbox;

    SettingsScreen(WidgetFactory factory) {
        saveButton = factory.createButton();
        notificationCheckbox = factory.createCheckbox();

        saveButton.setOnClick(() -> System.out.println(
            "Da luu: nhan thong bao = " + notificationCheckbox.isChecked()
        ));
    }

    void render() {
        notificationCheckbox.render();
        saveButton.render();
    }

    void simulateUserFlow() {
        notificationCheckbox.toggle(); // User enables notifications
        saveButton.click();             // User clicks Save
    }
}

// 7. Composition root selects the product family once
public class Demo {
    public static void main(String[] args) {
        WidgetFactory factory =
            args.length > 0 && args[0].equalsIgnoreCase("mac")
                ? new MacWidgetFactory()
                : new WindowsWidgetFactory();

        SettingsScreen screen = new SettingsScreen(factory);
        screen.render();
        screen.simulateUserFlow();
    }
}
```

Run from the directory containing `Demo.java`:

```bash
javac Demo.java
java Demo windows
java Demo mac
```

When running `java Demo mac`, the sample output is:

```text
[macOS] Checkbox thong bao = false
[macOS] Button: Luu
[macOS] Nhan nut Luu
Da luu: nhan thong bao = true
```

Running the Windows variant produces corresponding output with the `[Windows]` prefix, while the saved settings line preserves the exact same meaning. `SettingsScreen` contains no `if (platform == "mac")`, does not instantiate `new MacButton()`, and does not call any macOS-specific API.

Having the application choose the concrete factory in `main` is called the **composition root**: the place where concrete implementations are decided and dependencies are passed to the rest of the system. Switching product families only requires swapping the factory supplied to the screen.

## 6. Criteria for a Good Product Interface

### 6.1. Names and Methods Describe Domain Meaning

Prefer behaviors such as `click()`, `toggle()`, `isChecked()`, `show()`, and `close()` depending on each product type. Names like `doAction(int mode)` force the client to know option codes, making code harder to read and test.

**The contract must clearly specify behavioral semantics:** `isChecked()` only reads; `toggle()` flips the state; `setOnClick(...)` replaces the callback; `click()` invokes the current callback. Concrete products must obey the same rules even when their visual presentation differs.

### 6.2. Do Not Force Products to Implement Meaningless Behaviors

The following design lumps every product type into one interface:

```java
interface Widget {
    void click();
    void toggle();
    String getText();
}
```

A `Button` might not have a selection state to `toggle()`; a `Checkbox` does not necessarily support `getText()`. If classes implement these by throwing `UnsupportedOperationException`, clients can easily fail even though they coded against an interface.

The fix is to **split interfaces by the capabilities the client actually uses**, such as `Button`, `Checkbox`, and `TextField`; avoid merging them merely because they are all UI components. This is how the *Interface Segregation Principle* is applied.

### 6.3. Do Not Leak One Family's Details into the Shared Contract

For example, giving `Button` a `setWindowsAccentColor(...)` forces macOS buttons to fake a Windows API. Put platform-specific settings in an adapter, factory configuration, or appropriate implementation class. If the client truly needs a cross-platform capability such as `setThemeColor(Color)`, define a platform-neutral `Color` type and semantics, then require all variants to support it consistently.

### 6.4. Respect Substitutability

If replacing `WindowsCheckbox` with `MacCheckbox` suddenly causes `toggle()` to clear the state or `isChecked()` to have side effects, the interface is no longer trustworthy. In Abstract Factory, **behavioral substitutability** is the condition for swapping an entire product family safely; this is also the spirit of the *Liskov Substitution Principle*.

### 6.5. Keep Family Consistency in the Factory

`WindowsWidgetFactory` must create `WindowsButton` together with `WindowsCheckbox`; `MacWidgetFactory` must do the same. Do not let the client call `createButton("windows")` and then `createCheckbox("mac")`, because then the client coordinates variants itself and the factory loses its responsibility for maintaining a consistent family.

## 7. Extending the System: How Adding a Family Differs from Adding a Product Type

**Adding a product family** (for example, Linux) typically involves:

1. Implementing `LinuxButton implements Button`.
2. Implementing `LinuxCheckbox implements Checkbox`.
3. Writing `LinuxWidgetFactory implements WidgetFactory`.
4. Updating the factory selection point so Linux can be chosen.

Product contracts and the settings screen do not need to change **if behavioral requirements remain the same**. This is the strength of Abstract Factory when there are many variants of a stable product suite.

**Adding a product type** (for example, `TextField`) typically involves:

1. Analyzing the user flow: entering, editing, and reading text; then declaring `TextField` with the corresponding behaviors.
2. Adding `TextField createTextField()` to `WidgetFactory`.
3. Adding `WindowsTextField`, `MacTextField`, and the creation method in **every** concrete factory.
4. Updating only the clients that actually need text input.

Having to modify every factory when adding a product type is an **intentional trade-off** of Abstract Factory: the pattern favors adding *new families* over frequently adding *new product types*. If the set of product types changes constantly, reconsider factory boundaries or object organization.

## 8. Common Design Mistakes

| Practice | Problem | Improvement |
| --- | --- | --- |
| A single `Widget` containing `click()`, `toggle()`, `typeText()` | Many products are forced to implement meaningless methods. | Create contracts by product type and interaction needs. |
| `WidgetFactory.create(String type)` returning `Object` | Client must pass strings, cast, and handle type errors itself. | Declare strongly typed methods: `createButton()`, `createCheckbox()`. |
| `Button` containing `setWindowsBorder(...)` | Exposes platform details in the shared contract. | Keep platform details inside concrete products. |
| Screen calling `new WindowsButton()` directly | Client is locked to one implementation, hard to swap families. | Inject `WidgetFactory`; work through `Button` and `Checkbox`. |
| Factory creating a Windows button and a macOS checkbox | Product suite may lack visual or behavioral consistency. | Concrete factory selects products from the same family. |
| `toggle()` on one platform not flipping state | Violates the behavioral contract; swapping factories breaks logic. | Verify shared rules across all implementations. |

## 9. Self-Checking the Design Through Scenarios

Before accepting an interface design, ask yourself:

- **Substitutability test:** use `SettingsScreen` with both `WindowsWidgetFactory` and `MacWidgetFactory`. Does the `toggle() → isChecked() → click()` flow have the exact same meaning?
- **Method-removal test:** if a method is removed from the interface, which client is actually affected? If no client needs it, the method may be redundant.
- **Add-variant test:** must `SettingsScreen` be modified to support Linux? If so, check where platform details leaked into the client.
- **Add-product-type test:** does a type like `TextField` have its own contract matching input behavior? Do factories provide all variants?
- **Contract-failure test:** if no callback is assigned, what happens when the button is clicked? For example, choose a safe no-op default; if the system requires a callback to be assigned, specify and validate it explicitly.

### Practice Exercise

Extend the settings screen with a `Dialog` product to confirm before saving. Start from the required behaviors: `show()`, `confirm()`, and `cancel()` (you can design callbacks or return values suitable for the application flow). Next, create `WindowsDialog` and `MacDialog`, add `createDialog()` to the factory, and update the screen to use only the `Dialog` interface. Finally, verify that both families enforce the same rule: save only when the user confirms.

**Key takeaway:** in Abstract Factory, the interface of **each product type** is the behavioral contract the client needs; concrete products decide how to fulfill it per family; and the abstract factory ensures the client receives products from a compatible family. When these boundaries are clear, the system can easily switch platforms while keeping business flows stable.
