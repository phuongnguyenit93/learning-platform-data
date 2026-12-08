# Checking That the Client Depends Only on Abstractions at Defined Boundaries

> **Chapter:** Design Evaluation  
> **Module:** `SOFTWARE_DESIGN_DESIGN_PATTERN_CREATIONAL_ABSTRACT_FACTORY` — Learning about Abstract Factory in Design Patterns.

## 1. Purpose of the Evaluation

Abstract Factory allows a client to work with **multiple related product families** without having to instantiate concrete classes itself. When evaluating a design, do not merely ask "is there a `Factory` interface?"; you must determine **which class is allowed to select the family, which class creates products, and which class only uses them**.

After this lesson, you will be able to:

- Point out the **dependency boundaries** in an Abstract Factory design.
- Detect client dependencies on concrete factories/concrete products through `new`, data types, casts, type checks, or conditional branches.
- Verify the creation of a product set from the **same family**, even when the client only declares interfaces.
- Evaluate a design using a responsibility matrix, dependency diagram, Java examples, and an evaluation rubric.
- Distinguish where abstractions are required from where knowing concrete classes is valid, avoiding mechanical application of interfaces.

## 2. What Does "Client Depends Only on Abstractions" Mean?

In the context of Abstract Factory, the **client** is the code that needs to use products (for example, `SettingsScreen`), while **abstractions** are the shared contracts of the factory (`UIFactory`) and products (`Button`, `Checkbox`).

Suppose there are two UI component families:

| Product Type | Light Family | Dark Family |
| --- | --- | --- |
| Action button | `LightButton` | `DarkButton` |
| Checkbox | `LightCheckbox` | `DarkCheckbox` |
| Factory | `LightUIFactory` | `DarkUIFactory` |

Once it receives a `UIFactory`, the screen can request `createButton()` and `createCheckbox()`, and then invoke behavior on `Button` and `Checkbox`. The screen **does not need a compile-time dependency** on `LightButton` or `DarkUIFactory`.

This **does not mean the entire application is forbidden from mentioning concrete classes**. For the program to actually run, a wiring component must create or obtain `LightUIFactory` or `DarkUIFactory`. A concrete factory must also know the product classes it creates. The rule must be applied **at the chosen boundary**, such as the boundary between the screen and the UI component families.

### Boundary Matrix

| Location | Allowed to Know Concrete Classes? | Expected Dependencies |
| --- | --- | --- |
| `ApplicationBootstrap` / composition root | **Yes**, to select the family and wire components | Concrete factories and the factory interface |
| `LightUIFactory` / `DarkUIFactory` | **Yes**, to build products of their own family | Abstract factory, abstract products, concrete products of the same family |
| `SettingsScreen` (client using UI) | **Does not need** to know concrete UI | `UIFactory`, `Button`, `Checkbox` |
| Screen behavior handler class | **Does not need** to know concrete UI | Product interfaces and business contracts |
| Isolated tests of concrete factory/product | **Yes**, within test scope | Class under test and corresponding contract |

**Evaluation principle:** On the client side of the Abstract Factory boundary, static dependencies point toward **interfaces**. The wiring and implementation sides are allowed to depend on **concrete classes** because that is their responsibility.

## 3. Draw Boundaries Before Reviewing Code

A diagram clarifies design decisions:

```mermaid
flowchart TB
    subgraph W["Wiring point / family selection"]
        B["ApplicationBootstrap"]
    end
    subgraph A["Abstractions (contracts)"]
        F["UIFactory"]
        P1["Button"]
        P2["Checkbox"]
    end
    subgraph I["Family implementations"]
        LF["LightUIFactory"]
        DF["DarkUIFactory"]
        LP["LightButton, LightCheckbox"]
        DP["DarkButton, DarkCheckbox"]
    end
    subgraph C["Client using products"]
        S["SettingsScreen"]
    end

    B -->|"selects implementation"| LF
    B -->|"selects implementation"| DF
    B -->|"passes UIFactory"| S
    S -->|"depends on"| F
    S -->|"depends on"| P1
    S -->|"depends on"| P2
    LF -.->|"implements"| F
    DF -.->|"implements"| F
    LF -->|"creates"| LP
    DF -->|"creates"| DP
    LP -.->|"implements"| P1
    LP -.->|"implements"| P2
    DP -.->|"implements"| P1
    DP -.->|"implements"| P2
```

In this diagram, the dependency edges `SettingsScreen → UIFactory/Button/Checkbox` are **valid**. If arrows like `SettingsScreen → DarkButton` or `SettingsScreen → LightUIFactory` are added, they must be inspected because the boundary has been crossed.

A class diagram is only directional evidence; reviewing still requires reading method signatures, method bodies, and actual instantiation paths.

## 4. Identifying Boundary Violations

### 4.1. Client Instantiates a Concrete Product Directly

```java
// Violation example: client selects a Light product itself.
class SettingsScreen {
    private final Button saveButton = new LightButton();
}
```

`SettingsScreen` already knows `LightButton`. When Dark is needed, the client must modify code or add conditional branches. This is a concrete dependency right at the boundary that should be independent of product families.

### 4.2. Client Picks Individual Products via Separate Branches

```java
// Violation example: creating multiple variants through independent decisions.
Button button = darkMode ? new DarkButton() : new LightButton();
Checkbox checkbox = darkMode ? new DarkCheckbox() : new LightCheckbox();
```

Even if both branches currently use `darkMode`, the client still has to know both families. A missed edit in one condition can produce a product set from different families. Select **one factory for a scope requiring consistency**, then call its creation methods.

### 4.3. Concrete Dependency Leaks Through Signatures

```java
// Violation: factory contract exposes a concrete product.
interface UIFactory {
    DarkButton createButton();
}

// Desired:
interface UIFactory {
    Button createButton();
}
```

Naming an interface a factory is not enough. If the method returns `DarkButton`, calling code still depends on the Dark variant; new families will not be able to follow the same shared contract naturally.

### 4.4. Client Casts or Checks Concrete Implementation Types

```java
Button button = factory.createButton();

if (button instanceof DarkButton) {
    ((DarkButton) button).enableDarkGlow();
}
```

The client is relying on behavior that only exists on `DarkButton`. This breaks substitutability with `LightButton`. Ask whether that behavior is a **common capability of all buttons** or an **internal configuration** of the Dark family. If it is a common capability, consider putting an appropriate contract in the abstraction; if it is family-specific configuration, move that handling into the implementation side or an appropriate configuration mechanism.

Do not add every family-specific method to the interface: otherwise, the interface will grow full of behaviors meaningless to other families.

### 4.5. Client Calls a Factory Selector in Multiple Places

```java
// Design smell: client knows the registry and re-selects the family per product.
Button button = FactoryRegistry.forTheme(theme).createButton();
Checkbox checkbox = FactoryRegistry.forTheme(otherTheme).createCheckbox();
```

Even though the registry returns `UIFactory`, having the client re-select the family for each product still mixes configuration decisions into usage code. For a UI scope that needs synchronization, select the factory at the wiring point and pass that instance to the client.

## 5. Java Example: A Boundary-Compliant Design

The following example keeps implementation classes behind `UIFactory`, `Button`, and `Checkbox`. The point allowed to know `LightUIFactory`/`DarkUIFactory` is `chooseFactory()`.

Save as `BoundaryEvaluationDemo.java`:

```java
public class BoundaryEvaluationDemo {
    // Two abstract products.
    interface Button {
        void click();
    }

    interface Checkbox {
        void toggle();
    }

    // Abstract factory: no Light/Dark names exposed in signatures.
    interface UIFactory {
        Button createButton();
        Checkbox createCheckbox();
    }

    // Concrete products belonging to the Light family.
    static final class LightButton implements Button {
        @Override
        public void click() {
            System.out.println("Nhấn nút [Light]");
        }
    }

    static final class LightCheckbox implements Checkbox {
        @Override
        public void toggle() {
            System.out.println("Đổi trạng thái ô chọn [Light]");
        }
    }

    // Concrete products belonging to the Dark family.
    static final class DarkButton implements Button {
        @Override
        public void click() {
            System.out.println("Nhấn nút [Dark]");
        }
    }

    static final class DarkCheckbox implements Checkbox {
        @Override
        public void toggle() {
            System.out.println("Đổi trạng thái ô chọn [Dark]");
        }
    }

    // Concrete factories: valid places to know and instantiate concrete products.
    static final class LightUIFactory implements UIFactory {
        @Override
        public Button createButton() {
            return new LightButton();
        }

        @Override
        public Checkbox createCheckbox() {
            return new LightCheckbox();
        }
    }

    static final class DarkUIFactory implements UIFactory {
        @Override
        public Button createButton() {
            return new DarkButton();
        }

        @Override
        public Checkbox createCheckbox() {
            return new DarkCheckbox();
        }
    }

    // Client: knows only the factory contract and product contracts.
    static final class SettingsScreen {
        private final Button button;
        private final Checkbox checkbox;

        SettingsScreen(UIFactory factory) {
            this.button = factory.createButton();
            this.checkbox = factory.createCheckbox();
        }

        void interact() {
            button.click();
            checkbox.toggle();
        }
    }

    // Composition root: permitted to select the concrete factory.
    static UIFactory chooseFactory(String theme) {
        if ("light".equalsIgnoreCase(theme)) {
            return new LightUIFactory();
        }
        if ("dark".equalsIgnoreCase(theme)) {
            return new DarkUIFactory();
        }
        throw new IllegalArgumentException("Theme không hợp lệ: " + theme);
    }

    public static void main(String[] args) {
        String theme = args.length == 0 ? "light" : args[0];
        UIFactory factory = chooseFactory(theme);
        SettingsScreen screen = new SettingsScreen(factory);
        screen.interact();
    }
}
```

Compile/run with the JDK:

```bash
javac BoundaryEvaluationDemo.java
java BoundaryEvaluationDemo dark
```

Expected output:

```text
Nhấn nút [Dark]
Đổi trạng thái ô chọn [Dark]
```

When changing the argument to `light`, only `chooseFactory()` determines which implementation is supplied. `SettingsScreen` code does not change. This is direct evidence that the client boundary is not tied to a concrete family.

**Note:** When a theme needs to change after the screen has already created products, the application typically must recreate the screen/products or apply an appropriate update mechanism. Reassigning a variable pointing to a factory does not automatically switch already-created objects to the new family.

## 6. Step-by-Step Dependency Review Process

### Step 1 — Lock Down the Scope Requiring Substitutability

Specify which configuration determines the product family and which product types must go together.

For example: "Within a settings screen, every `Button` and `Checkbox` belongs to the Light family or all belong to the Dark family." This is the **invariant** of the scope under evaluation.

### Step 2 — Identify the Client Side and the Wiring Side

On the diagram or in design documents, mark:

- **Family-selection side:** `main`, composition root, provider/registry called at initialization.
- **Creation side:** concrete factories and concrete products.
- **Usage side:** screens, services, or use cases executing behavior.

Do not judge a line like `new LightUIFactory()` as wrong merely because it uses the `new` keyword. It is valid in the composition root, but suspicious when it appears in screen behavior handling code.

### Step 3 — Check Static Dependencies of the Client

Read the **imports, field types, constructor parameters, return types, and method bodies** of each client. Look for signals:

| Signal in Client | Review Question |
| --- | --- |
| `new LightButton()` | Why is the client creating products itself instead of asking the factory? |
| `LightUIFactory factory` | Does the client need to know the concrete factory type or only `UIFactory`? |
| `DarkButton button` | Can the variable be declared using `Button`? |
| `instanceof LightButton` or casting | Is any behavior leaking out of the abstraction? |
| `switch(theme)`/`if (providerId)` around product operations | Is the family-selection decision living inside the client? |
| `FactoryRegistry.getCurrent()` in multiple places | Is the client implicitly re-selecting a factory, risking family mismatch or global state coupling? |

This is a **checklist for finding code to inspect closely**, not a rule banning every `new`, `if`, or concrete dependency across the entire codebase.

### Step 4 — Check That Abstractions Are Sufficient and Stable

Verify that `UIFactory` returns the proper product interfaces, and that product interfaces declare the behaviors the client needs without tying to a concrete family.

If the client still has to cast, the root cause is usually that **the contract does not match actual needs** or responsibilities are placed in the wrong class. Do not patch it by adding `instanceof` for every family.

### Step 5 — Check Each Concrete Factory

Use a matrix to audit outputs:

| Method | `LightUIFactory` | `DarkUIFactory` |
| --- | --- | --- |
| `createButton()` | `LightButton` | `DarkButton` |
| `createCheckbox()` | `LightCheckbox` | `DarkCheckbox` |

A factory can **implement the right interface but return the wrong family**. For example, `DarkUIFactory.createCheckbox()` returning `LightCheckbox` is still valid for the `Checkbox` type, yet violates the Light/Dark invariant. Therefore, both **concrete factory implementations** and actual runtime scenarios must be checked.

### Step 6 — Check Where the Factory Is Selected and Passed

Place the family-selection decision at a sensible point such as the composition root, then pass `UIFactory` into the client via constructor or the application's dependency injection mechanism.

If a request/screen must share a family, objects within that scope need to receive the same factory decision. Avoid a global `currentFactory` state that can be mutated unexpectedly across concurrent requests or execution threads.

### Step 7 — Verify Change Scenarios

Pose two hypothetical requirements:

1. **Add the `HighContrast` family:** Can you write `HighContrastUIFactory`, `HighContrastButton`, and `HighContrastCheckbox`, and then update the selection point, without modifying `SettingsScreen`?
2. **Add the `Slider` product type:** Must you update `UIFactory` and all concrete factories? If yes, that is the inherent extension cost **along the product-type axis** of Abstract Factory.

If adding a new family always forces editing conditional branches inside the client, the decoupling goal has not been achieved.

## 7. Is Relying Only on Interfaces Enough?

**Not enough.** A client declaring only `Button` and `Checkbox` can still receive incompatible products if family selection is inconsistent or a concrete factory creates the wrong product.

Distinguish two verification layers:

| Layer | What to Verify | Error Example |
| --- | --- | --- |
| **Compile-time structure** | Client depends only on abstract factory/products at the chosen boundary | `SettingsScreen` uses `DarkButton` in a signature |
| **Runtime creation consistency** | Each factory creates a complete set of one family and the client receives the right factory for its scope | `DarkUIFactory` returns `LightCheckbox` |
| **Configuration and lifecycle flow** | Factory is chosen at the right time and scope, and products are updated/recreated when needed | Theme changed, yet screen still holds old products |

Abstractions reduce coupling to implementations, but **do not automatically prove that products share a family or that runtime configuration is correct**.

## 8. Testing and Acceptance Criteria

The following tests can support evaluation:

| Test Case | How to Execute | Expected Result |
| --- | --- | --- |
| Client uses a fake factory | Supply a fake `UIFactory` returning `Button`/`Checkbox` that record calls | Client initializes and works without concrete Light/Dark classes |
| Light family | Call both creation methods on `LightUIFactory` | Both products are Light variants |
| Dark family | Call both creation methods on `DarkUIFactory` | Both products are Dark variants |
| Configuration switch | Run the application sequentially with `light` and `dark` | Behavior changes by family; client does not change |
| Add a third family (hypothetical exercise) | Design `HighContrastUIFactory` | No need to add branches to `SettingsScreen` |
| Test invalid configuration error | Pass an unsupported theme value | Clearly rejected; does not silently mix variants from two families |

Example of a simple fake factory for testing the client side:

```java
// Place in tests or within an appropriate scope with the declared interfaces.
final class FakeUIFactory implements UIFactory {
    int buttonsCreated;
    int checkboxesCreated;

    @Override
    public Button createButton() {
        buttonsCreated++;
        return () -> { /* record click if needed */ };
    }

    @Override
    public Checkbox createCheckbox() {
        checkboxesCreated++;
        return () -> { /* record toggle if needed */ };
    }
}

// Test creates SettingsScreen with FakeUIFactory, then checks
// buttonsCreated == 1 and checkboxesCreated == 1.
```

The fake factory uses lambdas because `Button` and `Checkbox` in the example each have only one abstract method. In real projects, use a fake, stub, or mock suitable for your testing toolkit.

## 9. Design Evaluation Scorecard

Score each criterion **0 = not met, 1 = partially met, 2 = met**.

| Criterion | Signs of Scoring 2 Points | Score |
| --- | --- | ---: |
| Boundary identification | Clearly distinguishes composition root, factory implementation, and client | /2 |
| Static client dependencies | No references to concrete factory/product in client via types, instantiation, casts, or classification branches | /2 |
| Abstraction contracts | Abstract factory returns product interfaces; behaviors needed by client are in appropriate contracts | /2 |
| Within-family consistency | Each concrete factory creates variants of the right family across all product types | /2 |
| Substitutability and testability | Swapping families or supplying a fake factory requires no client code changes | /2 |
| **Total** | **10 points** | **/10** |

**Interpretation suggestions:**

- **9–10:** Clear boundaries, good structure; still verify behavior and lifecycle against real requirements.
- **7–8:** Mostly correct; address remaining dependencies or missing test evidence.
- **0–6:** Revisit the design at the Abstract Factory boundary before expanding product families.

The scorecard is only a review guide and does not replace business requirements or real runtime testing.

## 10. Self-Evaluation Exercise

Inspect the following code snippet:

```java
class ProfileScreen {
    private final UIFactory factory;

    ProfileScreen(UIFactory factory) {
        this.factory = factory;
    }

    void show() {
        Button button = factory.createButton();
        button.click();

        if (button instanceof DarkButton) {
            System.out.println("Đang dùng giao diện tối");
        }
    }
}
```

Answer:

1. Does the constructor of `ProfileScreen` comply with the abstraction boundary?
2. What dependency does the `instanceof DarkButton` expression show is still leaking into the client?
3. If you only want to display the text "Đang dùng giao diện tối" ("Using dark theme"), is it strictly necessary to query the `Button` type? Which component should be responsible for providing theme status information?
4. If `HighContrastButton` is added, is this client truly open for extension without modification?
5. Rewrite `show()` so that it does not depend on concrete products.

**Guided answer:** The constructor already accepts an abstraction; the violation is checking the concrete type in `show()`. Theme status can be provided as configuration/display data separate from identifying the `Button` type. After removing the type check, the client's behavior code only needs:

```java
void show() {
    Button button = factory.createButton();
    button.click();
}
```

Not every piece of theme information should be added to `Button`. Place the data in the component responsible for owning that state.

## 11. Inspection Conclusion

An Abstract Factory design achieves the goal **"client depends only on abstractions at defined boundaries"** when it can clearly demonstrate:

1. **Where the boundary lies:** for example, between `SettingsScreen` and the UI component group.
2. **Which contracts the client uses:** `UIFactory`, `Button`, `Checkbox`.
3. **Where concrete classes appear:** the composition root and concrete factories/products.
4. **Whether created products are consistent:** each factory supplies its complete family.
5. **Evidence when swapping families:** adding or changing a family does not require rewriting the client's product-usage logic.

**Key takeaway:** Evaluate Abstract Factory by both **dependency direction** and **product-family consistency**. Interfaces are tools to decouple the client from implementations; responsibility boundaries and how factories are selected determine whether the design is genuinely flexible.
