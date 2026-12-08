# Reading Runtime Output and Mapping Java Code to UML Diagram Roles

When reading an **Abstract Factory** example, knowing the interface and class names in a UML diagram is only the first step. You also have to identify **which objects are actually chosen at runtime**, why the client can invoke methods through interfaces, and which output lines prove a `ConcreteFactory` created its **matching product family**.

This lesson belongs to the **Java Implementation** chapter of the **SOFTWARE_DESIGN_DESIGN_PATTERN_CREATIONAL_ABSTRACT_FACTORY** module—studying Abstract Factory among *creational design patterns*. We will use Java 17, a UML diagram, directly runnable code, and execution-ordered logs to trace every role: **Abstract Factory, Concrete Factory, Abstract Product, Concrete Product, Client**, and **composition root**.

## 1. Problem and observation goals

A form application needs two UI component types:

- `Button`: represents a save-data button.
- `Checkbox`: represents a receive-notifications option.

The application runs in one of two variants: `WINDOWS` or `MACOS`. Each variant has a compatible **product family**:

| Product family | `Button` type | `Checkbox` type | Factory creating the family |
| --- | --- | --- | --- |
| `WINDOWS` | `WindowsButton` | `WindowsCheckbox` | `WindowsFactory` |
| `MACOS` | `MacButton` | `MacCheckbox` | `MacFactory` |

The requirement is that `FormScreen` uses a button and checkbox from **the same platform**, without containing `new WindowsButton(...)`, `new MacCheckbox(...)`, or branching on `platform`. When changing the command-line argument from `windows` to `macos`, only the **concrete factory** choice at startup changes.

After this lesson, you should be able to answer:

1. In UML, which arrow indicates a class **implements an interface**, which shows a class **uses** an interface, and which shows **creating** a product?
2. Given a log line like `[factory/windows] createButton -> WindowsButton`, which Java method and UML relationship does it map back to?
3. Why does a variable declared as `Button` still execute `WindowsButton.render()` or `MacButton.render()`?
4. What does runtime output prove about a product family, and where are the limits of that evidence?

## 2. UML diagram: identifying roles before reading code

```mermaid
classDiagram
    direction TB

    class WidgetFactory {
        <<interface>>
        +createButton(String) Button
        +createCheckbox(String, boolean) Checkbox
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
        +createButton(String) Button
        +createCheckbox(String, boolean) Checkbox
    }
    class MacFactory {
        +createButton(String) Button
        +createCheckbox(String, boolean) Checkbox
    }

    class WindowsButton {
        +render() String
    }
    class WindowsCheckbox {
        +render() String
    }
    class MacButton {
        +render() String
    }
    class MacCheckbox {
        +render() String
    }

    class FormScreen {
        -factory: WidgetFactory
        +show() String
    }

    class UmlTraceDemo {
        +main(String[]) void
    }

    WindowsFactory ..|> WidgetFactory
    MacFactory ..|> WidgetFactory
    WindowsButton ..|> Button
    MacButton ..|> Button
    WindowsCheckbox ..|> Checkbox
    MacCheckbox ..|> Checkbox

    WindowsFactory ..> WindowsButton : creates
    WindowsFactory ..> WindowsCheckbox : creates
    MacFactory ..> MacButton : creates
    MacFactory ..> MacCheckbox : creates

    FormScreen --> WidgetFactory : uses
    UmlTraceDemo ..> WindowsFactory : selects
    UmlTraceDemo ..> MacFactory : selects
    UmlTraceDemo ..> FormScreen : creates
```

This is a **class diagram**, focusing on type relationships and responsibilities. In the Java example, classes are nested inside `UmlTraceDemo` for single-file convenience; the diagram omits the outer class prefix such as `UmlTraceDemo.WindowsButton` for readability.

| Abstract Factory role | UML / Java element | Meaning |
| --- | --- | --- |
| **Abstract Factory** | `WidgetFactory` | Declares `createButton` and `createCheckbox`; return types are interfaces |
| **Concrete Factory** | `WindowsFactory`, `MacFactory` | Implements the contract, creating a product pair for one platform |
| **Abstract Product** | `Button`, `Checkbox` | Defines behavior the client calls—here `render()` |
| **Concrete Product** | `WindowsButton`, `WindowsCheckbox`, `MacButton`, `MacCheckbox` | Implements `render()` for each platform |
| **Client** | `FormScreen` | Stores only `WidgetFactory`, calls the factory for products, and uses them |
| **Composition root** | `UmlTraceDemo.main()` | Reads platform choice, creates the concrete factory, and passes it to the client |

### How to read the arrows in the diagram

- `WindowsFactory ..|> WidgetFactory` is a **realization** relationship: class `WindowsFactory` uses `implements WidgetFactory`.
- `WindowsButton ..|> Button` has the same meaning on the product side: a concrete class implements a product interface.
- `WindowsFactory ..> WindowsButton : creates` is a **creation dependency**: inside `createButton()`, the factory calls `WindowsButton`'s constructor.
- `FormScreen --> WidgetFactory : uses` shows that the client holds a reference to and uses the abstract factory without knowing concrete factories.
- `UmlTraceDemo ..> MacFactory : selects` shows that startup code knows how to instantiate `MacFactory` when configuration requests it.

**Note:** A UML class diagram shows *source-code structure*. It does not claim that both `WindowsFactory` and `MacFactory` are instantiated in a single run. Which factory is actually chosen depends on **runtime arguments**; we will confirm this via logs.

## 3. Complete Java 17 program for cross-referencing

Save all of the following code into **`UmlTraceDemo.java`**. The products only build strings and print logs without creating real UI; this makes the entire call path clearly observable without Swing, JavaFX, or non-JDK libraries.

```java
import java.util.Locale;
import java.util.Objects;

public final class UmlTraceDemo {
    enum Platform {
        WINDOWS, MACOS;

        static Platform parse(String raw) {
            if (raw == null || raw.isBlank()) {
                throw new IllegalArgumentException("Platform must not be blank");
            }

            return switch (raw.trim().toLowerCase(Locale.ROOT)) {
                case "windows", "win" -> WINDOWS;
                case "macos", "mac" -> MACOS;
                default -> throw new IllegalArgumentException(
                        "Unsupported platform: " + raw);
            };
        }
    }

    // ABSTRACT PRODUCTS: the client relies only on these two interfaces.
    interface Button {
        String render();
    }

    interface Checkbox {
        String render();
    }

    // ABSTRACT FACTORY: how to create a compatible product set.
    interface WidgetFactory {
        Button createButton(String label);

        Checkbox createCheckbox(String label, boolean checked);
    }

    // CONCRETE PRODUCTS for the WINDOWS family.
    record WindowsButton(String label) implements Button {
        @Override
        public String render() {
            System.out.println("[product/windows] render WindowsButton");
            return "WIN Button(" + label + ")";
        }
    }

    record WindowsCheckbox(String label, boolean checked) implements Checkbox {
        @Override
        public String render() {
            System.out.println("[product/windows] render WindowsCheckbox");
            return "WIN Checkbox(" + label + ", checked=" + checked + ")";
        }
    }

    // CONCRETE PRODUCTS for the MACOS family.
    record MacButton(String label) implements Button {
        @Override
        public String render() {
            System.out.println("[product/macos] render MacButton");
            return "MAC Button(" + label + ")";
        }
    }

    record MacCheckbox(String label, boolean checked) implements Checkbox {
        @Override
        public String render() {
            System.out.println("[product/macos] render MacCheckbox");
            return "MAC Checkbox(" + label + ", checked=" + checked + ")";
        }
    }

    // CONCRETE FACTORY for the WINDOWS family.
    static final class WindowsFactory implements WidgetFactory {
        @Override
        public Button createButton(String label) {
            System.out.println("[factory/windows] createButton -> WindowsButton");
            return new WindowsButton(label);
        }

        @Override
        public Checkbox createCheckbox(String label, boolean checked) {
            System.out.println("[factory/windows] createCheckbox -> WindowsCheckbox");
            return new WindowsCheckbox(label, checked);
        }
    }

    // CONCRETE FACTORY for the MACOS family.
    static final class MacFactory implements WidgetFactory {
        @Override
        public Button createButton(String label) {
            System.out.println("[factory/macos] createButton -> MacButton");
            return new MacButton(label);
        }

        @Override
        public Checkbox createCheckbox(String label, boolean checked) {
            System.out.println("[factory/macos] createCheckbox -> MacCheckbox");
            return new MacCheckbox(label, checked);
        }
    }

    // CLIENT: does not import or directly instantiate concrete products.
    static final class FormScreen {
        private final WidgetFactory factory;

        FormScreen(WidgetFactory factory) {
            this.factory = Objects.requireNonNull(factory);
        }

        String show() {
            System.out.println("[client] request Button");
            Button button = factory.createButton("Lưu");

            System.out.println("[client] request Checkbox");
            Checkbox checkbox = factory.createCheckbox("Nhận thông báo", true);

            System.out.println("[client] render Button");
            String buttonView = button.render();

            System.out.println("[client] render Checkbox");
            String checkboxView = checkbox.render();

            return buttonView + " | " + checkboxView;
        }
    }

    // COMPOSITION ROOT: where the concrete factory is selected.
    public static void main(String[] args) {
        if (args.length > 1) {
            throw new IllegalArgumentException("Accepts at most one platform");
        }

        Platform platform = Platform.parse(
                args.length == 0 ? "windows" : args[0]);

        WidgetFactory selected = switch (platform) {
            case WINDOWS -> new WindowsFactory();
            case MACOS -> new MacFactory();
        };

        System.out.println("[bootstrap] platform=" + platform);
        System.out.println("[bootstrap] factory="
                + selected.getClass().getSimpleName());

        String rendered = new FormScreen(selected).show();
        System.out.println("[result] " + rendered);
    }
}
```

Java keywords map quite directly to UML roles: `interface` defines a **contract**, `implements` binds a class to a contract, `new WindowsButton(...)` indicates the **creates** relationship, and `FormScreen`'s `private final WidgetFactory factory` field corresponds to **uses**. Product `record` declarations are still **concrete classes** with constructors implementing interfaces, fitting the Concrete Product role.

## 4. Running the code and reading output in sequence

In the directory containing `UmlTraceDemo.java`, using JDK 17 or newer:

```bash
javac -encoding UTF-8 UmlTraceDemo.java
java UmlTraceDemo windows
```

Expected output when choosing **WINDOWS**:

```text
[bootstrap] platform=WINDOWS
[bootstrap] factory=WindowsFactory
[client] request Button
[factory/windows] createButton -> WindowsButton
[client] request Checkbox
[factory/windows] createCheckbox -> WindowsCheckbox
[client] render Button
[product/windows] render WindowsButton
[client] render Checkbox
[product/windows] render WindowsCheckbox
[result] WIN Button(Lưu) | WIN Checkbox(Nhận thông báo, checked=true)
```

Run again with the other variant:

```bash
java UmlTraceDemo macos
```

Expected output when choosing **MACOS**:

```text
[bootstrap] platform=MACOS
[bootstrap] factory=MacFactory
[client] request Button
[factory/macos] createButton -> MacButton
[client] request Checkbox
[factory/macos] createCheckbox -> MacCheckbox
[client] render Button
[product/macos] render MacButton
[client] render Checkbox
[product/macos] render MacCheckbox
[result] MAC Button(Lưu) | MAC Checkbox(Nhận thông báo, checked=true)
```

Comparing both runs, **`[client] ...` lines stay unchanged**. What changes is the factory instantiated at bootstrap, the product classes created by the factory, and the behavior provided by concrete products. This is an observable manifestation of **the client depending on abstractions rather than concrete classes**.

Omitting the argument defaults to `windows`. Passing `linux` causes `Platform.parse()` to throw `IllegalArgumentException` before any `[bootstrap]` line is printed. That catches configuration errors early instead of silently picking an unrequested family.

## 5. Mapping every WINDOWS log line to code and UML

| Line | Output or log prefix | Origin in Java | UML role / relationship |
| --- | --- | --- | --- |
| 1 | `[bootstrap] platform=WINDOWS` | `main()` after `Platform.parse(...)` | **Composition root** reads and normalizes the variant |
| 2 | `[bootstrap] factory=WindowsFactory` | `selected.getClass().getSimpleName()` | Composition root selected **Concrete Factory** `WindowsFactory` |
| 3 | `[client] request Button` | `FormScreen.show()` | **Client** prepares to call `WidgetFactory.createButton()` |
| 4 | `[factory/windows] createButton -> WindowsButton` | `WindowsFactory.createButton()` | **Concrete Factory** instantiates **Concrete Product** via `creates` |
| 5 | `[client] request Checkbox` | `FormScreen.show()` | Client calls the second method on **the same factory** |
| 6 | `[factory/windows] createCheckbox -> WindowsCheckbox` | `WindowsFactory.createCheckbox()` | Concrete Factory creates the second product in **the same WINDOWS family** |
| 7 | `[client] render Button` | `FormScreen.show()` | Client invokes behavior via **Abstract Product** `Button` |
| 8 | `[product/windows] render WindowsButton` | `WindowsButton.render()` | **Concrete Product** implements `Button` interface behavior |
| 9 | `[client] render Checkbox` | `FormScreen.show()` | Client invokes behavior via the `Checkbox` interface |
| 10 | `[product/windows] render WindowsCheckbox` | `WindowsCheckbox.render()` | Concrete Product implements `Checkbox` interface behavior |
| 11 | `[result] WIN Button(...) \| WIN Checkbox(...)` | `main()` prints string returned by `show()` | Result **combined from two products of the WINDOWS family** |

When reading line 4, do not look at `-> WindowsButton` and conclude the client instantiated this class directly. It is **`WindowsFactory.createButton()`** that executes `new WindowsButton(label)`. On the client side, the code is simply:

```java
Button button = factory.createButton("Lưu");
```

The link between **client call site**, **concrete factory method body**, and **actual product class** is the central path to trace against UML.

## 6. Why do interface calls execute concrete class methods?

Two statements in `main()` hold the key:

```java
WidgetFactory selected = new WindowsFactory();
FormScreen screen = new FormScreen(selected);
```

This is a simplified snippet for the WINDOWS run. Java allows assigning a `WindowsFactory` instance to a `WidgetFactory` variable because `WindowsFactory implements WidgetFactory`.

Inside `FormScreen`, the `factory` variable has **declared (compile-time) type** `WidgetFactory`, while the actual object it refers to during this run has **runtime type** `WindowsFactory`. Therefore the call:

```java
Button button = factory.createButton("Lưu");
```

is **dynamically dispatched** to `WindowsFactory.createButton(...)`. That method instantiates a `WindowsButton` and returns it as `Button`. When the client later calls `button.render()`, Java dispatches to `WindowsButton.render()`, producing `[product/windows] ...`.

A brief mapping:

| Expression in client | Declared type | Actual object in WINDOWS run | Method executed |
| --- | --- | --- | --- |
| `factory` | `WidgetFactory` | `WindowsFactory` | `WindowsFactory.createButton/Checkbox` |
| `button` | `Button` | `WindowsButton` | `WindowsButton.render()` |
| `checkbox` | `Checkbox` | `WindowsCheckbox` | `WindowsCheckbox.render()` |

When switching to MACOS, **declared types stay identical**, while runtime objects become `MacFactory`, `MacButton`, and `MacCheckbox`. That is how Abstract Factory isolates family selection from `FormScreen`.

## 7. Sequence diagram for the WINDOWS run

The **class diagram** in section 2 answers *which classes are involved and what their relationships are*. The **sequence diagram** below answers *which object calls which method, and in what order during a run*:

```mermaid
sequenceDiagram
    actor U as Runner
    participant Root as UmlTraceDemo.main
    participant Client as FormScreen
    participant Factory as WindowsFactory
    participant Btn as WindowsButton
    participant Cb as WindowsCheckbox

    U->>Root: java UmlTraceDemo windows
    Root->>Factory: new WindowsFactory()
    Root->>Client: new FormScreen(factory)
    Client->>Factory: createButton("Lưu")
    Factory->>Btn: new WindowsButton("Lưu")
    Btn-->>Factory: Button
    Factory-->>Client: Button
    Client->>Factory: createCheckbox("Nhận thông báo", true)
    Factory->>Cb: new WindowsCheckbox(...)
    Cb-->>Factory: Checkbox
    Factory-->>Client: Checkbox
    Client->>Btn: render()
    Btn-->>Client: WIN Button(Lưu)
    Client->>Cb: render()
    Cb-->>Client: WIN Checkbox(...)
    Client-->>Root: result string
    Root-->>U: print [result] line
```

The sequence diagram omits intermediate log lines to highlight the call-and-return flow. It **adds no new product types** beyond the two abstract products already shown in the class diagram.

One distinction to remember: `render()` is **product behavior**, whereas `createButton()` and `createCheckbox()` are **factory instantiation responsibilities**. `[factory/...]` logs identify **where creation happens**; `[product/...]` logs identify **where behavior executes**.

## 8. Using logs to verify family consistency

In the WINDOWS run, two lines matter most:

```text
[factory/windows] createButton -> WindowsButton
[factory/windows] createCheckbox -> WindowsCheckbox
```

Both products are created by **the same `WindowsFactory`** and belong to `WINDOWS`. Correspondingly, the MACOS run has `MacButton` and `MacCheckbox`. This satisfies the invariant of the example: *one screen uses only products from the same platform*.

If `WindowsFactory.createCheckbox()` were mistakenly edited to:

```java
@Override
public Checkbox createCheckbox(String label, boolean checked) {
    return new MacCheckbox(label, checked); // Wrong family despite matching interface.
}
```

Java still compiles because `MacCheckbox implements Checkbox`. `WidgetFactory` specifies the product **type** (`Checkbox`), but carries no built-in static constraint that all results must belong to WINDOWS. When such a bug is introduced, family logs or output change and must be re-checked. **Never trust handwritten logs as absolute proof**: if a developer forgets to update a `System.out.println`, logs might claim `WindowsCheckbox` while the factory actually returns `MacCheckbox`.

In real projects, write behavioral tests or invariant checks (theme, platform, provider, dialect, etc.) on the actual products rather than relying only on log inspection.

## 9. A small test connecting UML to behavior

If the project has JUnit 5 (JUnit Jupiter), you can directly verify both product families in this example. The test below uses the nested classes of `UmlTraceDemo` in the same default package as the demo:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class UmlTraceDemoTest {
    @Test
    void windowsFactoryCreatesWindowsFamily() {
        UmlTraceDemo.WidgetFactory factory = new UmlTraceDemo.WindowsFactory();

        assertEquals("WIN Button(Lưu)",
                factory.createButton("Lưu").render());
        assertEquals("WIN Checkbox(Nhận thông báo, checked=true)",
                factory.createCheckbox("Nhận thông báo", true).render());
    }

    @Test
    void macFactoryCreatesMacFamily() {
        UmlTraceDemo.WidgetFactory factory = new UmlTraceDemo.MacFactory();

        assertEquals("MAC Button(Lưu)",
                factory.createButton("Lưu").render());
        assertEquals("MAC Checkbox(Nhận thông báo, checked=true)",
                factory.createCheckbox("Nhận thông báo", true).render());
    }
}
```

This illustrative test confirms the output of both product types per factory under the string model. It **does not replace** real Windows/macOS UI testing, but verifies the two `creates` relationships depicted in UML.

To test the client independently of implementations, pass a fake `WidgetFactory` into `FormScreen`. As long as `FormScreen` only calls `createButton()` and `createCheckbox()` on the interface, it works without instantiating `WindowsFactory` or `MacFactory` inside client code.

## 10. Common misconceptions when mapping UML to runtime output

| Misconception | Accurate understanding |
| --- | --- |
| "There are two concrete factories in UML, so both are instantiated at runtime" | UML shows **possible structure**; the composition root chooses one factory from configuration for the current run |
| "`FormScreen` returns `WindowsButton`, so it depends on `WindowsButton`" | Client variables have type `Button`; the runtime object is `WindowsButton`, while the client still depends only on interfaces |
| "`WindowsFactory` inherits `WidgetFactory` like a parent class" | Here `WidgetFactory` is an **interface** and `WindowsFactory implements WidgetFactory`; UML uses a realization relationship |
| "`createButton()` and `render()` are both product creation methods" | `createButton()` creates an object; `render()` invokes behavior on an existing object |
| "Seeing `WindowsFactory` in logs proves all products are Windows" | You must inspect **all creation methods** and product behavior/properties; one method could still return the wrong family |
| "The `[result]` line is printed directly by `WindowsFactory`" | `FormScreen.show()` builds the string; `main()` prints the final line; concrete products supply each segment |
| "Choosing a new factory automatically changes old products" | A new factory only affects subsequent creations; already-created products do not switch families |
| "A UML class diagram shows call order" | A class diagram shows **static relationships**; use a sequence diagram or runtime trace to understand execution order |

## 11. Log-reading exercises and answers

**Exercise A.** A run prints:

```text
[bootstrap] factory=MacFactory
[client] request Button
[factory/macos] createButton -> MacButton
[client] render Button
[product/macos] render MacButton
```

Identify the Abstract Factory, Concrete Factory, Abstract Product, Concrete Product, and Client.

**Answer:** `WidgetFactory` is the Abstract Factory held by `FormScreen`; `MacFactory` is the Concrete Factory; `Button` is the Abstract Product; `MacButton` is the Concrete Product; `FormScreen` is the Client. The `factory=MacFactory` line indicates the bootstrap selection, and the two lines about `Button` show **creating** and then **using** the product.

**Exercise B.** Suppose `[bootstrap] factory=WindowsFactory` is right, yet the final output shows `MAC Checkbox(...)`. Which code should you inspect first?

**Answer:** Start in `WindowsFactory.createCheckbox(...)`, because it is supposed to return `WindowsCheckbox`. Next check how the client receives its products: whether the client reuses a cached widget, fetches from another factory, or receives an external DI bean. **Do not rush to change the `Checkbox` interface**, since both concrete checkboxes can implement the interface properly.

**Exercise C.** To add a `LINUX` variant, which parts usually need to be added/modified, and which usually stay unchanged?

**Answer:** Add `LinuxButton`, `LinuxCheckbox`, `LinuxFactory`, add the `LINUX` value/mapping in `Platform.parse()`, and add selection in the composition root. The `WidgetFactory`, `Button`, `Checkbox`, and `FormScreen` interfaces/classes stay unchanged if product-type requirements do not change. This is the advantage of **adding a product family**, whereas adding a new product type (like `Menu`) requires updating the factory contract and every concrete factory.

## 12. Checklist for reading a Java Abstract Factory lesson via UML

- [ ] Identify the **Abstract Factory** and all product creation methods in UML.
- [ ] Identify each **Abstract Product** and which classes `implements` that interface.
- [ ] Identify each **Concrete Factory** and the pair/group of Concrete Products it creates.
- [ ] Identify which abstract types the **Client** holds references to; verify it does not `new` concrete products itself.
- [ ] Locate where the **composition root** selects the factory from arguments or configuration.
- [ ] When running, trace logs in order: configuration → selected factory → client call → created object → product behavior → final result.
- [ ] Distinguish **declared type** in code from **runtime object class** when explaining dynamic dispatch.
- [ ] Match each log line to the Java method that **actually emits it**, rather than guessing from display text.
- [ ] Check whether products used in the same context belong to **a compatible family**.
- [ ] Use a **sequence diagram** alongside the class diagram when explaining call order.

**Remember:** UML shows **who depends on which contract, who implements which contract, and who creates products**. Runtime logs show **which factory was selected and which concrete methods executed during a run**. Reading both together helps accurately identify Abstract Factory roles, explain Java polymorphism, and verify the path that produces a consistent product family—rather than merely memorizing class names in a diagram.
