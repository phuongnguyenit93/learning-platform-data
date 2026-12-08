# Combining Factory Method or Prototype Inside a ConcreteFactory

**Abstract Factory**, **Factory Method**, and **Prototype** all belong to *creational design patterns*, yet they answer different questions. Abstract Factory determines **which product types must be created together in the same family**. Factory Method provides **an extension point via inheritance to decide which concrete object is created**. Prototype creates new products by **copying a template object**.

These three patterns can be **combined**, because choosing a **product family** and choosing the mechanism for **creating each product** are two independent decisions. A `ConcreteFactory` in Abstract Factory can directly call `new`, use Factory Method via overridden methods, or copy pre-configured prototypes. The client still uses the exact same Abstract Factory interface.

This lesson belongs to the **Design Pattern Comparison** chapter of module `SOFTWARE_DESIGN_DESIGN_PATTERN_CREATIONAL_ABSTRACT_FACTORY` in the **Learning Abstract Factory in Design Patterns** track. The focus is choosing and implementing two combinations—**Factory Method or Prototype inside a ConcreteFactory**—and understanding their benefits, costs, limitations, and verification in Java.

After this lesson, you will be able to:

- Distinguish Abstract Factory's **role of creating a product family** from Factory Method's and Prototype's **mechanism for creating an individual product**.
- Write an Abstract Factory that uses **factory methods overridden by subclasses** to instantiate each product.
- Write a `ConcreteFactory` that **stores prototypes and returns independent copies** via a `copy()` method.
- Recognize why **not every method named `create...` constitutes the Factory Method pattern** in the full sense.
- Preserve family consistency and control mutable state, constructor parameters, and lifecycles.
- Evaluate when combining patterns is worthwhile and when calling constructors directly is enough.

## 1. Three Patterns Answer Three Different Questions

Suppose an application has two product types `Button` and `Checkbox`, with two UI families **Windows** and **macOS**:

~~~java
interface GUIFactory {
    Button createButton();
    Checkbox createCheckbox();
}
~~~

| Design pattern | Core question | Role in the GUI example |
| --- | --- | --- |
| **Abstract Factory** | How do we create **multiple related product types** belonging to a family without coupling the client to concrete classes? | `GUIFactory` defines `createButton()` and `createCheckbox()`; Windows/Mac factories create the corresponding products |
| **Factory Method** | How do we let subclasses decide **which implementation is instantiated** while the superclass holds the shared workflow? | A superclass implements the creation flow and calls `protected createRawButton()` for Windows/Mac subclasses to override |
| **Prototype** | How do we create objects by **copying from a configured template**? | `ConcreteFactory` holds template `Button`/`Checkbox` instances and calls `copy()` to supply products |

Key point to grasp: **Abstract Factory selects the product suite at the contract level**, whereas Factory Method or Prototype is an **implementation** choice for the object-creation process. They do not have to appear together.

### Two Independent Axes

| Axis | Options | Where does it change? |
| --- | --- | --- |
| **Product family** | Windows, macOS, Linux... | Choose the appropriate `ConcreteFactory` |
| **Product creation mechanism** | Direct `new`, Factory Method, Prototype, DI provider... | Internal details inside the factory |

A `WindowsGUIFactory` can switch how `WindowsButton` is created from a constructor to Factory Method without changing `GUIFactory`. Likewise, a `MacGUIFactory` can use prototypes because each widget has complex initial configuration. **The client does not need to know or care which mechanism is used**.

## 2. Minimal Structure: Abstract Factory with Direct Constructors

Before combining additional patterns, we need a clear baseline structure:

~~~java
interface Button {
    String render();
}

interface Checkbox {
    String render();
}

interface GUIFactory {
    Button createButton();
    Checkbox createCheckbox();
}

final class WindowsGUIFactory implements GUIFactory {
    @Override
    public Button createButton() {
        return new WindowsButton();
    }

    @Override
    public Checkbox createCheckbox() {
        return new WindowsCheckbox();
    }
}
~~~

`WindowsButton` and `WindowsCheckbox` in the snippet above are assumed to already exist and implement the product interfaces. The client depends only on `GUIFactory`:

~~~java
final class Screen {
    private final Button button;
    private final Checkbox checkbox;

    Screen(GUIFactory factory) {
        this.button = factory.createButton();
        this.checkbox = factory.createCheckbox();
    }

    void show() {
        System.out.println(button.render());
        System.out.println(checkbox.render());
    }
}
~~~

This is already a **valid Abstract Factory** implementation. If constructors are simple, there is no shared logic to reuse, and there is no complex template configuration, **there is no need to add Factory Method or Prototype**.

When does another mechanism add value? For instance:

- Every factory must run a shared workflow of **result validation**, attribute normalization, or metric recording, while subclasses decide the concrete product.
- Products have a **template configuration state** that is costly to build; each product creation needs to start from that state and then vary independently.
- There are multiple ways to create products within a family and you need a clear extension point to swap creation mechanics without editing the shared workflow.

## 3. Combining with Factory Method: Superclass Holds Workflow, Subclasses Pick Products

In **Factory Method**, a creator class typically has a shared operation and calls an **overridable method** to obtain the concrete product. When applied alongside Abstract Factory, we can introduce a base class `ValidatingGUIFactory`:

~~~java
abstract class ValidatingGUIFactory implements GUIFactory {
    @Override
    public final Button createButton() {
        Button button = createRawButton();
        return java.util.Objects.requireNonNull(
                button, "createRawButton() returned null");
    }

    @Override
    public final Checkbox createCheckbox() {
        Checkbox checkbox = createRawCheckbox();
        return java.util.Objects.requireNonNull(
                checkbox, "createRawCheckbox() returned null");
    }

    protected abstract Button createRawButton();
    protected abstract Checkbox createRawCheckbox();
}
~~~

Here:

1. `GUIFactory` remains the **Abstract Factory**: it describes the two **product types** every factory must create.
2. `ValidatingGUIFactory.createButton()` and `createCheckbox()` hold the **shared workflow**, which in this example is checking for non-`null`.
3. `createRawButton()` and `createRawCheckbox()` are **Factory Method hooks**: subclasses override them to decide how each concrete product is created.
4. Both public methods are marked `final` so subclasses cannot accidentally bypass the shared validation step. This is a design choice, not a mandatory requirement of the pattern.

The Windows `ConcreteFactory` only needs to define the extension points:

~~~java
final class WindowsGUIFactory extends ValidatingGUIFactory {
    @Override
    protected Button createRawButton() {
        return new WindowsButton();
    }

    @Override
    protected Checkbox createRawCheckbox() {
        return new WindowsCheckbox();
    }
}
~~~

The Mac factory implements them analogously:

~~~java
final class MacGUIFactory extends ValidatingGUIFactory {
    @Override
    protected Button createRawButton() {
        return new MacButton();
    }

    @Override
    protected Checkbox createRawCheckbox() {
        return new MacCheckbox();
    }
}
~~~

This is a clean combination of **Abstract Factory** and the **Factory Method** mechanism: the factories produce **a product suite**, while hooks in each `ConcreteFactory` pick **how each member is created**.

### A Common Naming Confusion

Because `GUIFactory` has a `createButton()` method, learners sometimes conclude that "Abstract Factory is automatically Factory Method". The patterns are closely related, yet in a concrete design **simply naming a method `create...` is not enough to prove the Factory Method structure**. What matters in the example is that **a superclass declares an overridable creation method and a shared operation calls it**, delegating product selection to subclasses.

Conversely, a concrete factory simply writing `return new WindowsButton()` already satisfies Abstract Factory completely without needing an extra creator layer.

~~~mermaid
classDiagram
    class GUIFactory {
        <<interface>>
        +createButton() Button
        +createCheckbox() Checkbox
    }
    class ValidatingGUIFactory {
        <<abstract>>
        +createButton() Button
        +createCheckbox() Checkbox
        #createRawButton() Button
        #createRawCheckbox() Checkbox
    }
    class WindowsGUIFactory {
        #createRawButton() Button
        #createRawCheckbox() Checkbox
    }
    class MacGUIFactory {
        #createRawButton() Button
        #createRawCheckbox() Checkbox
    }
    GUIFactory <|.. ValidatingGUIFactory
    ValidatingGUIFactory <|-- WindowsGUIFactory
    ValidatingGUIFactory <|-- MacGUIFactory
~~~

## 4. Complete Java Example for Combining with Factory Method

All code below belongs to **a single standalone file `FactoryMethodDemo.java`**, compilable with Java 8 or later. Only class `FactoryMethodDemo` is declared `public`. The snippets from the previous section were for explanation only and should not be pasted into the same file.

~~~java
import java.util.Objects;

interface Button {
    String render();
}

interface Checkbox {
    String render();
}

interface GUIFactory {
    Button createButton();
    Checkbox createCheckbox();
}

final class WindowsButton implements Button {
    @Override
    public String render() {
        return "Windows button";
    }
}

final class WindowsCheckbox implements Checkbox {
    @Override
    public String render() {
        return "Windows checkbox";
    }
}

final class MacButton implements Button {
    @Override
    public String render() {
        return "macOS button";
    }
}

final class MacCheckbox implements Checkbox {
    @Override
    public String render() {
        return "macOS checkbox";
    }
}

// Shared creation workflow + Factory Method hooks.
abstract class ValidatingGUIFactory implements GUIFactory {
    @Override
    public final Button createButton() {
        Button result = createRawButton();
        return Objects.requireNonNull(result, "button");
    }

    @Override
    public final Checkbox createCheckbox() {
        Checkbox result = createRawCheckbox();
        return Objects.requireNonNull(result, "checkbox");
    }

    protected abstract Button createRawButton();
    protected abstract Checkbox createRawCheckbox();
}

final class WindowsGUIFactory extends ValidatingGUIFactory {
    @Override
    protected Button createRawButton() {
        return new WindowsButton();
    }

    @Override
    protected Checkbox createRawCheckbox() {
        return new WindowsCheckbox();
    }
}

final class MacGUIFactory extends ValidatingGUIFactory {
    @Override
    protected Button createRawButton() {
        return new MacButton();
    }

    @Override
    protected Checkbox createRawCheckbox() {
        return new MacCheckbox();
    }
}

final class Screen {
    private final Button button;
    private final Checkbox checkbox;

    Screen(GUIFactory factory) {
        Objects.requireNonNull(factory, "factory");
        this.button = factory.createButton();
        this.checkbox = factory.createCheckbox();
    }

    void show() {
        System.out.println(button.render());
        System.out.println(checkbox.render());
    }
}

public final class FactoryMethodDemo {
    public static void main(String[] args) {
        new Screen(new WindowsGUIFactory()).show();
        new Screen(new MacGUIFactory()).show();
    }
}
~~~

Commands to run if saved in a dedicated working directory for the example:

~~~bash
javac FactoryMethodDemo.java
java FactoryMethodDemo
~~~

Expected output:

~~~text
Windows button
Windows checkbox
macOS button
macOS checkbox
~~~

**Observation:** `Screen` knows neither Windows/Mac nor the `createRaw...()` hooks. It only calls the two methods of `GUIFactory`. `ValidatingGUIFactory` performs the `null` check once for every family; subclasses decide the concrete implementation for each product.

### When Is This Approach Helpful?

- Multiple ConcreteFactories share **the same creation workflow**—validation, ID assignment, metric recording, or configuration checks—and each subclass differs only in the instantiation step.
- The shared rules are stable enough for inheritance; hooks have clear boundaries and do not force subclasses to understand excessive internal details.
- The application already uses a **base class** for factories and needs a consistent product-creation extension point.

### Trade-offs

This option adds **inheritance** and extra hook methods. If creation is just a single `new` call with no meaningful shared workflow, `ValidatingGUIFactory` can become an unnecessary abstraction. If creation steps vary widely across variants, a single shared workflow can grow tangled or force subclasses into an awkward flow.

Additionally, a `null` check **does not automatically guarantee** both products belong to the right family: `WindowsGUIFactory.createRawCheckbox()` could still mistakenly return `new MacCheckbox()`. Dedicated per-family tests are required.

## 5. Combining with Prototype: ConcreteFactory Copies Template Objects

**Prototype** uses a pre-configured object as a **template**. When a new product is needed, the factory calls an operation like `copy()` on the template instead of reconstructing all attributes from scratch.

For example, a checkbox carries a theme, a default state, and multiple presentation attributes. A ConcreteFactory can hold two templates:

~~~java
final class DarkGUIFactory implements GUIFactory {
    private final Button buttonPrototype =
            new ThemedButton(Theme.DARK, "Confirm");
    private final Checkbox checkboxPrototype =
            new ThemedCheckbox(Theme.DARK, false);

    @Override
    public Button createButton() {
        return buttonPrototype.copy();
    }

    @Override
    public Checkbox createCheckbox() {
        return checkboxPrototype.copy();
    }
}
~~~

Here, the product interfaces must expose `copy()` (or ConcreteFactory depends on a separate prototype interface):

~~~java
interface Button {
    Button copy();
    String render();
}

interface Checkbox {
    Checkbox copy();
    boolean isChecked();
    void setChecked(boolean checked);
    String render();
}
~~~

The factory still fulfills the **Abstract Factory** contract of creating Dark-family `Button` and `Checkbox` objects; its concrete approach is **copying prototypes**. `LightGUIFactory` can hold two Light templates and use the exact same mechanism.

~~~mermaid
flowchart TD
    A["Client"] --> B["GUIFactory.createButton / createCheckbox"]
    B --> C["DarkGUIFactory"]
    C --> D["buttonPrototype.copy()"]
    C --> E["checkboxPrototype.copy()"]
    D --> F["New Dark Button"]
    E --> G["New Dark Checkbox"]
~~~

### Why Copy Must Be Designed Explicitly

In Java, `Object.clone()` is an older mechanism with many rough edges: `Cloneable` is a marker interface, `Object.clone()` has `protected` visibility, and default field-by-field copying is a **shallow copy**. For products with mutable data, shallow copying can cause objects to share unintended state.

For learning examples, using an **explicit `copy()` method and copy constructor** is usually easier to read and test. This does not mean `clone()` is forbidden, but rather that copy semantics must be designed deliberately.

## 6. Complete Java Example for Combining with Prototype

This example is **independent** of `FactoryMethodDemo.java` in section 4. Run it in a separate directory or project because both examples reuse the names `Button`, `Checkbox`, and `GUIFactory`. Save the following as `PrototypeDemo.java` (Java 8+):

~~~java
import java.util.Objects;

enum Theme {
    LIGHT, DARK
}

interface Button {
    Theme theme();
    String render();
    Button copy();
}

interface Checkbox {
    Theme theme();
    boolean isChecked();
    void setChecked(boolean checked);
    String render();
    Checkbox copy();
}

interface GUIFactory {
    Button createButton();
    Checkbox createCheckbox();
}

final class ThemedButton implements Button {
    private final Theme theme;
    private final String label;

    ThemedButton(Theme theme, String label) {
        this.theme = Objects.requireNonNull(theme, "theme");
        this.label = Objects.requireNonNull(label, "label");
    }

    @Override
    public Theme theme() {
        return theme;
    }

    @Override
    public String render() {
        return theme + " button: " + label;
    }

    @Override
    public Button copy() {
        return new ThemedButton(theme, label);
    }
}

final class ThemedCheckbox implements Checkbox {
    private final Theme theme;
    private boolean checked;

    ThemedCheckbox(Theme theme, boolean checked) {
        this.theme = Objects.requireNonNull(theme, "theme");
        this.checked = checked;
    }

    @Override
    public Theme theme() {
        return theme;
    }

    @Override
    public boolean isChecked() {
        return checked;
    }

    @Override
    public void setChecked(boolean checked) {
        this.checked = checked;
    }

    @Override
    public String render() {
        return theme + " checkbox: "
                + (checked ? "checked" : "unchecked");
    }

    @Override
    public Checkbox copy() {
        return new ThemedCheckbox(theme, checked);
    }
}

final class LightGUIFactory implements GUIFactory {
    private final Button buttonPrototype =
            new ThemedButton(Theme.LIGHT, "Confirm");
    private final Checkbox checkboxPrototype =
            new ThemedCheckbox(Theme.LIGHT, false);

    @Override
    public Button createButton() {
        return buttonPrototype.copy();
    }

    @Override
    public Checkbox createCheckbox() {
        return checkboxPrototype.copy();
    }
}

final class DarkGUIFactory implements GUIFactory {
    private final Button buttonPrototype =
            new ThemedButton(Theme.DARK, "Confirm");
    private final Checkbox checkboxPrototype =
            new ThemedCheckbox(Theme.DARK, false);

    @Override
    public Button createButton() {
        return buttonPrototype.copy();
    }

    @Override
    public Checkbox createCheckbox() {
        return checkboxPrototype.copy();
    }
}

public final class PrototypeDemo {
    public static void main(String[] args) {
        GUIFactory factory = new DarkGUIFactory();

        Button button = factory.createButton();
        Checkbox first = factory.createCheckbox();
        Checkbox second = factory.createCheckbox();

        first.setChecked(true);

        System.out.println(button.render());
        System.out.println(first.render());
        System.out.println(second.render());
        System.out.println("Same checkbox instance: "
                + (first == second));

        GUIFactory lightFactory = new LightGUIFactory();
        System.out.println(lightFactory.createButton().render());
    }
}
~~~

Run with:

~~~bash
javac PrototypeDemo.java
java PrototypeDemo
~~~

Expected output:

~~~text
DARK button: Confirm
DARK checkbox: checked
DARK checkbox: unchecked
Same checkbox instance: false
LIGHT button: Confirm
~~~

**Key observation:** two calls to `createCheckbox()` on the same `DarkGUIFactory` yield **two distinct instances**, yet both belong to the Dark theme. Changing the state of `first` does not flip `second` to `checked`.

This is a small example of a copy contract: copies preserve **required initial configuration** (theme and default state) while having **independent state** for fields permitted to mutate.

### When Is Prototype Worth Considering?

- Template objects have **complex default configurations** (themes, styles, tree structures, many options) and you want to clone consistent setups.
- Concrete product types can vary by runtime or configuration; the factory only needs the `copy()` interface rather than every initialization parameter.
- Many instances must be spawned from the same template, after which each instance changes state independently.

### Prototype Is Not Automatically Faster Than a Constructor

In the `ThemedCheckbox` example, `copy()` actually still calls `new ThemedCheckbox(...)`. This is a mechanism for cloning configuration, **not proof of a performance gain**. For small objects, direct instantiation can be just as concise and equally fast or faster. Claim that Prototype improves performance only after identifying saved initialization cost and measuring in practice.

## 7. Shallow Copy, Deep Copy, and the Risk of Shared State

Some products have fields referencing mutable objects, such as a `List<String>` holding keyboard shortcuts or a `Map<String, String>` holding settings. If copying only passes the reference, mutating a copy can mutate the template and other copies as well.

**Wrong example of copying a mutable list**:

~~~java
final class WidgetConfig {
    private final java.util.List<String> shortcuts;

    WidgetConfig(java.util.List<String> shortcuts) {
        this.shortcuts = shortcuts;
    }

    WidgetConfig copyWrong() {
        // Both objects still share the same list.
        return new WidgetConfig(shortcuts);
    }
}
~~~

If the list is allowed to be modified, establish a clear policy:

~~~java
final class WidgetConfig {
    private final java.util.List<String> shortcuts;

    WidgetConfig(java.util.List<String> shortcuts) {
        this.shortcuts = new java.util.ArrayList<>(shortcuts);
    }

    WidgetConfig copy() {
        return new WidgetConfig(shortcuts);
    }
}
~~~

In the second version, the constructor allocates a new list and `copy()` also builds an object with its own list. This is a **deep copy down to the list level** when elements are immutable `String` values. If elements are mutable objects, you must further decide how each element is copied; `new ArrayList<>(...)` only copies the list itself, not the entire object graph.

### Which Objects Should Generally Not Be Copied As-Is?

- **Listeners, callbacks, subscriptions:** a copy could accidentally retain handlers pointing back to an old widget or screen.
- **Sockets, file handles, connections:** copying references does not create independent resources and easily causes resource-closing bugs.
- **Locks or multithreaded state:** improper sharing can break independence or synchronization ordering.
- **Unique identifiers:** a copy may require a fresh ID rather than copying the template's ID.
- **Instance-bound caches:** decide whether they should be shared, reset, or copied under a dedicated policy.

A good `copy()` method states clearly **what is copied**, **what is created fresh**, and **which dependencies are intentionally shared**. Prototype preserves configuration; "copy" should not be misunderstood as blindly duplicating all runtime state.

## 8. Preserving Product Family Compatibility When Combining Patterns

Why is **Abstract Factory** still necessary if you already have Factory Method or Prototype? Because knowing how to create individual objects **does not guarantee they belong to the same family**.

~~~java
// Compiles if the classes implement the right interfaces:
Button button = new WindowsButton();
Checkbox checkbox = new MacCheckbox();
~~~

Likewise, a concrete factory using Prototype can still misconfigure a pair:

~~~java
// Bug example: Dark factory holds a Light Checkbox template.
private final Checkbox checkboxPrototype =
        new ThemedCheckbox(Theme.LIGHT, false);
~~~

In that case `createCheckbox()` still returns a valid `Checkbox`, and copies are still state-independent, **yet from the wrong family** relative to `DarkGUIFactory`.

Three layers of guarantees should be kept distinct:

1. **Product type:** `createButton()` returns an object implementing `Button`.
2. **Creation mechanism:** Factory Method calls the right hook or Prototype returns a copy per convention.
3. **Product family:** all products provided by a concrete factory belong to the same variant and satisfy compatibility.

Neither of the first two mechanisms **automatically proves** the third. You must design clear factory boundaries and test each concrete factory.

## 9. Testing Both Combinations

### 9.1. Tests for a ConcreteFactory Using Factory Method

For `FactoryMethodDemo.java`, we can verify that both factories return products of the right classes and never return `null`:

~~~java
// JUnit Jupiter 5 example, using types from FactoryMethodDemo.java.
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class FactoryMethodContractTest {
    @Test
    void windowsFactoryUsesWindowsProducts() {
        GUIFactory factory = new WindowsGUIFactory();
        assertInstanceOf(WindowsButton.class, factory.createButton());
        assertInstanceOf(WindowsCheckbox.class, factory.createCheckbox());
    }

    @Test
    void macFactoryUsesMacProducts() {
        GUIFactory factory = new MacGUIFactory();
        assertInstanceOf(MacButton.class, factory.createButton());
        assertInstanceOf(MacCheckbox.class, factory.createCheckbox());
    }
}
~~~

`assertInstanceOf` has been in JUnit Jupiter since version 5.8; the project must use a version supporting this assertion. If the contract permits decorators or proxies to substitute for concrete classes, test **behavior and variant** rather than locking down concrete class names.

### 9.2. Tests for a ConcreteFactory Using Prototype

For `PrototypeDemo.java`:

~~~java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class PrototypeFactoryContractTest {
    private void assertFamily(GUIFactory factory, Theme theme) {
        Button button = factory.createButton();
        Checkbox checkbox = factory.createCheckbox();

        assertNotNull(button);
        assertNotNull(checkbox);
        assertEquals(theme, button.theme());
        assertEquals(theme, checkbox.theme());
    }

    @Test
    void factoriesPreserveFamily() {
        assertFamily(new LightGUIFactory(), Theme.LIGHT);
        assertFamily(new DarkGUIFactory(), Theme.DARK);
    }

    @Test
    void copiedCheckboxesDoNotShareMutableState() {
        GUIFactory factory = new DarkGUIFactory();
        Checkbox first = factory.createCheckbox();
        Checkbox second = factory.createCheckbox();

        assertNotSame(first, second);
        first.setChecked(true);

        assertTrue(first.isChecked());
        assertFalse(second.isChecked());
        assertFalse(factory.createCheckbox().isChecked());
    }
}
~~~

The second test catches situations where `copy()` returns **the prototype itself** or shares checked state across copies. It also verifies that the prototype is not mutated when the client modifies a supplied product.

**Lifecycle contract note:** only use `assertNotSame` when the factory genuinely **promises to create independent products**. Abstract Factory does not by default require a new instance per call; in systems allowing immutable product singletons, forcing `assertNotSame` would be an overly strict test.

### 9.3. What to Test at Each Layer?

| Subject under test | Should verify | Should not infer |
| --- | --- | --- |
| `GUIFactory` and each concrete factory | Complete product types, matching family, valid output | That Java return types guarantee the right family |
| Factory Method hook | Subclass picks the right implementation; shared workflow executes | That every method named `create` is a separate Factory Method pattern |
| Prototype `copy()` | Preserves required config; mutable state is properly isolated | That `clone()`/copy is always a deep copy |
| Client using `GUIFactory` | Needs no knowledge of family or creation mechanism | That the client must know whether the factory uses `new` or prototypes |

## 10. Choosing a Mechanism by Reason for Change

| Project condition | Typically reasonable choice | Reason |
| --- | --- | --- |
| Simple constructors, few initialization rules | Direct `new` inside ConcreteFactory | Fewer classes, readable, fully satisfies Abstract Factory |
| Multiple families share a creation workflow but differ in instantiation step | Factory Method hook | Keeps shared workflow, lets subclasses decide each product |
| Product templates have complex config and need many copies | Prototype | Clones template state via a defined `copy()` convention |
| Need runtime provider selection and DI framework already supports it | DI/provider | Keep Abstract Factory when it represents a genuine suite of compatible products |
| Each product type has different constructors with no shared flow | Direct creation or small helpers | Factory Method inheritance can add unnecessary complexity |
| Products own non-copyable resources | Specialized constructor/builder/factory | Prototype requires complex and error-prone copy rules |
| Families no longer support the same set of product types | Revisit the Abstract Factory interface | Factory Method/Prototype cannot fix an overly broad family contract |

### Three Questions to Avoid Over-Combining

1. **Does the creation workflow genuinely need reuse via inheritance?** If not, Factory Method hooks may only add more methods.
2. **Do template objects carry configuration worth copying?** If not, `new` can be simpler than Prototype.
3. **Do both product types truly need to travel together in one family?** If not, bundling them into an Abstract Factory can introduce unnecessary coupling.

Choose the simplest mechanism that satisfies the contract and the system's change requirements. "Combining as many design patterns as possible" is not a design goal.

## 11. Risks When Combining Patterns

### 11.1. Too Many Layers and Methods

If every product has `ProductCreator`, `ConcreteProductCreator`, `PrototypeProvider`, `ConcreteFactory`, and `FactoryRegistry` while the system only has a few simple constructors, developers must jump through many files just to find a single instantiation. Maintenance and review overhead can outweigh the benefit of abstraction.

### 11.2. Inheritance Ill-Suited for Variants

Factory Method relies on overriding. If one family needs completely different creation logic or multiple runtime behavior combinations, forcing everything into one superclass can result in empty hooks, overriding unrelated methods, or tangled `if/else` blocks in the superclass. In such cases, composition with collaborators or providers may fit better than inheritance.

### 11.3. Copy Failing to Isolate State Properly

A `Checkbox` with mutable state must not be returned as the same instance to multiple screens if screens must remain independent. Shallow-copying an object holding a `List` or listeners also easily leaks state. Tests must reflect **the specific state contract**, not just type checks.

### 11.4. Prototype Configuration Mutated After Creating the Factory

If a ConcreteFactory lets clients retain references to mutable prototypes, one caller could mutate a template and unintentionally alter all subsequently created products. Keep prototypes stable or perform **defensive copies** when accepting external prototypes.

### 11.5. Confusing Live Scope and Resources

Prototype fits copyable state. Copying an open network connection or a GUI widget already attached to an event loop may be invalid. If a product must register callbacks or open fresh resources, `copy()` must recreate those parts following the proper lifecycle; if that is too hard, fall back to a dedicated factory or builder.

### 11.6. Factory Contracts Can Still Be Violated

Whether using Factory Method or Prototype, a concrete factory can still return `null` or a wrong-family product. Do not treat pattern names as guarantees; write contract tests matching what clients expect.

## 12. Workflow for Applying This to an Existing Java Codebase

When tasked with changing the product-creation mechanism inside Abstract Factory, proceed in order:

1. **Document the current contract:** which product types `GUIFactory` must return, what variants exist, and any lifecycle or `null` rules.
2. **Classify creation cost:** are direct constructors enough, is there a repeated validation workflow, or is there template configuration to copy?
3. **Pick one mechanism inside the factory:** Factory Method if template + hooks are needed; Prototype if copying template state is needed; direct `new` if no extra classes are needed.
4. **Keep the client API stable:** strive to preserve the `GUIFactory.createButton()`/`createCheckbox()` contract; avoid leaking `clone()`, constructors, or subclass names into client code.
5. **Identify intentionally shared data:** for Prototype, specify which fields are shared, which require deep copying, and which are re-initialized.
6. **Verify family consistency:** each ConcreteFactory must produce the right group of products, even when instantiation is delegated to hooks or prototypes.
7. **Test each layer of responsibility:** test the factory contract, test hooks when a shared workflow exists, and test copy independence for mutable state.
8. **Evaluate readability and maintenance cost:** if navigating among superclass, subclasses, and prototypes costs more than it helps, simplify the design.

For example, when replacing `new DarkCheckbox()` with `checkboxPrototype.copy()`, do not only check that the screen still renders Dark. Verify that **two checkboxes on two screens do not share state** and that the factory still returns the right product types.

## 13. Analysis Exercises

### Exercise A — Identify Which Patterns Are Active

~~~java
interface GUIFactory {
    Button createButton();
    Checkbox createCheckbox();
}

final class DarkFactory implements GUIFactory {
    private final Button prototype = new DarkButton();

    @Override
    public Button createButton() {
        return prototype.copy();
    }

    @Override
    public Checkbox createCheckbox() {
        return new DarkCheckbox();
    }
}
~~~

**Question:** Which pattern is this design using at the contract level? Among the product-creation methods, which one applies Prototype? Must both methods use Prototype for it to qualify as Abstract Factory?

*Hint:* `DarkFactory` is still a ConcreteFactory in Abstract Factory. Creation mechanisms per product type can differ as long as the family and behavior contracts are upheld.

### Exercise B — Is Factory Method Really Needed?

Two factories differ only in `new WindowsButton()` and `new MacButton()`, with no other shared processing step. The team proposes an `AbstractButtonCreator` class, two subclasses, and a `GUIFactory` just to call the creator.

**Question:** What concrete benefit justifies paying the cost of three extra classes? Without a clear benefit, would you keep direct constructors?

### Exercise C — Spot the Copy Bug

~~~java
final class CheckboxState {
    final java.util.List<String> listeners;

    CheckboxState(java.util.List<String> listeners) {
        this.listeners = listeners;
    }

    CheckboxState copy() {
        return new CheckboxState(listeners);
    }
}
~~~

**Question:** Do two copies share the same `List`? If one copy's list is modified, is the other affected? When should a new list be created, and when is copying listeners still unsafe?

### Exercise D — Testing the Product Family

A `DarkGUIFactory` uses Prototype to create `Button` and `Checkbox`. `Button` has `theme() == DARK` while `Checkbox` has `theme() == LIGHT`. Existing tests check only `assertNotNull`.

**Question:** Which assertions should be added to catch the wrong family? If checkbox has mutable state, what else must be tested across two calls to `createCheckbox()`?

### Exercise E — Comparing Change Costs

An application needs to create widgets with dozens of presentation attributes but only three standard configurations. The team currently calls a multi-parameter constructor in each factory and proposes using Prototype.

**Question:** Which attributes must be copied, which should be re-initialized, and what tests prove two copies are independent? What benefit appears if configurations change frequently? When might Builder be a better fit?

## 14. Checklist Before Combining Design Patterns

- [ ] Clearly identified **Abstract Factory's responsibility** as creating a family of related product types.
- [ ] Separated **selecting the product family** from **the creation mechanism for each product**.
- [ ] Used Factory Method only when a shared workflow and inheritance hooks add real value.
- [ ] Used Prototype only when reusable template configurations exist and copy semantics are well defined.
- [ ] Did not treat every method named `create...` as sufficient proof of the Factory Method pattern.
- [ ] Client code uses only `GUIFactory` and product interfaces, without depending on `new`, hooks, or prototypes.
- [ ] Every ConcreteFactory produces **all product types, in the same family, obeying the contract**.
- [ ] For mutable products, `copy()` does not leak state between the template and copies.
- [ ] Did not blindly copy sockets, listeners, locks, IDs, or resources with special lifecycles.
- [ ] Did not claim Prototype is faster without real-world measurements.
- [ ] Added unit tests for each concrete factory, creation mechanism, and key invariants.
- [ ] Compared the cost of the new abstraction against simpler direct creation.

**Key Takeaway:** Abstract Factory answers **"a product suite from which family?"**; Factory Method answers **"which subclass decides each instantiated product?"**; Prototype answers **"how do we spawn a product from an existing template?"**. When combining them, keep the product-family contract stable and introduce additional mechanisms only when they genuinely help manage change, configuration, or object lifecycle.
