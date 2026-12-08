# The Significance of Creating Objects Through Interfaces Instead of Depending on Concrete Classes

## 1. Why Is This a Key Idea of Abstract Factory?

In an application with multiple ways of displaying the UI, a screen class needs a button and a dialog. Direct creation code could be written as:

~~~java
Button button = new DesktopButton();
Dialog dialog = new DesktopDialog();
~~~

Suppose later the product must run on mobile devices. If every screen calls `new DesktopButton()` and `new DesktopDialog()` itself, those screens have to be modified to choose the classes corresponding to the new environment. As more components are added, the number of places needing modification and the risk of mixing incompatible variants increase.

**Core idea of Abstract Factory:** consuming code requests products **through a factory interface**, receives the results **as product interfaces**, and the concrete factory is responsible for choosing and instantiating the implementation classes.

~~~java
Button button = factory.createButton();
Dialog dialog = factory.createDialog();
~~~

The screen class does not need to know `DesktopButton`, `MobileButton`, or their constructors. It only needs to know that it can call `createButton()`, `createDialog()`, and work with the results via the `Button` and `Dialog` contracts.

In this lesson on **Abstract Factory** in the **Creational Design Patterns** group, this is the mechanism that allows the same consuming code to work with **multiple families of related products** (for example, a Desktop UI suite and a Mobile UI suite) without being tightly coupled to individual concrete classes.

## 2. Distinguishing Interface, Implementation Class, and Runtime Object

Several terms need to be kept distinct:

| Concept | Meaning | Example |
| --- | --- | --- |
| **Product interface** (*Abstract Product*) | A commitment about the operations the client is allowed to use | `Button` has `draw()`; `Dialog` has `open()` |
| **Product implementation class** (*Concrete Product*) | Implements the behavior of a variant | `DesktopButton`, `MobileDialog` |
| **Factory interface** (*Abstract Factory*) | A contract on the product types that can be created | `WidgetFactory` with `createButton()`, `createDialog()` |
| **Factory implementation class** (*Concrete Factory*) | Creates concrete product classes belonging to the same family | `DesktopWidgetFactory`, `MobileWidgetFactory` |
| **Runtime object** | The actual instance obtained from the factory; always has a concrete implementation class | A `MobileButton` instance held in a variable of type `Button` |

Example:

~~~java
interface Button {
    void draw();
}

class MobileButton implements Button {
    @Override
    public void draw() {
        System.out.println("Drawing button for mobile");
    }
}

Button button = new MobileButton();
button.draw();
~~~

The variable `button` has **declared type** `Button`, while the created object has **runtime type** `MobileButton`. When `draw()` is called, Java executes the method corresponding to the actual object (*polymorphism*).

**Interfaces do not directly instantiate objects.** For instance, you cannot write `new Button()` to create an instance of an interface in the usual way. Somewhere in the program there must still be code creating concrete objects (such as `new MobileButton()`). Abstract Factory **moves that responsibility into the concrete factory**, so most consuming code does not need to know those constructors.

### 2.1. Two Abstraction Layers Participate Together

Abstract Factory usually uses **two layers of interfaces**, each answering a separate question:

1. **Factory interface:** *How do I request a set of products?* For example, `WidgetFactory.createButton()`.
2. **Product interface:** *After receiving a product, what am I allowed to do with it?* For example, `Button.draw()`.

Having only the product interface is not enough to hide instantiation if the client still writes `new DesktopButton()`. Conversely, having only the factory interface also fails to free the client from concrete classes if the factory method returns `DesktopButton` directly and the client depends on APIs specific to that class.

## 3. Comparing Two Dependency Designs

### 3.1. Client Directly Depends on Implementation Classes

~~~java
class CheckoutPage {
    void render() {
        DesktopButton button = new DesktopButton();
        DesktopDialog dialog = new DesktopDialog();

        button.draw();
        dialog.open();
    }
}
~~~

*The snippet above illustrates a directly coupled design; assume `DesktopButton` and `DesktopDialog` are already defined.*

`CheckoutPage` decides both **which classes to create** and **how to use the products**. It must be modified whenever class selection changes, making it hard to reuse unchanged on another platform. If a concrete class requires extra constructor parameters, that constructor can also pull changes into many screens.

### 3.2. Client Depends on Contracts

~~~java
class CheckoutPage {
    private final WidgetFactory factory;

    CheckoutPage(WidgetFactory factory) {
        this.factory = factory;
    }

    void render() {
        Button button = factory.createButton();
        Dialog dialog = factory.createDialog();

        button.draw();
        dialog.open();
    }
}
~~~

The client does not call concrete product constructors. A `WidgetFactory` object is **passed in from the outside** via the constructor (*constructor injection*), allowing the same `CheckoutPage` to use any factory that adheres to the contract.

The pivotal shift is **the direction of dependencies in source code**:

~~~mermaid
flowchart TB
    Client["CheckoutPage"] --> AF["WidgetFactory (interface)"]
    Client --> BP["Button (interface)"]
    Client --> DP["Dialog (interface)"]
    DesktopFactory["DesktopWidgetFactory"] -. "implements" .-> AF
    MobileFactory["MobileWidgetFactory"] -. "implements" .-> AF
    DesktopFactory --> DesktopProducts["DesktopButton + DesktopDialog"]
    MobileFactory --> MobileProducts["MobileButton + MobileDialog"]
~~~

`CheckoutPage` knows only the interfaces; the concrete factory classes and concrete product classes reside on the implementation side. Another part of the application is responsible for **selecting and providing** the concrete factory to `CheckoutPage`.

## 4. Self-Contained Java Example: One Client, Two Product Families

The demonstration application has two widget types (`Button`, `Dialog`) and two implementation families:

- **Desktop:** `DesktopButton`, `DesktopDialog`.
- **Mobile:** `MobileButton`, `MobileDialog`.

All product creation methods reside in the `WidgetFactory` interface. Each concrete factory implements those methods completely for **the same family**.

Save all of the following code in `InterfaceFactoryDemo.java`:

~~~java
// Two product interfaces: behaviors the client needs to use.
interface Button {
    void draw();
}

interface Dialog {
    void open();
}

// Factory interface: client does not need to know which class is instantiated with new.
interface WidgetFactory {
    Button createButton();
    Dialog createDialog();
}

// Desktop product family.
class DesktopButton implements Button {
    @Override
    public void draw() {
        System.out.println("Button for Desktop");
    }
}

class DesktopDialog implements Dialog {
    @Override
    public void open() {
        System.out.println("Dialog for Desktop");
    }
}

// Mobile product family.
class MobileButton implements Button {
    @Override
    public void draw() {
        System.out.println("Button for Mobile");
    }
}

class MobileDialog implements Dialog {
    @Override
    public void open() {
        System.out.println("Dialog for Mobile");
    }
}

// Each factory is responsible for creating the entire corresponding family.
class DesktopWidgetFactory implements WidgetFactory {
    @Override
    public Button createButton() {
        return new DesktopButton();
    }

    @Override
    public Dialog createDialog() {
        return new DesktopDialog();
    }
}

class MobileWidgetFactory implements WidgetFactory {
    @Override
    public Button createButton() {
        return new MobileButton();
    }

    @Override
    public Dialog createDialog() {
        return new MobileDialog();
    }
}

// Client only knows WidgetFactory, Button, and Dialog.
class CheckoutPage {
    private final WidgetFactory factory;

    CheckoutPage(WidgetFactory factory) {
        this.factory = factory;
    }

    void render() {
        Button button = factory.createButton();
        Dialog dialog = factory.createDialog();

        button.draw();
        dialog.open();
    }
}

public class InterfaceFactoryDemo {
    public static void main(String[] args) {
        // Application assembly point: choose concrete classes once.
        boolean useMobile =
                args.length > 0 && "mobile".equalsIgnoreCase(args[0]);

        WidgetFactory factory = useMobile
                ? new MobileWidgetFactory()
                : new DesktopWidgetFactory();

        CheckoutPage page = new CheckoutPage(factory);
        page.render();
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 InterfaceFactoryDemo.java
java InterfaceFactoryDemo
java InterfaceFactoryDemo mobile
~~~

Output of the two commands, in order:

~~~text
Button for Desktop
Dialog for Desktop

Button for Mobile
Dialog for Mobile
~~~

### 4.1. What Exactly Happens at Runtime?

1. `main()` inspects the argument to select `DesktopWidgetFactory` or `MobileWidgetFactory`.
2. The `factory` variable has declared type `WidgetFactory`, even though the real instance belongs to one of the two implementation classes.
3. `CheckoutPage` receives the factory via its constructor. This part neither checks `if (mobile)` nor references `DesktopButton` or `MobileDialog`.
4. `factory.createButton()` is executed by the **actual concrete factory** and returns a concrete instance.
5. `CheckoutPage` holds the product under the `Button` interface type and calls `draw()`; Java selects the implementation corresponding to the concrete product.
6. `createDialog()` works the same way. Because both products are obtained through **the same factory** by convention, they belong to the same family.

Note: `new MobileWidgetFactory()` and `new DesktopWidgetFactory()` still appear in `main()`. That is normal. **Selecting the implementation must happen at some boundary**, usually the application assembly point (*composition root*) or dependency injection configuration.

### 4.2. Why Should the Factory Interface Return Product Interfaces?

Compare these two signatures:

~~~java
// Coupled to the implementation in the API.
MobileButton createButton();

// Hides the implementation in the API.
Button createButton();
~~~

If the public API returns `MobileButton`, callers may start using features only present on the Mobile class. When switching to Desktop, that code will break. Returning `Button` ensures the client only uses **common, stable, and necessary** behavior. The method inside the concrete factory can still return `new MobileButton()` because `MobileButton` implements `Button`.

## 5. Practical Benefits of Depending on Interfaces

### 5.1. Switching Product Families Without Rewriting the Client

When moving from Desktop to Mobile, the change lies where the concrete factory is selected. As long as `CheckoutPage` uses the methods in the contract, the screen code does not need to know which variant is chosen.

This is an application of **programming to an interface, not an implementation**: the consumer describes *what capabilities are needed*, and the implementation decides *how those capabilities are carried out*.

### 5.2. Reducing Change Propagation and Centralizing Initialization Rules

Suppose `MobileButton` gets a new constructor requiring color or size parameters. With a factory, you can adjust `MobileWidgetFactory.createButton()` to supply suitable arguments. The client does not have to know those initialization details, provided the public interface stays unchanged.

If clients called constructors directly in many places, the same change might require editing many screens. A factory helps **isolate changes in how objects are created**.

### 5.3. Coordinating Related Products More Consistently

Sometimes a Desktop button must go with a Desktop dialog, or two clients of the same service must share the same configuration. A concrete factory can centralize the rule of **creating the right variants belonging to the same family**.

However, this is consistency **ensured by design and proper factory usage**, not something the interface proves on its own. If someone implements `MobileWidgetFactory.createDialog()` with `new DesktopDialog()`, Java will still compile because the return type is still `Dialog`. Therefore, important compatibility constraints should be verified with tests or stronger type structures when needed.

### 5.4. Easier Dependency Replacement During Testing

Because `CheckoutPage` accepts a `WidgetFactory`, you can pass a fake factory to observe which products it requests. For example, alongside the interfaces above, you can add:

~~~java
class CountingWidgetFactory implements WidgetFactory {
    int buttonsCreated;
    int dialogsCreated;

    @Override
    public Button createButton() {
        buttonsCreated++;
        return () -> {}; // Fake button: does not actually draw.
    }

    @Override
    public Dialog createDialog() {
        dialogsCreated++;
        return () -> {}; // Fake dialog: does not actually open.
    }
}
~~~

An illustrative test scenario:

~~~java
CountingWidgetFactory fake = new CountingWidgetFactory();
new CheckoutPage(fake).render();

if (fake.buttonsCreated != 1 || fake.dialogsCreated != 1) {
    throw new AssertionError("CheckoutPage must create both widgets");
}
~~~

Here you can verify **the client's interaction behavior with the factory** without creating real Desktop/Mobile widgets. This is useful when concrete products have complex dependencies like the operating system, database, or network connections. In a real project, tests must still choose assertions matching the behavior that needs to be guaranteed; merely counting creations does not replace integration testing.

### 5.5. Supporting Dependency Inversion

According to the **Dependency Inversion Principle (DIP)**, high-level logic should depend on appropriate abstractions rather than low-level implementation details. In the example:

- `CheckoutPage` is the client that needs to render widgets.
- `WidgetFactory`, `Button`, and `Dialog` are the contracts the client needs.
- `DesktopWidgetFactory`, `MobileWidgetFactory`, and the concrete products are the replaceable details.

Both the client and the concrete factories adhere to the contracts. **Passing the factory via constructor** is a *dependency injection* technique that wires them together; DIP is a **design principle for dependency relationships**. The two concepts are related but not synonymous, and Abstract Factory does not require a dependency injection framework.

## 6. Which Changes Are Easy, Which Changes Remain Hard?

| Change scenario | Impact when using Abstract Factory via interfaces |
| --- | --- |
| Switch Desktop to Mobile | Swap the factory provided to the client; client stays unchanged if the contract holds |
| Add a Tablet family | Add `TabletButton`, `TabletDialog`, `TabletWidgetFactory`, and factory selection logic; client usually stays unchanged |
| Change `MobileButton`'s constructor | Usually only requires editing creation logic inside `MobileWidgetFactory` |
| Add a `Checkbox` product type | Requires adding the `Checkbox` interface, `createCheckbox()` to the factory interface, and implementing it in all concrete factories |
| Client needs a Mobile-specific feature | May require redesigning the contract, separating functionality, or accepting a specific dependency within a reasonable scope |
| Want already-created widgets to switch themes when switching factories | The factory does not automatically update old instances; widgets must be recreated or a separate update mechanism designed |

**Trade-off:** Abstract Factory generally supports **extending by product family** better than **extending by product type**. When adding `createCheckbox()` to the interface, all concrete factories implementing that interface must supply the new method.

Interfaces establish a **useful boundary of change**, but they do not make every change free.

## 7. When Does Creation Through Interfaces Deliver Value?

This approach is particularly fitting when the following characteristics are present:

- The same logic must operate with **multiple implementation variants** based on environment, configuration, or platform.
- There are **multiple related object types** and a requirement to use compatible variants as a suite.
- Initialization details are complex and change relatively independently of the behavior the client needs.
- There is a need to supply fake implementations or swap dependencies in tests.
- You want a stable interface acting as a boundary between business logic and external systems.

Other application examples: a reporting service might choose a pair of `ReportWriter` and `ReportReader` that both use JSON or XML format; a cross-platform app might choose the Windows or macOS suite of buttons, dialogs, and navigation bars. What matters is the need to **swap an entire family sharing the same set of roles**.

If a program is small, has only one simple class, and needs no variants, creating interfaces along with multiple factories can increase code volume and reduce readability. **There is no rule that every `new` statement must be replaced by a factory.**

## 8. Common Confusions

**Confusion 1 — "Using interfaces means there are no more concrete classes."** False. Runtime always needs instances of implementation classes. Interfaces only limit what the client needs to know and how the client interacts.

**Confusion 2 — "Having product interfaces means you are already using Abstract Factory."** Not enough. If the client still decides `new DesktopButton()` itself, it still depends on instantiation details. The Abstract Factory structure also requires a contract to create **the product types in a family** and concrete factories implementing that contract.

**Confusion 3 — "Interfaces guarantee the products are definitely compatible."** Not automatically. `Button` and `Dialog` only describe behavior. Factories must be implemented consistently; stronger rules on combinability sometimes require additional checks.

**Confusion 4 — "Nowhere in the application may ever see concrete classes."** Unnecessary. The application assembly layer must know which implementation to choose or delegate that choice to configuration/a DI container. The focus is on **limiting the scope of code that depends on implementations**.

**Confusion 5 — "Interfaces allow changing the implementation on existing objects immediately."** No. Switching the concrete factory only affects subsequent product creations, unless the application actively replaces old instances or builds its own update mechanism.

**Confusion 6 — "An interface is always better than an abstract class."** Not in every case. Interfaces fit when capability contracts and multiple independent implementations are needed; abstract classes can be useful when implementations need to share state or behavior. Java allows a factory contract to use an interface or an abstract class depending on specific requirements.

## 9. Self-Check Questions

**Question 1:** If `WidgetFactory.createButton()` returns type `Button`, can the factory create `new DesktopButton()`?

**Answer:** Yes, because `DesktopButton implements Button`. The public type exposed to the client is `Button`, while the actual object type is `DesktopButton`.

**Question 2:** When wanting to run `CheckoutPage` on Mobile, is it mandatory to edit the `CheckoutPage` class?

**Answer:** No, as long as it only uses the `WidgetFactory`/`Button`/`Dialog` contracts. The application startup code only needs to pass `MobileWidgetFactory` instead of `DesktopWidgetFactory`.

**Question 3:** Why not let `CheckoutPage` select `MobileWidgetFactory` itself using an `if` statement?

**Answer:** Doing so would still run, but it brings implementation selection details back into the client. If many clients need this choice, configuration logic easily gets duplicated and becomes hard to change. Passing the factory from outside keeps assembly responsibility in an appropriate place.

**Question 4:** Is adding a `createCheckbox()` method to `WidgetFactory` completely free of impact on existing code?

**Answer:** No. Concrete factories implementing `WidgetFactory` will have to add the new method. Clients that do not use checkboxes usually do not need edits, yet the product creation contract has changed.

## 10. Remember

Creating objects **through interfaces in Abstract Factory** means the client **requests products via abstract methods** and **uses products through shared contracts**. Concrete factories still directly instantiate concrete objects, but keep those instantiation decisions out of client code.

The practical value lies in three relationships: **the client depends on contracts**, **the concrete factory decides how to create**, and **a single factory selects products belonging to the same family**. This organization allows controlled variant switching, limits the spread of implementation details, and supports testing—at the cost of adding an abstraction layer and needing to update factories when expanding the set of product types.
