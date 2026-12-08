# Role of AbstractFactory in Declaring Product Creation Methods

## 1. Problem Statement: The Client Needs to Know *What Can Be Created*, Not *Which Class Creates It*

In **Abstract Factory**, an application often needs to create **a group of related products** that have multiple implementation variants. For example, a UI application might need both a `Button` and a `Checkbox` in Windows or macOS style. Each style of button and checkbox has a different way of being built, while the screen that uses them only needs to know what behaviors they support.

| Product Role | Windows Family | macOS Family |
| --- | --- | --- |
| `Button` | `WindowsButton` | `MacButton` |
| `Checkbox` | `WindowsCheckbox` | `MacCheckbox` |

If the screen code directly calls `new WindowsButton()`, `new MacCheckbox()`, or writes conditional logic to choose each class itself, the screen must know platform-specific details. Every time a variant changes, all places where products are instantiated risk having to be modified. In particular, two products on the same screen could accidentally come from **two incompatible families**.

**The core role of `AbstractFactory` is to declare a set of product creation methods as a unified contract.** The client knows the *abstract product types* it can request and how to call them; choosing the concrete class and constructing the products is the responsibility of the concrete factory.

## 2. What Does AbstractFactory Declare?

An `AbstractFactory` is typically an interface or abstract class that declares **one creation method for each product role** that needs to be supported:

```java
interface Button {
    String render();
}

interface Checkbox {
    String render();
}

interface UIFactory {
    Button createButton();
    Checkbox createCheckbox();
}
```

In the contract above:

- `createButton()` declares the capability to provide a product belonging to the `Button` role.
- `createCheckbox()` declares the capability to provide a product belonging to the `Checkbox` role.
- The return type is an **abstract product interface**. The client does not need to know whether the actual object is `WindowsButton` or `MacButton`.
- `UIFactory` only specifies *the creation operations that every family must provide*. It does not directly decide which constructor or implementation class is used.

You can think of this contract as a **catalog of product creation capabilities**: factories implement the same catalog, but each factory provides a specific product family.

A distinction to note: `Button` and `Checkbox` describe **the behavior of products after they are created**; `UIFactory` describes **how the client requests those products**. They are abstract types with different responsibilities.

### Why Are There Usually Multiple Creation Methods?

A product family can include multiple roles that must operate consistently together. If only `createButton()` were declared, the client would still have to decide how to create `Checkbox` itself; the responsibility of instantiating the product family would not yet be consolidated into one place. When `UIFactory` declares both methods, the client can obtain the necessary products from **the same factory**.

The number of methods depends on the number of product roles the business logic actually needs, not on the number of families: with two roles (`Button`, `Checkbox`) and three families (Windows, macOS, Linux), the contract typically still has **two creation methods**; the three concrete factories implement them respectively.

## 3. Position in Structure and Collaboration

Participating components:

| Component | Responsibility |
| --- | --- |
| **AbstractFactory** (`UIFactory`) | Declares the `createButton()` and `createCheckbox()` methods; specifies abstract return types. |
| **ConcreteFactory** (`WindowsFactory`, `MacFactory`) | Implements each method, selecting and instantiating products belonging to the same family. |
| **AbstractProduct** (`Button`, `Checkbox`) | Declares the operations that the client can perform on the returned products. |
| **ConcreteProduct** (`WindowsButton`, `MacCheckbox`...) | Provides the actual product behavior for each family. |
| **Client** (`CheckoutScreen`) | Holds a reference to `UIFactory`, calls creation methods, and works with `Button` and `Checkbox` through their interfaces. |

```mermaid
classDiagram
    class UIFactory {
        <<interface>>
        +createButton() Button
        +createCheckbox() Checkbox
    }
    class Button {
        <<interface>>
        +render() String
    }
    class Checkbox {
        <<interface>>
        +render() String
    }
    class WindowsFactory {
        +createButton() Button
        +createCheckbox() Checkbox
    }
    class MacFactory {
        +createButton() Button
        +createCheckbox() Checkbox
    }
    class WindowsButton
    class WindowsCheckbox
    class MacButton
    class MacCheckbox
    class CheckoutScreen

    UIFactory <|.. WindowsFactory
    UIFactory <|.. MacFactory
    Button <|.. WindowsButton
    Button <|.. MacButton
    Checkbox <|.. WindowsCheckbox
    Checkbox <|.. MacCheckbox
    WindowsFactory ..> WindowsButton : creates
    WindowsFactory ..> WindowsCheckbox : creates
    MacFactory ..> MacButton : creates
    MacFactory ..> MacCheckbox : creates
    CheckoutScreen ..> UIFactory : requests products
    CheckoutScreen ..> Button : uses
    CheckoutScreen ..> Checkbox : uses
```

The arrow from the client to `UIFactory` represents **dependency on the contract**. The `creates` arrows represent **the instantiation responsibility of the concrete factory**. The client does not need to depend directly on `WindowsButton`, `MacCheckbox`, or their constructors.

A typical collaboration sequence:

1. Configuration/startup code selects a concrete factory, such as `WindowsFactory`, and provides that object to `CheckoutScreen` as type `UIFactory`.
2. `CheckoutScreen` calls `factory.createButton()` and `factory.createCheckbox()` through the contract.
3. `WindowsFactory` creates `WindowsButton` and `WindowsCheckbox`, then returns them as `Button` and `Checkbox`.
4. `CheckoutScreen` uses the operations on `Button`/`Checkbox`; it does not have to check which platform the products belong to.

Thus, **the decision of which product family to choose** is placed outside the code that uses the products. The factory acts as a bridge between the client's **abstract request** and the **concrete objects** created.

## 4. Complete Java Example

The code below illustrates the contract that declares creation methods and how the client uses a consistent product family. The `render()` methods return strings to make it easy to run and test; in a real application, they could draw UI components or call UI APIs.

```java
// Save as AbstractFactoryDemo.java
public class AbstractFactoryDemo {

    // AbstractProduct: behavior that the client uses
    interface Button {
        String render();
    }

    interface Checkbox {
        String render();
    }

    // AbstractFactory: catalog of product creation methods
    interface UIFactory {
        Button createButton();
        Checkbox createCheckbox();
    }

    // ConcreteProducts of the Windows family
    static class WindowsButton implements Button {
        @Override
        public String render() {
            return "Windows button";
        }
    }

    static class WindowsCheckbox implements Checkbox {
        @Override
        public String render() {
            return "Windows checkbox";
        }
    }

    // ConcreteProducts of the macOS family
    static class MacButton implements Button {
        @Override
        public String render() {
            return "Mac button";
        }
    }

    static class MacCheckbox implements Checkbox {
        @Override
        public String render() {
            return "Mac checkbox";
        }
    }

    // Each ConcreteFactory implements the entire contract
    static class WindowsFactory implements UIFactory {
        @Override
        public Button createButton() {
            return new WindowsButton();
        }

        @Override
        public Checkbox createCheckbox() {
            return new WindowsCheckbox();
        }
    }

    static class MacFactory implements UIFactory {
        @Override
        public Button createButton() {
            return new MacButton();
        }

        @Override
        public Checkbox createCheckbox() {
            return new MacCheckbox();
        }
    }

    // Client depends only on interfaces
    static class CheckoutScreen {
        private final Button payButton;
        private final Checkbox agreeCheckbox;

        CheckoutScreen(UIFactory factory) {
            this.payButton = factory.createButton();
            this.agreeCheckbox = factory.createCheckbox();
        }

        void render() {
            System.out.println(payButton.render());
            System.out.println(agreeCheckbox.render());
        }
    }

    public static void main(String[] args) {
        UIFactory factory = new WindowsFactory();
        new CheckoutScreen(factory).render();

        // Only replace the factory passed to the client:
        UIFactory anotherFactory = new MacFactory();
        new CheckoutScreen(anotherFactory).render();
    }
}
```

Run with `javac AbstractFactoryDemo.java` then `java AbstractFactoryDemo`. Output:

```text
Windows button
Windows checkbox
Mac button
Mac checkbox
```

Observe two points:

- The constructor `CheckoutScreen(UIFactory factory)` has no `isWindows` parameter, `switch` branch by OS, or `new` calls for concrete product classes.
- When given `WindowsFactory`, both creation calls return Windows products; when given `MacFactory`, both creation calls return macOS products. **The client remains unchanged**; only the factory supplied to it changes.

Here, `UIFactory` is where **the methods are declared**, `WindowsFactory`/`MacFactory` is where **creation is implemented**, and `CheckoutScreen` is where **the results are consumed**.

## 5. Design Rules for Creation Method Contracts

### 5.1. Name Methods by Product Role, Return Types by Abstraction

Prefer `createButton(): Button` over `createWindowsButton(): WindowsButton` in `UIFactory`. The latter tightly couples the shared contract to a specific family and forces the client to know the platform, going against the purpose of the pattern.

Method names should clearly indicate the product the client requests (`createButton`, `createCheckbox`, `createConnection`, `createTransaction`...), while the actual object is decided by the concrete factory.

### 5.2. Every Concrete Factory Must Fulfill the Same Method Catalog

If the contract declares two methods, each concrete factory must implement both. This allows the client to swap `WindowsFactory` for `MacFactory` without changing the list of product creation calls.

A sign of inconsistent design is a concrete factory that only supports a few methods and throws `UnsupportedOperationException` for the rest. In that case, the two factories **can no longer be substituted for one another** in every context promised by the contract; the product family boundaries and interface scope should be reviewed.

### 5.3. Concrete Factories Are Responsible for Family Consistency

The `UIFactory` contract only declares the return types. Java's type system guarantees that `createButton()` returns a `Button`, **it does not automatically prove** that every product created by the same factory belongs to a compatible family. That is a design convention enforced by the concrete factory—for instance, `WindowsFactory` must create both `WindowsButton` and `WindowsCheckbox`.

Example to avoid:

```java
class BrokenWindowsFactory implements UIFactory {
    public Button createButton() {
        return new WindowsButton();
    }

    public Checkbox createCheckbox() {
        return new MacCheckbox(); // Mixes two families, even though it is valid in Java types
    }
}
```

Therefore, when adding or maintaining a concrete factory, check **the entire set of products it creates**, not just each method in isolation.

### 5.4. "Creating" Means Supplying a Product, Not Necessarily Calling `new` Every Time

Simple examples use constructors, but a concrete factory can also configure objects, retrieve from a cache, use an object pool, or delegate to another creation component. The contract may simply promise that the client receives an appropriate product. Whether a new object is created on every call is part of lifecycle semantics that should be clarified if the client depends on it.

### 5.5. Understand the Cost of Extending the Contract

- **Adding a product family** (such as `LinuxFactory`): create the Linux concrete products and implement the already-declared methods; `CheckoutScreen` code usually does not change.
- **Adding a product role** (such as `Slider`): you must add `createSlider()` to `UIFactory` and update *every* concrete factory. Therefore, Abstract Factory is better suited when the list of product roles is relatively stable.

## 6. Distinguishing Easily Confused Contracts

| Design Approach | What Does the Client Know? | Consequence |
| --- | --- | --- |
| Client calls `new WindowsButton()` directly | Knows the concrete product class | Client is coupled to the Windows family. |
| A single `create(type)` method taking an arbitrary string and returning `Object` | Knows product type codes, may need type casting | Loses some clarity and type safety for each role. |
| `UIFactory` declares `createButton(): Button` and `createCheckbox(): Checkbox` | Knows product roles and return types | Client can request an entire family through one stable contract. |

**Abstract Factory differs from Factory Method in structural focus:** Abstract Factory represents a *contract for providing a family of related products*, usually with multiple creation methods; Factory Method focuses on *a single creation operation that can be overridden by subclasses*. A concrete factory can still use Factory Method techniques internally.

## 7. Self-Check When Reading a Design

Suppose a team is building a report export tool with two roles, `ReportHeader` and `ReportBody`, needing support for PDF and HTML families. An Abstract Factory design might declare:

```java
interface ReportFactory {
    ReportHeader createHeader();
    ReportBody createBody();
}
```

`PdfReportFactory` and `HtmlReportFactory` each implement both methods. The report generation code receives `ReportFactory`, creates the header/body, and assembles them through the product interfaces.

When evaluating that design, answer three questions:

1. **Which roles does the client need?** Does each required role have an appropriate creation method and abstract return type?
2. **Who decides the concrete classes?** Are `PdfHeader`/`HtmlBody` instantiation calls still scattered inside the client?
3. **Who ensures a consistent family?** Does each concrete factory supply all roles belonging to its own variant?

If the answers are **the AbstractFactory contract**, **the concrete factory**, and **the concrete factory** respectively, the boundaries of responsibility are clear.

## Key Takeaways

`AbstractFactory` declares **the product creation methods that the client is allowed to call**, with **return types being AbstractProduct**. `ConcreteFactory` implements those methods to provide **a compatible family of ConcreteProducts**. As a result, the client works through interfaces and can switch product families by receiving a different factory, while the product-consuming logic does not depend on implementation classes.
