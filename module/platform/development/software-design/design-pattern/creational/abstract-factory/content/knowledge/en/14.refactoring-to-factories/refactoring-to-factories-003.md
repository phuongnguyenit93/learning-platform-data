# Extracting Product Interfaces from Concrete Classes Currently in Use

## 1. Context and Refactoring Goal

In a growing Java application, UI code sometimes directly instantiates and uses concrete classes such as `LightButton` and `LightCheckbox`. This approach can be simple enough in the early stages. The problem arises when the application needs to support an additional **Dark** theme: every screen has to know the names of the new classes and select them on its own.

To move toward **Abstract Factory** — a creational design pattern that produces **families of related products** through a shared contract — you first need to define the **product interfaces** (*Abstract Products*). They describe **the behaviors the client actually needs**, decoupled from any single variant's implementation details.

This lesson focuses on one specific **refactoring** step:

> From product classes already used directly by the application, extract appropriate product interfaces and switch the client to depend on those interfaces.

The goal is to preserve existing working behavior while opening up the ability to substitute concrete classes with other variants. Building a `GUIFactory` can happen **after** product interface boundaries are clear.

After this lesson, learners can:

- Identify where clients depend on concrete product classes.
- Select methods for an interface based on actual usage needs.
- Have existing classes `implements` the new interface while preserving behavior.
- Transition client fields, parameters, and return types to interfaces in a controlled manner.
- Move concrete class instantiation out of clients in preparation for Abstract Factory.
- Recognize risks from extracting oversized interfaces, changing contracts, or downcasting back to concrete classes.

## 2. Current State: Client Directly Depends on Concrete Products

Suppose there is a settings screen currently running with two Light UI components:

- `LightButton`: the **Save** button.
- `LightCheckbox`: the **Enable notifications** option.

The current code might be structured as follows:

~~~java
// Current state illustration: existing classes in the project.
class LightButton {
    private String text = "";

    public void setText(String text) {
        this.text = text;
    }

    public void render() {
        System.out.println("[Light] Button: " + text);
    }

    // Method specific to Light visual effects.
    public void setLightShadow(int depth) {
        // Configure visual effect.
    }
}

class LightCheckbox {
    private boolean checked;

    public void setChecked(boolean checked) {
        this.checked = checked;
    }

    public boolean isChecked() {
        return checked;
    }

    public void render() {
        System.out.println("[Light] Checkbox: " + checked);
    }
}

class SettingsScreen {
    private final LightButton saveButton = new LightButton();
    private final LightCheckbox notifications = new LightCheckbox();

    void show() {
        saveButton.setText("Save");
        notifications.setChecked(true);

        saveButton.render();
        notifications.render();
        System.out.println(
            "Notifications enabled: " + notifications.isChecked()
        );
    }
}
~~~

Here, `SettingsScreen` is tightly coupled to the two concrete classes in **two ways**:

1. Fields are typed as `LightButton` and `LightCheckbox`.
2. The screen itself calls `new LightButton()` and `new LightCheckbox()` to create objects.

To switch to the Dark theme, the screen must change both types and product creation, or contain class selection conditions. When multiple screens do the same thing, variant selection rules get duplicated.

Initial dependency diagram:

~~~mermaid
flowchart LR
    Screen["SettingsScreen"] --> LB["LightButton"]
    Screen --> LC["LightCheckbox"]
~~~

The root of the issue is **not** that the `new` operator is always bad. The problem is that **a client that only needs generic Button and Checkbox operations is forced to know the exact Light classes**. This is where interfaces should be extracted.

## 3. Step 1: Survey the Behavior the Client Actually Uses

Before creating interfaces, list the operations the client needs. You can search for usages of concrete classes in fields, parameters, return types, constructor calls, `instanceof` checks or casts, and method calls.

In the example, `SettingsScreen` uses:

| Concrete class | Operation client needs | Include in product interface? | Reason |
| --- | --- | --- | --- |
| `LightButton` | `setText(String)` | **Yes** | Every Button variant needs a label set |
| `LightButton` | `render()` | **Yes** in example | Client asks to display the button without caring how it is drawn |
| `LightButton` | `setLightShadow(int)` | **No** | Only meaningful for Light rendering |
| `LightCheckbox` | `setChecked(boolean)` | **Yes** | Every Checkbox variant represents a checked state |
| `LightCheckbox` | `isChecked()` | **Yes** | Client needs to read the current selection |
| `LightCheckbox` | `render()` | **Yes** in example | Common display behavior of the Checkbox type |
| Both | Constructors, `text`/`checked` fields | **No** | Creation and state storage details belong to implementation classes |

**Extraction rule:** start from **client needs**, do not copy all public methods of concrete classes. If the client does not need `setLightShadow()`, or that operation has no meaning for a Dark Button, do not put it in the shared contract.

### 3.1. Identify "Product Types" Before Extracting Interfaces

The two product types in this lesson have different responsibilities:

- **Button** represents an action and has text to display.
- **Checkbox** represents a binary choice and has a state to set and read.

Therefore, two independent interfaces are needed: `Button` and `Checkbox`. Do not force them into a single interface containing only `render()` just because both have `render()`: the client would lose the ability to call `setText()` or `isChecked()` in a type-safe way.

Similarly, do not create one giant interface containing all methods of both types. A regular `Button` does not need to implement `isChecked()`, and such an interface easily violates the **Interface Segregation Principle**.

### 3.2. Define Contracts, Not Just Signatures

A method in an interface must have **consistent semantics** across implementing classes.

| Method | Semantics to keep consistent |
| --- | --- |
| `Button.setText(String)` | Updates the label to be used when rendering the button |
| `Button.render()` | Renders the button according to its current data |
| `Checkbox.setChecked(boolean)` | Sets the selection state to the supplied value |
| `Checkbox.isChecked()` | Returns the current state; reading itself does not mutate state |
| `Checkbox.render()` | Renders the checkbox according to its current state |

For example, if `setChecked(true)` completes successfully with no intervening operation, `isChecked()` must return `true`. If the Dark variant returns the inverted value just to suit how it draws, it breaks the logical contract the client relies on.

In a real system, you also need to establish policies for `null`, exceptions, UI threading, and events. **Refactoring should preserve the conventions expected by clients**, or change them only in a separate task with appropriate tests.

## 4. Step 2: Extract Abstract Products from Existing Classes

Once you know what the client needs, declare the two interfaces:

~~~java
// Product interface for the Button product type.
interface Button {
    void setText(String text);
    void render();
}

// Product interface for the Checkbox product type.
interface Checkbox {
    void setChecked(boolean checked);
    boolean isChecked();
    void render();
}
~~~

Only capabilities that are shared and useful to the client appear in the contract. Details such as Light colors, shadows, or specific drawing libraries remain inside implementing classes.

You can see what the names mean:

- **Abstract Product**: `Button`, `Checkbox`.
- **Concrete Product**: `LightButton`, `LightCheckbox`; later, `DarkButton` and `DarkCheckbox` can be added.

**Java interfaces do not instantiate objects directly.** When a variable has type `Button`, the actual object is still an instance of a class that `implements Button`. The interface only defines the operations the client is allowed to rely on.

### 4.1. Have Existing Classes Implement the New Interfaces

The first change to an existing class should be small:

~~~java
class LightButton implements Button {
    // Keep existing state and implementation untouched.

    @Override
    public void setText(String text) {
        // Keep existing handling.
    }

    @Override
    public void render() {
        // Keep Light rendering.
    }

    // Specific methods are still allowed to exist.
    public void setLightShadow(int depth) {
        // Specific to LightButton only.
    }
}
~~~

Similarly:

~~~java
class LightCheckbox implements Checkbox {
    private boolean checked;

    @Override
    public void setChecked(boolean checked) {
        this.checked = checked;
    }

    @Override
    public boolean isChecked() {
        return checked;
    }

    @Override
    public void render() {
        System.out.println("[Light] Checkbox: " + checked);
    }
}
~~~

The two snippets above illustrate **in-place edits** to existing classes; they are not complete standalone runnable programs. The self-contained example in Section 7 includes all classes.

If the original signatures already match the interface, usually all you need is to add `implements Button` or `implements Checkbox` and `@Override`. Method implementations do not need to change.

If an existing method has a different name or parameters, evaluate how to adapt it rather than changing the entire application at once. For example, if the old class has `setCaption(String)` while the unified interface uses `setText(String)`, you can create a bridge:

~~~java
@Override
public void setText(String text) {
    setCaption(text); // Reuse existing behavior.
}
~~~

**Java note:** methods implementing interface methods must have `public` visibility; `@Override` helps the compiler catch misspelled names or mismatched signatures.

## 5. Step 3: Switch the Client from Concrete Types to Interfaces

Once existing classes implement the interfaces, you can change dependency types in `SettingsScreen`.

### 5.1. Replace Field and Parameter Types

Before:

~~~java
class SettingsScreen {
    private final LightButton saveButton;
    private final LightCheckbox notifications;

    SettingsScreen(LightButton saveButton,
                   LightCheckbox notifications) {
        this.saveButton = saveButton;
        this.notifications = notifications;
    }
}
~~~

After:

~~~java
class SettingsScreen {
    private final Button saveButton;
    private final Checkbox notifications;

    SettingsScreen(Button saveButton,
                   Checkbox notifications) {
        this.saveButton = saveButton;
        this.notifications = notifications;
    }
}
~~~

The key point is that **client logic still calls the same operations** such as `setText()`, `render()`, `setChecked()`, and `isChecked()`. Only the type boundary changes.

Assembly code can still pass the existing Light objects:

~~~java
SettingsScreen screen = new SettingsScreen(
    new LightButton(),
    new LightCheckbox()
);
~~~

This enables an **independently testable** refactoring step: the client already depends on product interfaces without needing to add a new factory immediately. Concrete product creation still happens at the assembly point.

In an application with many classes calling `new`, migrate each area to an appropriate initialization point in a controlled way. Do not replace all screens and all object creation paths simultaneously unless you can verify behavior after each step.

### 5.2. Change Return Types at Appropriate Boundaries

A client-facing method that only needs to return a product via the contract should declare:

~~~java
Button createSaveButton() {
    return new LightButton();
}
~~~

Notice this is still a method returning **a product by interface**, not necessarily the **Abstract Factory pattern**. Abstract Factory requires an interface creating **multiple product types belonging to the same family**.

In a Java library with external consumers, changing the return type or signature of a **public API** can break source or binary compatibility. Assess caller scope and consider overloads, adapters, or a transition period rather than mechanically altering public APIs.

### 5.3. Transition Product Collections

A common mistake is assuming `List<LightButton>` can be assigned directly to `List<Button>`. Java generics are **not covariant** for `List`:

~~~java
// Invalid:
// List<Button> buttons = new ArrayList<LightButton>();
~~~

You can declare the collection with the interface type right at creation:

~~~java
java.util.List<Button> buttons = new java.util.ArrayList<>();
buttons.add(new LightButton());
~~~

Or, if an API only needs to **read** elements as `Button`, consider `List<? extends Button>`. Do not use raw casts to "bypass" the error, as that can introduce type errors at runtime.

## 6. Step 4: Prepare to Add a New Family and Extract a Factory

Once the client uses only `Button` and `Checkbox`, adding Dark products no longer requires editing the screen operations in use.

~~~java
class DarkButton implements Button {
    // Implement setText/render the Dark way.
}

class DarkCheckbox implements Checkbox {
    // Implement setChecked/isChecked/render the Dark way.
}
~~~

*This is a role outline; the full implementation is in the next section.*

Now product instantiation can be moved into an **Abstract Factory**:

~~~java
interface GUIFactory {
    Button createButton();
    Checkbox createCheckbox();
}
~~~

Concrete factories select the products corresponding to each family:

~~~java
class LightGUIFactory implements GUIFactory {
    @Override
    public Button createButton() {
        return new LightButton();
    }

    @Override
    public Checkbox createCheckbox() {
        return new LightCheckbox();
    }
}

class DarkGUIFactory implements GUIFactory {
    @Override
    public Button createButton() {
        return new DarkButton();
    }

    @Override
    public Checkbox createCheckbox() {
        return new DarkCheckbox();
    }
}
~~~

From here, instead of receiving two individual products, the client can receive a `GUIFactory` and request both through the interface:

~~~java
class SettingsScreen {
    private final Button saveButton;
    private final Checkbox notifications;

    SettingsScreen(GUIFactory factory) {
        saveButton = factory.createButton();
        notifications = factory.createCheckbox();
    }
}
~~~

What changed from the previous step: **one factory represents the entire family**. Creating the Button and Checkbox is coordinated in one place, reducing the risk of a screen accidentally pairing `DarkButton` with `LightCheckbox`.

Dependency diagram after refactoring:

~~~mermaid
flowchart TB
    Client["SettingsScreen"] --> Factory["GUIFactory"]
    Client --> Button["Button"]
    Client --> Checkbox["Checkbox"]
    LF["LightGUIFactory"] -. "implements" .-> Factory
    DF["DarkGUIFactory"] -. "implements" .-> Factory
    LF --> LB["LightButton"]
    LF --> LC["LightCheckbox"]
    DF --> DB["DarkButton"]
    DF --> DC["DarkCheckbox"]
    LB -. "implements" .-> Button
    DB -. "implements" .-> Button
    LC -. "implements" .-> Checkbox
    DC -. "implements" .-> Checkbox
~~~

Clearly separate **two boundaries**:

1. `GUIFactory` (Abstract Factory): the client asks **which product type to create**.
2. `Button` and `Checkbox` (Abstract Products): what the client is allowed to **do with the created products**.

During refactoring, extracting product interfaces first typically keeps each change small, controllable, and easy to verify behaviorally.

## 7. Complete Java Example After Refactoring

The example below is **a standalone Java file**. It combines two product interfaces, two product families, and two concrete factories. The `render()` methods simply print output for illustration; they do not replace the rendering and event-handling mechanisms of a real UI toolkit.

Save the following as `ExtractProductInterfaceDemo.java`:

~~~java
// ==== Abstract Products ====
interface Button {
    void setText(String text);
    void render();
}

interface Checkbox {
    void setChecked(boolean checked);
    boolean isChecked();
    void render();
}

// ==== Concrete Products: Light ====
class LightButton implements Button {
    private String text = "";

    @Override
    public void setText(String text) {
        this.text = text;
    }

    @Override
    public void render() {
        System.out.println("[Light] Button: " + text);
    }

    // Specific API, not in the product interface.
    public void setLightShadow(int depth) {
        // Configure Light visual effect if needed.
    }
}

class LightCheckbox implements Checkbox {
    private boolean checked;

    @Override
    public void setChecked(boolean checked) {
        this.checked = checked;
    }

    @Override
    public boolean isChecked() {
        return checked;
    }

    @Override
    public void render() {
        System.out.println("[Light] Checkbox: " + checked);
    }
}

// ==== Concrete Products: Dark ====
class DarkButton implements Button {
    private String text = "";

    @Override
    public void setText(String text) {
        this.text = text;
    }

    @Override
    public void render() {
        System.out.println("[Dark] Button: " + text);
    }
}

class DarkCheckbox implements Checkbox {
    private boolean checked;

    @Override
    public void setChecked(boolean checked) {
        this.checked = checked;
    }

    @Override
    public boolean isChecked() {
        return checked;
    }

    @Override
    public void render() {
        System.out.println("[Dark] Checkbox: " + checked);
    }
}

// ==== Abstract Factory ====
interface GUIFactory {
    Button createButton();
    Checkbox createCheckbox();
}

// ==== Concrete Factories ====
class LightGUIFactory implements GUIFactory {
    @Override
    public Button createButton() {
        return new LightButton();
    }

    @Override
    public Checkbox createCheckbox() {
        return new LightCheckbox();
    }
}

class DarkGUIFactory implements GUIFactory {
    @Override
    public Button createButton() {
        return new DarkButton();
    }

    @Override
    public Checkbox createCheckbox() {
        return new DarkCheckbox();
    }
}

// ==== Client ====
class SettingsScreen {
    private final Button saveButton;
    private final Checkbox notifications;

    SettingsScreen(GUIFactory factory) {
        this.saveButton = factory.createButton();
        this.notifications = factory.createCheckbox();
    }

    void show() {
        saveButton.setText("Save");
        notifications.setChecked(true);

        saveButton.render();
        notifications.render();
        System.out.println(
            "Notifications enabled: " + notifications.isChecked()
        );
    }
}

public class ExtractProductInterfaceDemo {
    public static void main(String[] args) {
        // Check state contract for both families.
        checkCheckboxContract(new LightGUIFactory());
        checkCheckboxContract(new DarkGUIFactory());

        // Application assembly point decides the product family.
        boolean useDark = args.length > 0
                && "dark".equalsIgnoreCase(args[0]);

        GUIFactory factory = useDark
                ? new DarkGUIFactory()
                : new LightGUIFactory();

        SettingsScreen screen = new SettingsScreen(factory);
        screen.show();
    }

    private static void checkCheckboxContract(GUIFactory factory) {
        Checkbox checkbox = factory.createCheckbox();

        checkbox.setChecked(true);
        if (!checkbox.isChecked()) {
            throw new AssertionError(
                "isChecked() must be true after setChecked(true)"
            );
        }

        checkbox.setChecked(false);
        if (checkbox.isChecked()) {
            throw new AssertionError(
                "isChecked() must be false after setChecked(false)"
            );
        }
    }
}
~~~

Compile and run in the directory containing the file, with an available JDK:

~~~bash
javac -encoding UTF-8 ExtractProductInterfaceDemo.java
java ExtractProductInterfaceDemo
java ExtractProductInterfaceDemo dark
~~~

Running with no arguments displays:

~~~text
[Light] Button: Save
[Light] Checkbox: true
Notifications enabled: true
~~~

Running with the `dark` argument displays:

~~~text
[Dark] Button: Save
[Dark] Checkbox: true
Notifications enabled: true
~~~

Observation: `SettingsScreen` **does not reference any concrete class**. Output having a Light or Dark prefix is decided by the concrete product's `render()` method. Family consistency is the concrete factory's responsibility.

`checkCheckboxContract()` illustrates a simple check for **the interface's state contract**: both variants must accurately reflect the value set via `setChecked()`. This check does not cover all UI behavior, but shows why **contract semantics** must be defined when extracting interfaces.

### 7.1. Why Is This Refactoring, Not Just Rewriting Code?

Looking at the parts after the change:

- `LightButton` and `LightCheckbox` **still exist**, retaining their previous responsibilities and basic behavior.
- The two new interfaces only express **methods the client already used**.
- The client no longer depends directly on Light classes.
- The decision to select Light/Dark is centralized where `GUIFactory` is created.
- Dark classes are added without editing `SettingsScreen.show()` logic.

Moving from the initial code to the new boundaries should be done in **small, behavior-verified steps**; adding the Dark family is a subsequent extension step. In an active project, keep "extracting interfaces" and "adding a new variant" as separate, easily reviewable changes.

## 8. How to Keep Behavior Stable During Refactoring

Refactoring aims to change **code structure** while maintaining externally observed behavior, unless there is an explicit functional change requirement.

A practical workflow:

1. **Record current behavior:** observe checkbox state, button labels, rendered output, and handled errors.
2. **Map the API the client currently uses:** distinguish common operations from Light-specific operations.
3. **Extract the smallest useful product interface:** document the contract, parameter types, return types, and exception policy.
4. **Have existing classes implement the interfaces:** prioritize keeping existing logic inside methods unchanged.
5. **Switch dependency points one location at a time:** change needed parameter/field/return types to interfaces and move constructors to the assembly boundary.
6. **Verify behavior at each point:** check whether existing clients still produce the same results; avoid introducing functional changes at the same time.
7. **Once boundaries stabilize, add factories and new families:** verify that variants jointly adhere to product contracts.

### 8.1. What to Verify

| Scenario | Expected result |
| --- | --- |
| `setChecked(true)` then `isChecked()` | Returns `true` |
| `setChecked(false)` then `isChecked()` | Returns `false` |
| `setText("Save")` then `render()` | Displayed label is updated properly |
| Client receives `LightGUIFactory` | Uses both Button and Checkbox via interfaces |
| Client receives `DarkGUIFactory` | Without editing client code, same actions still work |
| One family's factory creates both products | Products have matching variants |
| Light-specific API `setLightShadow()` | Not mistakenly pulled into the shared interface |

**Compiler limitation:** if both `LightCheckbox` and `DarkCheckbox` implement `Checkbox`, a buggy Dark factory could still return `new LightCheckbox()` without Java reporting a type error. **Family compatibility** must be ensured through proper implementation and testing, as interfaces alone cannot encode the entire rule.

### 8.2. Behavioral Differences to Watch For

When switching clients to interfaces, inspect carefully if legacy code contains:

- **Casts or `instanceof`:** for example, the client uses `((LightButton) button).setLightShadow(...)`. This indicates the client still needs variant specifics; adjust responsibilities or create an appropriate abstraction rather than casting in every screen.
- **State and lifecycle:** should each product creation call return a new instance, or share one object? A factory with the wrong lifecycle can lose state even if interfaces match.
- **Arguments and exceptions:** concrete products must maintain compatible semantics regarding `null`, invalid values, and error messages if clients depend on them.
- **Public APIs:** changing return types/signatures in shared libraries can cause source or binary compatibility errors for other modules.
- **Platform-specific operations:** not every difference should be forced into a shared contract; some capabilities should later be split into separate capability interfaces.

## 9. Common Mistakes When Extracting Product Interfaces

### 9.1. Copying the Entire Concrete Class API

A Light class might contain `setLightShadow()`, `applyLightGradient()`, or methods returning native UI objects. Putting all of them into the `Button` interface forces Dark variants to implement meaningless operations.

**How to handle:** identify what the client needs in the Button role. Keep specialized APIs in concrete products or extract a separate capability interface when multiple clients genuinely need it.

### 9.2. Changing Variable Types While Still Instantiating Concrete Products in Every Client

~~~java
// The client still knows the concrete class, so decoupling benefits are limited.
Button button = new LightButton();
~~~

Declaring variables with type `Button` is a good step, but if every screen still calls `new LightButton()`, variant selection decisions remain scattered. **The next step** is to pass products/factories from outside or move instantiation statements to one assembly point.

### 9.3. Extracting Overly Abstract Interfaces

~~~java
interface Widget {
    void render();
}
~~~

If the client needs `Checkbox.isChecked()`, having only `Widget.render()` is insufficient. Do not force the client to cast back to a concrete class to read state. Design **interfaces per product type** with the operations actually needed.

### 9.4. Rewriting the Entire Implementation Just When Adding Interfaces

The goal of this step is to **decouple contracts**. Simultaneously changing drawing logic, state structures, event names, and exception handling makes it hard to pinpoint the source of bugs.

**How to handle:** add `implements`, preserve existing logic, update dependency points one by one, and only then extend with new variants.

### 9.5. Confusing Product Interfaces with Factory Interfaces

`Button` describes **what a Button can do**. `GUIFactory` describes **how to request the creation of a Button or Checkbox**. These are two distinct roles; do not make `Button` manage the creation of the entire product family.

### 9.6. Assuming Swapping the Factory Automatically Changes Existing Products

A factory controls **subsequent instantiations**. If a screen currently holds a `LightButton` instance, changing a factory variable elsewhere does not transform that instance into a `DarkButton`. The application needs to recreate components or have a separate state/UI update mechanism.

## 10. Self-Check Questions

**Question 1.** Why not extract `setLightShadow()` into the `Button` interface?

**Answer:** Because it is Light-specific behavior, not a contract that every Button variant needs to guarantee. Putting it in the shared interface forces other variants to support an inappropriate operation.

**Question 2.** When does a client genuinely stop depending directly on `LightButton`?

**Answer:** When the fields, parameters, and operations the client relies on use `Button`, and the decision to call `new LightButton()` has been moved outside the client or into an appropriate factory.

**Question 3.** If we want to add `DarkCheckbox` while the client still uses `Checkbox.isChecked()`, does the client need modification?

**Answer:** Usually no, provided `DarkCheckbox` implements the `Checkbox` contract properly and is supplied via a factory or suitable dependency-passing mechanism.

**Question 4.** Why can't converting `List<LightButton>` to `List<Button>` be done by direct assignment?

**Answer:** Because generic `List` in Java is invariant in its type parameter. You must declare a new collection using the interface type or use an appropriate wildcard depending on access requirements.

**Question 5.** Once two product interfaces exist, has the system automatically applied Abstract Factory?

**Answer:** Not yet. Product interfaces are a helpful prerequisite for designing a factory, but Abstract Factory additionally requires **a contract for creating related product types** and concrete factories representing each family.

## 11. Summary

**Extracting product interfaces** is an essential step when refactoring Java code from concrete class dependencies to **Abstract Factory**. The right workflow starts from **behaviors the client currently uses**, forms small product interfaces with clear semantics, has existing classes implement the interfaces, and then transitions clients to depend on the contracts.

Once `SettingsScreen` knows only `Button` and `Checkbox`, the application can easily move creation of both into `GUIFactory` and swap Light/Dark families without rewriting screen operations. Preserve behavior during the transition, constrain public API changes, and verify compatibility across the products of each family.
