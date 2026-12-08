# Role of ConcreteProduct in Providing Behavior for Each Variant

> **Chapter:** Structure and Collaboration  
> **Module:** `SOFTWARE_DESIGN_DESIGN_PATTERN_CREATIONAL_ABSTRACT_FACTORY` — Learning Abstract Factory in Design Patterns.  
> **Objective:** Distinguish the responsibilities of *AbstractProduct*, *ConcreteProduct*, *AbstractFactory*, and *ConcreteFactory*; explain how a ConcreteProduct provides variant-specific behavior through a shared contract; observe the runtime collaboration between factory, client, and products.

## 1. From Object Creation Needs to Behavior Usage Needs

Suppose a desktop application supports Windows and macOS interfaces. The login screen needs two types of components:

- **Button:** displays the Login button and responds when activated.
- **Checkbox:** displays the Remember Login option and maintains its selected state.

Each platform has two corresponding products:

| Product Type | Windows Family | macOS Family |
| --- | --- | --- |
| Button | `WindowsButton` | `MacButton` |
| Checkbox | `WindowsCheckbox` | `MacCheckbox` |

Abstract Factory solves the creation of **a family of related objects**. However, after the objects are created, the actual work such as rendering, handling activation, and updating state must be performed by another component.

That component is **ConcreteProduct**: a class that implements a *product interface* and provides concrete behavior for one variant.

A Windows button does not merely carry the name `WindowsButton`. It is an object that implements button behavior according to the Windows design. Similarly, `MacCheckbox` is responsible for how a checkbox of the macOS family represents its state and performs the operations defined by the interface.

## 2. Position of ConcreteProduct in the Abstract Factory Structure

Abstract Factory has four main role groups:

| Role | Responsibility | Example |
| --- | --- | --- |
| **AbstractProduct** | Declares shared operations for **one product type** | `Button`, `Checkbox` |
| **ConcreteProduct** | Implements that contract with the behavior and state of **one variant** | `WindowsButton`, `MacCheckbox` |
| **AbstractFactory** | Declares how to create **multiple product types** within the same family | `GUIFactory` |
| **ConcreteFactory** | Instantiates ConcreteProducts belonging to **its exact family** | `WindowsFactory`, `MacFactory` |

**Client** (for example `LoginScreen`) uses only `GUIFactory` and the AbstractProducts. It does not need to know how many concrete Button or Checkbox classes exist.

~~~mermaid
classDiagram
    direction TB

    class GUIFactory {
        <<interface>>
        +createButton() Button
        +createCheckbox() Checkbox
    }

    class WindowsFactory
    class MacFactory

    class Button {
        <<interface>>
        +render() String
        +activate() String
    }

    class Checkbox {
        <<interface>>
        +render() String
        +setSelected(boolean) void
        +isSelected() boolean
    }

    class WindowsButton
    class MacButton
    class WindowsCheckbox
    class MacCheckbox

    GUIFactory <|.. WindowsFactory
    GUIFactory <|.. MacFactory

    Button <|.. WindowsButton
    Button <|.. MacButton

    Checkbox <|.. WindowsCheckbox
    Checkbox <|.. MacCheckbox

    WindowsFactory ..> WindowsButton : creates
    WindowsFactory ..> WindowsCheckbox : creates
    MacFactory ..> MacButton : creates
    MacFactory ..> MacCheckbox : creates
~~~

The `creates` arrows show that the factory **instantiates** the products; the interface realization arrows show that the products **provide behavior**. These two relationships should not be confused.

For example, `WindowsFactory.createButton()` returns a `WindowsButton`, but when the client calls `button.activate()`, the behavior of that method resides in `WindowsButton`. The factory does not need to directly handle the button activation.

## 3. AbstractProduct Defines the Contract; ConcreteProduct Implements the Contract

Consider two shared interfaces:

~~~java
interface Button {
    String render();
    String activate();
}

interface Checkbox {
    String render();
    void setSelected(boolean selected);
    boolean isSelected();
}
~~~

This is the **contract** the client can rely on:

- Every Button can `render()` and `activate()`.
- Every Checkbox can `render()`, receive a new state via `setSelected(...)`, and return the current state via `isSelected()`.
- The client does not need to know whether those operations are executed in a Windows or macOS class.

The interface does not yet define exactly how a Button looks or how a Checkbox displays a checkmark. That is the space of variation reserved for ConcreteProduct.

### Same Abstract Type, Different Implementation

~~~java
final class WindowsButton implements Button {
    @Override
    public String render() {
        return "[Windows] Button: Windows style";
    }

    @Override
    public String activate() {
        return "[Windows] Button was activated";
    }
}

final class MacButton implements Button {
    @Override
    public String render() {
        return "[macOS] Button: macOS style";
    }

    @Override
    public String activate() {
        return "[macOS] Button was activated";
    }
}
~~~

Both classes have **the same methods according to the interface**, yet each class provides **its own expression**.

In a real GUI, the differences might lie in colors, dimensions, focus/hover/disabled states, press animations, how platform UI APIs are accessed, or how events are wired. In the educational examples in this lesson, the methods only return simulated strings. They **do not actually draw real Windows/macOS UIs**.

Point to remember: the factory is responsible for which object is returned; **ConcreteProduct is responsible for what happens when that object's methods are called**.

## 4. ConcreteProduct Also Manages State and Interaction Rules

Not every difference is merely visual display. A product can also have its own state and control rules.

The following two Checkboxes both implement `Checkbox`:

~~~java
final class WindowsCheckbox implements Checkbox {
    private boolean selected;

    @Override
    public void setSelected(boolean selected) {
        this.selected = selected;
    }

    @Override
    public boolean isSelected() {
        return selected;
    }

    @Override
    public String render() {
        return "[Windows] Checkbox " + (selected ? "[x]" : "[ ]");
    }
}

final class MacCheckbox implements Checkbox {
    private boolean selected;

    @Override
    public void setSelected(boolean selected) {
        this.selected = selected;
    }

    @Override
    public boolean isSelected() {
        return selected;
    }

    @Override
    public String render() {
        return "[macOS] Checkbox " + (selected ? "(on)" : "(off)");
    }
}
~~~

When the client executes:

~~~java
Checkbox rememberMe = /* a checkbox from the chosen family */;
rememberMe.setSelected(true);
System.out.println(rememberMe.render());
~~~

the render result depends on **the actual ConcreteProduct class**:

| Actual Object | Illustrative Output When Selected |
| --- | --- |
| `WindowsCheckbox` | `[Windows] Checkbox [x]` |
| `MacCheckbox` | `[macOS] Checkbox (on)` |

However, **the meaning of the state** must remain consistent: calling `setSelected(true)` causes `isSelected()` to return `true` on both families. Variations in appearance or interaction mechanism must not break the shared contract.

This relates to the **Liskov Substitution Principle**: the client must be able to use a ConcreteProduct through AbstractProduct while all declared shared expectations remain preserved. If a macOS Checkbox returned `false` after `setSelected(true)` without any contract rule allowing it, it would not be a valid implementation merely because it wears macOS styling.

### Separating UI State from Login Business Logic

A Checkbox knows whether it is checked; a Button knows how to respond to an activation action. However, **remembering a login session**, **verifying a password**, or **calling a login API** is the responsibility of the business layer or screen controller, not necessarily ConcreteProduct.

In a real UI, a Button typically emits an event so controller code calls the login service. That organization allows swapping a Windows UI for macOS without rewriting the authentication workflow.

## 5. Factory Creates Products; Client Invokes Behavior; ConcreteProduct Executes

Let us trace a flow from when the application selects Windows to when the screen interacts with both products:

~~~mermaid
sequenceDiagram
    participant App as Entry Point
    participant Factory as WindowsFactory
    participant Screen as LoginScreen
    participant Button as WindowsButton
    participant Checkbox as WindowsCheckbox

    App->>Factory: create or select WindowsFactory
    App->>Screen: pass GUIFactory
    Screen->>Factory: createButton()
    Factory-->>Screen: Button (WindowsButton)
    Screen->>Factory: createCheckbox()
    Factory-->>Screen: Checkbox (WindowsCheckbox)
    Screen->>Button: render()
    Button-->>Screen: Windows display string
    Screen->>Checkbox: setSelected(true)
    Screen->>Checkbox: render()
    Checkbox-->>Screen: Windows state string
    Screen->>Button: activate()
    Button-->>Screen: Windows activation result
~~~

The flow has three points with different responsibilities:

1. **Family selection:** the entry point decides whether to use `WindowsFactory` or `MacFactory`.
2. **Product instantiation:** the concrete factory returns ConcreteProducts belonging to the same family.
3. **Behavior execution:** the client calls through interfaces; Java dispatches to the implementation of the concrete object currently referenced.

The call:

~~~java
Button button = factory.createButton();
System.out.println(button.render());
~~~

does not require the client to check the type with `instanceof`. Even though the variable `button` has static type `Button`, calling `render()` runs the implementation of `WindowsButton` or `MacButton` held in the variable. This is **polymorphism** at runtime.

## 6. Self-Contained Java Example: Two Families, Same Shared Behavior

Below is an example that can be compiled with the standard JDK. The code is placed in a single file for ease of learning; types are declared as nested classes to clearly illustrate the structure.

Save as `ConcreteProductDemo.java`:

~~~java
public class ConcreteProductDemo {

    // AbstractProduct: shared contract for each product type.
    interface Button {
        String render();
        String activate();
    }

    interface Checkbox {
        String render();
        void setSelected(boolean selected);
        boolean isSelected();
    }

    // ConcreteProducts belonging to the Windows family.
    static final class WindowsButton implements Button {
        @Override
        public String render() {
            return "[Windows] Button: Windows style";
        }

        @Override
        public String activate() {
            return "[Windows] Button was activated";
        }
    }

    static final class WindowsCheckbox implements Checkbox {
        private boolean selected;

        @Override
        public String render() {
            return "[Windows] Checkbox "
                    + (selected ? "[x]" : "[ ]");
        }

        @Override
        public void setSelected(boolean selected) {
            this.selected = selected;
        }

        @Override
        public boolean isSelected() {
            return selected;
        }
    }

    // ConcreteProducts belonging to the macOS family.
    static final class MacButton implements Button {
        @Override
        public String render() {
            return "[macOS] Button: macOS style";
        }

        @Override
        public String activate() {
            return "[macOS] Button was activated";
        }
    }

    static final class MacCheckbox implements Checkbox {
        private boolean selected;

        @Override
        public String render() {
            return "[macOS] Checkbox "
                    + (selected ? "(on)" : "(off)");
        }

        @Override
        public void setSelected(boolean selected) {
            this.selected = selected;
        }

        @Override
        public boolean isSelected() {
            return selected;
        }
    }

    // AbstractFactory: list of product types that can be created.
    interface GUIFactory {
        Button createButton();
        Checkbox createCheckbox();
    }

    // ConcreteFactory: selects the right ConcreteProducts in each family.
    static final class WindowsFactory implements GUIFactory {
        @Override
        public Button createButton() {
            return new WindowsButton();
        }

        @Override
        public Checkbox createCheckbox() {
            return new WindowsCheckbox();
        }
    }

    static final class MacFactory implements GUIFactory {
        @Override
        public Button createButton() {
            return new MacButton();
        }

        @Override
        public Checkbox createCheckbox() {
            return new MacCheckbox();
        }
    }

    // Client: knows only GUIFactory, Button, Checkbox.
    static final class LoginScreen {
        private final Button loginButton;
        private final Checkbox rememberMe;

        LoginScreen(GUIFactory factory) {
            this.loginButton = factory.createButton();
            this.rememberMe = factory.createCheckbox();
        }

        void simulateInteraction() {
            System.out.println(loginButton.render());
            System.out.println(rememberMe.render());

            rememberMe.setSelected(true);

            System.out.println(rememberMe.render());
            System.out.println(loginButton.activate());
            System.out.println("rememberMe=" + rememberMe.isSelected());
        }
    }

    public static void main(String[] args) {
        System.out.println("=== Windows ===");
        new LoginScreen(new WindowsFactory()).simulateInteraction();

        System.out.println("=== macOS ===");
        new LoginScreen(new MacFactory()).simulateInteraction();
    }
}
~~~

Run:

~~~bash
javac ConcreteProductDemo.java
java ConcreteProductDemo
~~~

Expected output:

~~~text
=== Windows ===
[Windows] Button: Windows style
[Windows] Checkbox [ ]
[Windows] Checkbox [x]
[Windows] Button was activated
rememberMe=true
=== macOS ===
[macOS] Button: macOS style
[macOS] Checkbox (off)
[macOS] Checkbox (on)
[macOS] Button was activated
rememberMe=true
~~~

Observe three points:

- **Different factories** create objects belonging to two different families; `LoginScreen` does not have to be modified.
- **Different ConcreteProducts** provide different display strings and activation results.
- **Shared behavior** is preserved: after `setSelected(true)`, both Checkboxes have `isSelected() == true`.

The example uses strings to simulate UI and feedback. In real GUI code, a ConcreteProduct might wrap a *native widget*, call a graphics library, or integrate with the platform's event mechanism.

## 7. Responsibility Boundaries: What Belongs to ConcreteProduct Behavior?

Not every screen-dependent behavior should be placed inside ConcreteProduct. Define boundaries according to **the product contract**.

| Behavior or Decision | Usually Responsible Component | Why |
| --- | --- | --- |
| Choosing Windows or macOS at startup | Composition root / application configuration | Decides the shared variant |
| Creating corresponding Button and Checkbox | ConcreteFactory | Keeps products in the same family |
| Rendering Button style by platform | ConcreteProduct Button | Specific behavior of each Button version |
| Maintaining selected state of Checkbox | ConcreteProduct Checkbox | State per the Checkbox contract |
| Integrating click events with platform widgets | ConcreteProduct / UI adapter | Differs by UI technology |
| Validating username and password | Business service / controller | Independent of UI variant |
| Deciding post-login navigation | Controller / application | Screen business flow |

**Key point:** ConcreteProduct **is not a class that holds every piece of logic occurring on the screen**. It holds behavior and state matching the **product role** declared by the interface, along with the implementation specific to that platform.

### Variants Can Differ in Both Appearance and Mechanism

For example, `WindowsButton` might be implemented using a Windows widget API, while `MacButton` uses a macOS widget. Underneath, the classes might register callbacks or handle focus differently. However, when the client only needs to "activate the button" or "attach a handler", both classes must provide that capability through **the same abstract contract**.

Differences in implementation **do not mean** interfaces are allowed to change meaning depending on the platform. If one family's Button requires the client to call an extra proprietary method to work properly, the client may be forced to downcast and lose the benefit of polymorphism.

## 8. Family Compatibility: Factory Supports It, Products Fulfill It

An important property of Abstract Factory is that a group of products is **designed to be used together**:

~~~text
Windows family: WindowsFactory
                     |---> WindowsButton
                     +---> WindowsCheckbox

macOS family:   MacFactory
                     |---> MacButton
                     +---> MacCheckbox
~~~

The factory does not necessarily have a function to inspect every attribute of the products. **The creation methods of each ConcreteFactory themselves** need to return the right ConcreteProducts. If written incorrectly:

~~~java
// Wrong example: the WindowsFactory class supplies a macOS Checkbox.
@Override
public Checkbox createCheckbox() {
    return new MacCheckbox();
}
~~~

the code still compiles because `MacCheckbox` implements `Checkbox`. However, a screen using `WindowsFactory` will have a Windows Button and a macOS Checkbox: **valid in Java types, wrong by the same-family rule**.

Therefore, two types of checks must be distinguished:

1. **Product contract checks:** `WindowsCheckbox` and `MacCheckbox` both behave as `Checkbox` specifies.
2. **Family consistency checks:** `WindowsFactory` only creates Windows products; `MacFactory` only creates macOS products.

These two requirements complement each other. A ConcreteProduct with proper behavior can still be created by a factory of the wrong family; conversely, a factory returning the right class types does not prove that the methods inside those classes work correctly.

## 9. Testing ConcreteProduct and ConcreteFactory

The two levels should be tested separately.

### 9.1. Testing the Shared Contract of Each ConcreteProduct

For example, every Checkbox must accept and return the set state properly:

~~~java
static void verifyCheckboxContract(Checkbox checkbox) {
    checkbox.setSelected(true);
    if (!checkbox.isSelected()) {
        throw new AssertionError("Checkbox did not select");
    }

    checkbox.setSelected(false);
    if (checkbox.isSelected()) {
        throw new AssertionError("Checkbox did not deselect");
    }
}
~~~

In `ConcreteProductDemo`, this method can be called with:

~~~java
verifyCheckboxContract(new WindowsCheckbox());
verifyCheckboxContract(new MacCheckbox());
~~~

Because both arguments are received as type `Checkbox`, the same check works for every variant. When Linux is added, a similar check can be applied to `LinuxCheckbox` without rewriting the general state rules.

For Button, you can verify that `render()` or `activate()` returns results conforming to the contract, while separately testing intentional differences of each platform.

### 9.2. Testing That the Factory Does Not Mix Families

At the factory test level, concrete types can be checked:

~~~java
GUIFactory windows = new WindowsFactory();
GUIFactory mac = new MacFactory();

if (!(windows.createButton() instanceof WindowsButton)
        || !(windows.createCheckbox() instanceof WindowsCheckbox)) {
    throw new AssertionError("WindowsFactory mixes product families");
}

if (!(mac.createButton() instanceof MacButton)
        || !(mac.createCheckbox() instanceof MacCheckbox)) {
    throw new AssertionError("MacFactory mixes product families");
}
~~~

Using `instanceof` in **concrete factory tests** aims to verify wiring, since here we intentionally know the concrete classes. **Client business code** does not need and should not repeat such checks to decide every render or activation.

In a real application, product tests may also cover focus, keyboard navigation, accessibility, disabled-state feedback, error handling, and native UI rules. Those checks belong to the widget's contract and specific behavioral requirements, distinct from verifying the product creation path.

## 10. Common Mistakes When Designing ConcreteProduct

### Mistake 1 — Making the Factory Handle Every Product Operation

~~~java
// Example design coupling the client to the factory after creation:
factory.drawButton(button);
factory.handleCheckboxState(checkbox);
~~~

If every operation goes back to the factory, the factory risks becoming a giant class containing product logic. Typically, the factory should only **create** objects, while the objects' own methods should handle the corresponding behavior:

~~~java
Button button = factory.createButton();
button.render();
button.activate();
~~~

This is a common separation of responsibilities, not an absolute ban on factories having additional initialization or configuration policies. Consider the factory's purpose in the specific design.

### Mistake 2 — ConcreteProduct Violates Interface Semantics

A `MacCheckbox.setSelected(true)` that does not update state while `WindowsCheckbox` updates properly will force the client to write special-case exceptions. Instead of branching by concrete class, preserve the **shared contract** and place implementation details inside each class.

### Mistake 3 — Client Checks Concrete Types to Call Specific Methods

~~~java
// Client code starts knowing concrete classes:
if (button instanceof WindowsButton) {
    // Windows-specific handling
} else if (button instanceof MacButton) {
    // macOS-specific handling
}
~~~

If the client frequently needs this operation, consider whether the `Button` interface is missing a shared capability or whether platform responsibility is in the wrong place. You can sensibly extend the contract or extract a specialized interface, but do not arbitrarily add single-variant methods to the shared contract.

### Mistake 4 — Mixing Product Behavior with Business Logic

Do not attach account authentication directly to `WindowsButton` and `MacButton` just because the login screen has a button. Those two classes should handle UI or generic events; the controller or login service handles business logic.

### Mistake 5 — Allowing Products of the Same Type to Share Unintended State

If each `createCheckbox()` call creates an independent Checkbox, two different checkboxes should not accidentally share a `static selected` variable. When state sharing is genuinely desired, the design must clearly specify the state source and lifecycle. The fact that some implementations share native resources does not automatically mean the selection state of every object is shared.

## 11. When Extending Variants or Product Types

### Adding the Linux Family

We can create:

- `LinuxButton implements Button` with behavior matching Linux requirements.
- `LinuxCheckbox implements Checkbox` with Linux state and rendering.
- `LinuxFactory implements GUIFactory` returning these two ConcreteProducts.

**The client can remain unchanged**, provided it uses the factory through `GUIFactory` and Linux fully implements the contracts. This is one of the benefits of Abstract Factory when extending by **product family**.

### Adding a Product Type Such as TextField

When the screen needs a text input box, the design typically has to:

1. Create a new AbstractProduct `TextField`.
2. Create `WindowsTextField` and `MacTextField`, each implementing the shared behavior for its family.
3. Add `createTextField()` to `GUIFactory`.
4. Update **every ConcreteFactory** to create the right TextField for its family.

This is a change by **product type**, so the factory contract must be extended and all existing factories are affected. The difference between adding a family and adding a type should be weighed when deciding how strongly to group products into a single abstract factory.

## 12. Exercises: Identifying the Right ConcreteProduct

**Scenario A — Different behavior, same contract.** Two Buttons differ in press animation and accessibility announcements, yet both emit the same activation event. Identify which parts belong to ConcreteProduct and which belong to the screen controller.

**Scenario B — Broken contract.** `LinuxCheckbox.setSelected(true)` only highlights the UI color while `isSelected()` still returns `false`. Explain why this class does not satisfy the `Checkbox` contract.

**Scenario C — Factory returns the wrong family.** `MacFactory.createButton()` returns `MacButton`, while `createCheckbox()` returns `WindowsCheckbox`. Does the code compile? How do type correctness and family correctness differ?

**Scenario D — Extending products.** Add `TextField`. List which ConcreteProducts must be added for Windows and macOS, and identify which methods of `GUIFactory` and the ConcreteFactories need to change.

### Review Questions

1. What does `AbstractProduct` define, and what is `ConcreteProduct` responsible for?
2. Why does a factory returning a `Button` not mean the factory must also execute `render()`?
3. What does Java use to choose the implementation of `button.render()` when `button` has declared type `Button`?
4. Why can two ConcreteProducts differ in appearance yet must keep the same contract semantics?
5. In what case can `instanceof` be reasonable in tests yet be a bad smell in client code?
6. When a ConcreteProduct contains too much business logic, which parts should be moved out?

**Key Takeaway:** **ConcreteFactory decides which concrete product is created; ConcreteProduct provides the behavior and state of that product; AbstractProduct lets the client use shared behaviors without depending on each variant's class.** These three roles collaborate so the application can swap an entire UI family while keeping client code stable and usage semantics consistent.
