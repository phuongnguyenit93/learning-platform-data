# Checking the Ability to Correctly Explain the Roles of Factory, Product, and Client

## 1. Evaluation Objective

In **Abstract Factory** (a design pattern in the *Creational Design Patterns* group), memorizing class names is not enough to prove a good design. Learners must be able to explain **who creates the objects, who uses the objects, and why the created objects must belong to the same family**.

This evaluation focuses on three role groups:

1. **Factory:** Defines and carries out the creation of related product types.
2. **Product:** Defines the usage contract; provides concrete variants for each family.
3. **Client:** Uses products through a shared contract without deciding concrete product classes itself.

After the lesson, you should be able to read Java code and provide well-grounded answers to:

- Which components are the *Abstract Factory*, *Concrete Factory*, *Abstract Product*, *Concrete Product*, and *Client*?
- Which objects does a product creation request pass through, and which class actually calls `new`?
- Why must the Windows factory create both a button and a checkbox in the Windows style?
- How does adding a new **product family** differ from adding a new **product type**?
- Which cases cause the client to depend improperly on concrete classes or mix product families?

What is being evaluated here is **the ability to reason about design**, not just whether the program compiles and produces the expected output.

## 2. Running Scenario: A Cross-Platform Settings Screen

An application has a settings screen containing a `Button` (save button) and a `Checkbox` (toggle auto-save). The application runs with two UI families:

| UI Family | Button | Checkbox |
| --- | --- | --- |
| Windows | `WindowsButton` | `WindowsCheckbox` |
| macOS | `MacOSButton` | `MacOSCheckbox` |

Design requirement: the settings screen must use **the same UI family** for both components. At the same time, the settings screen code must work for both Windows and macOS without branching on the platform name.

Dependency diagram:

```mermaid
classDiagram
    direction TB
    class GUIFactory {
        <<interface>>
        +createButton() Button
        +createCheckbox() Checkbox
    }
    class Button {
        <<interface>>
        +render(String caption) String
    }
    class Checkbox {
        <<interface>>
        +render(String caption, boolean checked) String
    }
    class WindowsFactory
    class MacOSFactory
    class WindowsButton
    class WindowsCheckbox
    class MacOSButton
    class MacOSCheckbox
    class SettingsPanel
    class Main

    GUIFactory <|.. WindowsFactory
    GUIFactory <|.. MacOSFactory
    Button <|.. WindowsButton
    Button <|.. MacOSButton
    Checkbox <|.. WindowsCheckbox
    Checkbox <|.. MacOSCheckbox
    WindowsFactory ..> WindowsButton : creates
    WindowsFactory ..> WindowsCheckbox : creates
    MacOSFactory ..> MacOSButton : creates
    MacOSFactory ..> MacOSCheckbox : creates
    SettingsPanel --> GUIFactory : receives
    SettingsPanel --> Button : uses
    SettingsPanel --> Checkbox : uses
    Main ..> WindowsFactory : selects
    Main ..> MacOSFactory : selects
```

**Terminology note:** `GUIFactory` is the **Abstract Factory**, while `WindowsFactory` and `MacOSFactory` are **Concrete Factories**. Similarly, `Button`/`Checkbox` are **Abstract Products**, whereas the Windows/macOS variants are **Concrete Products**. `SettingsPanel` is the **Client** using the products; `Main` is the configuration and wiring point (*composition root*) that selects the factory.

## 3. Java Code for Role Analysis

The following code is self-contained and placed entirely in `Main.java`. The `render` methods return strings so the design flow can be observed without depending on a GUI library; this is a structural simulation of Abstract Factory and does not create real windows.

```java
// Main.java

// Abstract Product: contract for using a button.
interface Button {
    String render(String caption);
}

// Abstract Product: contract for using a checkbox.
interface Checkbox {
    String render(String caption, boolean checked);
}

// Abstract Factory: declares the product types in a family.
interface GUIFactory {
    Button createButton();
    Checkbox createCheckbox();
}

// Concrete Products belonging to the Windows family.
final class WindowsButton implements Button {
    @Override
    public String render(String caption) {
        return "Windows button: [" + caption + "]";
    }
}

final class WindowsCheckbox implements Checkbox {
    @Override
    public String render(String caption, boolean checked) {
        return "Windows checkbox: [" + (checked ? "x" : " ") + "] " + caption;
    }
}

// Concrete Products belonging to the macOS family.
final class MacOSButton implements Button {
    @Override
    public String render(String caption) {
        return "macOS button: (" + caption + ")";
    }
}

final class MacOSCheckbox implements Checkbox {
    @Override
    public String render(String caption, boolean checked) {
        return "macOS checkbox: (" + (checked ? "x" : " ") + ") " + caption;
    }
}

// Concrete Factory: creates all products belonging to the Windows family.
final class WindowsFactory implements GUIFactory {
    @Override
    public Button createButton() {
        return new WindowsButton();
    }

    @Override
    public Checkbox createCheckbox() {
        return new WindowsCheckbox();
    }
}

// Concrete Factory: creates all products belonging to the macOS family.
final class MacOSFactory implements GUIFactory {
    @Override
    public Button createButton() {
        return new MacOSButton();
    }

    @Override
    public Checkbox createCheckbox() {
        return new MacOSCheckbox();
    }
}

// Client: requests products through the factory, uses them through interfaces.
final class SettingsPanel {
    private final Button saveButton;
    private final Checkbox autoSaveCheckbox;

    SettingsPanel(GUIFactory factory) {
        saveButton = factory.createButton();
        autoSaveCheckbox = factory.createCheckbox();
    }

    void show() {
        System.out.println(saveButton.render("Save"));
        System.out.println(autoSaveCheckbox.render("Auto-save", true));
    }
}

// Composition root: selects the factory for the entire screen.
public class Main {
    public static void main(String[] args) {
        String platform = args.length == 0 ? "windows" : args[0];
        GUIFactory factory;

        if ("windows".equalsIgnoreCase(platform)) {
            factory = new WindowsFactory();
        } else if ("macos".equalsIgnoreCase(platform)) {
            factory = new MacOSFactory();
        } else {
            System.err.println("Use: java Main [windows|macos]");
            return;
        }

        new SettingsPanel(factory).show();
    }
}
```

Test with the JDK:

```bash
javac Main.java
java Main windows
java Main macos
```

Output of `java Main windows`:

```text
Windows button: [Save]
Windows checkbox: [x] Auto-save
```

Output of `java Main macos`:

```text
macOS button: (Save)
macOS checkbox: (x) Auto-save
```

Both runs produce different concrete products while using **the exact same `SettingsPanel` code**. This is observable evidence that the client does not depend directly on the Windows/macOS product classes.

## 4. Correctly Explaining Each Role

### 4.1. Factory: Where the *Product Set* to Create Is Decided

`GUIFactory` **declares** `createButton()` and `createCheckbox()`. It does not specify whether it will return `WindowsButton` or `MacOSButton`. This is the product creation contract, allowing the client to request products without naming concrete classes.

`WindowsFactory` and `MacOSFactory` **implement** that contract. The concrete factories themselves use `new` to create products of a single family. Because `WindowsFactory.createButton()` creates `WindowsButton` and `WindowsFactory.createCheckbox()` creates `WindowsCheckbox`, callers using this factory receive a consistent Windows product set.

An inaccurate explanation is: "`GUIFactory` draws the UI for the application itself." In reality, the factory is responsible for **creating or providing** products. Using or displaying products belongs to the objects that consume the products and the implementation of the products themselves.

> **Check question:** If `WindowsFactory` is replaced with `MacOSFactory` in `Main`, which class must change?  
> **Standard answer:** The selection in `Main` changes; `SettingsPanel` does not need modification because it only receives `GUIFactory` and uses product interfaces.

### 4.2. Product: Shared Contract and Family-Specific Behavior

`Button` and `Checkbox` are **two different product types**, each with its own operation contract. `WindowsButton` and `MacOSButton` both implement `Button`; `WindowsCheckbox` and `MacOSCheckbox` both implement `Checkbox`.

Two axes must be distinguished:

| Classification Axis | Question | In the Example |
| --- | --- | --- |
| **Product type** | What kind of component is this? | `Button` or `Checkbox` |
| **Product family** | Which variant does the component carry? | Windows or macOS |

Therefore, `WindowsButton` and `MacOSButton` are **variants of the same product type**. Meanwhile, `WindowsButton` and `WindowsCheckbox` belong to **the same family**, even though they are two different types.

`Button` and `Checkbox` do not enforce the coordination rules of the entire family by themselves; the concrete factories are responsible for choosing the right variants. Family compatibility is a **commitment of the design and the factory implementation**, not something Java verifies automatically solely through the `Button`/`Checkbox` return types.

> **Check question:** Which product type and product family does `WindowsCheckbox` belong to?  
> **Standard answer:** It is a Concrete Product belonging to the **`Checkbox` type** and the **Windows family**.

### 4.3. Client: Using Products Without Coupling to Concrete Classes

`SettingsPanel` is the client because it needs to use `Button` and `Checkbox` to render the settings screen. It receives `GUIFactory` via its constructor, requests products, and stores the results in interface-typed fields.

In `SettingsPanel`, none of the following appear:

```java
// The following expressions DO NOT appear in the sample SettingsPanel.
// new WindowsButton();
// new MacOSCheckbox();
// if (platform.equals("windows")) { ... }
```

The client **is allowed to know about `GUIFactory`** and call creation methods through that interface. The key requirement is that the client does not have to decide which *concrete product* gets created. If a client has a special condition to pick `WindowsButton` directly, the ability to swap families via the factory has already been compromised.

In the example, `Main` knows the names `WindowsFactory` and `MacOSFactory` to wire the system together. This **does not violate** the intent of the pattern: a configuration point usually needs to know concrete classes; dependencies on concrete products are kept outside the logic of `SettingsPanel`.

> **Check question:** Why can `Main` call `new WindowsFactory()` while `SettingsPanel` is still considered platform-independent?  
> **Standard answer:** `Main` is responsible for selecting and passing the dependency; `SettingsPanel` only receives `GUIFactory`, works with `Button`/`Checkbox`, and does not branch on platform.

## 5. Inspecting the Object Creation and Usage Flow

When running `java Main macos`, trace the steps:

1. `Main` selects `new MacOSFactory()` and holds a `GUIFactory`-typed reference.
2. `Main` passes the factory to the constructor of `SettingsPanel`.
3. `SettingsPanel` calls `factory.createButton()`; `MacOSFactory` creates `MacOSButton`.
4. `SettingsPanel` calls `factory.createCheckbox()`; `MacOSFactory` creates `MacOSCheckbox`.
5. `SettingsPanel.show()` uses both products through the `Button` and `Checkbox` interfaces.

```mermaid
sequenceDiagram
    actor User
    participant Main
    participant MacFactory as MacOSFactory
    participant Panel as SettingsPanel
    participant Btn as MacOSButton
    participant Check as MacOSCheckbox
    User->>Main: java Main macos
    Main->>MacFactory: new MacOSFactory()
    Main->>Panel: new SettingsPanel(factory)
    Panel->>MacFactory: createButton()
    MacFactory->>Btn: new MacOSButton()
    Btn-->>Panel: Button
    Panel->>MacFactory: createCheckbox()
    MacFactory->>Check: new MacOSCheckbox()
    Check-->>Panel: Checkbox
    Main->>Panel: show()
    Panel->>Btn: render("Save")
    Panel->>Check: render("Auto-save", true)
```

A complete explanation should mention **both stages**: the factory creates the objects and the client uses the objects. Merely saying "the factory decouples code" is too vague and fails to pinpoint which specific dependencies were moved out of the client.

## 6. Practice Spotting and Fixing Explanation or Design Errors

### Case A: A Factory Mixes Two Product Families

```java
// A design-flawed variant, even though Java types remain valid.
final class BrokenWindowsFactory implements GUIFactory {
    @Override
    public Button createButton() {
        return new WindowsButton();
    }

    @Override
    public Checkbox createCheckbox() {
        return new MacOSCheckbox(); // Wrong product family.
    }
}
```

**Explanation required:** `BrokenWindowsFactory` still satisfies the return type of `GUIFactory`, because `MacOSCheckbox` is of type `Checkbox`. However, it breaks the commitment to provide a **consistent product family**. The fix is to return `WindowsCheckbox`, or redesign the factory name and contract if mixed UIs are intentionally supported.

### Case B: The Client Instantiates Concrete Products Itself

```java
// Snippet directly coupled to concrete classes.
final class RigidPanel {
    private final Button saveButton = new WindowsButton();
    private final Checkbox autoSaveCheckbox = new WindowsCheckbox();
}
```

**Explanation required:** `RigidPanel` does not accept a factory, and the Windows UI choice is hardcoded inside the client. To use macOS, you must modify the client or add conditional branches right here. Fix the design by accepting `GUIFactory` in the constructor and calling `createButton()`/`createCheckbox()` like `SettingsPanel` above.

### Case C: The Client Depends on Concrete Types to Use Products

```java
// Illustrative example: not a standalone runnable snippet.
if (button instanceof WindowsButton) {
    // Windows-specific handling.
} else if (button instanceof MacOSButton) {
    // macOS-specific handling.
}
```

**Explanation required:** If a client frequently uses `instanceof` to choose operations by concrete class, the `Button` contract may be missing needed behavior or the abstraction is misplaced. Consider moving the shared behavior into the interface and letting each Concrete Product implement it. Not every `instanceof` is wrong, but it is a signal to re-examine the client's platform independence.

### Case D: Confusing Factory with Product

Statement: "`WindowsFactory` is a `Button` because it creates buttons."

**Explanation required:** Incorrect. The factory is the object that **provides products**, whereas `WindowsButton` is the **Concrete Product** implementing `Button`. Roles in a design pattern diagram are based on contracts and responsibilities, not on whether one class mentions another class's name.

## 7. Change-Scenario Evaluation Questions

Simply naming roles accurately is only the basic level. Someone who understands the pattern must be able to predict how the design will change when requirements change.

| New Requirement | Reasonable Approach | Affected Roles |
| --- | --- | --- |
| Add a Linux UI consisting of `Button` and `Checkbox`. | Add `LinuxButton`, `LinuxCheckbox`, and `LinuxFactory`; update the factory selection point in `Main`. | Add Concrete Products and Concrete Factory; `SettingsPanel` stays unchanged. |
| Add a `Slider` component type for **all** families. | Create a `Slider` interface, add `createSlider()` to `GUIFactory`, implement slider in every family, and update the factories. | Modify Abstract Factory and all Concrete Factories; add related Abstract/Concrete Products. |
| Change only the rendering style of the Windows button. | Modify `WindowsButton` or the corresponding UI implementation. | Windows Concrete Product; factory and client usually do not need changes. |
| Create a new screen using existing buttons and checkboxes. | Have the new client receive `GUIFactory` or abstract products passed from outside. | Add Client; reuse the factory/product system. |
| User wants to switch themes after the screen is open. | Recreate products from the new factory and update active components, or recreate the corresponding client. | Lifecycle design and product replacement mechanism; does not happen automatically by reassigning a factory variable. |

Why do the first two rows differ? Abstract Factory is structured to **make adding a complete product family easy**. Conversely, adding **a new product type** changes the factory contract, requiring updates across every concrete factory. This is a key trade-off when evaluating the choice of design pattern.

## 8. Rubric for Grading Explanations (10 Points)

Graders can use the following table when asking learners to inspect the code in Section 3 and explain the design. Each criterion is worth up to **2 points**:

| Criterion | 0 Points | 1 Point | 2 Points |
| --- | --- | --- | --- |
| **1. Identifying Factory** | Misidentifies factory as product/client. | Gives correct class names but fails to explain responsibilities. | Distinguishes `GUIFactory` from `WindowsFactory`/`MacOSFactory`, pinpointing where concrete products are created. |
| **2. Identifying Product** | Fails to distinguish product type and family. | Identifies some interfaces/classes. | Distinguishes Abstract/Concrete Product, correctly explains `Button`/`Checkbox` types and Windows/macOS families. |
| **3. Identifying Client** | Claims client must instantiate all concrete products. | Identifies `SettingsPanel` as client without justification. | Points out factory injection, interface usage, and the separate configuration role of `Main`. |
| **4. Explaining Flow and Consistency** | Cannot trace creation/usage flow. | States general order but omits why products share a family. | Traces `Main` → factory → product → client usage; explains the no-mixing guarantee. |
| **5. Predicting Changes and Trade-offs** | Fails to identify where to edit when requirements change. | Answers only one of the two extension directions. | Clearly distinguishes adding a new family vs. adding a new product type, stating corresponding impacts. |

Score interpretation guide:

- **9–10 points:** Accurate explanation backed by evidence from the code and able to predict impacts of design changes.
- **7–8 points:** Grasps most roles and processing flow, missing some details on family consistency or extension trade-offs.
- **5–6 points:** Can identify classes, but explanations of responsibilities and change consequences remain uncertain.
- **0–4 points:** Fundamental confusion between factory, product, and client; should re-read and trace the code from the beginning.

This rubric is a **learning assessment tool**, not an official GoF standard or a mechanical design-quality metric applicable to every system.

## 9. Applied Check Quiz and Guided Answers

Re-read `Main.java` in Section 3 and answer on your own before viewing the answers.

**Question 1.** When running `java Main macos`, which class selects the product family and which class executes `new MacOSCheckbox()`?

<details>
<summary>Answer</summary>

`Main` selects `MacOSFactory`; the method `MacOSFactory.createCheckbox()` executes `new MacOSCheckbox()`. `SettingsPanel` only requests a `Checkbox` through the factory.

</details>

**Question 2.** Why can `SettingsPanel` use `WindowsButton` and `MacOSButton` without mentioning either class name?

<details>
<summary>Answer</summary>

Both implement the `Button` interface. `SettingsPanel` receives a `Button`-typed reference and calls `render()`. Choosing the concrete variant resides in the passed-in factory.

</details>

**Question 3.** If `WindowsFactory.createCheckbox()` returns `MacOSCheckbox`, does Java force a type error? What is wrong with the design quality?

<details>
<summary>Answer</summary>

No. `MacOSCheckbox` implements `Checkbox`, so the return type remains valid. However, the factory has mixed two families, breaking the consistency convention of the created product set.

</details>

**Question 4.** When adding the Linux platform, is modifying `SettingsPanel` mandatory? When adding the `Slider` type for all platforms, is modifying `GUIFactory` mandatory?

<details>
<summary>Answer</summary>

Adding Linux with the existing product types does not require modifying `SettingsPanel` because it uses interfaces. You need to add Linux products and factory, plus the factory selection mechanism. Adding `Slider` alters the set of product types, so `createSlider()` must be added to `GUIFactory` and all concrete factories must be updated.

</details>

**Question 5.** Can a class be judged as a Client merely because its name is `Application`, `Screen`, or `Panel`?

<details>
<summary>Answer</summary>

No. You must read its responsibilities and dependencies: which class uses products to carry out business logic, whether it receives abstractions or creates concrete products, and whether it chooses the platform itself. Class names are only hints and do not determine design pattern roles.

</details>

## 10. Model Satisfactory Explanation

A concise yet sufficiently accurate explanation can be stated as follows:

> `GUIFactory` is the Abstract Factory because it declares how to request two product types, `Button` and `Checkbox`, without tying to concrete variants. `WindowsFactory` and `MacOSFactory` are Concrete Factories because they implement the creation methods, each providing a consistent set of platform products. `Button` and `Checkbox` are Abstract Products; `WindowsButton`, `MacOSButton`, `WindowsCheckbox`, and `MacOSCheckbox` are Concrete Products. `SettingsPanel` is the Client: it receives `GUIFactory`, obtains products, and calls `render()` through interfaces without instantiating Windows/macOS products itself. `Main` selects the concrete factory at startup. Therefore, the UI family can be swapped by changing the supplied factory while `SettingsPanel`'s product-usage logic remains unchanged. If a completely new product type is added, the `GUIFactory` contract and all existing factories must be extended.

When self-evaluating, cross-check your explanation against the **actual code**: which class declares the contract, which class supplies objects, which class uses objects, and which point decides the product family. Stating those pieces of evidence clearly is the surest way to demonstrate you accurately understand the three roles **factory – product – client** in Abstract Factory.
