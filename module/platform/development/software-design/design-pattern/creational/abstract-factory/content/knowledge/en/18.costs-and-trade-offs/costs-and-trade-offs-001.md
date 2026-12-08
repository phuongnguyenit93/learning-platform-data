# Evaluating Benefits in Consistency, Replaceability, and Dependency Isolation

**Abstract Factory** is a creational design pattern that provides a contract for creating **groups of related objects** without requiring the code that uses them to directly call concrete implementation classes. In the *Costs and Trade-offs* chapter, what needs to be evaluated is not merely the ability to create objects, but whether this mechanism makes the system **consistent**, **easy to replace**, and **less dependent on implementation details** enough to justify the additional classes and interfaces introduced.

These three benefits are closely related, yet not synonymous:

| Benefit | Question to answer | Expected outcome |
| --- | --- | --- |
| **Consistency** | Are objects that work together created according to a unified rule? | Limit mixing products from incompatible families |
| **Replaceability** | Can the system switch from product family A to B with minimal changes to business code? | Swap the factory provided to the client instead of modifying numerous instantiation sites |
| **Dependency isolation** | Does business code need to know concrete classes, libraries, or platforms? | Client depends on interfaces; code that selects and wires implementations is concentrated at the system boundary |

These are **conditional benefits**, not automatic guarantees of every program that has class names ending in `Factory`.

## 1. Context: choosing one product family for an entire screen

Consider an application that needs to display a **Button** and a **Checkbox** using either a Windows or macOS interface:

| Product family | Button type | Checkbox type |
| --- | --- | --- |
| Windows | WindowsButton | WindowsCheckbox |
| macOS | MacButton | MacCheckbox |

**Button** and **Checkbox** are two *abstract products*. The classes WindowsButton, MacButton, WindowsCheckbox, and MacCheckbox are *concrete products*. Each row in the table is a *product family*.

If the screen creates each component on its own across multiple places, variant-selection decisions can become scattered:

~~~java
// Example illustrating inconsistent pairing.
Button button = new WindowsButton();
Checkbox checkbox = new MacCheckbox();
~~~

The snippet may be valid in terms of data types, yet it violates the application's UI convention: the button uses the Windows style while the checkbox uses the macOS style. In another system, mixing families can even cause actual configuration or protocol errors. **Abstract Factory solves the problem at the time a set of products is created**, by making a single concrete factory responsible for providing the members of the same family.

## 2. First benefit: consistency across products

### 2.1. Mechanism that produces the benefit

An abstract factory declares operations for creating the product types that the client needs:

~~~java
interface GUIFactory {
    Button createButton();
    Checkbox createCheckbox();
}
~~~

A concrete factory for Windows implements **both methods** to return Windows variants; the concrete factory for macOS does the same for macOS. The client receives **one factory** and then uses that same factory to create related products.

As a result, the rule **"one screen uses one UI family"** is placed in a clear design location:

- The family-selection decision happens when providing `GUIFactory` to the screen.
- The sites creating Button and Checkbox both rely on the selected factory.
- When the initialization rule for a family needs to change, developers have one clear place of responsibility to inspect.

This reduces the risk of picking the wrong variant when a screen has many components or when platform-selection logic changes.

### 2.2. Scope of guarantee: consistency by implementation convention

It is important to distinguish **a design that encourages consistency** from **proving consistency via the type system**. The signature `Button createButton()` does not prevent a developer from writing incorrect code:

~~~java
// Violates the product-family convention, yet still compiles.
final class BrokenWindowsFactory implements GUIFactory {
    public Button createButton() {
        return new WindowsButton();
    }

    public Checkbox createCheckbox() {
        return new MacCheckbox();
    }
}
~~~

For the benefit to actually hold, the following are required:

1. Each concrete factory returns the exact set of variants according to its family's rules.
2. The client does not bypass the factory to directly instantiate or mix products from multiple factories.
3. Tests or configuration checks exist to verify that each factory creates compatible members.

**How to evaluate:** inspect the object-creation paths. If previously multiple places chose concrete classes on their own and now only one entry point selects the family, the ability to maintain consistency has increased. If the client still scatters `new WindowsButton()` calls, the benefit has not been achieved even though `GUIFactory` exists.

## 3. Second benefit: replacing an entire product family

### 3.1. Changing a configuration decision instead of changing business code

A client that only requires the `Button`, `Checkbox`, and `GUIFactory` contracts will not depend on whether the active family is Windows or macOS. When switching platforms, the application can supply a different concrete factory at the place where components are assembled (*composition root*).

~~~text
SettingsScreen(GUIFactory)
    + WindowsFactory  -> WindowsButton + WindowsCheckbox
    + MacFactory      -> MacButton     + MacCheckbox
~~~

The screen-rendering code remains unchanged when replacing the whole family. Factory selection can be based on configuration, platform, launch arguments, or a dependency injection mechanism.

### 3.2. What does "replacement" mean precisely?

Replaceability is understood as **swapping a set of implementations that share the same contract observable from the client side**. It does not mean all platform-specific features are identical, nor does it mean active objects can be swapped immediately at runtime without handling state.

For example, if `SettingsScreen` stores Button and Checkbox right in its constructor, switching families while the application is running may require recreating the screen or designing a state-update workflow. Abstract Factory **does not implement a hot-switching mechanism by itself**.

When a new family appears, such as Linux, the development team typically has to add `LinuxButton`, `LinuxCheckbox`, and `LinuxFactory`. Clients already using the interfaces can remain unchanged; however, **factory selection, packaging, and testing of the new family** still need to be updated.

**How to evaluate:** try adding a new family and count the places that must be edited. If the changes mainly stay within the family's implementations and the configuration step, while business code remains untouched, the replaceability goal has been met. If every screen has to add `if (platform == ...)`, the abstraction is not yet effective.

## 4. Third benefit: isolating dependencies on implementation details

### 4.1. Intentionally designed dependency direction

Without a factory, a screen may directly import platform-specific classes and instantiate them itself. When using Abstract Factory, the client can know only the interfaces:

~~~mermaid
flowchart LR
    Composition["Composition root: select family"] --> WindowsFactory["WindowsFactory"]
    Composition --> MacFactory["MacFactory"]
    Composition --> Client["SettingsScreen"]
    Client --> Contracts["GUIFactory, Button, Checkbox"]
    WindowsFactory -. "implements" .-> Contracts
    MacFactory -. "implements" .-> Contracts
    WindowsFactory --> WinProducts["WindowsButton, WindowsCheckbox"]
    MacFactory --> MacProducts["MacButton, MacCheckbox"]
    WinProducts -. "implements" .-> Contracts
    MacProducts -. "implements" .-> Contracts
~~~

This is an application of the **Dependency Inversion Principle**: high-level code uses abstract contracts instead of knowing concrete instantiation classes. Useful consequences:

- **Reduced cascading changes:** swapping UI libraries or implementations can be handled inside the corresponding concrete products and concrete factory.
- **Easier isolated testing:** a fake/stub factory can be passed into the client, avoiding the need for real UI components or services.
- **Clear integration boundaries:** vendor/platform selection code and business code are placed in distinct locations of responsibility.

However, **dependencies still exist at the wiring site and at runtime**. The application must still have the classes, libraries, and configuration needed to create WindowsButton or MacButton. Abstract Factory **does not eliminate** dependencies, initialization cost, or packaging requirements; it only keeps the client from having to know those details directly.

### 4.2. Dependency isolation is only effective when interfaces do not leak details

Suppose the `Button` interface returns `WindowsNativeHandle`. Even if the client never calls `new WindowsButton()`, the code using the interface still has to know a Windows-specific data type. In that case, dependency isolation is weakened.

A sound contract should express the client's shared needs, such as `render()`, `onClick()`, or a neutral data model. If APIs differ too deeply across platforms, the system may need an **Adapter** or an abstraction redesign; simply adding a factory will not solve it.

**How to evaluate:** inspect the client's imports, parameter types, return types, and module dependencies. Do these parts still depend directly on an SDK or concrete class? Can client tests run with a fake factory without loading platform libraries? This is clearer practical evidence than merely counting interfaces.

## 5. Complete Java example: three benefits in one design

The following program uses a single file `Main.java`. To make it easy to run standalone, `render()` returns a string rather than calling real windowing APIs. The code illustrates three exact points: **one factory creates a complete family**, **the client does not change when swapping the factory**, and **the client can be tested with a fake factory**.

~~~java
public class Main {
    // Contracts for the two product types.
    interface Button {
        String render();
    }

    interface Checkbox {
        String render();
    }

    // Abstract Factory: creates the entire set of related product types.
    interface GUIFactory {
        Button createButton();
        Checkbox createCheckbox();
    }

    // Variants of the Windows family.
    static final class WindowsButton implements Button {
        public String render() {
            return "[Windows] Button";
        }
    }

    static final class WindowsCheckbox implements Checkbox {
        public String render() {
            return "[Windows] Checkbox";
        }
    }

    // Variants of the macOS family.
    static final class MacButton implements Button {
        public String render() {
            return "[macOS] Button";
        }
    }

    static final class MacCheckbox implements Checkbox {
        public String render() {
            return "[macOS] Checkbox";
        }
    }

    // Each concrete factory provides a consistent family.
    static final class WindowsFactory implements GUIFactory {
        public Button createButton() {
            return new WindowsButton();
        }

        public Checkbox createCheckbox() {
            return new WindowsCheckbox();
        }
    }

    static final class MacFactory implements GUIFactory {
        public Button createButton() {
            return new MacButton();
        }

        public Checkbox createCheckbox() {
            return new MacCheckbox();
        }
    }

    // Client uses only the contracts; unaware of Windows/Mac classes.
    static final class SettingsScreen {
        private final Button button;
        private final Checkbox checkbox;

        SettingsScreen(GUIFactory factory) {
            this.button = factory.createButton();
            this.checkbox = factory.createCheckbox();
        }

        String render() {
            return button.render() + " | " + checkbox.render();
        }
    }

    // Fake factory usable without real variants.
    static final class FakeFactory implements GUIFactory {
        public Button createButton() {
            return () -> "[Test] Button";
        }

        public Checkbox createCheckbox() {
            return () -> "[Test] Checkbox";
        }
    }

    public static void main(String[] args) {
        // Composition root: one decision selects the entire family.
        GUIFactory factory = args.length > 0
                && "mac".equalsIgnoreCase(args[0])
                ? new MacFactory()
                : new WindowsFactory();

        System.out.println(new SettingsScreen(factory).render());
        System.out.println(new SettingsScreen(new FakeFactory()).render());
    }
}
~~~

Compile and run in the directory containing `Main.java`:

~~~text
javac Main.java
java Main
[Windows] Button | [Windows] Checkbox
[Test] Button | [Test] Checkbox

java Main mac
[macOS] Button | [macOS] Checkbox
[Test] Button | [Test] Checkbox
~~~

Relating the output to the three benefits:

1. **Consistency:** `WindowsFactory` always creates both Windows variants; `MacFactory` always creates both macOS variants. A `SettingsScreen` instance obtains its components from the exact factory passed in.
2. **Replaceability:** both runs use the exact same `SettingsScreen` code; only the `GUIFactory` selection in `main()` changes.
3. **Dependency isolation:** `SettingsScreen` declares fields of type `Button` and `Checkbox` and receives `GUIFactory`; `FakeFactory` demonstrates that the object-creation source can be swapped without modifying the client.

In real software, **automated tests** need to add assertions about behavior and same-family rules. The fact that the example prints the right strings only illustrates the dependency structure and does not prove the full quality or compatibility of a UI library.

## 6. Costs and trade-offs of Abstract Factory

The benefits come from having clear contracts and boundaries. Those very elements also increase design, development, and maintenance costs.

| Cost / trade-off | Cause | Impact to account for |
| --- | --- | --- |
| **More classes and interfaces** | Each type needs a contract; each family needs corresponding implementations and factory | Effort spent on naming, file organization, reading, and navigating code |
| **Hard to add new product types** | Abstract factory gains a new creation method | Every concrete factory must be updated to satisfy the new contract |
| **Risk of overly broad abstractions** | Grouping too many unrelated product types into one factory | Clients depend on a large interface, making implementation and testing harder |
| **Variant management overhead** | Each family may have its own implementation approach and compatibility constraints | Must test each family and valid configuration cases |
| **Difficulty expressing specific differences** | A shared interface only describes behavior supported by all families | May require Adapters, splitting interfaces, or accepting missing specialized features |
| **Increased startup configuration** | Must select and supply the factory at the composition root | Need to define lifecycle, usage scope, and invalid-configuration handling |

### 6.1. Adding a new family vs. adding a new type

Let `P` be the number of **product types** each family must support, and `F` be the number of **product families**. In a straightforward design with one concrete product class per (type, family) pair, there are roughly **`P × F` concrete product classes**, plus `P` product interfaces, one abstract factory, and `F` concrete factories. This is only an estimation model; the actual number of classes may differ due to reuse or combined implementations.

For example, with 3 types and 4 families, you may have to maintain 12 concrete product classes:

- **Adding a fifth family:** add at most 3 concrete products and 1 concrete factory (if the families share the same structure); existing interfaces do not necessarily change.
- **Adding a fourth type:** add a new type contract, a new creation method, and update **all 4 existing concrete factories**, along with their corresponding concrete implementations.

Therefore, Abstract Factory is usually suitable when **product types are relatively stable** while the system needs to **add or swap families**. When types change continuously and families are few, the cost of modifying the factory interface and all implementations may outweigh the benefits.

### 6.2. No automatic performance advantage by default

Calling a factory method is usually not a significant overhead compared to network connections, data queries, or UI rendering, yet that does not mean all implementations perform identically. A factory might perform configuration lookups, allocations, resource management, or expensive connection initialization. Only draw performance conclusions after measuring the application's **real execution paths**, especially when object creation occurs inside a hot loop.

### 6.3. Common misuse scenarios

- **Only one product type exists:** if you only need to create a `Logger` with a few variants, a simple factory, Factory Method, or direct dependency injection is usually easier to understand.
- **No group-consistency requirement exists:** if Button and Checkbox are chosen completely independently with no coordination rule, forcing them into the same factory can create artificial constraints.
- **Families do not share a reasonable contract:** for instance, two providers have vastly different transaction models or feature limits. Hiding differences behind a shared interface can lead to unsupported methods or runtime errors.
- **Clients still invoke concrete products everywhere:** adding a factory while business code continues calling `new` on platform classes forfeits most of the isolation and centralized family-selection benefits.

## 7. Evaluating benefits using project evidence

For a practical evaluation, an absolute score is not strictly necessary. It is best to start from **a typical change the project genuinely expects to make** and observe how the design responds.

| Criterion | How to check | Good sign | Sign to reconsider |
| --- | --- | --- | --- |
| **Consistency** | Review how a screen/service obtains related products | One factory creates the whole family; compatibility rules have tests | Products are chosen independently; code paths exist that mix families |
| **Replaceability** | Try adding a hypothetical family or swapping families via configuration | Mostly adding concrete products, concrete factory, and configuration | Must edit many clients and scatter additional platform conditionals |
| **Dependency isolation** | Inspect imports and interface signatures in business modules | Client references only contracts; using a fake factory is straightforward | Interfaces expose SDK types; client knows concrete class names |
| **Type-extension cost** | Simulate adding one product type to the set | Number of types is stable; updating factories is acceptable | Frequently having to expand the factory and update many families |
| **Complexity level** | Compare against simple factory / direct DI | Each abstraction has an easily explainable responsibility | Multiple forwarding layers just to create a single object |

**Evaluation example A — cross-platform UI application:** the application always needs to create Button, Checkbox, and Menu in the same style; new platforms are expected to be added. Abstract Factory is likely to deliver clear value: one factory selects the whole component suite, clients have low platform coupling, and adding a new family is relatively clean. The cost is appropriate when the number of component types does not fluctuate too often.

**Evaluation example B — service needing only one notification sender:** the system only selects one `NotificationSender` implementation (such as email or SMS) at startup and does not need to create other related products alongside it. The benefit of selecting a consistent product suite is virtually nonexistent; injecting `NotificationSender` directly or using a simple factory is usually less complex.

**Evaluation example C — multi-cloud provider integration:** each provider has a storage client and a queue client. A per-provider factory *can* help create a uniform client suite, yet differences in reliability, transactions, access permissions, and error handling must be clarified. If the shared interface hides differences that affect business logic, the isolation benefit is merely superficial. Adapters and carefully designed contracts may be needed before applying Abstract Factory.

### A short decision process

1. **List the product types** that the same client needs to coordinate; state the compatibility rules among them explicitly.
2. **List the families** expected to exist and how frequently families must be switched or added.
3. **Map the current instantiation flow** to see whether variant selection is scattered across multiple locations.
4. **Draft the abstract products and abstract factory** with the fewest methods that satisfy client needs.
5. **Dry-run two changes:** adding a family and adding a type; compare the number of places to edit, dependency coupling, and testing effort.
6. **Choose the simplest design that meets real constraints.** If there is no need to synchronously create multiple product types per family, Abstract Factory may not be the right choice.

## 8. Relationship with Dependency Injection, Factory Method, and Adapter

These three techniques can appear alongside Abstract Factory, yet they address different concerns:

| Technique | Focus | Relationship with Abstract Factory |
| --- | --- | --- |
| **Dependency Injection (DI)** | Supplying dependencies to an object from the outside | Can inject a `GUIFactory` into the client; DI does not dictate product-family structure itself |
| **Factory Method** | Placing creation of a single product type behind a method overridable by subclasses or implementations | Usually more suitable when the problem mainly revolves around one product type |
| **Adapter** | Converting the interface of an existing implementation into the contract the client needs | Can wrap platform SDKs into concrete products, keeping abstract products free of platform-specific types |

Abstract Factory focuses on **creating a suite of related products**, DI focuses on **how dependencies are supplied**, and Adapter focuses on **how interfaces are made compatible**. Combining their roles appropriately can reduce dependencies further than using a single pattern alone.

## 9. Practical conclusion

When evaluating Abstract Factory, keep in mind **three benefits corresponding to three conditions that must be verified**:

1. **Consistency:** each concrete factory must create products belonging to a valid family, and the client must use the same creation source for the related product suite.
2. **Replaceability:** the client must rely on shared contracts; switching families occurs mainly at the factory-selection or injection step.
3. **Dependency isolation:** contracts must not leak SDK or concrete implementation details; implementation dependencies are concentrated at the integration boundary.

In return, the system takes on additional interfaces, concrete factories, per-family implementations, and testing effort. **The benefits usually outweigh the costs when multiple product types must work together consistently, there are two or more families, and families are likely to change or be added.** If the requirement is simply creating a standalone object, a simpler design is usually easier to maintain.
