# Drawing a UML Diagram and Implementing the Light and Dark Example in Java

In the **Practice Exercises** chapter of the **Abstract Factory** topic (creational design pattern), we will design a simulated UI application with two themes: **Light** and **Dark**. Each theme provides a set of components with a consistent display style. This lesson guides you through identifying product families, drawing a **UML class diagram**, implementing it in Java, running it, and evaluating the design.

The example only prints UI descriptions to the console so we can focus on the Abstract Factory structure, meaning it can run on a JDK without JavaFX, Swing, or external libraries.

## 1. Objectives and Problem Statement

After this practice lesson, learners can:

1. Distinguish **product type**, **product variant**, and **product family** in the Light/Dark example.
2. Draw a UML class diagram with accurate relationships among Abstract Factory, Concrete Factory, Abstract Product, Concrete Product, and Client.
3. Implement the interfaces, concrete classes, and client code in Java.
4. Switch the entire UI theme by selecting a single factory without modifying client code.
5. Verify product consistency and recognize the design's limitations.

### Functional Requirements

The application has a screen named **SettingsPanel**, which uses two component types:

- **Button**: a clickable button providing a `render()` operation.
- **Checkbox**: a selection box providing a `render()` operation.

The screen supports two **product families**:

| Product Family | Button Variant | Checkbox Variant | Style |
| --- | --- | --- | --- |
| Light | LightButton | LightCheckbox | Light background, dark content |
| Dark | DarkButton | DarkCheckbox | Dark background, light content |

Constraint: when the screen is created with the Light theme, both Button and Checkbox must belong to the Light family; with the Dark theme, both must belong to the Dark family. `SettingsPanel` code **must not directly instantiate** `LightButton`, `DarkButton`, `LightCheckbox`, or `DarkCheckbox`.

### Design Requirements

- Two product interfaces: **Button** and **Checkbox**.
- One factory interface: **ThemeFactory** with two methods, `createButton()` and `createCheckbox()`.
- Two concrete factories: **LightThemeFactory** and **DarkThemeFactory**.
- Four concrete products: `LightButton`, `DarkButton`, `LightCheckbox`, `DarkCheckbox`.
- Client **SettingsPanel** receives `ThemeFactory` externally via its constructor.
- Program entry point (**Main**) chooses the theme from startup arguments; defaults to Light.

## 2. Analysis Before Drawing UML

Clearly identify what role each component plays:

| Role in Abstract Factory | Component in This Exercise | Meaning |
| --- | --- | --- |
| Abstract Product | Button, Checkbox | Shared contract for each control type |
| Concrete Product | LightButton, DarkButton, LightCheckbox, DarkCheckbox | Concrete representation of each control |
| Abstract Factory | ThemeFactory | Contract for creating a set of controls |
| Concrete Factory | LightThemeFactory, DarkThemeFactory | Creates a set in the same theme |
| Client | SettingsPanel | Uses only interfaces and the passed-in factory object |
| Composition root | Main | Selects the concrete factory and wires objects together |

To distinguish **type** and **family**, read the product matrix:

- **By column:** Button and Checkbox are two types with different responsibilities.
- **By row:** Light and Dark are two families, each with one variant per type.
- **By cell:** `LightButton` or `DarkCheckbox` is a specific concrete product.

The two variants `LightButton` and `DarkButton` both implement the `Button` interface, yet **do not belong to the same family**. Conversely, `LightButton` and `LightCheckbox` belong to the **same Light family** even though they implement different interfaces.

## 3. Drawing the UML Class Diagram

### 3.1. Reference Diagram

Use the following Mermaid `classDiagram` syntax to represent the UML:

~~~mermaid
classDiagram
    direction TB

    class Button {
        <<interface>>
        +render() String
    }
    class Checkbox {
        <<interface>>
        +render() String
    }
    class ThemeFactory {
        <<interface>>
        +createButton() Button
        +createCheckbox() Checkbox
    }

    class LightButton {
        +render() String
    }
    class DarkButton {
        +render() String
    }
    class LightCheckbox {
        +render() String
    }
    class DarkCheckbox {
        +render() String
    }
    class LightThemeFactory {
        +createButton() Button
        +createCheckbox() Checkbox
    }
    class DarkThemeFactory {
        +createButton() Button
        +createCheckbox() Checkbox
    }
    class SettingsPanel {
        -button : Button
        -checkbox : Checkbox
        +SettingsPanel(factory : ThemeFactory)
        +show() String
    }

    Button <|.. LightButton
    Button <|.. DarkButton
    Checkbox <|.. LightCheckbox
    Checkbox <|.. DarkCheckbox
    ThemeFactory <|.. LightThemeFactory
    ThemeFactory <|.. DarkThemeFactory

    ThemeFactory ..> Button : createButton
    ThemeFactory ..> Checkbox : createCheckbox
    LightThemeFactory ..> LightButton : creates
    LightThemeFactory ..> LightCheckbox : creates
    DarkThemeFactory ..> DarkButton : creates
    DarkThemeFactory ..> DarkCheckbox : creates
    SettingsPanel ..> ThemeFactory : constructor parameter
    SettingsPanel --> Button : holds
    SettingsPanel --> Checkbox : holds
~~~

### 3.2. How to Read the Diagram

- The **dashed arrow with a hollow triangle** from `LightButton` to `Button` (notation `<|..`) is a **realization** relationship: the class implements the interface. The other variants and factories follow the same notation.
- The **dependency** arrow from a concrete factory to a concrete product (notation `..>`) indicates that the factory **creates** that type of object.
- `SettingsPanel` has an **association** with `Button` and `Checkbox` because it holds references to both objects, while depending on `ThemeFactory` via its constructor parameter.
- `ThemeFactory` depends on `Button` and `Checkbox` in the **return types** of its two creation methods. It does not need to know the class names `LightButton` or `DarkCheckbox`.

Key takeaway: **a concrete factory fully implements both product creation methods**; each method returns a variant belonging to the same family. That is the mechanism keeping the theme consistent during screen initialization.

### 3.3. Object Creation Flow Diagram

The sequence diagram shows that the Light/Dark decision is made **before** the client requests products:

~~~mermaid
sequenceDiagram
    actor User as Program Runner
    participant Main
    participant Factory as ThemeFactory
    participant Panel as SettingsPanel
    participant Button
    participant Checkbox
    User->>Main: Choose light or dark
    Main->>Main: Instantiate concrete factory
    Main->>Panel: new SettingsPanel(factory)
    Panel->>Factory: createButton()
    Factory-->>Panel: Same-theme Button
    Panel->>Factory: createCheckbox()
    Factory-->>Panel: Same-theme Checkbox
    Main->>Panel: show()
    Panel->>Button: render()
    Button-->>Panel: Button description string
    Panel->>Checkbox: render()
    Checkbox-->>Panel: Checkbox description string
    Panel-->>Main: Result
~~~

In Java, the `Factory` variable in the diagram has declared type `ThemeFactory`, but at runtime points to **LightThemeFactory** or **DarkThemeFactory**. It is **polymorphism** that determines which concrete creation method is invoked.

## 4. Complete Java Implementation

Create a file named **Main.java** and place all of the code below into it. The example uses nested classes so beginners can run it immediately in a single file; for larger projects, each interface/class should be separated into its own file.

~~~java
public class Main {
    // Abstract Products: two UI control types.
    interface Button {
        String render();
    }

    interface Checkbox {
        String render();
    }

    // Abstract Factory: how to create a set of same-theme products.
    interface ThemeFactory {
        Button createButton();
        Checkbox createCheckbox();
    }

    // Concrete Products of the Light family.
    static final class LightButton implements Button {
        @Override
        public String render() {
            return "[Light] Button: white background, black text";
        }
    }

    static final class LightCheckbox implements Checkbox {
        @Override
        public String render() {
            return "[Light] Checkbox: gray border, black checkmark";
        }
    }

    // Concrete Products of the Dark family.
    static final class DarkButton implements Button {
        @Override
        public String render() {
            return "[Dark] Button: black background, white text";
        }
    }

    static final class DarkCheckbox implements Checkbox {
        @Override
        public String render() {
            return "[Dark] Checkbox: light border, white checkmark";
        }
    }

    // Concrete Factory of the Light family.
    static final class LightThemeFactory implements ThemeFactory {
        @Override
        public Button createButton() {
            return new LightButton();
        }

        @Override
        public Checkbox createCheckbox() {
            return new LightCheckbox();
        }
    }

    // Concrete Factory of the Dark family.
    static final class DarkThemeFactory implements ThemeFactory {
        @Override
        public Button createButton() {
            return new DarkButton();
        }

        @Override
        public Checkbox createCheckbox() {
            return new DarkCheckbox();
        }
    }

    // Client: knows only abstract products and the abstract factory.
    static final class SettingsPanel {
        private final Button button;
        private final Checkbox checkbox;

        SettingsPanel(ThemeFactory factory) {
            this.button = factory.createButton();
            this.checkbox = factory.createCheckbox();
        }

        String show() {
            return button.render() + System.lineSeparator()
                    + checkbox.render();
        }
    }

    // Composition root: only here do concrete factories need to be known.
    private static ThemeFactory chooseFactory(String theme) {
        if ("light".equalsIgnoreCase(theme)) {
            return new LightThemeFactory();
        }
        if ("dark".equalsIgnoreCase(theme)) {
            return new DarkThemeFactory();
        }
        throw new IllegalArgumentException(
                "Invalid theme: " + theme
                + ". Only light or dark is supported.");
    }

    public static void main(String[] args) {
        String theme = args.length == 0 ? "light" : args[0];
        ThemeFactory factory = chooseFactory(theme);
        SettingsPanel settingsPanel = new SettingsPanel(factory);
        System.out.println(settingsPanel.show());
    }
}
~~~

### 4.1. Step-by-Step Implementation Breakdown

**Step 1 — Declare abstract products.** `Button` and `Checkbox` only define the `render()` behavior, with no Light/Dark details. The client can use them without knowing specifics of any variant.

**Step 2 — Write concrete products.** Each class simulates how one control type renders in one theme. For instance, `LightButton` and `DarkButton` both implement `Button` but return different description strings.

**Step 3 — Declare the abstract factory.** `ThemeFactory` has both `createButton()` and `createCheckbox()`. Each method returns an **interface**, not directly `LightButton` or `DarkCheckbox`.

**Step 4 — Write concrete factories.** `LightThemeFactory` always returns `LightButton` and `LightCheckbox`; `DarkThemeFactory` always returns `DarkButton` and `DarkCheckbox`. This is where the variant decision lives.

**Step 5 — Write the client.** `SettingsPanel` receives the factory through its constructor, calls both creation methods, and stores references only of types `Button` and `Checkbox`. Therefore, client code contains no theme conditionals or concrete product names.

**Step 6 — Choose the family at the composition root.** `Main` reads the command-line argument, chooses the appropriate concrete factory, and supplies it to `SettingsPanel`. Adding selection by config file, environment, or dependency injection can be implemented here without modifying `SettingsPanel`'s display logic.

## 5. Compiling, Running, and Comparing Output

With a JDK installed and `javac`/`java` available on `PATH`, open a terminal in the folder containing `Main.java` and run:

~~~text
javac -encoding UTF-8 Main.java
java Main light
~~~

Output:

~~~text
[Light] Button: white background, black text
[Light] Checkbox: gray border, black checkmark
~~~

Switch to Dark **without modifying SettingsPanel**:

~~~text
java Main dark
~~~

Output:

~~~text
[Dark] Button: black background, white text
[Dark] Checkbox: light border, white checkmark
~~~

With no arguments passed, the program defaults to Light:

~~~text
java Main
~~~

If an unsupported theme is passed, such as `java Main blue`, the program throws `IllegalArgumentException` with an invalid-theme message. This behavior avoids silently using the wrong product set.

**Note:** in this exercise, `render()` only returns a descriptive string rather than creating actual graphical buttons or checkboxes. When integrating a UI library, the same idea applies: concrete products switch to invoking the corresponding UI calls.

## 6. Verifying the Design with Specific Cases

Rather than merely checking whether the program prints to the screen, verify the correctness of the Abstract Factory model.

| Case | How to Execute | Expected Result |
| --- | --- | --- |
| Run Light theme | `java Main light` | Both lines start with `[Light]` |
| Run Dark theme | `java Main dark` | Both lines start with `[Dark]` |
| No arguments passed | `java Main` | Uses default Light family |
| Test uppercase/lowercase | `java Main DARK` | Still uses Dark family |
| Pass unknown theme | `java Main blue` | Input error message, no screen created |
| Inspect `SettingsPanel` | Read constructor and `show()` | No `new LightButton`, `new DarkCheckbox`, or `light`/`dark` conditionals |

You can add a small check inside `main`, right after selecting the factory and before creating `SettingsPanel`, to verify that a factory supplies the right family:

~~~java
// Optional snippet inside main, not a standalone program.
String expected = "dark".equalsIgnoreCase(theme) ? "[Dark]" : "[Light]";
String buttonText = factory.createButton().render();
String checkboxText = factory.createCheckbox().render();

if (!buttonText.startsWith(expected)
        || !checkboxText.startsWith(expected)) {
    throw new AssertionError("Factory mixed two product families");
}
~~~

The check above suffices to illustrate the rule in the console example; in real projects, **display strings are not reliable proof of type or compatibility**. You should test factories against the actual properties and constraints of products, such as theme tokens, protocols, or behaviors published in the contract.

### What Happens When Not Using the Same Factory?

If the client wires things manually as follows, the program still compiles, yet the UI mixes themes:

~~~java
// Counter-example snippet: DO NOT put inside SettingsPanel.
Button button = new LightButton();
Checkbox checkbox = new DarkCheckbox();
~~~

Having valid `Button` and `Checkbox` interfaces **does not automatically guarantee** they belong to the same family. Abstract Factory creates a **unified instantiation point** to uphold this convention, though each concrete factory must still be implemented properly.

## 7. Self-Practice Exercises

After running the baseline example, solve the exercises below on your own. Each exercise requires updating the UML diagram before modifying Java code so the diagram always reflects the design.

### Exercise A — Add a New Product Type: TextField

**Requirements:**

1. Add a `TextField` interface with a `render()` method returning `String`.
2. Write `LightTextField` and `DarkTextField`.
3. Add `createTextField()` to `ThemeFactory` and implement it in **both** concrete factories.
4. Extend `SettingsPanel` to display `Button`, `Checkbox`, and `TextField`.

**Passing criteria:** every Light or Dark run produces three lines belonging to the same theme; UML adds the corresponding interface/realization relationships and product creation dependencies. No theme-branching conditionals are added to `SettingsPanel`.

**Key takeaway:** adding a **product type** forces changes to the factory interface and **every concrete factory**. This is a classic trade-off of Abstract Factory.

### Exercise B — Add a New Product Family: HighContrast

**Requirements:**

1. Write `HighContrastButton` and `HighContrastCheckbox` with high-contrast descriptions.
2. Write `HighContrastThemeFactory` implementing `ThemeFactory`.
3. Update `chooseFactory()` to support the `high-contrast` argument.
4. Update the UML diagram with the new factory and products.

**Passing criteria:** running `java Main high-contrast` creates both Button and Checkbox from the HighContrast family, without modifying `SettingsPanel` or existing product interfaces.

**Key takeaway:** adding a **new family** is usually more convenient than adding a **new type**, provided the existing product types meet requirements.

### Exercise C — Isolate Dependencies and Test the Client

**Requirements:** create a `FakeThemeFactory` returning fake `Button` and `Checkbox` instances that simply record `render()` being called. Use that factory to verify that `SettingsPanel` **does not depend** on `LightButton` or `DarkButton`.

Hint: since `Button` and `Checkbox` have only one abstract method, lambdas can be used as follows:

~~~java
// Example used inside a class implementing ThemeFactory.
public Button createButton() {
    return () -> "[Fake] Button";
}

public Checkbox createCheckbox() {
    return () -> "[Fake] Checkbox";
}
~~~

**Passing criteria:** `SettingsPanel` displays the output of both fake products without knowing the Light/Dark classes. In real projects, use test-suite assertions to verify behavior instead of merely inspecting console output.

### Exercise D — Analyze a Design Change

Suppose the application needs to switch from Light to Dark **immediately when the user clicks a button**, without restarting the entire program. Answer:

- Is changing only the `factory` variable in `Main` enough to update previously created `Button`/`Checkbox` instances?
- Should `SettingsPanel` be recreated, or should `SettingsPanel` support replacing the product set and managing state?
- If there is user input or pending events, what state must the system preserve when switching themes?

**Hint:** a factory determines *which objects are created*, and does not automatically update already-existing objects. If runtime theme switching is required, design lifecycle and state transfer explicitly.

## 8. Common Mistakes During the Exercise

### 8.1. Concrete Factory Creates Only One Product Type

If `LightThemeFactory` only has `createButton()` while `Checkbox` is instantiated scattered across the client, the factory does not take full responsibility for the product family. Fix this by moving `Checkbox` creation into `ThemeFactory` and implementing it consistently in all concrete factories.

### 8.2. Factory Method Returns a Concrete Type

For example, declaring `ThemeFactory.createButton()` to return `LightButton` hard-binds the contract to the Light family. The shared contract should return **Button**; the concrete factory is still free to instantiate `LightButton` internally.

### 8.3. Client Checks the Theme Itself

If `SettingsPanel` contains conditional checks for Light/Dark to call the corresponding `new`, client code becomes coupled to the variants. Move factory selection to `Main` or the composition root, leaving `SettingsPanel` to accept only `ThemeFactory`.

### 8.4. Equating “Changing the Factory” with “Live Theme Switching”

`SettingsPanel` in the example stores `Button` and `Checkbox` right at initialization time. Reassigning the factory variable afterward does not automatically change the theme of already-created products. To switch live, you must define how to recreate or update them.

### 8.5. Using Abstract Factory When There Is No Product Family

For a problem with only a single `Button` and no related product set, a structure with multiple factories and interfaces can be overkill. Abstract Factory shines when **different product types must be created together consistently** for Light, Dark, or other families.

## 9. Self-Assessment Checklist

Before finishing, check yourself against:

- [ ] UML fully shows two abstract products and one abstract factory.
- [ ] `LightThemeFactory` and `DarkThemeFactory` both implement `ThemeFactory`.
- [ ] Each concrete product implements its corresponding product interface.
- [ ] Each concrete factory returns **both a Button and a Checkbox from the same family**.
- [ ] `SettingsPanel` references only `Button`, `Checkbox`, and `ThemeFactory`.
- [ ] Both themes run using the exact same client code.
- [ ] You can explain why adding a new family and adding a new type have different change costs.
- [ ] You distinguish product creation from runtime UI theme switching.

**Expected outcome of this practice exercise:** you can read a UML diagram to accurately identify every role in Abstract Factory, implement Java code matching the diagram, and demonstrate that replacing **LightThemeFactory** with **DarkThemeFactory** produces a same-theme product set without coupling `SettingsPanel` to concrete UI classes.
