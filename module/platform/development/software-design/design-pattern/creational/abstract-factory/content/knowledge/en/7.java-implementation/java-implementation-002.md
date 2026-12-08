# Declaring the `Button` and `Checkbox` Interfaces with UI-Domain Operations

## 1. Goal of this implementation step

When learning **Abstract Factory** in **Creational Design Patterns** with Java, an important step is identifying **the types of products** the application needs to create, and then describing them via interfaces. In the graphical user interface (GUI) domain, two common product types are **Button** and **Checkbox**.

A settings screen might need:

- A **Save** button for the user to trigger an action.
- an **Enable notifications** checkbox to represent and toggle an on/off option.

Across Windows, macOS, or a custom theme, drawing and interaction handling may differ. However, the screen using these components still needs the same **UI domain capabilities**: setting a label, rendering, triggering a button, and reading or changing checkbox state.

In Abstract Factory, `Button` and `Checkbox` are called **Abstract Products**. They describe what GUI components can do, without deciding what colors they have, which library draws them, or which operating system they belong to.

This lesson focuses on choosing **operations suited to the UI domain**, declaring the two product interfaces, defining their contracts, and connecting them to a factory in a runnable Java example.

## 2. Start from behavior, not concrete classes

Ask from the perspective of the **calling code** (*client*): what does the screen need to do with a product?

| Component | Client need | Illustrative method |
| --- | --- | --- |
| Button | Display text describing an action | `setLabel(String label)` |
| Button | Display the button according to the active UI variant | `render()` |
| Button | Trigger the button in the simulated demo | `click()` |
| Checkbox | Set checked or unchecked state | `setChecked(boolean checked)` |
| Checkbox | Read current state | `isChecked()` |
| Checkbox | Display state according to the UI variant | `render()` |

The key point is that **Button and Checkbox have different responsibilities**:

- A Button represents **an action**. It has a label, is rendered, and can be activated.
- A Checkbox represents **a binary choice**. It has a checked/unchecked state and must allow the client to read or set that state.

You should not force every component to share a single interface containing both `click()` and `setChecked()`. A button has no meaningful "is checked" concept in this model; a checkbox is not a "Save" command on the screen.

### 2.1. The two basic product interfaces

~~~java
interface Button {
    void setLabel(String label);
    void render();
    void click();
}

interface Checkbox {
    void setChecked(boolean checked);
    boolean isChecked();
    void render();
}
~~~

These methods express a **behavioral contract**:

- `setLabel(label)` updates the button's display label.
- `render()` displays the component based on its current data. How it is drawn is up to the concrete class.
- `click()` simulates activating the button in a console example. In a real GUI, click events are usually dispatched to the program by the toolkit's event system.
- `setChecked(checked)` sets the checkbox state; a subsequent call to `isChecked()` must reflect the set state unless another event changes it.
- `isChecked()` is a **state query** and must not mutate state on its own.

This is an **intentionally illustrative API** designed to clarify Abstract Factory. Real UI toolkits may use different method names, event listeners instead of `click()`, or not have the client call `render()` directly. What matters is that the chosen methods represent behavior **common across all variants** of the same product type.

### 2.2. Why do we need both a Button interface and a Checkbox interface?

Suppose we only used one minimal interface:

~~~java
interface Widget {
    void render();
}
~~~

The client can render the widget, but has no **type-safe** way to ask whether a checkbox is checked or to set a button's label. If you write:

~~~java
Widget widget = factory.createCheckbox();
// There is no widget.isChecked() in the Widget contract.
~~~

the client would have to cast to a concrete type or use a separate mechanism to access behavior. That undermines the goal of having the client depend only on abstractions.

A better design gives each **product type** an interface that accurately reflects its responsibilities. An underlying `Widget` base interface can be added if multiple products genuinely share common behavior, but it should not replace the `Button` and `Checkbox` contracts.

## 3. Role of the two interfaces in Abstract Factory

Abstract Factory is not just a set of GUI interfaces. The pattern also includes a **factory interface** with one creation method per product type:

~~~java
interface GUIFactory {
    Button createButton();
    Checkbox createCheckbox();
}
~~~

Here there are **two contract layers**:

1. `GUIFactory` specifies **which product types** the client can request to create.
2. `Button` and `Checkbox` specify **what the client can do** with the received products.

Each concrete factory creates two products belonging to the same **variant family**. For example:

| Product interface | Windows family | macOS family |
| --- | --- | --- |
| `Button` | `WindowsButton` | `MacButton` |
| `Checkbox` | `WindowsCheckbox` | `MacCheckbox` |
| Concrete Factory | `WindowsGUIFactory` | `MacGUIFactory` |

Relationship diagram:

~~~mermaid
flowchart TB
    Client["SettingsScreen"] --> AF["GUIFactory"]
    Client --> B["Button"]
    Client --> C["Checkbox"]
    WFactory["WindowsGUIFactory"] -. "implements" .-> AF
    MFactory["MacGUIFactory"] -. "implements" .-> AF
    WFactory --> WB["WindowsButton"]
    WFactory --> WC["WindowsCheckbox"]
    MFactory --> MB["MacButton"]
    MFactory --> MC["MacCheckbox"]
    WB -. "implements" .-> B
    MB -. "implements" .-> B
    WC -. "implements" .-> C
    MC -. "implements" .-> C
~~~

`SettingsScreen` only needs to know the interfaces. The Windows factory creates a **WindowsButton** and a **WindowsCheckbox**; the macOS factory creates the corresponding products for the macOS family.

In Java, these concrete classes can `implements Button` or `implements Checkbox`. The factory returns those interfaces, so the client does not need to know which concrete classes are instantiated.

## 4. Complete Java example

The following example does not use a real GUI library; `render()` prints to the console so we can see each family's distinct display, while `click()` simulates activating the button. The goal is to observe the **Abstract Product contracts** and **how the factory produces products from the right family**.

Save all the code in the file **`ButtonCheckboxDemo.java`**:

~~~java
// Abstract Product 1: common behavior for all buttons.
interface Button {
    void setLabel(String label);
    void render();

    // Only used to simulate a single activation in the console demo.
    void click();
}

// Abstract Product 2: common behavior for all checkboxes.
interface Checkbox {
    void setChecked(boolean checked);
    boolean isChecked();
    void render();
}

// Abstract Factory: creates two product types from the same family.
interface GUIFactory {
    Button createButton();
    Checkbox createCheckbox();
}

// ===== Windows Family =====

class WindowsButton implements Button {
    private String label = "";

    @Override
    public void setLabel(String label) {
        this.label = label;
    }

    @Override
    public void render() {
        System.out.println("[Windows] Button: " + label);
    }

    @Override
    public void click() {
        System.out.println("[Windows] Click: " + label);
    }
}

class WindowsCheckbox implements Checkbox {
    private boolean checked;

    @Override
    public void setChecked(boolean checked) {
        this.checked = checked;
    }

    @Override
    public boolean isChecked() {
        return checked;
    }

    @Override
    public void render() {
        System.out.println(
            "[Windows] Checkbox: " + (checked ? "[x]" : "[ ]")
        );
    }
}

class WindowsGUIFactory implements GUIFactory {
    @Override
    public Button createButton() {
        return new WindowsButton();
    }

    @Override
    public Checkbox createCheckbox() {
        return new WindowsCheckbox();
    }
}

// ===== macOS Family =====

class MacButton implements Button {
    private String label = "";

    @Override
    public void setLabel(String label) {
        this.label = label;
    }

    @Override
    public void render() {
        System.out.println("(macOS) Button: " + label);
    }

    @Override
    public void click() {
        System.out.println("(macOS) Click: " + label);
    }
}

class MacCheckbox implements Checkbox {
    private boolean checked;

    @Override
    public void setChecked(boolean checked) {
        this.checked = checked;
    }

    @Override
    public boolean isChecked() {
        return checked;
    }

    @Override
    public void render() {
        System.out.println(
            "(macOS) Checkbox: " + (checked ? "ON" : "OFF")
        );
    }
}

class MacGUIFactory implements GUIFactory {
    @Override
    public Button createButton() {
        return new MacButton();
    }

    @Override
    public Checkbox createCheckbox() {
        return new MacCheckbox();
    }
}

// Client does not reference WindowsButton or MacCheckbox.
class SettingsScreen {
    private final Button saveButton;
    private final Checkbox notificationCheckbox;

    SettingsScreen(GUIFactory factory) {
        saveButton = factory.createButton();
        notificationCheckbox = factory.createCheckbox();
    }

    void show() {
        saveButton.setLabel("Lưu");
        notificationCheckbox.setChecked(true);

        saveButton.render();
        notificationCheckbox.render();

        System.out.println(
            "Bật thông báo: " + notificationCheckbox.isChecked()
        );

        // Simulate a user clicking the button in the console version.
        saveButton.click();
    }
}

public class ButtonCheckboxDemo {
    public static void main(String[] args) {
        boolean mac = args.length > 0
                && "mac".equalsIgnoreCase(args[0]);

        // Composition root selects one concrete factory.
        GUIFactory factory = mac
                ? new MacGUIFactory()
                : new WindowsGUIFactory();

        SettingsScreen screen = new SettingsScreen(factory);
        screen.show();
    }
}
~~~

Compile with the standard JDK without external libraries:

~~~bash
javac -encoding UTF-8 ButtonCheckboxDemo.java
java ButtonCheckboxDemo
java ButtonCheckboxDemo mac
~~~

Output when running with the Windows factory:

~~~text
[Windows] Button: Lưu
[Windows] Checkbox: [x]
Bật thông báo: true
[Windows] Click: Lưu
~~~

Output when running with the macOS factory:

~~~text
(macOS) Button: Lưu
(macOS) Checkbox: ON
Bật thông báo: true
(macOS) Click: Lưu
~~~

**What to observe:** both runs execute the **exact same** `SettingsScreen` code. The screen does not check `if (mac)`, does not cast, and never calls `new WindowsButton()`. All differences in the demo are determined by the **concrete factory** and **product implementation classes**.

### 4.1. Tracing the execution flow

1. `main()` chooses `WindowsGUIFactory` or `MacGUIFactory` from the command-line argument.
2. `SettingsScreen` receives an object typed as `GUIFactory` via its constructor.
3. The factory creates a button and a checkbox from the same family.
4. `SettingsScreen` calls only methods defined on `Button` and `Checkbox`.
5. `render()` dispatches to either the Windows or macOS rendering depending on the actual runtime object.
6. `isChecked()` returns the checkbox state through the shared contract, even though each variant renders state differently.

Java performs **dynamic dispatch**: when an interface method is called on a `Button` variable, the method on the actual instance's class (`WindowsButton` or `MacButton`) is executed.

### 4.2. Why not declare concrete classes as the return types?

Compare:

~~~java
// Client is exposed to Windows details right in the API.
WindowsButton createButton();

// Client only knows the general product type.
Button createButton();
~~~

When `GUIFactory` returns `Button`, calling code does not depend on methods specific to `WindowsButton`. As a result, the same client keeps working when another factory returns `MacButton`.

This **does not mean the runtime creates an "interface object"**: `new WindowsButton()` still runs inside `WindowsGUIFactory`. An interface is simply the **contract type** at the boundary between consuming code and implementation code.

## 5. Designing method contracts for the UI domain

Choosing methods for an interface requires balancing two goals: **being sufficient for the client to use** and **not forcing the client to depend on platform-specific details**.

### 5.1. Choose meaningful names and avoid leaking platforms

Methods like `setLabel(String)` and `isChecked()` describe component behavior. Avoid putting methods like these into the shared interface:

~~~java
// Names like these should NOT be placed in the shared interface
// if only one platform understands these capabilities.
void applyWindowsNativeStyle();
void setMacSpecificAppearance();
~~~

They force the client to depend on concrete details. If the application truly requires a platform-specific feature, consider a separate abstraction, an adapter, or handling it inside the implementation class. Not every capability of a concrete product belongs in the shared interface.

### 5.2. Keep each interface focused on the component's responsibility

`Button` does not necessarily need `isChecked()`; `Checkbox` does not necessarily need `setLabel()` if the domain models the checkbox label as a separate object. Likewise, do not cram every API into a giant `UIComponent` interface for reuse only to have some classes throw `UnsupportedOperationException`.

Inappropriate example:

~~~java
interface EverythingWidget {
    void click();
    void setChecked(boolean checked);
    boolean isChecked();
    void setLabel(String label);
}
~~~

A regular button may not support `setChecked()`, while a checkbox may not behave like a button as expected. An overly broad interface makes guaranteed capabilities unclear to the client and easily violates the **Interface Segregation Principle**.

### 5.3. Clarifying Checkbox state

The two methods:

~~~java
void setChecked(boolean checked);
boolean isChecked();
~~~

carry a simple yet practical contract:

- `true` means the checkbox is currently checked; `false` means it is unchecked.
- `setChecked(value)` sets the state to `value`.
- `isChecked()` reads the current state.
- In the console example, calling `setChecked(true)` and then `isChecked()` returns `true`.

If the application later needs a third (*indeterminate*) state such as "partially selected," a boolean can no longer represent it adequately. At that point, deliberately redesign the contract—for example, with an enum `UNCHECKED`, `CHECKED`, `INDETERMINATE`. **Never sneak in `null` or arbitrary integers** to represent the new state.

### 5.4. Do not confuse simulated operations with real GUI mechanisms

`render()` and `click()` in the console example help visualize behavior; they are **not mandatory requirements of Abstract Factory**.

A real UI toolkit typically uses an event mechanism. A button contract might look like:

~~~java
interface Button {
    void setLabel(String label);
    void setOnClick(Runnable handler);
}
~~~

A checkbox might register a callback when the user changes the selection:

~~~java
import java.util.function.Consumer;

interface Checkbox {
    void setChecked(boolean checked);
    boolean isChecked();
    void setOnCheckedChange(Consumer<Boolean> handler);
}
~~~

This is an **API variant for discussion**, not meant to be pasted directly into the demo file above. With callback-based APIs, you must clearly define when the callback fires: only on user interaction, or also when code calls `setChecked()`? Does it fire when setting the same value again? Which thread does the callback execute on? Those decisions depend on the UI toolkit and application requirements, not on Abstract Factory.

In real Swing or JavaFX applications, the framework typically manages events and the UI thread; you should not treat the console demo as a pattern for calling `render()` directly or handling clicks outside the framework's event loop.

## 6. Choosing interfaces based on real client needs

Before adding a method to `Button` or `Checkbox`, you can ask four questions:

1. **Does the client genuinely need this capability?** For instance, the screen needs to know whether notifications are enabled, so `isChecked()` has clear value.
2. **Can all product variants provide equivalent semantics?** If both macOS and Windows can set checkbox state, `setChecked(boolean)` is suitable to abstract.
3. **Does the method name reflect the UI domain or a technical detail?** `setLabel()` describes behavior; `paintWithGDI()` exposes one platform's graphics library.
4. **Is the contract specific enough for the client to rely on?** For example, `isChecked()` must return the current state; it should not return unrelated data depending on the variant.

Regarding extensibility: adding a new **GUI family**, such as Linux, usually only requires new concrete products and a new concrete factory. However, adding a new **product type**, such as `Slider`, requires declaring a `Slider` interface, adding `createSlider()` to `GUIFactory`, and implementing the method in every concrete factory.

## 7. Common mistakes when declaring Abstract Products

| Mistake | Why it causes problems | How to fix |
| --- | --- | --- |
| Interface only has `render()` even though the client needs to read checkbox state | Client must cast or inspect classes to access functionality | Declare `Checkbox.isChecked()` and `setChecked()` on the appropriate product type |
| `GUIFactory.createButton()` returns `WindowsButton` | Factory contract is tightly coupled to one variant | Return `Button` |
| Client uses `instanceof WindowsCheckbox` | Client knows about and branches on concrete implementation classes | Express shared needs as interface methods where appropriate |
| Putting Windows/macOS-specific APIs in the shared interface | Other variants struggle to implement equivalent semantics | Keep the shared API focused on UI-domain behavior |
| Merging Button and Checkbox into one interface with all methods | Some methods are meaningless on certain widgets | Split interfaces by product type and responsibility |
| Calling `setChecked()` while `isChecked()` returns an inconsistent state | Breaks the contract clients depend on | Define state semantics clearly and implement consistently |
| Assuming calling `setChecked()` always triggers callbacks | Leads to duplicate or unexpected event handling | Specify exact event semantics for the chosen API |

**You do not need an interface for every standalone class.** An interface adds value when there is a **contract needed by clients** and different implementations must share that contract. In Abstract Factory, product types belonging to multiple families are a natural reason to define interfaces.

## 8. Check your understanding

**Question 1.** `Button` and `Checkbox` are two different product interfaces, so why does `GUIFactory` declare both `createButton()` and `createCheckbox()`?

**Answer:** Because the factory represents **one product family** composed of multiple **product types**. Each method creates one type; the same factory determines the consistent variant for the entire set.

**Question 2.** If `WindowsButton` has an extra `setWindowsAccentColor()` method, can a client holding a `Button` variable call it directly?

**Answer:** No. The client only sees methods declared on `Button`. This is an intentional constraint to reduce platform coupling; if the feature is truly needed, the API design must be reconsidered.

**Question 3.** Why does `Checkbox` need `isChecked()` instead of only `render()`?

**Answer:** The settings screen must read the selection state to use in its logic. "Reading checkbox state" belongs to the product's contract, not merely its rendering.

**Question 4.** Does switching `GUIFactory` from `WindowsGUIFactory` to `MacGUIFactory` automatically update all previously created widgets?

**Answer:** No. The factory determines products created in subsequent calls. Previously created widgets are separate instances; to change already-displayed UI, the application must recreate widgets or provide a dedicated update mechanism.

**Question 5.** If `Slider` is added, do the `Button` and `Checkbox` interfaces need to change?

**Answer:** Usually not. `Slider` is a **separate product type**; you declare a `Slider` interface along with a corresponding creation method on the factory. Existing interfaces only change if their own behavioral requirements genuinely change.

## 9. Takeaways when writing Java

In Abstract Factory, **`Button` and `Checkbox` are product contracts with distinct responsibilities**. `Button` expresses button behavior; `Checkbox` expresses the state and operations of a selection. Concrete products such as `WindowsButton` or `MacCheckbox` implement that behavior for each GUI family.

When `GUIFactory` returns `Button` and `Checkbox`, calling code can invoke **the same domain-meaningful methods** without knowing the implementing classes. This is what enables swapping an entire product family by swapping the factory, keeping the client clean and preventing screen logic from being tied to specific platforms.
