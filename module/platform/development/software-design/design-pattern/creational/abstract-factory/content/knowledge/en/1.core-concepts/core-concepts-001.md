# Abstract Factory Concept and the Goal of Creating Families of Related Objects

## 1. The Problem That Leads to Abstract Factory

Suppose a booking application has two UI themes: **Light** and **Dark**. Each theme consists of multiple components such as buttons, dialogs, and notification bars. When a user selects the Dark theme, the components that appear together must have the Dark style; a Dark button next to a Light dialog is an inconsistent combination.

If the code of each screen chooses concrete classes on its own, object creation logic can become scattered:

~~~java
Button button = darkMode ? new DarkButton() : new LightButton();
Dialog dialog = darkMode ? new DarkDialog() : new LightDialog();
~~~

Those two lines still work in a small example. However, when the application has many screens, many component types, and adds a high-contrast mode, each place has to know about the concrete classes and repeat the variant selection rule. One screen might accidentally create a `DarkButton` together with a `LightDialog`.

**Abstract Factory** solves this problem by placing the creation of **a family of related objects** into a single creation contract. The consuming code only selects or receives **one appropriate factory**, and then asks that factory to create the needed components.

## 2. What Is Abstract Factory?

**Abstract Factory** is a design pattern belonging to the **Creational Design Patterns** group. This pattern provides **an interface for creating families of related or dependent objects without requiring consuming code to specify their concrete classes directly**.

There are three main ideas in the definition:

1. **Create objects through a contract:** the consuming side calls methods such as `createButton()` and `createDialog()` on the `UIFactory` interface, instead of calling `new LightButton()` everywhere itself.
2. **Create by family:** a concrete factory produces product types belonging to the same variant, for example `LightUIFactory` creates `LightButton` and `LightDialog`.
3. **Hide implementation classes from consuming code:** the screen works with `Button`, `Dialog`, and `UIFactory`; the concrete classes are decided in the configuration or application startup part.

The word *abstract* refers to **the product creation contract**: the consuming class knows **which product types** the factory can create, without needing to know **the exact class that will be instantiated**. The concrete factory still contains the real instantiation logic.

### 2.1. Distinguishing "Product Type" and "Product Family"

These two concepts are easy to confuse:

- **Product type:** the role or contract of an object, such as `Button` or `Dialog`.
- **Variant:** a way of implementing a product type, such as `LightButton` or `DarkButton`.
- **Product family:** a set of variants of **multiple product types** designed to be used together, such as `LightButton` + `LightDialog`.

| Product type | Light family | Dark family |
| --- | --- | --- |
| `Button` | `LightButton` | `DarkButton` |
| `Dialog` | `LightDialog` | `DarkDialog` |
| Factory creating the whole family | `LightUIFactory` | `DarkUIFactory` |

**The most important goal:** when a screen obtains both `Button` and `Dialog` from the same chosen factory, they belong to the same family. This pattern helps **organize and maintain compatibility/consistency among related objects**, rather than simply replacing `new` with another function.

"Related" can mean the same UI theme, the same operating system, the same provider, or the same protocol suite. "Dependent" can mean the products must be compatible in format, configuration, or how they coordinate. Products **do not have to** reference each other directly in source code.

## 3. Roles in the Abstract Factory Structure

| Role | Responsibility | Example |
| --- | --- | --- |
| **Abstract Factory** | Declares creation methods for each product *type* in the family | `UIFactory` with `createButton()`, `createDialog()` |
| **Concrete Factory** | Decides the concrete variant for **every** product type the factory supports | `LightUIFactory`, `DarkUIFactory` |
| **Abstract Product** | The interface seen by consuming code | `Button`, `Dialog` |
| **Concrete Product** | Implements the behavior of each variant | `LightButton`, `DarkDialog`, ... |
| **Client** | Receives the factory and uses products through their interfaces | `Screen` |
| **Composition root** | Selects the concrete factory once based on configuration/context | `main` method, where dependency injection is configured |

Diagram illustrating the main relationships:

~~~mermaid
flowchart TB
    Client["Screen (client)"] --> AbstractFactory["UIFactory"]
    AbstractFactory -. "implemented by" .-> LightFactory["LightUIFactory"]
    AbstractFactory -. "implemented by" .-> DarkFactory["DarkUIFactory"]
    LightFactory --> LightButton["LightButton : Button"]
    LightFactory --> LightDialog["LightDialog : Dialog"]
    DarkFactory --> DarkButton["DarkButton : Button"]
    DarkFactory --> DarkDialog["DarkDialog : Dialog"]
~~~

The diagram shows that each concrete factory knows which products it must create. The `Screen` code only depends on the `UIFactory` contract; it does not need to branch by Light/Dark.

## 4. Complete Java Example: Creating a Theme-Consistent UI

The following example uses a single file `AbstractFactoryDemo.java`, compilable with standard Java. To focus on the design pattern, the `render()` method simply prints simulated text instead of displaying a real GUI.

~~~java
// Abstract Product 1
interface Button {
    void render();
}

// Abstract Product 2
interface Dialog {
    void render();
}

// Abstract Factory: declares the product types in a family
interface UIFactory {
    Button createButton();
    Dialog createDialog();
}

// Products belonging to the Light family
class LightButton implements Button {
    @Override
    public void render() {
        System.out.println("Button: LIGHT theme");
    }
}

class LightDialog implements Dialog {
    @Override
    public void render() {
        System.out.println("Dialog: LIGHT theme");
    }
}

// Products belonging to the Dark family
class DarkButton implements Button {
    @Override
    public void render() {
        System.out.println("Button: DARK theme");
    }
}

class DarkDialog implements Dialog {
    @Override
    public void render() {
        System.out.println("Dialog: DARK theme");
    }
}

// Concrete Factory 1: always creates Light family products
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

// Concrete Factory 2: always creates Dark family products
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

// Client: does not reference LightButton, DarkButton, ...
class Screen {
    private final Button button;
    private final Dialog dialog;

    Screen(UIFactory factory) {
        this.button = factory.createButton();
        this.dialog = factory.createDialog();
    }

    void render() {
        button.render();
        dialog.render();
    }
}

public class AbstractFactoryDemo {
    public static void main(String[] args) {
        // Composition root: choose a product family for the screen.
        boolean darkMode =
                args.length > 0 && "dark".equalsIgnoreCase(args[0]);

        UIFactory factory = darkMode
                ? new DarkUIFactory()
                : new LightUIFactory();

        Screen screen = new Screen(factory);
        screen.render();
    }
}
~~~

Compile and run in the directory containing the file:

~~~bash
javac -encoding UTF-8 AbstractFactoryDemo.java
java AbstractFactoryDemo
java AbstractFactoryDemo dark
~~~

The two runs print, respectively:

~~~text
Button: LIGHT theme
Dialog: LIGHT theme

Button: DARK theme
Dialog: DARK theme
~~~

### 4.1. Step-by-Step Execution Flow

1. `main` reads the argument and creates one of the two concrete factories. **This is the place that knows about Light/Dark.**
2. `Screen` only receives `UIFactory`; it does not know whether that factory is `LightUIFactory` or `DarkUIFactory`.
3. `Screen` calls `factory.createButton()` and `factory.createDialog()`.
4. The concrete factory returns two objects of the same family, yet the types that `Screen` uses remain only `Button` and `Dialog`.
5. `Screen` calls `render()` through the product interfaces. The actual behavior is defined by each concrete product.

**Observation on separation:** the authority to **select the family** belongs to the application assembly layer; the authority to **select classes within the family** belongs to the concrete factory; the authority to **use the products** belongs to the client. This division reduces the coupling of business code to concrete instantiation classes.

### 4.2. Why Not Let `Screen` Call `new` Directly?

When a screen creates `LightButton` or `DarkDialog` itself, it must know both *the family selection rule* and *the implementation classes*. If there are dozens of screens, that rule is duplicated and easily becomes out of sync. With Abstract Factory, you only need to pass the right factory into each screen; adding or replacing a family does not require modifying usage logic inside `Screen`.

From a design standpoint, `Screen` depends on **abstractions** (`UIFactory`, `Button`, `Dialog`), which aligns with the Dependency Inversion Principle. Passing the factory via the constructor also makes testing easier, since a fake factory can be provided to observe how the client interacts with the products.

## 5. Design Goals Targeted by Abstract Factory

### 5.1. Ensuring Consistency When Creating Multiple Related Products

A system often has rules such as: **components appearing together must belong to the same platform or configuration set**. Grouping the creation methods for those components into a single factory expresses this rule clearly in the API.

However, Abstract Factory **does not automatically and absolutely prevent** creating the wrong family: code elsewhere can still call constructors directly if access permissions allow, and a poorly written concrete factory can still return a product from another family. Consistency comes from **the client sharing a single factory** and from implementing the factory faithfully to its contract.

### 5.2. Reducing Coupling to Concrete Classes

The client uses product interfaces, so it does not need to change whenever `LightButton` is replaced by another implementation that still adheres to `Button`. Concrete class selection is concentrated at the initialization or configuration point.

### 5.3. Swapping an Entire Suite of Behavior by Switching the Factory

To switch from Light to Dark, the example above only needs to change the `UIFactory` object supplied to **newly created screens**. `Screen` still uses the exact same two methods and data types.

Note: once `Screen` has been created and its products stored in fields, changing the `factory` variable elsewhere **does not automatically transform existing objects**. To change the theme of an already displayed UI, the application needs to recreate the products/screen or design an additional state-update mechanism. Abstract Factory only controls **instantiation**; it does not automatically manage lifecycle or UI updates.

### 5.4. Consolidating Initialization Rules in One Place

Beyond calling constructors, a concrete factory can handle default configurations or pass dependencies required for the products to be compatible. Thus, updating rules for an entire family happens centrally, provided the factory is not turned into a class overloaded with too many unrelated responsibilities.

## 6. When to Use It and When Not To?

**Consider Abstract Factory when:**

- There are **at least two related product types** commonly created and used together, such as `Button` and `Dialog`.
- There are **multiple families/variants** of those product types, such as Light/Dark, Windows/macOS, or component sets by provider.
- You need to switch an entire family based on configuration, runtime environment, customer, or platform.
- You want consuming code to remain stable even as concrete implementation classes change.

**Abstract Factory is not yet needed when:**

- There is only one simple object type, or no true concept of a "family".
- The number of variants is very small and instantiation is cleanly managed in one small place.
- Creating multiple interfaces and factories makes the structure more complex than the benefit gained.

Do not apply it simply because a system has many classes. The core signal is that **a single configuration decision must govern the creation of a set of related products**.

## 7. Two Extension Axes and Important Trade-offs

### 7.1. Adding a New Family Is Usually Straightforward

If adding a **High Contrast** theme, you can add `HighContrastButton`, `HighContrastDialog`, and `HighContrastUIFactory`, then update where the factory is chosen. Client classes like `Screen` do not need to change if they continue using only `Button` and `Dialog`.

This is a prominent benefit: **easy to extend along the axis of adding product variants/families**.

### 7.2. Adding a New *Product Type* Is Usually Costly

Suppose every family needs to add `Checkbox`. You must:

1. Define the `Checkbox` interface.
2. Add `createCheckbox()` to `UIFactory`.
3. Write `LightCheckbox`, `DarkCheckbox`, and implement the new method in **every** existing concrete factory.

Thus, Abstract Factory is **hard to extend along the axis of adding product types** because the abstract factory contract and every concrete factory must change. This is a natural trade-off of grouping multiple object creation methods into one shared interface.

If the set of product types changes continuously, consider an alternative design or split into smaller factories along clear responsibility boundaries.

## 8. Distinguishing from Similar Creation Approaches

| Approach | Focus | Key Distinction |
| --- | --- | --- |
| **Direct constructor** | Creates a concrete instance | The client usually knows concrete class names and may combine variants inconsistently |
| **Simple Factory** (a common organizational idiom, not on the official GoF list) | Chooses implementation class based on a parameter | Usually returns one product type; may end up containing many branches for both types and variants |
| **Factory Method** | Defines a product creation method and lets subclasses decide how to create it | Usually centers on **one creation method**, whereas Abstract Factory encapsulates **multiple creation methods for a product family** |
| **Abstract Factory** | Creates an entire set of compatible product types via a shared contract | The client selects/receives a concrete factory and uses all products via abstractions |
| **Builder** | Assembles a complex object step by step / by configuration | Mainly handles **the construction process of a single object**, not necessarily creating multiple product types in the same family |

Factory Method and Abstract Factory **can be combined**: the `createButton()` and `createDialog()` methods in a concrete factory can be implemented via factory methods. They are not mutually exclusive choices.

## 9. Common Misconceptions

**"Abstract Factory must create every object immediately."** No. The factory only defines which methods can create products; the client calls whichever method it needs when needed. In the example, `Screen` proactively creates both products in its constructor, but that is `Screen`'s choice, not a mandatory rule of the pattern.

**"Products in the same family must share the same interface."** No. `Button` and `Dialog` are **two different product types**. Only *variants of the same type* adhere to the same interface: `LightButton` and `DarkButton` are both `Button`.

**"Just having a factory means you are using Abstract Factory."** Not necessarily. If the factory only creates one product type, there is usually no family-level design benefit yet. The pattern's value emerges clearly when a factory must coordinate **multiple compatible product types**.

**"Abstract Factory eliminates all Light/Dark conditionals."** No. The family selection condition still exists at the **assembly boundary**, such as `main`, environment configuration, or a dependency injection container. The improvement is that the condition is not duplicated inside each client.

**"The factory automatically guarantees two products match."** The pattern expresses that rule in the design structure; developers still need to implement concrete factories consistently and may add tests for coordination rules.

## 10. Core Takeaways

Abstract Factory answers the question: **"How can we create multiple types of objects belonging to the same family while keeping consuming code unaware of the concrete implementation classes?"**

In the example, `UIFactory` is the contract for creating `Button` and `Dialog`; `LightUIFactory` and `DarkUIFactory` are two ways of creating **the same set of product types**, but with their corresponding variants. When passing a factory into `Screen`, the application selects the whole family without making `Screen` depend on Light or Dark.

Remember the two decision points: **swapping a whole family is easy by changing the factory**, while **adding a new product type requires updating every factory**. When business requirements truly prioritize compatibility among multiple products, this trade-off usually yields a structure that is easier to understand and maintain.
