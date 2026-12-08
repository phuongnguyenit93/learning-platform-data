# UML Class Diagram and Dependency Relationships Among Factory, Product, and Client

## 1. Goal: Reading a Design Through Its Arrows

**Abstract Factory** is a creational design pattern (*Creational Design Pattern*) that lets a client create and use **families of related products** through abstract contracts. To understand the pattern's structure, two questions must be clearly answered:

- **Who knows whom?** Which classes depend on interfaces, and which classes must know concrete class names?
- **Who creates and who uses?** How does the factory create products, and how does the client use those products in its work?

A good UML class diagram helps answer these two questions even before reading the entire source code. This lesson explains the roles of **Abstract Factory, Concrete Factory, Abstract Product, Concrete Product, Client**, and the assembly point (*composition root*), then uses UML diagrams and a Java example to verify each relationship.

After this lesson, you will be able to:

1. Distinguish **realization**, **dependency**, and **association** arrows in a class diagram.
2. Identify the required dependencies among factory, product, and client.
3. Map arrows on a diagram to individual interface declarations, fields, parameters, and `new` expressions in Java.
4. Detect diagrams where the client is hardcoded to concrete products or a factory mixes families.
5. Predict which classes need to be added when introducing a new product family or a new product type.

## 2. Running Example: Light and Dark UI

Suppose a settings screen has two types of components:

| Product Type | Contract | Light Family | Dark Family |
| --- | --- | --- | --- |
| Button | `Button` | `LightButton` | `DarkButton` |
| Checkbox | `Checkbox` | `LightCheckbox` | `DarkCheckbox` |

The business rule is that **one screen must use a button and a checkbox from the same theme**. When supplied with the Light theme, the screen uses both `LightButton` and `LightCheckbox`; with the Dark theme, it uses both `DarkButton` and `DarkCheckbox`.

We organize the code according to the roles:

| Abstract Factory Role | Component | Responsibility |
| --- | --- | --- |
| **Abstract Product** | `Button`, `Checkbox` | Declares the behavior the client needs from each product **type**. |
| **Concrete Product** | `LightButton`, `LightCheckbox`, `DarkButton`, `DarkCheckbox` | Implements behavior for each product **family**. |
| **Abstract Factory** | `GUIFactory` | Declares methods to create related product types. |
| **Concrete Factory** | `LightGUIFactory`, `DarkGUIFactory` | Supplies a set of products of the same theme. |
| **Client** | `SettingsScreen` | Uses `Button` and `Checkbox` via interfaces and requests them from `GUIFactory`. |
| **Composition root** | `Main` | Decides whether to use the Light or Dark factory and passes it to the client. |

**Product type** answers "is this a button or a checkbox?"; **product family** answers "which style does the product belong to?". `LightButton` and `DarkButton` share the `Button` type but belong to different families. `LightButton` and `LightCheckbox` have different types but belong to the same Light family.

## 3. UML Class Diagram of Abstract Factory

Here is the complete UML diagram describing both product families in the example:

```mermaid
classDiagram
    direction TB

    class Button {
        <<interface>>
        +render(String label) String
    }
    class Checkbox {
        <<interface>>
        +render(String label, boolean checked) String
    }
    class GUIFactory {
        <<interface>>
        +createButton() Button
        +createCheckbox() Checkbox
    }

    class LightButton {
        +render(String label) String
    }
    class LightCheckbox {
        +render(String label, boolean checked) String
    }
    class DarkButton {
        +render(String label) String
    }
    class DarkCheckbox {
        +render(String label, boolean checked) String
    }

    class LightGUIFactory {
        +createButton() Button
        +createCheckbox() Checkbox
    }
    class DarkGUIFactory {
        +createButton() Button
        +createCheckbox() Checkbox
    }
    class SettingsScreen {
        -saveButton Button
        -autoSaveCheckbox Checkbox
        +SettingsScreen(GUIFactory factory)
        +show() void
    }
    class Main {
        +main(String[] args) void
    }

    Button <|.. LightButton : realizes
    Button <|.. DarkButton : realizes
    Checkbox <|.. LightCheckbox : realizes
    Checkbox <|.. DarkCheckbox : realizes
    GUIFactory <|.. LightGUIFactory : realizes
    GUIFactory <|.. DarkGUIFactory : realizes

    GUIFactory ..> Button : return type
    GUIFactory ..> Checkbox : return type

    LightGUIFactory ..> LightButton : creates
    LightGUIFactory ..> LightCheckbox : creates
    DarkGUIFactory ..> DarkButton : creates
    DarkGUIFactory ..> DarkCheckbox : creates

    SettingsScreen ..> GUIFactory : constructor parameter
    SettingsScreen --> Button : stores reference
    SettingsScreen --> Checkbox : stores reference

    Main ..> LightGUIFactory : instantiates
    Main ..> DarkGUIFactory : instantiates
    Main ..> SettingsScreen : instantiates
```

The diagram has many arrows, yet not all of them carry the same meaning. Read them in three groups:

1. **Classes implementing interfaces**: dashed lines with a hollow triangle pointing toward `Button`, `Checkbox`, `GUIFactory`.
2. **Classes needing to know other classes**: dashed lines with a plain arrowhead pointing toward the used component; for instance, `LightGUIFactory` needs to know `LightButton` to call its constructor.
3. **Classes holding references to products**: solid directed lines from `SettingsScreen` to `Button` and `Checkbox`; here the client's two fields have those interface types.

The relationship between `GUIFactory` and `Button`/`Checkbox` exists because of the **return types** of the factory methods. The relationship between `LightGUIFactory` and `LightButton`/`LightCheckbox` exists because **the implementation code actually instantiates the concrete classes**. This is a key distinction when evaluating coupling.

## 4. Reading UML Notation Correctly Before Analyzing Code

### 4.1. Realization: A Class Implements an Interface

UML uses a **dashed line** ending in a **hollow triangle** to denote *realization* (a class implementing an interface's contract):

```mermaid
classDiagram
    direction LR
    class Button {
        <<interface>>
        +render(String label) String
    }
    class LightButton
    class DarkButton
    Button <|.. LightButton
    Button <|.. DarkButton
```

Mermaid writes `Button <|.. LightButton`, corresponding in Java to:

```java
interface Button {
    String render(String label);
}

final class LightButton implements Button {
    @Override
    public String render(String label) {
        return "[Light] Button [" + label + "]";
    }
}
```

The triangle **points toward the `Button` interface**, because `LightButton` is the implementing class. Do not reverse the direction and infer that `Button` depends on `LightButton`. `Button` does not need to know which themes exist.

Similarly:

- `GUIFactory <|.. LightGUIFactory`: `LightGUIFactory implements GUIFactory`.
- `Checkbox <|.. DarkCheckbox`: `DarkCheckbox implements Checkbox`.

**Distinction from inheritance:** UML *generalization* between two classes uses a **solid line** with a hollow triangle (Mermaid `<|--`). In this lesson, the interface–class relationship is **realization** (`<|..`). Both express substitutability at the type level, yet they are two distinct relationships in UML.

### 4.2. Dependency: One Class Uses Another Component

A **dashed line with a plain arrowhead** represents *dependency*. In Mermaid: `A ..> B` means **A depends on B** at a point of use, for example:

```mermaid
classDiagram
    direction LR
    class GUIFactory {
        <<interface>>
        +createButton() Button
    }
    class Button {
        <<interface>>
    }
    class LightGUIFactory
    class LightButton
    GUIFactory ..> Button : return type
    LightGUIFactory ..> LightButton : creates
```

In Java, common sources that create a dependency include:

- **Parameter type**: constructor `SettingsScreen(GUIFactory factory)` makes the client use the `GUIFactory` interface.
- **Return type**: `Button createButton()` makes `GUIFactory` use the `Button` type.
- **Local variable**: a method declaring `Button button` needs to know the `Button` type.
- **Instantiation expression**: `new LightButton()` forces the enclosing class to know `LightButton`.
- **Static method calls** or using a class inside a method body can also create a dependency.

A dependency describes a **usage relationship**; it does not mean A must own or retain B throughout its lifecycle. In the main diagram, `SettingsScreen ..> GUIFactory` is a dependency because the constructor receives the factory without **storing the factory in a field**.

### 4.3. Association: One Object Holds a Link to Another Object

An *association* is typically drawn as a **solid line**. A directed solid line in the main diagram represents the navigability of the link:

```mermaid
classDiagram
    direction LR
    class SettingsScreen {
        -saveButton Button
        -autoSaveCheckbox Checkbox
    }
    class Button {
        <<interface>>
    }
    class Checkbox {
        <<interface>>
    }
    SettingsScreen --> Button : field reference
    SettingsScreen --> Checkbox : field reference
```

Two fields in Java:

```java
private final Button saveButton;
private final Checkbox autoSaveCheckbox;
```

show that `SettingsScreen` holds references to the product objects. The diagram uses association because the links are stored in the client's state.

Some simplified UML diagrams may use dashed dependencies even when talking about general coupling. Here we intentionally distinguish **association for long-lived stored fields** and **dependency for type usage or temporary constructor calls** so it maps cleanly to code.

> **Do not draw composition merely because of the `new` keyword.** A UML composition relationship (filled diamond) implies whole–part ownership and stronger lifecycle binding. A factory that creates a product and immediately returns it does not inherently own that product; `SettingsScreen` holding a reference is also not enough to assert exclusive ownership or simultaneous destruction in the UML sense.

### 4.4. Quick Reference Table of Diagram Edges

| Mermaid/UML Notation | Meaning in the Example | Evidence in Java |
| --- | --- | --- |
| `Button <|.. LightButton` | `LightButton` implements `Button`. | `implements Button` |
| `GUIFactory <|.. LightGUIFactory` | Light factory implements the product creation contract. | `implements GUIFactory` |
| `GUIFactory ..> Button` | Factory uses `Button` as a return type. | `Button createButton()` |
| `LightGUIFactory ..> LightButton` | Light factory knows the Light product constructor. | `new LightButton()` |
| `SettingsScreen ..> GUIFactory` | Client needs the factory during initialization. | Parameter `GUIFactory factory` |
| `SettingsScreen --> Button` | Client holds a reference of type `Button`. | Field `Button saveButton` |
| `Main ..> LightGUIFactory` | The assembly point knows the concrete factory. | `new LightGUIFactory()` |

Labels like `creates`, `return type`, and `stores reference` in Mermaid are **explanatory annotations**, not additional UML arrow types.

## 5. Java Code Corresponding to the Class Diagram

The following example puts everything into **`Main.java`** and runs on JDK 8+. The `render` method only returns a string so you can see which theme is in use; this is not real GUI rendering code.

```java
// Main.java
import java.util.Objects;

// Abstract Product #1
interface Button {
    String render(String label);
}

// Abstract Product #2
interface Checkbox {
    String render(String label, boolean checked);
}

// Abstract Factory: two creation methods for two related product types.
interface GUIFactory {
    Button createButton();
    Checkbox createCheckbox();
}

// Concrete Products: Light family.
final class LightButton implements Button {
    @Override
    public String render(String label) {
        return "[Light] Button [" + label + "]";
    }
}

final class LightCheckbox implements Checkbox {
    @Override
    public String render(String label, boolean checked) {
        return "[Light] Checkbox [" + (checked ? "x" : " ")
                + "] " + label;
    }
}

// Concrete Products: Dark family.
final class DarkButton implements Button {
    @Override
    public String render(String label) {
        return "[Dark] Button <" + label + ">";
    }
}

final class DarkCheckbox implements Checkbox {
    @Override
    public String render(String label, boolean checked) {
        return "[Dark] Checkbox <" + (checked ? "x" : " ")
                + "> " + label;
    }
}

// Concrete Factory: supplies the full Light product set.
final class LightGUIFactory implements GUIFactory {
    @Override
    public Button createButton() {
        return new LightButton();
    }

    @Override
    public Checkbox createCheckbox() {
        return new LightCheckbox();
    }
}

// Concrete Factory: supplies the full Dark product set.
final class DarkGUIFactory implements GUIFactory {
    @Override
    public Button createButton() {
        return new DarkButton();
    }

    @Override
    public Checkbox createCheckbox() {
        return new DarkCheckbox();
    }
}

// Client: receives factory via constructor and stores abstract products.
final class SettingsScreen {
    private final Button saveButton;
    private final Checkbox autoSaveCheckbox;

    SettingsScreen(GUIFactory factory) {
        Objects.requireNonNull(factory, "factory");
        saveButton = factory.createButton();
        autoSaveCheckbox = factory.createCheckbox();
    }

    void show() {
        System.out.println(saveButton.render("Save"));
        System.out.println(
                autoSaveCheckbox.render("Auto-save", true));
    }
}

// Composition root: one place chooses the concrete factory to assemble the system.
public class Main {
    public static void main(String[] args) {
        String theme = args.length == 0 ? "light" : args[0];
        GUIFactory factory;

        if ("light".equalsIgnoreCase(theme)) {
            factory = new LightGUIFactory();
        } else if ("dark".equalsIgnoreCase(theme)) {
            factory = new DarkGUIFactory();
        } else {
            System.err.println("Unknown theme: " + theme);
            System.err.println("Usage: java Main [light|dark]");
            return;
        }

        SettingsScreen screen = new SettingsScreen(factory);
        screen.show();
    }
}
```

### 5.1. Compile and Run

Save as `Main.java`, open a terminal in the directory containing the file, and run:

```bash
javac Main.java
java Main light
```

Expected output:

```text
[Light] Button [Save]
[Light] Checkbox [x] Auto-save
```

Run again with the Dark factory:

```bash
java Main dark
```

Expected output:

```text
[Dark] Button <Save>
[Dark] Checkbox <x> Auto-save
```

When no argument is passed, the program selects Light. If another theme name is given, the program prints usage instructions and exits, avoiding silently falling back to an unintended family.

### 5.2. Mapping Each UML Relationship to Its Location in Code

| In Code | Appropriate Arrow | What It Proves |
| --- | --- | --- |
| `final class LightGUIFactory implements GUIFactory` | `GUIFactory <|.. LightGUIFactory` | Concrete Factory implements the Abstract Factory contract. |
| `final class LightCheckbox implements Checkbox` | `Checkbox <|.. LightCheckbox` | Concrete Product implements Abstract Product. |
| `Button createButton()` in `GUIFactory` | `GUIFactory ..> Button` | Abstract factory uses only **the shared product type**. |
| `return new LightButton();` | `LightGUIFactory ..> LightButton` | Concrete factory knows the concrete product class. |
| `SettingsScreen(GUIFactory factory)` | `SettingsScreen ..> GUIFactory` | Client requires the factory without storing it in a field. |
| `private final Button saveButton` | `SettingsScreen --> Button` | Client holds a reference to the abstract product. |
| `factory.createCheckbox()` | Usage dependency on `GUIFactory`'s method | Client requests a product through the factory contract. |
| `new DarkGUIFactory()` in `Main` | `Main ..> DarkGUIFactory` | Platform/theme choice resides at the assembly point. |

Because `SettingsScreen` has no `new LightButton()`, `new DarkButton()`, or concrete product parameter types, **there is no need to draw a direct dependency** from the client to concrete product classes. At runtime, the client *may hold an instance* of `LightButton`, yet at the source-code level it knows only the `Button` reference type.

This point is crucial: **a class diagram represents type relationships and static dependencies**, not which exact runtime objects are created on a given run. We need to combine the class diagram with the execution flow to understand the dynamic behavior.

## 6. Runtime Collaboration: Reading from Class Diagram to Sequence Diagram

When running `java Main dark`, the interaction flow is:

1. `Main` creates `DarkGUIFactory` and passes it into `SettingsScreen` as type `GUIFactory`.
2. `SettingsScreen`'s constructor calls `createButton()` and `createCheckbox()` on **the same factory**.
3. `DarkGUIFactory` creates `DarkButton` and `DarkCheckbox`, then returns them as `Button` and `Checkbox`.
4. The client stores both references and calls `render()` when `show()` executes.

```mermaid
sequenceDiagram
    participant Main
    participant Factory as DarkGUIFactory
    participant Client as SettingsScreen
    participant Btn as DarkButton
    participant Check as DarkCheckbox

    Main->>Factory: new DarkGUIFactory()
    Main->>Client: new SettingsScreen(factory)
    Client->>Factory: createButton()
    Factory->>Btn: new DarkButton()
    Btn-->>Client: Button
    Client->>Factory: createCheckbox()
    Factory->>Check: new DarkCheckbox()
    Check-->>Client: Checkbox
    Main->>Client: show()
    Client->>Btn: render("Save")
    Btn-->>Client: "[Dark] Button <Save>"
    Client->>Check: render("Auto-save", true)
    Check-->>Client: "[Dark] Checkbox <x> Auto-save"
```

In the sequence diagram, arrows show **calls over time**. Alongside that information, the class diagram shows **stable relationships among types**: the client receives a `GUIFactory`, concrete factories implement interfaces and depend on concrete products.

The sequence diagram shows that `createButton()` creates `DarkButton`; the class diagram explains why `SettingsScreen` code still compiles if `DarkGUIFactory` is replaced by `LightGUIFactory`: both return `Button` and `Checkbox` as declared by the contract.

### Difference Between Compile-Time Dependencies and Runtime Instances

- **Static dependencies:** `SettingsScreen` references the interfaces `Button`, `Checkbox`, and `GUIFactory`; client code never mentions Dark or Light classes.
- **Actual objects:** with `DarkGUIFactory`, runtime references point to `DarkButton`/`DarkCheckbox` instances.
- **Dynamic dispatch:** Java invokes the right `render()` implementation on the actual object, even though the variable's type is an interface.

**Dependency inversion** here means high-level business code (client) depends on product and factory **abstractions**. Concrete factories depend on concrete products, and implementation selection is moved to `Main`. This should not be described as "the client has no dependencies at all": the client still depends on the **interfaces** it uses.

## 7. Arrows Show Where Changes Will Propagate

### 7.1. Adding a New Family: HighContrast

Suppose the application requires a high-contrast theme. We add:

- `HighContrastButton implements Button`.
- `HighContrastCheckbox implements Checkbox`.
- `HighContrastGUIFactory implements GUIFactory`, returning those two new products.
- A factory selection branch in `Main` or assembly configuration.

On the UML diagram, we only add realization relationships to existing interfaces, plus dependencies from the new concrete factory to the new concrete products. `SettingsScreen` still depends on `GUIFactory`/`Button`/`Checkbox`; no new arrows point from the client to HighContrast classes.

This demonstrates a strength of Abstract Factory: **adding a new product family has relatively little impact on the client** as long as product types and their contracts remain unchanged.

### 7.2. Adding a New Product Type: Slider

Suppose every theme also needs a `Slider`. We must:

1. Create the `Slider` interface.
2. Add `Slider createSlider()` to `GUIFactory`.
3. Add `LightSlider`, `DarkSlider`, and variants for all currently supported families.
4. Implement `createSlider()` in **every** concrete factory.
5. Modify `SettingsScreen` only if this client actually needs to use the slider.

On the diagram, `GUIFactory` gains a dependency on `Slider`; each concrete factory gains a dependency on the concrete slider of its family. Existing `GUIFactory` implementations are affected by extending the contract, even if a current client does not yet need a slider.

**Design trade-off:** the pattern makes adding new **families** easier, while adding a new **product type** usually touches all concrete factories.

## 8. Incorrect Diagrams or Interpretations to Catch

### Error 1: Client Depends Directly on Concrete Products

If a screen class is written as:

```java
// Tight coupling example; not part of Main.java above.
final class RigidScreen {
    private final Button button = new LightButton();
    private final Checkbox checkbox = new LightCheckbox();
}
```

then the class diagram must show dependencies from `RigidScreen` to `LightButton` and `LightCheckbox`, because the client itself contains the `new` expressions. The client is coupled to the Light theme; changing themes may require modifying it.

**How to fix:** take `GUIFactory` via constructor, request both products through the factory, and store them under interface types like `SettingsScreen`.

### Error 2: Concrete Factory Mixes Products from Two Families

```java
// Consistency error example; Java types are still valid.
final class BrokenLightGUIFactory implements GUIFactory {
    @Override
    public Button createButton() {
        return new LightButton();
    }

    @Override
    public Checkbox createCheckbox() {
        return new DarkCheckbox(); // Wrong family for Light factory.
    }
}
```

On the diagram, this factory has dependencies on `LightButton` **and** `DarkCheckbox`. It still implements `GUIFactory` because both methods have the right return types, yet it breaks the promise of creating **a compatible family**.

UML clearly exposes the "wrong-family" dependency; Java's type system alone cannot prevent this bug using just `Button` and `Checkbox`. You need factory contract tests or more sophisticated type mechanisms if the problem demands strict enforcement.

### Error 3: Drawing the Realization Arrow in the Wrong Direction

`LightButton` **implements** `Button`, so the hollow triangle must point **toward `Button`**. If reversed, readers may think the interface depends on or implements the concrete class, contradicting the source code.

### Error 4: Confusing Dependency with Association or Composition

A factory calls `new LightButton()` and **immediately returns the object**, not necessarily storing it. In UML, `LightGUIFactory ..> LightButton` (*creates/depends on*) is usually sufficient; drawing an association implying long-term ownership or a filled-diamond composition without ownership/lifecycle facts is misleading.

In our example `SettingsScreen` stores `Button`/`Checkbox` fields, so association to those interfaces makes sense. If a client only creates a product inside a method, uses it, and discards it, a dashed dependency can reflect that more accurately.

### Error 5: Thinking the Composition Root Must Depend Only on Abstractions

Some place must decide whether to use `LightGUIFactory` or `DarkGUIFactory`. `Main` knows both concrete factories in order to pick at startup. This is a valid dependency at the **assembly boundary**; what matters is that the selection is not duplicated and scattered inside clients like `SettingsScreen`.

### Error 6: Bundling Unrelated Products into One Factory

A `GUIFactory` should create components that need theme synchronization. If `createInvoiceExporter()` and `createEmailSender()` are added simply because they also need `new`, the diagram will sprout dependencies from the factory to subsystems unrelated to theme compatibility. At that point, re-examine the family boundaries and separation of responsibilities.

## 9. Checklist When Reading an Abstract Factory Class Diagram

Read any diagram in the following order:

1. **Locate Abstract Products.** Which interfaces describe the product types the client needs? Are they free of theme/platform names?
2. **Locate Concrete Product families.** Which classes implement the same product type? Which classes belong to the same family?
3. **Locate Abstract Factory.** Does it declare enough methods to supply related product types, or does it only create a single object?
4. **Check realizations.** Does each concrete factory implement the right factory interface? Does each product implement the right product interface?
5. **Check dependencies from factories.** Does each concrete factory supply a complete set of same-family products?
6. **Locate the Client.** Does the client store or use abstractions, or instantiate concrete products directly?
7. **Locate the implementation selection point.** Is there a composition root/configuration choosing a concrete factory and passing it to the client?
8. **Assess changeability.** When adding a new product family, can the client stay untouched? When adding a new product type, which factories must change?

A satisfactory diagram must explain both **static dependencies** (which types the code must know) and **runtime substitutability** (which concrete factory supplies compatible products).

## 10. Practice Reading and Fixing UML

**Exercise 1.** Given the following code:

```java
class PreviewPanel {
    private final GUIFactory factory;

    PreviewPanel(GUIFactory factory) {
        this.factory = factory;
    }

    String preview() {
        return factory.createButton().render("Preview");
    }
}
```

Identify the difference between `PreviewPanel`'s relationship with `GUIFactory` and its relationship with `Button`.

**Suggested answer:** `PreviewPanel` **holds a field** of type `GUIFactory`, so an association can be drawn from the panel to the factory. The `preview()` method uses a `Button` product temporarily without storing a `Button` field, so a dependency can be drawn from the panel to `Button`. The choice of notation should be consistent with the lifecycle information being represented.

**Exercise 2.** A diagram shows an arrow `SettingsScreen ..> DarkButton`, yet `SettingsScreen`'s Java code only declares `Button` and calls `factory.createButton()`. Does this arrow reflect a static dependency?

**Suggested answer:** No, if the client does not mention `DarkButton` in any type or call location. The client may receive a `DarkButton` instance at runtime, yet its code depends only on `Button` and `GUIFactory`. A class diagram should accurately reflect type relationships, whereas an object diagram or sequence diagram can show runtime instances.

**Exercise 3.** A concrete factory named `LightGUIFactory` uses `new LightButton()` and `new DarkCheckbox()`. Which arrows reveal the issue?

**Suggested answer:** The two dependencies from `LightGUIFactory` to `LightButton` and `DarkCheckbox` show that the factory is mixing Light/Dark products. The error lies in **family consistency**, even though the return types are still `Button` and `Checkbox`.

**Exercise 4.** If `SettingsScreen` needs to create a new button every time a shortcut key is pressed, how does the class diagram change when the client **stores the factory** in a field rather than using it only in the constructor?

**Suggested answer:** Now the client can have an association to `GUIFactory` because it stores the factory for repeated calls. Depending on usage, the client might no longer hold every `Button` as a long-lived field. The change in **retention** relationships is reflected on the diagram, while the interfaces and product families remain unchanged.

**Exercise 5.** Can you create a class diagram containing only `GUIFactory` and `LightGUIFactory` and conclude that it completely describes Abstract Factory?

**Suggested answer:** No. You must show **which Abstract Product types are created**, the concrete products of each family, and how the client depends on abstractions. Omitting the products loses the very reason why a factory creating **a product family** is needed instead of a class creating a single object.

## 11. Things to Remember

The UML class diagram of Abstract Factory has a characteristic dependency structure:

- **Client → Abstract Factory and Abstract Product**: the client requests and uses interfaces, allowing product families to be swapped without modifying usage logic.
- **Concrete Factory → Concrete Product**: each factory knows concrete classes to create **the right set of products of the same family**.
- **Concrete Factory/Concrete Product → corresponding interface** via realization: implementations adhere to the declared contracts.
- **Composition root → Concrete Factory**: the assembly point decides which product family will be used at runtime.

When looking at these arrows, always ask **which UML relationship type the arrow represents, where the evidence is in code, and which classes will be impacted by changing a product family**. That is how to use UML to evaluate an Abstract Factory architecture rather than viewing a diagram merely as a list of class names.
