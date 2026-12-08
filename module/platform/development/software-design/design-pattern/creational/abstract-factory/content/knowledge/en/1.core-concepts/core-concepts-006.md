# Lesson Scope, Required Java Knowledge, and Expected Learning Outcomes

## 1. What Foundation Does This Lesson Set?

**Abstract Factory** is a *Creational Design Pattern* in object-oriented programming. This pattern provides **an interface for creating families of related or dependent objects**, while the code using the products does not have to specify concrete implementation classes.

This lesson belongs to the **Overview** chapter of the **Abstract Factory in Design Patterns** learning topic. The goal here is to help you understand **what you will learn, what level of Java you need to know, and what you should be able to do after studying**. Subsequent sections go deeper into contract design, implementation, lifecycle, and trade-offs; you do not need to master all those topics yet to begin.

A familiar example is an application with two UI themes: **Light** and **Dark**. Each theme needs components that match each other, such as a `Button` and a `Checkbox`.

| Product type | Light family | Dark family |
|---|---|---|
| Button | `LightButton` | `DarkButton` |
| Checkbox | `LightCheckbox` | `DarkCheckbox` |

The application needs to create **an entire suite of compatible products**: when Dark is chosen, both the button and checkbox must follow Dark. Rather than letting each screen pick `new DarkButton(...)` or `new DarkCheckbox(...)` itself, we can delegate that responsibility to a `DarkGUIFactory`. The screen receives objects under the shared types `Button` and `Checkbox`, so it does not need to know actual class names.

From this example, there are three foundational concepts:

- **Product type**: a role that a client needs, such as `Button` or `Checkbox`.
- **Product family**: a collection of variants designed to work consistently together, such as the Light suite or Dark suite.
- **Factory**: an object responsible for supplying product types belonging to one family; the Light factory and Dark factory can adhere to the same product creation contract.

**Central question of the course:** How can you swap out an entire family of objects in use without having to modify the logic of the components using them?

## 2. Scope of Knowledge Covered

In this topic, you will progress from identifying the problem to implementing and evaluating Abstract Factory. The main knowledge areas include:

| Knowledge area | What you will explore | Skills after learning |
|---|---|---|
| **Nature and motivation** | Why creating multiple related products via direct constructors can couple clients to implementations | Recognize when to consider Abstract Factory |
| **Structure and collaboration** | `AbstractFactory`, `ConcreteFactory`, `AbstractProduct`, `ConcreteProduct`, client, and how they interact | Explain class diagrams and the call path of product creation |
| **Interface design** | Factory methods returning product interfaces, shared contracts, and family consistency | Define type-safe product creation APIs |
| **Java implementation** | `interface`, `implements`, `@Override`, constructors, polymorphism, and injecting a factory into a client | Write a program with two or more product families |
| **Refactoring legacy code** | Grouping same-family creation into concrete factories and extracting an abstract factory | Migrate code with multiple `new` branches to depend on abstractions |
| **Lifecycle and resources** | Fresh creation, sharing, caching, mutable state, and resource-closing responsibilities | Choose appropriate ways to manage products |
| **Costs and trade-offs** | Number of interfaces, classes, and factories when adding a family or adding a product type | Estimate the impact of extending the structure |
| **Testing and practice** | Verifying contracts, correct family, and client independence from concrete classes | Prove the design meets requirements with examples and tests |

These topics all serve one goal: **reducing coupling to concrete classes when a system needs multiple compatible product families**. Abstract Factory is not meant to replace every constructor or every standalone factory in a program.

### Things Outside the Initial Focus

To keep the learning path clear, you **do not yet need to**:

- Master details of GUI libraries such as JavaFX, Swing, Android UI, or web UI frameworks.
- Deeply understand dependency injection frameworks such as Spring; you can start by passing a factory through a constructor.
- Know all GoF design patterns beforehand. Comparing with Factory Method, Builder, or simpler creation approaches will be easier after understanding Abstract Factory.
- Be proficient in multithreading, distributed caching, or object pools; these are additional concerns when products have complex state or resources.
- Build a full plugin architecture or large-scale production system in the very first lesson.

Examples in this topic will mainly simulate products in plain Java, so judging right from wrong relies on **contracts and object organization**, without relying on external libraries.

## 3. Required Java Knowledge Before Starting

You should be able to read and edit simple object-oriented Java code, and know how to compile and run a class with `main`. The table below distinguishes the required levels.

| Knowledge | Level | How it is used in Abstract Factory |
|---|---|---|
| Variables, data types, methods, conditionals | **Required** | Passing arguments, handling product family selection |
| Classes, objects, and constructors | **Required** | Understanding what `new DarkButton(...)` actually instantiates |
| `interface` and `implements` | **Required** | Defining `GUIFactory`, `Button`, `Checkbox`, and implementation classes |
| `@Override` and method signatures | **Required** | Checking that concrete factories/products properly implement contracts |
| Polymorphism | **Required** | Assigning `new DarkGUIFactory()` to a variable of type `GUIFactory` |
| `private`, `final`, and encapsulation | **Recommended** | Keeping product implementation details and state hidden |
| Passing dependencies via constructor | **Recommended** | Client receives a factory instead of instantiating concrete products itself |
| Exceptions like `IllegalArgumentException` | **Recommended** | Defining how invalid configuration or input is handled |
| `record`, `enum`, `switch expression` | **Optional to learn** | Concisely modeling data and selecting factories in modern Java |
| Generics, collections, thread safety | **Not yet required** | Useful later when designing caches, registries, or resource management |

### Self-Check on the Three Most Important Concepts

**One: distinguishing a class from an interface.** You need to understand that `Button` can describe the capability to use a product, while `DarkButton` implements that capability:

```java
interface Button {
    String render();
}

final class DarkButton implements Button {
    @Override
    public String render() {
        return "Dark button";
    }
}
```

**Two: understanding polymorphism.** The assignment below is valid because `DarkButton` implements `Button`:

```java
Button button = new DarkButton();
System.out.println(button.render()); // Dark button
```

The variable `button` has **declared type** `Button`; the actual object has **runtime type** `DarkButton`. The `render()` method is invoked according to the object's implementation.

**Three: understanding constructor injection at a basic level.** A client can receive an interface via its constructor:

```java
final class Screen {
    private final Button button;

    Screen(Button button) {
        this.button = button;
    }

    void show() {
        System.out.println(button.render());
    }
}

// An external component selects the implementation:
Screen screen = new Screen(new DarkButton());
screen.show();
```

In Abstract Factory, the same idea applies to the **factory**: instead of passing a pre-built button, the client can receive a `GUIFactory` to request multiple products belonging to the same family when needed.

If you still find these three small examples difficult, review interfaces, constructors, and polymorphism before writing a factory with multiple methods.

## 4. Introductory Example: Two Product Families, One Client

The following example is self-contained and runs with **Java 17+**. It uses `Button` and `Checkbox` as **AbstractProduct**, `GUIFactory` as **AbstractFactory**, two concrete factories creating the Light/Dark families, and `SettingsScreen` as the client.

Place the entire code snippet in **`Demo.java`**:

```java
// AbstractProduct A
interface Button {
    String render();
}

// AbstractProduct B
interface Checkbox {
    String render();
}

// AbstractFactory
interface GUIFactory {
    Button createButton(String text);
    Checkbox createCheckbox(boolean checked);
}

// ConcreteProducts belonging to the Light family
record LightButton(String text) implements Button {
    @Override
    public String render() {
        return "Light button: " + text;
    }
}

record LightCheckbox(boolean checked) implements Checkbox {
    @Override
    public String render() {
        return "Light checkbox: " + checked;
    }
}

// ConcreteProducts belonging to the Dark family
record DarkButton(String text) implements Button {
    @Override
    public String render() {
        return "Dark button: " + text;
    }
}

record DarkCheckbox(boolean checked) implements Checkbox {
    @Override
    public String render() {
        return "Dark checkbox: " + checked;
    }
}

// Each ConcreteFactory creates all product types of the same family
final class LightGUIFactory implements GUIFactory {
    @Override
    public Button createButton(String text) {
        return new LightButton(text);
    }

    @Override
    public Checkbox createCheckbox(boolean checked) {
        return new LightCheckbox(checked);
    }
}

final class DarkGUIFactory implements GUIFactory {
    @Override
    public Button createButton(String text) {
        return new DarkButton(text);
    }

    @Override
    public Checkbox createCheckbox(boolean checked) {
        return new DarkCheckbox(checked);
    }
}

// Client only uses abstractions, does not know concrete product names
final class SettingsScreen {
    private final GUIFactory factory;

    SettingsScreen(GUIFactory factory) {
        this.factory = factory;
    }

    void show() {
        Button save = factory.createButton("Save");
        Checkbox notifications = factory.createCheckbox(true);
        System.out.println(save.render());
        System.out.println(notifications.render());
    }
}

// Application startup point decides the product family
public class Demo {
    public static void main(String[] args) {
        GUIFactory factory = new DarkGUIFactory();
        new SettingsScreen(factory).show();

        factory = new LightGUIFactory();
        new SettingsScreen(factory).show();
    }
}
```

Compile and run in the directory containing `Demo.java`:

```powershell
javac -encoding UTF-8 Demo.java
java Demo
```

Expected output:

```text
Dark button: Save
Dark checkbox: true
Light button: Save
Light checkbox: true
```

### Reading the Program by Role

1. `GUIFactory` declares **the two product types to create** via `createButton` and `createCheckbox`.
2. Both factory methods return **`Button`** and **`Checkbox`**, not forcing the client to know Light/Dark classes.
3. `DarkGUIFactory` returns `DarkButton` and `DarkCheckbox`; `LightGUIFactory` returns the two Light products.
4. `SettingsScreen` receives `GUIFactory` via its constructor, then uses those common methods to work.
5. `Demo.main` is **the factory selection point**. When switching from Dark to Light, the code of `SettingsScreen` remains unchanged.

```mermaid
flowchart LR
    M["Demo.main: select factory"] --> S["SettingsScreen"]
    S --> F["GUIFactory"]
    F -. "LightGUIFactory" .-> L["LightButton + LightCheckbox"]
    F -. "DarkGUIFactory" .-> D["DarkButton + DarkCheckbox"]
```

**What the example aims to demonstrate:** a single client can use multiple product families **without modifying product creation and usage calls**. In a larger program, the factory is selected based on configuration, runtime arguments, or a dependency injection mechanism; the client's role stays the same.

**Limitations of the example:** `render()` only returns a string; this is not code that creates graphical widgets. The `record` types in the example hold immutable data and the factory creates a new instance on each call. Abstract Factory does not require all concrete products to be `record`s, immutable, or always freshly allocated.

## 5. Core Questions to Answer During Learning

When reading the introductory example, pay attention to each of the following questions. They help distinguish understanding Java syntax from understanding **why the design pattern exists**.

### Why Not Let the Client Call `new`?

A very small application can certainly call constructors directly. Abstract Factory delivers value when there are **multiple families**, multiple related product types, and multiple clients needing those product suites. If each client chooses `new DarkButton` and `new DarkCheckbox` itself, adding a HighContrast family will require editing conditionals and constructors in many places.

With Abstract Factory, concrete class selection is centralized in concrete factories. Most clients work solely through existing contracts.

### Why Must There Also Be Product Interfaces?

Suppose `GUIFactory.createButton()` returned `DarkButton`. Then the client would still depend on the Dark class in its data type and API usage. Returning `Button` enables the client to use Light/Dark variants interchangeably with Java's type checking.

### Why Is It Called a Product *Family*?

A concrete factory must create products designed to **go together**. `DarkGUIFactory` returning `DarkButton` and `LightCheckbox` might still type-check in Java if both implement the product interfaces, yet violate UI consistency requirements. That is a bug in **the product family's business contract**, not a syntax error.

### When Is Abstract Factory Not Suitable?

If a program has only one product type, few variants, and no requirement to create a compatible product suite, using a constructor, a factory method, or a simple strategy may be easier to understand. Abstract Factory introduces extra interfaces and classes; the benefit must outweigh the need to swap product families.

### How Do Adding a New Family and Adding a New Product Type Differ?

With two types `Button` and `Checkbox`, adding a **HighContrast** family usually requires adding concrete products and one concrete factory. The `GUIFactory` contract and `SettingsScreen` code can remain unchanged.

Conversely, adding a **new product type** such as `Dialog` requires adding a product interface, a `createDialog()` method in `GUIFactory`, and concrete dialogs for each family. Existing concrete factories must also be updated. This is an important trade-off of the pattern that you will practice estimating.

## 6. Expected Learning Outcomes

Learning outcomes must be **observable and verifiable**. Upon completing this topic, you should achieve the following competencies:

| Code | Learning outcome | Verifiable evidence |
|---|---|---|
| **LO1 — Identify** | Distinguish product families, product types, and signals needing Abstract Factory | Draw the Light/Dark x Button/Checkbox matrix accurately; explain why products in a family must be compatible |
| **LO2 — Explain structure** | State the roles of AbstractFactory, ConcreteFactory, AbstractProduct, ConcreteProduct, and Client accurately | Label roles accurately for types in code or diagrams |
| **LO3 — Design contracts** | Write factory interfaces returning appropriate product interfaces | `GUIFactory` declares methods creating `Button` and `Checkbox`, without returning Light/Dark classes |
| **LO4 — Implement in Java** | Build at least two concrete factories, each creating all products belonging to one family | Java program compiles, runs, and produces consistent Light/Dark results |
| **LO5 — Refactor** | Convert client code choosing direct constructors into receiving a factory via abstraction | Client no longer has concrete product selection branches; before/after behavior is preserved |
| **LO6 — Extend** | Add a new product family without changing client logic | Add HighContrast and only change factory registration/selection if contracts still suffice |
| **LO7 — Verify** | Detect factories returning the wrong family or products violating contracts | Have tests checking right types, right family, outcomes, and state when needed |
| **LO8 — Evaluate** | Assess interface/class costs, lifecycles, and when not to use the pattern | Explain trade-offs when adding a family, adding a product type, or sharing instances |

You **do not need to memorize every class name in the examples**. What matters is being able to replace Button/Checkbox with another product suite (such as `QueryBuilder` and `TypeMapper` for each database system) and still properly apply the relationship **product type <-> product family <-> factory**.

## 7. Learning Roadmap and How to Self-Check Progress

A helpful learning sequence is:

1. **Understand the problem:** map out the families and product types; identify why clients should not pair concrete products themselves.
2. **Grasp the structure:** locate the role of each interface and class in the diagram, then trace a `factory.createButton(...)` call.
3. **Write one family:** implement all concrete products for the Dark family and the corresponding concrete factory.
4. **Write the second family:** add Light, keep the client unchanged, and verify substitutability.
5. **Practice refactoring:** start from a client with direct product creation conditionals; move factory selection outside.
6. **Extend and test:** add the HighContrast family, testing both valid and invalid inputs.
7. **Evaluate:** count the additional classes/interfaces, determine which objects need fresh creation or can be reused, and weigh whether the pattern is worthwhile.

You can self-assess at each milestone with a short question:

| After milestone | Self-check question |
|---|---|
| Understand the problem | In what role do `Button` and `DarkButton` differ? |
| Grasp the structure | `GUIFactory` is called by the client to create products, while what is `Button` used for? |
| Write a factory | If `DarkGUIFactory.createCheckbox()` returns `LightCheckbox`, what is wrong? |
| Refactor | Where in the application should `LightGUIFactory` or `DarkGUIFactory` be chosen? |
| Extend | Does adding a new family require editing `SettingsScreen`? Why or why not? |
| Evaluate | With a single product type and only one fixed family, is Abstract Factory needed? |

Do not use the number of classes created as the sole metric. A good design must also have **sound contracts, consistent families, easy testability, and clear dependency scopes**.

## 8. Diagnostic Warm-Up Exercises

Before diving deep, try these three short exercises on your own. They help gauge your current Java knowledge and understanding of the pattern.

### Exercise A — Read Code and Identify Roles

From the `Demo.java` example in section 4, name:

- One AbstractFactory.
- Two AbstractProducts.
- One ConcreteFactory.
- Two ConcreteProducts created by that factory.
- One Client that depends only on abstractions.

<details>
<summary>Suggested answer</summary>

- AbstractFactory: `GUIFactory`.
- AbstractProduct: `Button` and `Checkbox`.
- ConcreteFactory: `DarkGUIFactory`.
- ConcreteProduct: `DarkButton` and `DarkCheckbox`.
- Client: `SettingsScreen`.

</details>

### Exercise B — Check Java Understanding

Consider the snippet:

```java
GUIFactory factory = new DarkGUIFactory();
Button button = factory.createButton("OK");
System.out.println(button.render());
```

Answer: what are the declared types of `factory` and `button`? Which concrete classes are used when the program runs? Why is the call `button.render()` valid?

<details>
<summary>Suggested answer</summary>

- `factory` has declared type `GUIFactory`, but references `DarkGUIFactory`.
- `button` has declared type `Button`; in this example, the factory creates `DarkButton`.
- `render()` is a method declared in the product interface `Button`, so Java allows calling it without casting to `DarkButton`.

</details>

### Exercise C — Predict the Impact of Adding a Family

Suppose the system needs to add **HighContrast** with Button and Checkbox. List the expected new types and existing components that can remain unchanged.

<details>
<summary>Suggested answer</summary>

Following the structure of one implementation per matrix cell, three new types are needed: `HighContrastButton`, `HighContrastCheckbox`, and `HighContrastGUIFactory`. The interfaces `GUIFactory`, `Button`, `Checkbox`, along with `SettingsScreen` code, can stay unchanged; the configuration/factory selection point needs to know about the new HighContrast family.

</details>

## 9. Checklist Before Moving to Detailed Implementation

- [ ] I can distinguish a **product type** (`Button`) from a **variant belonging to a family** (`DarkButton`).
- [ ] I understand why a concrete factory must supply **all related products** belonging to the same family.
- [ ] I can read `interface`, `implements`, `@Override`, constructors, and method calls in Java.
- [ ] I understand a variable of type `GUIFactory` can reference `DarkGUIFactory` or `LightGUIFactory`.
- [ ] I understand why a factory interface should return **product interfaces**.
- [ ] I can identify where the **factory is selected** and where the **factory is used** in the example.
- [ ] I can explain one case where using Abstract Factory is helpful and one case where it may be overly complex.
- [ ] I know the expected learning outcomes are **runnable code, consistent contracts, testability, and explained trade-offs**.

**Remember:** The first step in learning Abstract Factory is not memorizing a UML template. Grasp **the product types**, **the compatible product families**, and **the two creation/usage contracts**: `GUIFactory` creates `Button` and `Checkbox`, while the client uses those products through interfaces. Once comfortable with classes, interfaces, and polymorphism in Java, you have the foundation to implement, extend, refactor, and evaluate Abstract Factory deliberately.
