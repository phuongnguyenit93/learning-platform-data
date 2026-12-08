# Position of Abstract Factory in the Creational Design Patterns Group

## 1. Context: Why Do Creational Design Patterns Exist?

In software development, creating objects is not always as simple as writing `new SomeClass()`. As an application grows, deciding **which class to create**, **how to create it**, **whether to share or create anew**, and **how objects must coordinate** can become rules that vary by configuration, platform, or business requirements.

For example, an application has **Light** and **Dark** themes. Each mode has its own buttons, dialogs, and navigation bars. If screen code creates concrete classes directly, a screen might pick `DarkButton` while using `LightDialog`. As the application adds new modes, class-selection conditionals easily get duplicated across many places.

The **Creational Design Patterns** group focuses on how to **organize object creation responsibility** so consuming code does not become overly coupled to instantiation mechanisms. Within this group, **Abstract Factory** is especially suitable when an application must create **multiple related object types belonging to the same family/variant**.

This lesson belongs to the **Abstract Factory** module under software design. The goal is to identify its position within the system of creational patterns, recognize differences from neighboring patterns, and choose the right tool for each kind of problem.

## 2. The Big Picture: Five GoF Creational Patterns

The *Gang of Four (GoF)* classifies five classic creational design patterns:

1. **Singleton**
2. **Factory Method**
3. **Abstract Factory**
4. **Builder**
5. **Prototype**

They all concern object creation, yet they solve different **design questions**.

| Design pattern | Core question | Prominent responsibility | Illustrative scenario |
| --- | --- | --- | --- |
| **Singleton** | How to restrict instantiation of a class to a single instance within a design scope? | Controls instance count and provides a way to access/obtain it | A shared configuration object with a managed lifecycle |
| **Factory Method** | How to let a base class define a product creation point while subclasses decide the concrete product? | Allows subclasses to vary the instantiated product via a creation method | Each editor type creates its own document type |
| **Abstract Factory** | How to create **a family of multiple related product types** without the client knowing concrete classes? | Groups product creation methods by **compatible family** | One factory creates both Light buttons and dialogs; another creates the Dark suite |
| **Builder** | How to construct a complex object through controlled steps? | Separates the assembly process from the representation/finished object | Building an HTTP request or a multi-option report configuration |
| **Prototype** | How to create a new object from an existing template object? | Clones a prototype instead of configuring every instance from scratch | Duplicating a chart template or pre-configured component |

Diagram showing the position of Abstract Factory:

~~~mermaid
flowchart TB
    GoF["GoF Design Patterns"] --> C["Creational"]
    GoF --> S["Structural"]
    GoF --> B["Behavioral"]
    C --> Single["Singleton"]
    C --> FM["Factory Method"]
    C --> AF["Abstract Factory"]
    C --> Build["Builder"]
    C --> Proto["Prototype"]
    AF --> Family["Synchronized creation of related product families"]
~~~

**Key point:** Abstract Factory is **one pattern within the creational group**, alongside Factory Method, Builder, Prototype, and Singleton. It is not a generic name for all factories or any code snippet that has a `create()` method.

### 2.1. "Creational" Is More Than Hiding the `new` Operator

A creational pattern is useful when it isolates a **decision that can vary**. For example:

- Factory Method isolates the decision of **which concrete product a subclass will create**.
- Builder isolates **the construction process of an object with many parts or steps**.
- Prototype isolates **how to create a new object from a template object**.
- Singleton handles **instance count limits and how the instance is obtained**.
- Abstract Factory isolates the decision of **which family a suite of multiple product types will belong to**.

Simply wrapping `new` inside a function does not automatically deliver the full structure and benefits of these patterns. You need to examine the **axis of variation** the design aims to manage.

## 3. What Makes Abstract Factory Stand Out?

### 3.1. Two Dimensions of the Problem: Product Type and Product Family

Suppose an application has two **product types**: `Button` and `Dialog`. Each type has two **variants**: Light and Dark.

| Product type (role) | Light family | Dark family |
| --- | --- | --- |
| `Button` | `LightButton` | `DarkButton` |
| `Dialog` | `LightDialog` | `DarkDialog` |
| Corresponding factory | `LightUIFactory` | `DarkUIFactory` |

Reading the table by **row** shows the implementations of the same product type. Reading by **column** shows **a family** consisting of multiple product types designed to be used together.

Abstract Factory selects **an entire column**: the client receives a `UIFactory` and then asks the factory to create `Button` and `Dialog`. The concrete factory decides which classes to instantiate so that the products belong to the same variant.

### 3.2. Typical Structure

~~~java
// Abstract Products
interface Button {
    void draw();
}

interface Dialog {
    void show();
}

// Abstract Factory
interface UIFactory {
    Button createButton();
    Dialog createDialog();
}
~~~

The structural components consist of:

| Role | Responsibility |
| --- | --- |
| **Abstract Product** | Shared contract for each product type, e.g., `Button` and `Dialog` |
| **Concrete Product** | Class implementing one variant, e.g., `DarkButton` and `DarkDialog` |
| **Abstract Factory** | Contract for creating multiple product types, e.g., `UIFactory` |
| **Concrete Factory** | Implements the creation of an entire family, e.g., `DarkUIFactory` |
| **Client** | Receives the factory and uses products through interfaces |

Thus, the client knows **which product types it needs**, without having to decide **which variant is created** on each call.

An important note: Java does not automatically guarantee that `DarkUIFactory` always returns Dark products. An incorrectly written concrete factory can still return `LightDialog` since both implement `Dialog`. The ability to produce same-family products comes from **design convention and proper implementation**; critical compatibility rules should be tested.

### 3.3. Benefits Tied Directly to the "Whole Family" Problem

When the theme choice switches from Light to Dark, the application assembly code passes a different factory to new clients. The client still calls `createButton()` and `createDialog()` under the unchanged contract.

The main benefits are:

- **Isolates concrete classes:** screens do not need to call `new DarkButton()` or `new LightDialog()`.
- **Increases consistency among products:** a single factory is responsible for picking the right related variants.
- **Convenient family swapping:** adding a new factory and products for a variant usually does not require modifying existing client logic.
- **Supports testing:** a fake factory or alternative implementation can be passed through the same interface.

These benefits all serve one specific goal: **managing the diversity of product suites that share roles but differ in variants**.

## 4. Distinguishing Abstract Factory from Factory Method

These two patterns are easy to confuse because both have object creation methods. In the classic GoF presentation, the notable difference lies in **extension structure** and **product scope**.

### 4.1. Factory Method: Subclasses Decide Which Product Is Created

Factory Method defines a product creation method in a base class (*Creator*). Subclasses implement or override that method to decide the concrete product. Code in the base class uses the result through the product interface.

Conceptual example:

~~~java
interface Document {
    void open();
}

abstract class Editor {
    // This is the factory method.
    protected abstract Document createDocument();

    public void openNewDocument() {
        Document document = createDocument();
        document.open();
    }
}

// A subclass of Editor chooses the concrete Document type.
~~~

Here, the base class dictates **when a document is needed**, while the subclass decides **what kind of document to create**. This is a mechanism based on **inheritance and method overriding**.

Do not equate every function named `createSomething()` with the **Factory Method pattern**. A creation method inside Abstract Factory can simultaneously use a Factory Method-based implementation, but the name `create` alone is not enough to identify the pattern.

### 4.2. Abstract Factory: A Factory Object Creates an Entire Set of Products

In Abstract Factory, the client typically **receives a factory object** and calls multiple methods on it:

~~~java
UIFactory factory = /* factory selected at the configuration point */;
Button button = factory.createButton();
Dialog dialog = factory.createDialog();
~~~

This example illustrates **composition**: the client holds a factory via an interface. The concrete factory is responsible for creating **a family consisting of multiple product types**.

| Perspective | Factory Method | Abstract Factory |
| --- | --- | --- |
| Primary question | Which concrete product does a subclass create? | Which product family should be created for multiple related product types? |
| Typical mechanism | Inherit Creator and override the creation method | Supply a concrete factory as a dependency |
| Main contract | A product creation point in the base class | An interface of creation methods for each product type |
| Common scope | One product role at an extension point | Multiple product roles within the same family |
| Strength | Customizes creation through subclasses | Switches multiple products synchronously by variant |

**There is no rule making the two patterns mutually exclusive.** A concrete factory in Abstract Factory may use Factory Method internally to create individual products, or use Prototype to clone a pre-configured object.

## 5. Distinguishing from Builder, Prototype, and Singleton

### 5.1. Builder: Focuses on How to Assemble One Object

When a report request has dozens of optional attributes, the client may need to create it across multiple steps:

~~~java
ReportRequest request = new ReportRequestBuilder()
        .withTitle("Quarterly Revenue")
        .includeCharts(true)
        .withFormat("PDF")
        .build();
~~~

*The snippet above illustrates the API; `ReportRequestBuilder` is not part of the self-contained Java example later.*

Builder fits because the focus is on **constructing an object with complex configuration**. Meanwhile, Abstract Factory fits if the system needs to create **an entire suite of different object types** by variant, such as `PdfFormatter` + `PdfExporter` or `HtmlFormatter` + `HtmlExporter`.

The two patterns can be combined: an Abstract Factory can create a builder per family; the builder proceeds to assemble the complex product.

### 5.2. Prototype: Focuses on Creating from an Existing Template

Prototype fits when you already have an object configured as a template and want to create a new object with matching state:

~~~java
// Pseudocode: the prototype defines an appropriate copy mechanism itself.
Shape copy = template.copy();
~~~

Key difference:

- Prototype asks: **"Can we create a new object by cloning a template object?"**
- Abstract Factory asks: **"Which family do multiple types of objects to be created belong to?"**

The copying mechanism needs clear rules regarding **deep copy** and **shallow copy**. Prototype does not inherently guarantee that all nested components are copied independently.

A concrete factory in Abstract Factory can even store prototypes and clone them when creating products. This is an example of the two patterns supporting each other.

### 5.3. Singleton: Focuses on Instance Count, Not Product Families

Singleton organizes a class so it has one instance within its designed scope and provides a way to retrieve that instance. This is a concern about **object count/lifecycle**, distinct from choosing multiple products of the same variant.

A factory can be implemented as a Singleton if the factory itself needs to be shared and holds no per-request mutable state; however, **Abstract Factory does not require Singleton**. You can perfectly well have multiple `LightUIFactory` instances and those instances still create the Light family properly.

Do not use Singleton just because you want to access a factory everywhere. Global shared objects can hide dependencies and make isolation in tests harder. Passing the factory explicitly or using dependency injection is usually easier to control.

## 6. Java Example: One Client, Multiple Product Families

To see why Abstract Factory holds its exact place in the creational group, consider creating **two types of GUI components** according to Light/Dark mode. The implementation classes simply print simulations to the console to avoid UI framework dependencies.

Save the code in `CreationalPositionDemo.java`:

~~~java
// Abstract Product 1
interface Button {
    String display();
}

// Abstract Product 2
interface Dialog {
    String display();
}

// Abstract Factory: declares the product types to create.
interface UIFactory {
    Button createButton();
    Dialog createDialog();
}

// Light family
class LightButton implements Button {
    @Override
    public String display() {
        return "Button Light";
    }
}

class LightDialog implements Dialog {
    @Override
    public String display() {
        return "Dialog Light";
    }
}

// Dark family
class DarkButton implements Button {
    @Override
    public String display() {
        return "Button Dark";
    }
}

class DarkDialog implements Dialog {
    @Override
    public String display() {
        return "Dialog Dark";
    }
}

// Each factory implements creation of the whole product family.
class LightUIFactory implements UIFactory {
    @Override
    public Button createButton() {
        return new LightButton();
    }

    @Override
    public Dialog createDialog() {
        return new LightDialog();
    }
}

class DarkUIFactory implements UIFactory {
    @Override
    public Button createButton() {
        return new DarkButton();
    }

    @Override
    public Dialog createDialog() {
        return new DarkDialog();
    }
}

// Client only depends on interfaces.
class SettingsPage {
    private final UIFactory factory;

    SettingsPage(UIFactory factory) {
        this.factory = factory;
    }

    void render() {
        Button button = factory.createButton();
        Dialog dialog = factory.createDialog();

        System.out.println(button.display());
        System.out.println(dialog.display());
    }
}

public class CreationalPositionDemo {
    public static void main(String[] args) {
        boolean darkMode = args.length > 0
                && "dark".equalsIgnoreCase(args[0]);

        // Select the product family at the application assembly point.
        UIFactory factory = darkMode
                ? new DarkUIFactory()
                : new LightUIFactory();

        new SettingsPage(factory).render();
    }
}
~~~

Compile and run with the JDK:

~~~bash
javac -encoding UTF-8 CreationalPositionDemo.java
java CreationalPositionDemo
java CreationalPositionDemo dark
~~~

Output of the two runs:

~~~text
Button Light
Dialog Light

Button Dark
Dialog Dark
~~~

### 6.1. Why Is This Example Abstract Factory?

Five signs can be pointed out directly:

1. **Two different product types:** `Button` and `Dialog`.
2. **Two product families:** Light and Dark.
3. **One contract creating both types:** `UIFactory`.
4. **Two concrete factories:** each factory returns products of the same family.
5. **Client only knows abstractions:** `SettingsPage` does not reference `LightButton` or `DarkDialog`.

If the client only needed to create **one** `Button` type and had no need to coordinate multiple product types, a simple factory or Factory Method might suffice. Adding Abstract Factory in that case might not bring commensurate value.

### 6.2. Which Part Still Has to Know Concrete Classes?

`main()` still has `new LightUIFactory()` or `new DarkUIFactory()`. This is reasonable: **the application assembly point** (*composition root*) needs to know the configuration decision to supply the right factory.

Abstract Factory does not completely eliminate concrete class instantiation. It **moves that decision out of most clients**, allowing clients to work with the same product interfaces.

Another limitation: once `SettingsPage` has created products, changing the factory elsewhere **does not transform old instances** into the Dark version. Switching modes on a live UI requires updating/recreating components or an additional state mechanism.

## 7. Which Pattern for Which Requirement?

Use the following questions to find the right focus; the answers may lead to **combining multiple patterns**.

| Prominent requirement | Direction to consider | Why? |
| --- | --- | --- |
| Same logic, but multiple **compatible suites of different product types** by variant | **Abstract Factory** | One factory represents the entire product family |
| Base class defines a workflow, subclasses decide the created object at an extension point | **Factory Method** | Leverages polymorphism and overridden methods |
| One object needs assembly across multiple steps or configuration options | **Builder** | Clarifies the object construction process |
| A pre-configured template exists, and creating new ones by copying is fitting | **Prototype** | Reuses template state |
| Must enforce a single instance within a specific scope | **Singleton** | Controls instance count and access |
| Only need to `new` a simple class in one place, unlikely to change | **Direct creation** | Avoids adding abstraction layers without real need |

An easy question to remember is: **what changes the most?**

- Changing the **family** of multiple products -> prioritize considering Abstract Factory.
- Changing the **product type chosen by a subclass** -> look at Factory Method.
- Changing **construction steps and options** -> look at Builder.
- Changing the **template to clone** -> look at Prototype.
- Controlling **instance count** -> look at Singleton.

### 7.1. Why Doesn't Abstract Factory Replace All the Other Patterns?

In the UI problem, Abstract Factory solves the question "create Light or Dark family?". It does not dictate:

- How a complex object is created across multiple steps.
- How to safely clone an existing instance.
- How many instances of the factory or products should exist in the application.
- When a GUI event is emitted or handled.

Those other responsibilities belong to lifecycle design, event handling, or other appropriate patterns. An application can use Abstract Factory to select the product family and Builder to configure a complex product within that family.

## 8. Trade-Offs of Abstract Factory in the Big Picture

Because the factory contract typically declares **one method per product type**, the two extension directions have different costs.

### 8.1. Adding a New Family Usually Touches Clients Very Little

If adding a **High Contrast** mode, we can write:

- `HighContrastButton implements Button`
- `HighContrastDialog implements Dialog`
- `HighContrastUIFactory implements UIFactory`

Then update where the factory is chosen. `SettingsPage` still uses `UIFactory`, `Button`, and `Dialog`.

This is a standout advantage when the system expects **many families sharing the same set of product roles**.

### 8.2. Adding a New Product Type Affects Many Factories

Suppose every family needs `Checkbox`. Then you need to:

1. Define `Checkbox` and corresponding concrete products for Light, Dark, High Contrast.
2. Add `Checkbox createCheckbox()` to `UIFactory`.
3. Implement the new method in **all** existing concrete factories.

Therefore, Abstract Factory fits best when **the set of product types is relatively stable**, while **the families/variants may change or expand**.

If new product types are added continuously, revisit factory boundaries: consider splitting into smaller factories grouped by responsibility, or choosing another structure to avoid overly large interfaces.

### 8.3. Benefits and Costs

| Benefit | Cost or limitation |
| --- | --- |
| Clients depend less on concrete classes | Requires extra interfaces and concrete factories |
| Swaps product suites via configuration | Still needs a place to select the concrete factory |
| Easier to keep products in the same family | A wrongly implemented factory can still produce an incompatible set |
| Convenient to add new variants | Adding a **product type** requires updating all families |
| Easy to swap in fake factories in tests | Abstraction may be excessive if the problem only has one class |

Abstract Factory is not an "always must use" rule. It is a tool to **reduce the spread of the product-family selection decision** when that decision truly matters.

## 9. Common Misconceptions About the Pattern's Position

**"Abstract Factory is just Factory Method with more functions."** Not accurate. Abstract Factory expresses **a family of related products** through one object creation contract; Factory Method emphasizes **an extension point via overriding a creation method**. They can collaborate, but their primary axes of variation differ.

**"Abstract Factory forces creating all products at the same time."** No. The interface has multiple creation methods, but the client can call whichever methods it needs at the appropriate time. The factory provides the ability to create the right family, not a requirement that every product be born together.

**"A Singleton factory is Abstract Factory."** No. Singleton is about instance count; Abstract Factory is about creating products of the same family. A factory can be a Singleton, but that is an optional addition.

**"Builder creates objects so you can use it instead of Abstract Factory."** Only when the real problem is **the assembly process of one complex object**. If the requirement is creating multiple compatible product types by variant, Builder alone does not fully express family-based selection.

**"If you use interfaces, it is definitely Abstract Factory."** No. An interface is just a language abstraction mechanism. You need to check whether there is a **factory contract** and **multiple product types belonging to corresponding families**.

**"Abstract Factory always guarantees all products belong to the same family at compile time."** Not inherently. Methods return interfaces, so a miswritten concrete factory can still return the wrong variant. Maintaining consistency requires proper implementation and verification.

## 10. Self-Assessment Questions

**Question 1.** A system only creates interchangeable `PaymentGateway` instances, with no accompanying product suite. Is Abstract Factory strictly necessary?

**Suggested answer:** No. You can use Factory Method, a simple factory, or dependency injection depending on how the dependency is created and supplied. Abstract Factory provides clearer value when **multiple product types must share the same variant**.

**Question 2.** A report generator has over 20 options and needs step-by-step configuration before obtaining the finished object. Which pattern stands out?

**Suggested answer:** Builder, because the problem is **the assembly process of a complex object**. If you also have to pick a matching PDF/HTML component suite, Abstract Factory can be combined as well.

**Question 3.** If adding a Solarized family to the current UI, which parts usually need editing?

**Suggested answer:** Add concrete products for the new family, a new concrete factory, and update where the factory is chosen. Clients using the old interfaces usually do not need edits.

**Question 4.** If adding a `Menu` type to every family, why is the change broader?

**Suggested answer:** You must add a `Menu` creation method in the abstract factory and implement it in each concrete factory. This is the characteristic trade-off of Abstract Factory.

**Question 5.** If a factory uses a `createButton()` method, is it definitely the Factory Method pattern?

**Suggested answer:** No. You need to examine how the Creator is structured, the extension point via inheritance/overriding, and the overall context. A method named `createButton()` in Abstract Factory simply indicates a product creation operation; the name alone does not determine the design pattern.

## 11. Conclusion

Among the five GoF creational patterns, **Abstract Factory holds a distinct position because it solves the creation of *a family of multiple related product types***. Factory Method leans toward subclasses deciding a concrete product at one creation point; Builder focuses on the object construction process; Prototype creates from an existing template; Singleton controls instance count.

When you need to swap a Light/Dark, Windows/macOS, or equivalent product suite via a single configuration decision, Abstract Factory lets **clients depend on interfaces while concrete factories select classes belonging to the same family**. Understanding this boundary properly helps you choose design patterns based on real requirements, avoiding mechanical application just because code has many `new` statements.
