# Abstract Factory vs. Factory Method: Goals, Structure, and Object Creation Scope

> **Chapter:** Design Pattern Comparison  
> **Module:** Learning Abstract Factory in Design Patterns (module code: `SOFTWARE_DESIGN_DESIGN_PATTERN_CREATIONAL_ABSTRACT_FACTORY`).  
> **Focus:** Distinguish these two GoF *creational patterns* by **the problem to solve**, **how participants collaborate**, and **the scope of object-creation decisions**.

## 1. Why Are These Two Patterns Often Confused?

Both **Factory Method** and **Abstract Factory** help client code reduce its dependency on concrete classes. In both patterns, calling code may invoke a method named `createButton()` without directly calling `new WindowsButton()` or `new MacButton()`.

However, **merely looking at a method name is not enough to identify the design pattern**. You need to answer:

- **Factory Method:** *A workflow has a step that needs to create an object; subclasses are given the authority to decide which product variant is created at that step.* The workflow that uses the object is still organized by the base class.
- **Abstract Factory:** *A system needs a suite of related or mutually compatible products; calling code selects a factory representing an entire family and asks that factory to create the required product types.*

For example, a desktop application screen needs a `Button`. If a `Dialog` class has a fixed `show()` workflow while allowing subclasses to choose the Button to display, that is a classic **Factory Method** scenario. If a screen needs a `Button`, a `Checkbox`, and later a `TextField` all in the Windows or macOS style, that is a classic **Abstract Factory** scenario.

## 2. Comparison Table Across Three Core Dimensions

| Criterion | Factory Method | Abstract Factory |
| --- | --- | --- |
| **Primary goal** | Let subclasses decide which concrete product class is instantiated at one step of a workflow | Create **an entire family** of related/compatible objects without forcing clients to depend on concrete classes |
| **Unit of variation** | How one product is created at an *extension point* of `Creator` | A **product family** consisting of multiple product types |
| **Dominant structure** | `Creator` declares a factory method; `ConcreteCreator` overrides it; `Product` is the shared contract | `AbstractFactory` declares multiple creation operations; each `ConcreteFactory` provides same-family variants of the `AbstractProduct`s |
| **Common extension mechanism** | Inheritance and method overriding | Passing/swapping a factory object via composition |
| **Calling code depends on** | Base `Creator` interface/class and `Product` | `AbstractFactory` and `AbstractProduct` interfaces |
| **Coordination scope** | A single creator's workflow that needs a suitable product at a given point | A client or subsystem that needs to coordinate multiple product types belonging to the same family |
| **Key strength** | Keeps the product-using workflow stable while allowing creation to vary via subclasses | Keeps same-family products consistent and swaps the entire family at a single configuration point |
| **Key trade-off** | Increases the number of creator classes as more variants are added; ties extension to inheritance | Adding a new *product type* typically requires updating the factory interface and every concrete factory |

These are two patterns with **different focuses**, rather than two names for the same method. A single system can use both.

## 3. Factory Method: Subclasses Choose a Product for a Workflow

### 3.1. Problem and Goal

Suppose an application has a `Dialog` class with a shared display workflow: create a Button, place the Button on the UI, and handle interaction. This workflow applies across operating systems, but the concrete Button differs by platform.

If `Dialog.show()` hardcodes `new WindowsButton()`, the workflow becomes tied to Windows. If `show()` contains `if` branches for every platform, the base class must be modified whenever a new variant is introduced.

Factory Method solves this by moving the **Button-creation decision** into a method that subclasses can override. `Dialog` controls *when and why* a Button is needed; `WindowsDialog` and `MacDialog` decide *which Button* is created.

### 3.2. Structural Roles

| Role | Example |
| --- | --- |
| `Product` | `Button` interface |
| `ConcreteProduct` | `WindowsButton`, `MacButton` |
| `Creator` | Base class `Dialog` declaring `createButton()` and containing `show()` |
| `ConcreteCreator` | `WindowsDialog`, `MacDialog` overriding `createButton()` |

~~~mermaid
flowchart TB
    Caller["Calling code"] --> Creator["Dialog: show()"]
    Creator --> Method["createButton(): Button"]
    WinCreator["WindowsDialog"] -. "overrides" .-> Method
    MacCreator["MacDialog"] -. "overrides" .-> Method
    WinCreator --> WinButton["WindowsButton"]
    MacCreator --> MacButton["MacButton"]
~~~

Dashed arrows represent subclasses providing implementations for the factory method. When `show()` calls `createButton()` on a `WindowsDialog` instance, polymorphism invokes the overridden method on `WindowsDialog`.

### 3.3. Standalone Runnable Java Example

Save the following as `FactoryMethodDemo.java`:

~~~java
public class FactoryMethodDemo {
    interface Button {
        String render();
    }

    static final class WindowsButton implements Button {
        @Override
        public String render() {
            return "Windows Button";
        }
    }

    static final class MacButton implements Button {
        @Override
        public String render() {
            return "macOS Button";
        }
    }

    // Creator: organizes the workflow; unaware of the concrete Button class.
    static abstract class Dialog {
        public final void show() {
            Button button = createButton();  // Factory Method
            System.out.println("Dialog shows " + button.render());
        }

        protected abstract Button createButton();
    }

    // Windows ConcreteCreator.
    static final class WindowsDialog extends Dialog {
        @Override
        protected Button createButton() {
            return new WindowsButton();
        }
    }

    // macOS ConcreteCreator.
    static final class MacDialog extends Dialog {
        @Override
        protected Button createButton() {
            return new MacButton();
        }
    }

    public static void main(String[] args) {
        Dialog dialog = args.length > 0
                && "mac".equalsIgnoreCase(args[0])
                ? new MacDialog()
                : new WindowsDialog();

        dialog.show();
    }
}
~~~

Run:

~~~bash
javac FactoryMethodDemo.java
java FactoryMethodDemo
# Dialog shows Windows Button

java FactoryMethodDemo mac
# Dialog shows macOS Button
~~~

**Key observation:** `Dialog.show()` is the shared workflow; `createButton()` is the point of variation. Subclasses decide which Button type the workflow will use. The fact that `main()` picks a `ConcreteCreator` does not diminish Factory Method: the decision of the concrete product class is still delegated to the overridden method in the creator.

The snippet uses `render()` returning a string for illustration; a real UI library would draw the button on screen or return a widget object.

## 4. Abstract Factory: Selecting a Compatible Product Family

### 4.1. Problem and Goal

Now suppose `LoginScreen` always needs **two product types**: a Button for signing in and a Checkbox for remembering the account. Under the Windows look and feel, both must be Windows variants; under macOS, both must be macOS variants.

Expected combinations:

| Selected family | Button | Checkbox |
| --- | --- | --- |
| Windows | `WindowsButton` | `WindowsCheckbox` |
| macOS | `MacButton` | `MacCheckbox` |

The goal is no longer limited to a Button-creation step inside a workflow. We need a **contract that supplies products of a family consistently together**, so the client does not decide the concrete class for each component individually.

### 4.2. Structural Roles

| Role | Example |
| --- | --- |
| `AbstractProductA`, `AbstractProductB` | `Button`, `Checkbox` |
| `ConcreteProduct` | `WindowsButton`, `WindowsCheckbox`, `MacButton`, `MacCheckbox` |
| `AbstractFactory` | `WidgetFactory` declaring `createButton()` and `createCheckbox()` |
| `ConcreteFactory` | `WindowsWidgetFactory`, `MacWidgetFactory` |
| Client | `LoginScreen` supplied with a `WidgetFactory` |

~~~mermaid
flowchart TB
    Client["LoginScreen"] --> AF["WidgetFactory"]
    AF --> TypeA["createButton(): Button"]
    AF --> TypeB["createCheckbox(): Checkbox"]
    W["WindowsWidgetFactory"] -. "implements" .-> AF
    M["MacWidgetFactory"] -. "implements" .-> AF
    W --> WB["WindowsButton"]
    W --> WC["WindowsCheckbox"]
    M --> MB["MacButton"]
    M --> MC["MacCheckbox"]
~~~

**Each concrete factory represents one row in the product-family matrix.** The client receives only a `WidgetFactory` object. Calling `createButton()` and `createCheckbox()` on that factory returns variants from the same family.

### 4.3. Standalone Runnable Java Example

Save the following as `AbstractFactoryDemo.java`:

~~~java
public class AbstractFactoryDemo {
    interface Button {
        String render();
    }

    interface Checkbox {
        String render();
    }

    static final class WindowsButton implements Button {
        @Override
        public String render() {
            return "Windows Button";
        }
    }

    static final class MacButton implements Button {
        @Override
        public String render() {
            return "macOS Button";
        }
    }

    static final class WindowsCheckbox implements Checkbox {
        @Override
        public String render() {
            return "Windows Checkbox";
        }
    }

    static final class MacCheckbox implements Checkbox {
        @Override
        public String render() {
            return "macOS Checkbox";
        }
    }

    // AbstractFactory: describes the product types in a family.
    interface WidgetFactory {
        Button createButton();
        Checkbox createCheckbox();
    }

    static final class WindowsWidgetFactory implements WidgetFactory {
        @Override
        public Button createButton() {
            return new WindowsButton();
        }

        @Override
        public Checkbox createCheckbox() {
            return new WindowsCheckbox();
        }
    }

    static final class MacWidgetFactory implements WidgetFactory {
        @Override
        public Button createButton() {
            return new MacButton();
        }

        @Override
        public Checkbox createCheckbox() {
            return new MacCheckbox();
        }
    }

    // Client knows shared interfaces, not concrete widget classes.
    static final class LoginScreen {
        private final Button loginButton;
        private final Checkbox rememberMe;

        LoginScreen(WidgetFactory factory) {
            loginButton = factory.createButton();
            rememberMe = factory.createCheckbox();
        }

        void render() {
            System.out.println(loginButton.render());
            System.out.println(rememberMe.render());
        }
    }

    public static void main(String[] args) {
        WidgetFactory factory = args.length > 0
                && "mac".equalsIgnoreCase(args[0])
                ? new MacWidgetFactory()
                : new WindowsWidgetFactory();

        new LoginScreen(factory).render();
    }
}
~~~

Run:

~~~bash
javac AbstractFactoryDemo.java
java AbstractFactoryDemo
# Windows Button
# Windows Checkbox

java AbstractFactoryDemo mac
# macOS Button
# macOS Checkbox
~~~

**Key observation:** `LoginScreen` is passed **one factory** and requests both Button and Checkbox from that factory. Switching from `WindowsWidgetFactory` to `MacWidgetFactory` changes the entire component family together without modifying `LoginScreen` code.

Abstract Factory **helps maintain** family compatibility, though it does not automatically prevent all misuse. If a client deliberately takes a Button from the Windows factory and a Checkbox from the macOS factory, it can still mix families. The standard design approach is to select one factory at application startup (*composition root*) and supply that same factory to the corresponding screen or subsystem.

## 5. Structural Comparison: Creator Inheritance vs. Factory Composition

### Factory Method: Creator's Algorithm Contains an Extension Point

~~~text
WindowsDialog ──inherits──> Dialog
                            ├─ show()                 [workflow using Button]
                            └─ createButton(): Button [extension point]

WindowsDialog.createButton() ──> WindowsButton
MacDialog.createButton()     ──> MacButton
~~~

Inheritance matters because **the creator can call a factory method overridden by subclasses**. The workflow in the base class does not need to know instantiation details.

### Abstract Factory: Client Receives a Factory Object

~~~text
LoginScreen ──receives──> WidgetFactory
                            ├─ createButton(): Button
                            └─ createCheckbox(): Checkbox

WindowsWidgetFactory ──> WindowsButton  + WindowsCheckbox
MacWidgetFactory     ──> MacButton      + MacCheckbox
~~~

The important relationship on the client side is **composition/collaboration with an abstract factory**. Concrete factories themselves may implement an interface, inherit from an abstract class, or be configured through another mechanism. Therefore, you should not conclude that Abstract Factory "does not use inheritance"; the distinguishing trait is the **responsibility for supplying a product family**.

### Same Method Name, Different Roles

Both examples include `createButton()`:

- In **Factory Method**, it is an overridable step within the `Dialog` hierarchy; the creator's `show()` calls the method to complete its workflow.
- In **Abstract Factory**, it is **one of several product-creation operations** grouped inside `WidgetFactory`; the client calls those operations on the same factory to obtain compatible products.

Thus, **a method named `create...` is not automatically the Factory Method pattern**. A design pattern is identified by the roles and relationships across the whole solution, not by API naming alone.

## 6. Comparing Creation Scope and Extensibility

Consider the UI variant matrix:

| Family / product type | Button | Checkbox | TextField (if added) |
| --- | --- | --- | --- |
| Windows | WindowsButton | WindowsCheckbox | WindowsTextField |
| macOS | MacButton | MacCheckbox | MacTextField |
| Linux (if added) | LinuxButton | LinuxCheckbox | LinuxTextField |

In **Abstract Factory**, each factory typically represents **one row** (Windows/macOS/Linux family); factory methods represent **columns** (Button/Checkbox/TextField types). In the **Factory Method** example, the extension point `Dialog.createButton()` only determines one cell in the Button column for the `Dialog` workflow. This is a helpful mental model, not a strict rule saying a creator can only ever declare one factory method.

| Impact of a change request | Factory Method | Abstract Factory |
| --- | --- | --- |
| Add a Button variant for `Dialog` | Can add a `ConcreteProduct` and corresponding `ConcreteCreator`; `Dialog.show()` workflow stays unchanged | If there is a new UI family, add a concrete factory and the corresponding products in that family |
| Add the entire Linux family (Button + Checkbox) | If multiple creators are independent, their selection rules must be coordinated to guarantee Linux consistently | Add `LinuxWidgetFactory` with methods returning Linux products; factory-selection configuration must support Linux |
| Add a new product type `TextField` | If a TextField-creation workflow is needed, may need another factory method or a separate creator hierarchy; no built-in whole-family contract | Add `createTextField()` to `WidgetFactory` and implement it in **every** concrete factory |
| Change how a single product is built | Override/update the factory method in the corresponding creator | Update the product-creation operation on the relevant concrete factory |
| Change the entire UI style in a subsystem | Requires a mechanism to choose matching creators if multiple product types exist | Supply the new family's factory to the client or subsystem |

Two important observations:

1. **Factory Method is not rigidly limited to "a single product class".** A creator may declare multiple factory methods, and multiple creators may collaborate. The core point remains that subclasses decide product creation at extension points of the creator.
2. **Abstract Factory does not make extension easy in every direction.** It is convenient when adding a new *product family* that follows the existing contract, but carries higher cost when adding a new *product type* to the shared contract because every concrete factory must be updated.

## 7. How Can the Two Patterns Work Together?

In classic design, **Abstract Factory can often be implemented using Factory Methods**: an abstract factory class declares product-creation operations and concrete subclass factories override them.

~~~java
abstract class WidgetFactory {
    abstract Button createButton();
    abstract Checkbox createCheckbox();
}

final class WindowsWidgetFactory extends WidgetFactory {
    @Override
    Button createButton() {
        return new WindowsButton();
    }

    @Override
    Checkbox createCheckbox() {
        return new WindowsCheckbox();
    }
}
~~~

*Assume* the `Button` and `Checkbox` interfaces and concrete product classes have already been declared as in the previous example. Here, the creation methods are implemented via subclass overriding; at the same time, the overall `WidgetFactory` class represents **the contract for creating a product family**.

This does not mean the two patterns are the same:

- **Abstract Factory** describes the *set of capabilities to create multiple related products* needed by a client.
- **Factory Method** describes *a technique for delegating instantiation decisions to subclasses*.

Another Abstract Factory can also use **composition**, a registry, prototypes, or delegated constructors to create products. Inheritance and overriding factory methods is a common implementation technique, not the sole requirement for having an Abstract Factory.

## 8. Situational Pattern Selection Guide

### Choose Factory Method When

- There is **a shared workflow or behavior** that needs to create an object at a specific step.
- Subclasses need to choose which product variant is created at that step.
- Changing the product does not necessarily require synchronizing multiple product types belonging to the same family.

**Example:** `Dialog.show()` always executes the same workflow, while `WindowsDialog` and `MacDialog` decide the concrete Button.

### Choose Abstract Factory When

- There are **two or more product types** that must be provided in **consistent families**.
- Client code needs to swap the whole product family when environment, platform, or theme configuration changes.
- Mixing products from different families causes design, behavioral, or UX bugs.

**Example:** `LoginScreen` needs `WindowsButton` + `WindowsCheckbox` or `MacButton` + `MacCheckbox` together, and a TextField in the future.

### When Neither Is Needed Yet

If an application only creates a simple object and has neither inheritance extension points nor product-family constraints, calling a constructor directly can be clearer. If you only want to centralize a `switch` or `if` statement to pick a concrete class, a **simple factory** (a simple creation function or class) may suffice; a simple factory by itself is not synonymous with the GoF Factory Method structure.

If Button and Checkbox only differ in colors or typography and can be swapped via a theme or stylesheet, evaluate a theme-based solution before creating product classes per family.

## 9. Common Misconceptions When Learning and Designing

| Misconception | Accurate understanding |
| --- | --- |
| "Having a `createButton()` method definitely means Factory Method." | A method name does not determine the pattern; Factory Method involves a creator–subclass relationship and an overridable instantiation step |
| "Abstract Factory is just Factory Method with multiple `create` functions." | Abstract Factory focuses on **a family of related products**, family selection, and client consistency |
| "Factory Method always creates only one object." | A factory method can be called multiple times; a creator can also declare multiple factory methods |
| "Abstract Factory automatically forbids mixing families at compile time." | Usually not. Clients must be given the right factory and use it consistently; standard types do not automatically encode all family constraints |
| "Adding TextField to Abstract Factory does not affect old code." | Extending the factory interface requires existing concrete factories to support `createTextField()` |
| "The two patterns are mutually exclusive." | They can collaborate: Abstract Factory provides the family contract, and Factory Methods can implement the creation operations |
| "A factory with `switch(platform)` is always Abstract Factory." | You must examine whether it supplies **product types related as a family** or just creates a single product |

## 10. Identification Exercises and Answer Explanations

**Scenario 1 — Report export.** Base class `ReportGenerator` has an invariant `generate()` workflow, while subclass `PdfReportGenerator` creates a `PdfDocument` and `HtmlReportGenerator` creates an `HtmlDocument` at the document-creation step.

**Assessment:** Fits **Factory Method**, because `generate()` is the creator's workflow and subclasses decide which product is created at a step in that workflow.

**Scenario 2 — Themed UI kit.** A retail application supports "Classic" and "Modern" themes. Each screen must consistently receive `Button`, `Checkbox`, and `TextField` from the same theme.

**Assessment:** Fits **Abstract Factory**, because a family must be selected and multiple object types belonging to that family must be provided together.

**Scenario 3 — Creating a connection.** Function `openConnection(config)` inspects configuration values and returns an appropriate `Connection`. There is no creator hierarchy and no related product family.

**Assessment:** From this description alone, it fits a **simple factory** better; there is not enough evidence to identify GoF Factory Method or Abstract Factory.

**Scenario 4 — Cross-platform UI combined with workflows.** `LoginScreen` uses a factory supplied at startup to create same-platform Button/Checkbox controls. Later, a `Dialog` base class uses `createButton()` overridden by subclasses inside its `show()` workflow.

**Assessment:** The same application can have **Abstract Factory** (providing the widget family for `LoginScreen`) and **Factory Method** (an extension point in `Dialog`'s workflow); there is no need to force every part into a single pattern.

### Self-Check Questions

1. In the `Dialog` example, which method is the extension point and which method holds the shared workflow?
2. Why does supplying **the same** `WidgetFactory` to `LoginScreen` reduce the risk of mixing a `WindowsButton` with a `MacCheckbox`?
3. If Linux is added without adding new widget types, where are changes typically concentrated in Abstract Factory?
4. If `Slider` is added to every family, how are the factory interface and concrete factories affected?
5. Is having two `create...` methods enough to prove a design is Abstract Factory? Explain in terms of relationships between products.

When distinguishing the two patterns, start from the **boundary of object-creation responsibility**. If the question is "*Which subclass decides the product for this step of the workflow?*", think **Factory Method**. If the question is "*Which factory supplies the entire set of compatible products for the chosen family?*", think **Abstract Factory**.
