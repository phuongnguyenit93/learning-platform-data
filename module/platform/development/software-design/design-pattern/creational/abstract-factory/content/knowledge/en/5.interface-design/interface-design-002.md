# Designing Factory Interfaces with Product Interface Return Types

## Lesson Objectives

In the **Abstract Factory** pattern from the *Creational Design Patterns* group, clients need to create **families of related objects** without knowing their concrete implementation classes. The decisive point in API design is: **factory interface methods return product interfaces**, so clients work through a stable contract.

After this lesson, you will be able to:

- Distinguish **factory interface**, **product interface**, **concrete factory**, and **concrete product**.
- Declare factory methods with appropriate abstraction return types instead of concrete class names or `Object`.
- Design a product family with consistent methods; swap the entire family simply by swapping the factory.
- Spot mistakes that leak implementation details and interface changes that affect all factories.

## 1. Two Layers of Abstraction in Abstract Factory

Consider an application that switches its UI between **Light** and **Dark** modes. Each mode provides a compatible suite of products: `Button` and `Checkbox`.

This design has **two kinds of interfaces with two different responsibilities**:

| Component | Role | Question to answer |
|---|---|---|
| **Product interface** (`Button`, `Checkbox`) | Defines the behavior that clients use on each product | “What can a button/checkbox do?” |
| **Factory interface** (`UiFactory`) | Defines the product types a factory can supply | “How do I request a button or checkbox from the same family?” |
| **Concrete product** (`LightButton`, `DarkCheckbox`, ...) | Implements the product interface behavior for one variant | “How does a Light or Dark button/checkbox behave?” |
| **Concrete factory** (`LightUiFactory`, `DarkUiFactory`) | Creates concrete products **belonging to the same family** | “Which objects should be returned in Dark mode?” |

The relationships to preserve:

```mermaid
flowchart TB
    C["Client knows only UiFactory, Button, Checkbox"]
    C -->|"calls createButton(), createCheckbox()"| A["UiFactory (factory interface)"]
    A -. "implements" .-> L["LightUiFactory"]
    A -. "implements" .-> D["DarkUiFactory"]
    L --> LB["LightButton implements Button"]
    L --> LC["LightCheckbox implements Checkbox"]
    D --> DB["DarkButton implements Button"]
    D --> DC["DarkCheckbox implements Checkbox"]
```

The client calls `UiFactory.createButton(...)` and receives a **`Button`**. The Light factory can create `LightButton`, while the Dark factory creates `DarkButton`. Both share the same `Button` API, so the client does not need to know which class was used.

These are the two key boundaries:

1. **Object-creation boundary:** the client depends on `UiFactory`, while choosing concrete products stays inside concrete factories.
2. **Object-usage boundary:** the client depends on `Button`/`Checkbox`, while rendering and implementation details stay inside concrete products.

If you only abstract the creation step while still returning concrete classes, the client remains coupled to implementations at the usage step.

## 2. Writing a Factory Interface That Returns Product Interfaces

First, identify the behavior the client actually needs from each product:

```java
interface Button {
    String render();
}

interface Checkbox {
    String render();
}
```

Both product interfaces happen to have `render()` in this example because both need to be represented, but **there is no requirement that every product interface share the same methods**. In a real system, `Button` may have click behavior while `Checkbox` has its own state-checking behavior. Each interface should describe the exact role of that product type.

Next, declare the **factory interface**:

```java
interface UiFactory {
    Button createButton(String label);
    Checkbox createCheckbox(boolean checked);
}
```

Pay attention to the **return types**:

- `createButton(...)` returns **`Button`**, not `LightButton` or `DarkButton`.
- `createCheckbox(...)` returns **`Checkbox`**, not `LightCheckbox` or `DarkCheckbox`.
- `UiFactory` has no `theme` parameter on each method: **the chosen concrete factory** already determines the Light or Dark family.

Each method clearly states the *product type* and the *inputs needed to build the product*. Clients can call the factory safely at compile time: Java knows `createButton()` returns `Button` and which behaviors are available on `Button`.

### Why Not Return Concrete Classes?

The following design defeats the goal of substituting product families:

```java
// Design to avoid for multi-family abstract factories:
interface BadUiFactory {
    LightButton createButton(String label);
    LightCheckbox createCheckbox(boolean checked);
}
```

When switching to the Dark family, the client still sees `LightButton` and `LightCheckbox` in the API. Developers may be forced to change types, cast, or alter client logic just to change the theme.

Returning `Object` does not solve the problem either:

```java
// Also avoid:
interface WeakUiFactory {
    Object createButton(String label);
}
```

With `Object`, the client loses product-specific methods and must perform type checks or casts; errors may only surface at runtime. **Product interfaces are the just-right abstraction:** they hide concrete classes while preserving a clear contract.

## 3. Complete Java Example: One Interface, Two Product Families

All of the following code can be placed in **`Demo.java`**, using Java 17 or higher. To keep the focus on interface design, `render()` returns a string simulating the UI; the example does not depend on any GUI library.

```java
import java.util.Objects;

// Abstract products
interface Button {
    String render();
}

interface Checkbox {
    String render();
}

// Abstract factory: every return type is a product interface
interface UiFactory {
    Button createButton(String label);
    Checkbox createCheckbox(boolean checked);
}

// Light family
record LightButton(String label) implements Button {
    LightButton {
        Objects.requireNonNull(label, "label");
    }

    @Override
    public String render() {
        return "[Light] Button: " + label;
    }
}

record LightCheckbox(boolean checked) implements Checkbox {
    @Override
    public String render() {
        return "[Light] Checkbox: " + (checked ? "checked" : "unchecked");
    }
}

final class LightUiFactory implements UiFactory {
    @Override
    public Button createButton(String label) {
        return new LightButton(label);
    }

    @Override
    public Checkbox createCheckbox(boolean checked) {
        return new LightCheckbox(checked);
    }
}

// Dark family
record DarkButton(String label) implements Button {
    DarkButton {
        Objects.requireNonNull(label, "label");
    }

    @Override
    public String render() {
        return "[Dark] Button: " + label;
    }
}

record DarkCheckbox(boolean checked) implements Checkbox {
    @Override
    public String render() {
        return "[Dark] Checkbox: " + (checked ? "checked" : "unchecked");
    }
}

final class DarkUiFactory implements UiFactory {
    @Override
    public Button createButton(String label) {
        return new DarkButton(label);
    }

    @Override
    public Checkbox createCheckbox(boolean checked) {
        return new DarkCheckbox(checked);
    }
}

// Client depends only on abstractions
final class SettingsScreen {
    private final UiFactory factory;

    SettingsScreen(UiFactory factory) {
        this.factory = Objects.requireNonNull(factory, "factory");
    }

    void show() {
        Button save = factory.createButton("Luu");
        Checkbox notifications = factory.createCheckbox(true);
        System.out.println(save.render());
        System.out.println(notifications.render());
    }
}

public class Demo {
    public static void main(String[] args) {
        // Application initialization selects the concrete factory.
        UiFactory light = new LightUiFactory();
        UiFactory dark = new DarkUiFactory();

        new SettingsScreen(light).show();
        new SettingsScreen(dark).show();
    }
}
```

Sample output:

```text
[Light] Button: Luu
[Light] Checkbox: checked
[Dark] Button: Luu
[Dark] Checkbox: checked
```

Three observations stand out:

1. **`SettingsScreen` contains no `new LightButton(...)`, `new DarkButton(...)`, or any casts.** The client works solely through `UiFactory`, `Button`, and `Checkbox`.
2. **Both concrete factories implement the exact same contract.** Each factory returns both a `Button` and a `Checkbox` belonging to its own family.
3. **Swap the entire family with a single factory object.** In a real application, the startup component (*composition root*) can choose `new LightUiFactory()` or `new DarkUiFactory()` based on configuration and pass it to clients.

In Java, overriding methods may use **covariant return types**, such as a concrete factory declaring `LightButton createButton(...)`. That is valid if `LightButton` implements `Button`; however, when the client holds a `UiFactory` reference, the return type visible to the client is still `Button`. In the reference design above, concrete factories also declare product interfaces directly as return types for consistency.

## 4. Process for Designing Interfaces from Requirements

Do not start by listing existing class names. Start from how the client uses the products.

### Step 1 — Identify the Product Types the Client Needs

For example, the settings screen needs `Button` and `Checkbox`. These are **two product types**, not two Light/Dark variants. Place each type in its own abstraction when their behaviors differ.

**Question:** If Light is replaced by Dark, which client operations must stay the same? Those operations are candidates for methods on the product interface.

### Step 2 — Design Sufficient Product Interfaces

If the client only needs `render()`, the interfaces in the example are enough. In an application with real interaction, common behaviors such as `setEnabled(boolean)` may be needed on `Button`. Do not put a method that exists only on `DarkButton` into the shared interface just for one class.

A good product interface:

- Describes the **public behavior** the client needs, without exposing widget toolkit details, CSS classes, or constructors.
- Has consistent conventions for parameters, return types, state, and errors.
- Lets multiple distinct concrete products fulfill a meaningful contract.

If two types merely happen to share a method name with different meanings, do not force them into the same product interface.

### Step 3 — Design the Factory Interface by **Product Type**

Each method returns the **corresponding abstract product**:

| Factory method | Good return type | Responsibility |
|---|---|---|
| `createButton(String label)` | `Button` | Requests a button matching the selected family |
| `createCheckbox(boolean checked)` | `Checkbox` | Requests a checkbox matching the selected family |
| `createDialog(String title)`, if the real system needs it | `Dialog` | Requests a dialog from the same family, once the `Dialog` product interface is defined |

Naming methods `create...` fits when the API expresses requesting a product. The name **does not by itself guarantee a fresh allocation every time**: if an implementation reuses or caches instances, the API documentation must state the lifecycle policy, state sharing, and resource ownership.

Avoid vague methods like `Object create(String type)`: the `type` string and `Object` return type weaken compile-time contract checking and invite casting.

### Step 4 — Enforce Product Family Consistency

`LightUiFactory` must create `LightButton` and `LightCheckbox`; `DarkUiFactory` must create `DarkButton` and `DarkCheckbox`. A factory returning `LightButton` with `DarkCheckbox` can still be **type-valid in Java**, yet **violate the product family guarantee**.

This is crucial: the compiler checks that `LightButton` is a `Button`, but it cannot automatically know the business rule “every product from this factory must belong to the Light family.” Clear conventions and tests on concrete factories are required.

### Step 5 — Move Family Selection Outside the Client

The client receives `UiFactory` via constructor, dependency injection, or method parameter. Do not let the client call `new LightUiFactory()` in the middle of business logic if the requirement is to support switching product families.

When `HighContrastUiFactory` needs to be added, product-consuming code can remain untouched as long as the new factory conforms to `UiFactory` and the existing product interfaces.

## 5. Benefits and Limitations of Interface Return Types

**Reduced coupling:** Clients only need to import and understand `UiFactory`, `Button`, and `Checkbox`, rather than depending on all concrete products.

**Swappable implementations:** The same code using `Button` works with Light, Dark, or another family as long as the behavior promised by the interface is fulfilled.

**Easier client testing:** Tests can pass a fake/stub factory returning simple products instead of requiring a real UI toolkit or theme setup. This verifies how the client uses the contract.

**Aligns with the Dependency Inversion Principle:** Both product-consuming code and factory implementations depend on abstractions. However, merely “using interfaces” is not enough; methods, behavioral semantics, and state management must remain consistent.

There are two limitations to keep in mind:

- **Adding a new product family** (such as `HighContrastUiFactory`) is straightforward: implement the existing methods of `UiFactory`.
- **Adding a new product type** (such as adding `createSlider()` to `UiFactory`) forces **every concrete factory** implementing that interface to add the method, unless contracts are split or evolved using a suitable compatibility strategy. Therefore, only include product types in a factory interface that genuinely belong to the same client need group.

If some clients only use `Button` while others need a broader UI suite, consider splitting interfaces by actual usage (*Interface Segregation Principle*) rather than building one giant factory full of optional products.

## 6. Distinguishing Three Easily Confused Designs

### Factory Interface Returning Product Interfaces

```java
interface UiFactory {
    Button createButton(String label);
}
```

This is the focus of the lesson: the client has a clear contract for both creation (`UiFactory`) and product usage (`Button`).

### Factory Method Returning a Concrete Product

```java
final class DirectButtonFactory {
    LightButton createButton(String label) {
        return new LightButton(label);
    }
}
```

This can be reasonable in code that does not require swapping product families, but it does not create an abstraction for a client wanting multiple Light/Dark families. Calling a method “factory” alone does not make it **Abstract Factory**.

### A Generic Factory Returning `Object` by String

```java
interface GenericObjectFactory {
    Object create(String productType);
}
```

This style typically forces the client to know runtime names and types of products. Unless dynamic product lookup is genuinely required (such as a plugin registry), prefer methods with explicit product interface return types.

Also distinguish **Abstract Factory** from **Factory Method**: Factory Method focuses on a creation method for a single product type that subclasses can implement differently; Abstract Factory groups creation methods for **a family of related products**. In practice, concrete factories may use factory methods internally; the two patterns are not mutually exclusive.

## 7. Common Contract Definition Mistakes

| Mistake | Impact | Fix |
|---|---|---|
| Factory interface returns `LightButton`/`DarkButton` | API is tightly coupled to one family | Return `Button` |
| Factory returns `Object` or forces client casts | Loses compile-time product contract | Define a separate product interface per type |
| Passing `theme` into every call of an already-themed factory | Client still has to choose the variant each time | Select the concrete factory at the composition root |
| Client checks `instanceof DarkButton` to use a needed feature | Client logic depends on concrete product type | Model proper behavior on the abstraction or separate capabilities |
| Concrete factory accidentally mixes Light/Dark families | Return types compile, but products are incompatible | Test family consistency inside the factory |
| Product interface is too broad, containing behavior supported by only one variant | Implementations must throw errors or stub methods | Split contracts by role/capability |
| Adding every product type to one huge factory interface | Every new factory must implement unnecessary methods | Split interfaces by related product groups |
| Not documenting `null` returns, errors, or instance sharing | Clients do not know how to handle results or manage lifecycles | Specify the contract clearly; prefer non-null results or intentional errors |

**Pragmatic rule:** if factory-consuming code has to know `LightButton`, `DarkButton`, or cast products to complete a normal task, revisit the product interface design before adding conditionals to the client.

## 8. Self-Evaluating a Factory Interface Design

Suppose a requirement asks to add a **High Contrast UI family**. Check:

1. Does the client hold factory references as `UiFactory` and product references as `Button`/`Checkbox`?
2. Can `HighContrastUiFactory implements UiFactory` be written without modifying `SettingsScreen`?
3. Does every method of the new concrete factory return products belonging to the High Contrast family?
4. Does the client rely solely on public behavior of the product interfaces, without casting or calling concrete class APIs?
5. Are input rules, `null` handling, exceptions, and product lifecycles consistent across implementations?

An effective testing strategy is to run the **same contract test suite** against every concrete factory: create each product type, verify that the product interface behaviors work, verify family membership, and test invalid inputs. Test the client separately with a fake factory to confirm it does not depend on any specific theme.

**Takeaway:** in Abstract Factory, **the factory interface describes how to request product types**, while **product interfaces describe how clients use each type**. When every factory method returns the proper product interface and each concrete factory produces a consistent family, the system can swap implementations without forcing clients to change how they use products.
