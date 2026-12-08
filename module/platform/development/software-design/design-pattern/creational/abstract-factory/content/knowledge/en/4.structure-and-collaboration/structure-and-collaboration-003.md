# Role of AbstractProduct in Defining the Contract of Each Product Type

## 1. What Is AbstractProduct and Why Is It Needed?

In the **Abstract Factory** design pattern (*Creational Design Pattern*), the client requests objects belonging to a **family of related products** without needing to know which classes are instantiated. For the client to use those objects, each **product type** needs a shared contract. That contract is represented by **AbstractProduct**, typically an `interface` or abstract class.

For example, consider a UI kit with two families, **Light** and **Dark**, where each family includes:

- A **button** (`Button`): displays a label and renders the button according to the theme.
- A **checkbox** (`Checkbox`): stores the checked state and renders the checkbox according to the theme.

`LightButton` and `DarkButton` both adhere to the `Button` contract. Similarly, `LightCheckbox` and `DarkCheckbox` both adhere to the `Checkbox` contract. Consequently, the client uses `Button` and `Checkbox` without needing to know which product belongs to the Light or Dark family.

**AbstractProduct does not necessarily have to be an interface named `AbstractProduct`.** It is a **role** in the pattern. In this example, `Button` and `Checkbox` are two distinct AbstractProducts because they represent two product types with separate responsibilities.

After this lesson, you will know how to:

1. Identify the right AbstractProduct for **each product type**.
2. Design a contract covering methods, data types, state rules, and observable behavior.
3. Understand how client, AbstractFactory, ConcreteFactory, and ConcreteProduct collaborate through that contract.
4. Avoid concrete class dependencies, type casting, and interfaces that take on too many responsibilities.
5. Verify the substitutability of products across multiple families.

## 2. Position of AbstractProduct in the Abstract Factory Structure

An Abstract Factory implementation typically has the following components:

| Component | Example | Responsibility |
|---|---|---|
| **AbstractFactory** | `UiFactory` | Declares methods to request product types belonging to the same family |
| **AbstractProduct A** | `Button` | Defines the public contract for **all buttons** |
| **AbstractProduct B** | `Checkbox` | Defines the public contract for **all checkboxes** |
| **ConcreteFactory** | `LightUiFactory`, `DarkUiFactory` | Selects and creates concrete products of the same family |
| **ConcreteProduct** | `LightButton`, `DarkButton`, `LightCheckbox`, `DarkCheckbox` | Implements the contract of each product type |
| **Client** | `PreferencesPage` | Requests and uses products through the abstractions |

```mermaid
classDiagram
    class UiFactory {
        <<interface>>
        +createButton(label) Button
        +createCheckbox(checked) Checkbox
    }
    class Button {
        <<interface>>
        +label() String
        +render() String
    }
    class Checkbox {
        <<interface>>
        +checked() boolean
        +withChecked(value) Checkbox
        +render() String
    }
    class LightUiFactory
    class DarkUiFactory
    class LightButton
    class DarkButton
    class LightCheckbox
    class DarkCheckbox

    UiFactory <|.. LightUiFactory
    UiFactory <|.. DarkUiFactory
    Button <|.. LightButton
    Button <|.. DarkButton
    Checkbox <|.. LightCheckbox
    Checkbox <|.. DarkCheckbox
    LightUiFactory ..> LightButton : creates
    LightUiFactory ..> LightCheckbox : creates
    DarkUiFactory ..> DarkButton : creates
    DarkUiFactory ..> DarkCheckbox : creates
```

Two contracts must be distinguished:

- **AbstractFactory answers "which product type to get and how?"** For example, `UiFactory.createButton("Save")` has return type `Button`.
- **AbstractProduct answers "how is the product used?"** For example, `Button.render()` allows the client to render the button without knowing `LightButton` or `DarkButton`.

If the factory declares return type `Button` yet the client still has to cast to `DarkButton` to do normal work, the abstraction is missing behavior or its boundary is placed incorrectly.

## 3. What Does an AbstractProduct "Contract" Consist Of?

In Java, an interface defines the **signatures** of operations: method names, parameters, return types, and visibility. However, a design contract also includes the **semantics of those operations**.

For example:

```java
interface Button {
    String label();
    String render();
}

interface Checkbox {
    boolean checked();
    Checkbox withChecked(boolean value);
    String render();
}
```

Here:

- `Button.label()` provides the button label; `Button.render()` describes its visual representation.
- `Checkbox.checked()` provides the current state.
- `Checkbox.withChecked(value)` requests a checkbox with a new state; the return type is **`Checkbox`**, without leaking `LightCheckbox` or `DarkCheckbox`.
- Both types have `render()`, but **they do not have to inherit a single shared interface containing everything just because of that**. Each type still has its own contract.

For concrete products to be truly **substitutable**, it is good practice to also define:

| Contract Aspect | Question to Answer | Convention in the Example |
|---|---|---|
| **Valid input (precondition)** | Are empty or `null` labels accepted? | `Button` label must be non-`null` and not blank |
| **Result (postcondition)** | Can a method return `null`? | `render()` returns a non-`null` string; factory returns a non-`null` product |
| **State** | Is the object in use mutated? | `Checkbox` is immutable; `withChecked` returns a new object |
| **Behavioral semantics** | Does `checked()` reflect the state requested by the client? | Yes; `withChecked(true).checked()` is `true` |
| **Errors** | When input is violated, what error occurs? | Creating a `Button` with an invalid label throws `IllegalArgumentException` |
| **Consistency** | Does behavior keep the same meaning across Light/Dark? | Yes; only the rendering style depends on the family |
| **Lifecycle and resources** | Must the client call `close()` or can it retain the object? | The example uses immutable value objects with no resources to close |

The conventions in this table are **design decisions of the example**, not default obligations of Abstract Factory. In a real system, mutable products or `AutoCloseable` resources can be used, but behavior and ownership must be clearly documented in the API.

### Contract Does Not Mean Identical Implementation

The `render()` contract does not force every product to produce the exact same string: `LightButton` can use the Light style, while `DarkButton` uses the Dark style. What must not change is **the meaning to the client**: representing a valid button with the provided label.

Similarly, the `Checkbox.withChecked(true)` contract does not dictate the constructor or algorithm used to produce the new value. It only dictates that the result has state `true`, the original object does not change (if the contract commits to immutability), and the result continues to satisfy `Checkbox`.

An interface with only signatures and no semantic conventions is weak: two implementations can still compile successfully yet return opposite behaviors, making it unsafe for the client to substitute them.

## 4. Java 17 Example: AbstractProduct Keeps the Client Independent of Product Families

The code below can be saved as **`Demo.java`** and run with Java 17+. To stay focused on Abstract Factory, `render()` only returns a string describing the UI; this is not a real HTML or GUI renderer.

```java
import java.util.Objects;

// AbstractProduct A: contract for all button types.
interface Button {
    String label();
    String render();
}

// AbstractProduct B: separate contract for checkboxes.
interface Checkbox {
    boolean checked();
    Checkbox withChecked(boolean value);
    String render();
}

// AbstractFactory: methods return AbstractProducts.
interface UiFactory {
    Button createButton(String label);
    Checkbox createCheckbox(boolean checked);
}

// ConcreteProducts belonging to the Light family.
record LightButton(String label) implements Button {
    LightButton {
        if (label == null || label.isBlank()) {
            throw new IllegalArgumentException(
                    "Button label must not be blank");
        }
    }

    @Override
    public String render() {
        return "Light button: " + label;
    }
}

record LightCheckbox(boolean checked) implements Checkbox {
    @Override
    public Checkbox withChecked(boolean value) {
        return new LightCheckbox(value);
    }

    @Override
    public String render() {
        return "Light checkbox: " + checked;
    }
}

// ConcreteProducts belonging to the Dark family.
record DarkButton(String label) implements Button {
    DarkButton {
        if (label == null || label.isBlank()) {
            throw new IllegalArgumentException(
                    "Button label must not be blank");
        }
    }

    @Override
    public String render() {
        return "Dark button: " + label;
    }
}

record DarkCheckbox(boolean checked) implements Checkbox {
    @Override
    public Checkbox withChecked(boolean value) {
        return new DarkCheckbox(value);
    }

    @Override
    public String render() {
        return "Dark checkbox: " + checked;
    }
}

// Each concrete factory creates all products of the same family.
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

// Client knows only the interfaces.
final class PreferencesPage {
    private final UiFactory factory;

    PreferencesPage(UiFactory factory) {
        this.factory = Objects.requireNonNull(factory);
    }

    void show() {
        Button save = factory.createButton("Lưu");
        Checkbox notification = factory.createCheckbox(false);

        System.out.println(save.render());
        System.out.println(notification.render());

        Checkbox selected = notification.withChecked(true);
        System.out.println(selected.render());
        System.out.println(notification.checked()); // false: original unchanged
    }
}

public class Demo {
    public static void main(String[] args) {
        new PreferencesPage(new LightUiFactory()).show();
        new PreferencesPage(new DarkUiFactory()).show();
    }
}
```

Simulated output:

```text
Light button: Lưu
Light checkbox: false
Light checkbox: true
false
Dark button: Lưu
Dark checkbox: false
Dark checkbox: true
false
```

**The effect of AbstractProduct in this example:**

1. `PreferencesPage` declares `Button save` and `Checkbox notification`, not the Light/Dark classes.
2. `UiFactory` returns **the exact abstraction of each product type**. The compiler knows `Button` has `label()/render()`, and `Checkbox` has `checked()/withChecked()/render()`.
3. Both `LightButton` and `DarkButton` satisfy the same contract for label and rendering; both checkbox types preserve the meaning of state.
4. `withChecked(...)` preserves the abstraction on **the subsequent returned value**. The client does not need to cast the new product to use it.
5. Switching from Light to Dark happens where `UiFactory` is chosen, without changing the logic of `PreferencesPage`.

`record` is used to illustrate immutable products, which is convenient for comparing contracts. For interactive real-world buttons, you can use regular classes and add behavior to `Button`, provided every concrete button can uphold the semantics of the contract.

## 5. How Objects Collaborate Through AbstractProduct

During a run of `PreferencesPage`, the call sequence occurs as follows:

```mermaid
sequenceDiagram
    participant C as PreferencesPage
    participant F as UiFactory
    participant B as Button (AbstractProduct)
    participant X as Checkbox (AbstractProduct)

    C->>F: createButton("Lưu")
    F-->>C: Button
    C->>B: render()
    B-->>C: Button representation string
    C->>F: createCheckbox(false)
    F-->>C: Checkbox
    C->>X: withChecked(true)
    X-->>C: New Checkbox
    C->>X: checked() / render()
    X-->>C: State and representation string
```

The diagram uses interface types to describe the interactions seen by the client. At runtime, the concrete factory and concrete products execute the corresponding calls.

Let us separate the three responsibilities:

- **Factory** decides which class is created for each type: `LightUiFactory` selects `LightButton` and `LightCheckbox`.
- **AbstractProduct** restricts the operations the client is allowed to expect: `Button.render()`, `Checkbox.checked()`...
- **ConcreteProduct** decides how those operations are carried out.

The client does not need to participate in choosing the implementation class once the product is returned. Therefore, AbstractProduct is the **usage-side** connection point in the pattern; AbstractFactory is the **object-creation-side** connection point.

### Two Levels of Consistency

AbstractProduct guarantees that a product type can be used through the same API. However, **having only product interfaces is not enough to guarantee that all products belong to the same family**.

For example, `LightUiFactory` returning `LightButton` and `DarkCheckbox` can still compile: both implement the right product interfaces. However, that violates Abstract Factory's goal of combining **compatible** products. The concrete factory and tests must enforce the product-family rule.

In other words:

- **Right type:** a product returned from `createButton()` must be a `Button`.
- **Right family:** when using `LightUiFactory`, the created product types must all belong to the Light family per system policy.

These are two distinct conditions and both are important.

## 6. Designing AbstractProduct: From Client Behavior to Interface

### Step 1 — Identify *Product Types*, Not Individual Variants

List the objects the client needs to use: Button, Checkbox, Dialog... Each type is a candidate for a separate AbstractProduct.

**Wrong direction:** starting by creating `LightButtonInterface` and `DarkButtonInterface` because there are two themes. Splitting by variant makes it hard for the client to substitute products, since each theme has its own contract.

**Right direction:** themes are **concrete variants**, while `Button` is the shared contract for the button type.

### Step 2 — Identify Essential Behavior of Each Type

Analyze **what the client does with the product**, then place behaviors with shared meaning into the interface.

For example:

- Every button needs to provide a label and rendering: `Button.label()`, `Button.render()`.
- Every checkbox needs to return its state and render: `Checkbox.checked()`, `Checkbox.render()`.
- If the client needs to toggle checkbox state, add a behavior with consistent semantics: `Checkbox.withChecked(value)`.

Do not put details like `setDarkBorderColor()`, `getSwingComponent()`, or `getCssSelector()` into `Button` just because one implementation uses them. Such details force other concrete products to depend on unrelated technologies.

### Step 3 — Clearly Document Data and Error Rules

Methods with identical signatures but different behavior will be hard to substitute. At a minimum, clarify:

- Are `null` or blank strings allowed in inputs?
- When an error occurs, is an exception thrown, an error result returned, or a unified mechanism used?
- Does the method mutate state? If so, what changes are observable?
- Can the result be `null`?
- Does a call use or own resources that need to be closed?

For example, if the client expects `Button.label()` never to be empty, yet `DarkButton` accepts and returns an empty string, both implement the interface while **not sharing the same semantic contract**.

### Step 4 — Preserve Substitutability (LSP)

In the spirit of the **Liskov Substitution Principle**, the client should be able to use `LightButton` and `DarkButton` through the same `Button` type without breaking valid assumptions about the contract.

A concrete product should not:

- Impose stricter input preconditions than the `Button` contract.
- Return results that violate promised postconditions.
- Suddenly throw `UnsupportedOperationException` for a behavior that the interface considers mandatory.
- Change the meaning of `checked()` to "disabled" in one product family.

Java interfaces guarantee **method callability**, while LSP requires **behavioral substitutability**. This must be verified during code review and testing.

### Step 5 — Avoid Overly Large AbstractProducts

Do not cram every operation of every widget into one shared interface:

```java
// Poor design: Button is forced to support Checkbox's state as well.
interface GiantWidget {
    void click();
    boolean checked();
    void setChecked(boolean value);
    String render();
}
```

If `LightButton` has to implement `checked()` with a dummy value or throw an error, the interface is bundling unrelated responsibilities.

There should be **independent `Button` and `Checkbox` interfaces**, each describing the behavior of that product type. This is also how the **Interface Segregation Principle** is applied: clients depend only on the operations they need.

If multiple product types genuinely share a capability, a small interface such as `Renderable` can be extracted. However, do not create an extra abstraction simply because a method happens to share the same name.

## 7. Distinguishing AbstractProduct from Easily Confused Components

| Component | Meaning | Example |
|---|---|---|
| **AbstractProduct** | Public contract of **one product type** | `Button` |
| **ConcreteProduct** | Implementation of one variant of a product type | `DarkButton` |
| **AbstractFactory** | Contract for creating **multiple product types in one family** | `UiFactory` |
| **ConcreteFactory** | Creates concrete products compatible with one family | `DarkUiFactory` |
| **Other high-level shared interface** | Capability contract shared across multiple types, if genuinely needed | `Renderable` |

Some typical confusions:

**Confusion 1 — AbstractFactory alone is enough.**

```java
// The factory is abstract, yet the return type is still locked to the Light family.
interface BadUiFactory {
    LightButton createButton(String label);
}
```

If `LightButton` is a concrete class, the client is forced to know that class. Declare `Button createButton(String label)` to abstract **the returned object**.

**Confusion 2 — Using `Object` to avoid creating product interfaces.**

```java
interface WeakUiFactory {
    Object createButton(String label);
}
```

The client will have to type-check/cast to call `render()`. The `Object` type hides necessary semantic information, whereas `Button` provides both abstraction and type safety.

**Confusion 3 — One AbstractProduct represents the entire family.**

The Light family is not a product type on which the client calls `render()`. A family is a collection of **compatible variants** of different types. `Button` and `Checkbox` are the AbstractProducts; `LightUiFactory` selects their implementations.

**Confusion 4 — AbstractProduct must be an `interface`.**

An **abstract class** can also serve as an AbstractProduct—for example, when genuinely shared code or state is needed. The trade-off is that Java only allows single class inheritance, and a base class can tightly couple concrete products to its internal structure. If the goal is to define implementation-independent usage capabilities, an `interface` is usually simpler.

## 8. Extending Product Families vs. Extending Product Types

Suppose we need to add a **High Contrast** theme:

- Create `HighContrastButton implements Button`.
- Create `HighContrastCheckbox implements Checkbox`.
- Create `HighContrastUiFactory implements UiFactory`.

If the existing contracts are sufficient, the `PreferencesPage` client **does not need to be modified**. This is a standout benefit of choosing the right AbstractProducts from the start.

Conversely, if adding **a new product type `Dialog`**, we need to:

1. Design a **new AbstractProduct** `Dialog` based on the actual behavior the client needs.
2. Add `Dialog createDialog(...)` to `UiFactory`.
3. Implement a concrete dialog in **each family**.
4. Update the concrete factories to create the family-appropriate dialog.

Therefore, Abstract Factory is generally more favorable for **adding families** than adding **product types**, because a new type changes the factory contract and affects all concrete factories. Do not shove an `Object`-returning method into the factory just for quick extension and leave the client to handle it.

If the new product is only needed by some clients, review the scope of the factory interface and contract splitting. Not every optional capability has to be added to a single `AbstractFactory`.

## 9. Verifying the AbstractProduct Contract

Having the same interface does not prove that concrete products have **compatible behavior**. The same group of checks should be applied to every concrete factory, followed by family-specific checks.

A simple contract test (using the classes from the earlier Java example) can be written as follows:

```java
// Place these methods in a test class or the Demo class.
static void check(boolean condition, String message) {
    if (!condition) {
        throw new AssertionError(message);
    }
}

static void verifyProductContracts(UiFactory factory, String family) {
    Button button = factory.createButton("OK");
    check(button != null, "Button must not be null");
    check("OK".equals(button.label()), "Button label differs");
    check(button.render() != null, "Button render must not be null");

    Checkbox original = factory.createCheckbox(false);
    check(original != null, "Checkbox must not be null");
    check(!original.checked(), "Initial checkbox state is wrong");

    Checkbox updated = original.withChecked(true);
    check(updated != null, "Updated checkbox must not be null");
    check(updated.checked(), "Updated state must be true");
    check(!original.checked(), "Original checkbox must stay unchanged");
    check(updated.render() != null, "Checkbox render must not be null");

    // Rendering convention specific to the example: family name at the start of the string.
    check(button.render().startsWith(family + " button:"),
            "Button belongs to a different family");
    check(updated.render().startsWith(family + " checkbox:"),
            "Checkbox belongs to a different family");
}

// Example calls:
// verifyProductContracts(new LightUiFactory(), "Light");
// verifyProductContracts(new DarkUiFactory(), "Dark");
```

In real application code, verifying "right family" should rely on **meaningful business attributes** or observable behavior; it does not have to use string prefixes like in the simulated example.

Invalid cases should also be tested, such as `createButton(null)` and `createButton(" ")`, to ensure all concrete factories adhere to the same input rules. If there are multiple concrete factories, **parameterized tests** can be used to run the same contract test suite across every implementation.

### Self-Evaluation Checklist

- [ ] Each product **type** has an appropriate AbstractProduct; no separate interfaces are created solely for different themes/vendors.
- [ ] The factory interface returns the proper product interfaces and does not force the client to know concrete classes.
- [ ] AbstractProduct methods reflect actual client needs and have consistent semantics.
- [ ] Concrete products do not strengthen input preconditions or weaken contract postconditions.
- [ ] The client does not need `instanceof`, type casting, or imports of concrete classes for normal behavior.
- [ ] Each concrete factory creates products of the right family that can work together.
- [ ] Rules for state, `null`, exceptions, and resource ownership are clearly defined.

**Key Takeaway:** AbstractProduct is **the usage contract of each product type** in Abstract Factory. It does not decide which products are created; that duty belongs to AbstractFactory and ConcreteFactory. When concrete products adhere to the same semantic contract, the client can work through abstractions, and the factory can swap an entire product family without forcing the client to rewrite its usage logic.
