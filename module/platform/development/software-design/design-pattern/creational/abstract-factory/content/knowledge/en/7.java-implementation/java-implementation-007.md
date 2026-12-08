# Wiring the Program in `main` and Running Two Product Families Sequentially

## 1. Goal: verify Abstract Factory with a runnable program

When studying **Abstract Factory** under **Creational Design Patterns**, interfaces and concrete factories are only part of the design. We also need to **wire the objects together at the program's entry point** and demonstrate that **the same client** works across **multiple product families**.

Suppose an application has two UI themes:

- **Windows:** `WindowsButton` and `WindowsCheckbox`.
- **macOS:** `MacButton` and `MacCheckbox`.

A settings screen needs to display a **Lưu thay đổi** (Save changes) button and a **Nhận thông báo** (Receive notifications) checkbox. That screen must not contain `new WindowsButton()`, `new MacCheckbox()`, or OS-checking conditionals to pick individual widgets.

Instead:

1. `main()` creates a Windows factory.
2. `main()` passes that factory into a client class and tells the client to display.
3. `main()` creates a macOS factory.
4. `main()` passes the macOS factory into **the exact same client class** and displays again.
5. The output shows that both the button and checkbox in each run belong to **the same family**, while the client code never changed.

**Lesson focus:** `main()` acts as the **composition root**—the place where concrete factories are chosen and dependencies are wired. The example intentionally runs **both families sequentially in a single execution** so you can easily observe the swap between variants. Production applications typically choose a single family matching the configuration or context of each session.

## 2. Preparing the structure: who creates, who uses?

### 2.1. Two product types and two implementation families

| Role | Windows family | macOS family |
| --- | --- | --- |
| `Button` | `WindowsButton` | `MacButton` |
| `Checkbox` | `WindowsCheckbox` | `MacCheckbox` |
| Concrete Factory | `WindowsUIFactory` | `MacUIFactory` |
| Client receiving factory | `SettingsScreen` | **Same `SettingsScreen`** |

There are two ways to read the table:

- By **row**: which concrete classes implement the same product interface?
- By **column**: which products must be created together so the UI stays consistent for a variant?

Abstract Factory is especially useful along the **column direction**: one factory creates multiple **product types** belonging to the same **family**.

### 2.2. Roles in the program

| Component | Responsibility |
| --- | --- |
| `Button` and `Checkbox` | **Abstract Products**: describe the UI operations needed by the client |
| `WindowsButton`, `MacButton`, `WindowsCheckbox`, `MacCheckbox` | **Concrete Products**: provide behavior for each variant |
| `UIFactory` | **Abstract Factory**: declares how to request Button and Checkbox creation |
| `WindowsUIFactory` and `MacUIFactory` | **Concrete Factories**: choose concrete classes for the entire family |
| `SettingsScreen` | **Client**: receives a factory and uses products via interfaces |
| `AbstractFactoryMainDemo.main()` | **Composition root**: creates factories, injects dependencies, and invokes the client |

Dependency diagram:

~~~mermaid
flowchart TB
    Main["main() / composition root"] --> WF["WindowsUIFactory"]
    Main --> MF["MacUIFactory"]
    Main --> Client["SettingsScreen (instantiated twice)"]
    Client --> AF["UIFactory"]
    Client --> B["Button"]
    Client --> C["Checkbox"]
    WF -. "implements" .-> AF
    MF -. "implements" .-> AF
    WF --> WB["WindowsButton"]
    WF --> WC["WindowsCheckbox"]
    MF --> MB["MacButton"]
    MF --> MC["MacCheckbox"]
    WB -. "implements" .-> B
    MB -. "implements" .-> B
    WC -. "implements" .-> C
    MC -. "implements" .-> C
~~~

Key distinction: `SettingsScreen` **receives a factory**; `main()` **knows the concrete factories**; each concrete factory **knows its concrete products**. Each layer holds only the information required for its responsibility.

## 3. Designing interfaces before wiring in main

### 3.1. Product interfaces

A button and a checkbox have different functions and therefore need **two separate contracts**:

~~~java
interface Button {
    void setLabel(String label);
    void render();
    void click();
}

interface Checkbox {
    void setLabel(String label);
    void setChecked(boolean checked);
    boolean isChecked();
    void render();
}
~~~

In this example:

- `Button.setLabel()` stores the text to display on the button.
- `Button.render()` simulates drawing the button.
- `Button.click()` simulates activating the button.
- `Checkbox.setLabel()` sets the text next to the checkbox.
- `Checkbox.setChecked()` and `isChecked()` manipulate selection state.
- `Checkbox.render()` displays the state in the corresponding style.

`render()` and `click()` here primarily serve the **console demo**. In Swing, JavaFX, or a real UI toolkit, the framework normally manages rendering and events. Abstract Factory **does not mandate** these method names; contracts should reflect how clients actually use the real GUI.

### 3.2. Factory interface

~~~java
interface UIFactory {
    Button createButton();
    Checkbox createCheckbox();
}
~~~

These two methods create **two product types**. The factory **does not decide when the user clicks a button** or whether a checkbox should be turned on or off. The factory only decides **which implementation class is created** for each product type.

Because the return types are `Button` and `Checkbox`, `SettingsScreen` does not need to know whether the actual instances came from `WindowsButton` or `MacCheckbox`.

### 3.3. Why not pass both concrete products directly in main?

If `main()` passed individual products separately, the client could still use product interfaces:

~~~java
Button button = new WindowsButton();
Checkbox checkbox = new WindowsCheckbox();
~~~

This works for a small application. However, when there are multiple clients and multiple families, `main()` would have to directly know how to construct **every product**. Abstract Factory consolidates this rule: `main()` only picks `WindowsUIFactory` or `MacUIFactory`, and the concrete factories create the matching products themselves.

## 4. Complete Java code in a single file

The following example is **self-contained** and requires no external libraries. Save it as **`AbstractFactoryMainDemo.java`**. Only one `public` class matches the file name; the supporting interfaces and classes are package-private inside the same file so learners can run it easily.

~~~java
// ===== Abstract Product 1: Button =====

interface Button {
    void setLabel(String label);
    void render();
    void click();
}

// ===== Abstract Product 2: Checkbox =====

interface Checkbox {
    void setLabel(String label);
    void setChecked(boolean checked);
    boolean isChecked();
    void render();
}

// ===== Abstract Factory =====

interface UIFactory {
    Button createButton();
    Checkbox createCheckbox();
}

// ===== Concrete Products: Windows =====

class WindowsButton implements Button {
    private String label = "";

    @Override
    public void setLabel(String label) {
        this.label = label;
    }

    @Override
    public void render() {
        System.out.println("[Windows] Button: " + label);
    }

    @Override
    public void click() {
        System.out.println("[Windows] Click: " + label);
    }
}

class WindowsCheckbox implements Checkbox {
    private String label = "";
    private boolean checked;

    @Override
    public void setLabel(String label) {
        this.label = label;
    }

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
        String mark = checked ? "[x]" : "[ ]";
        System.out.println(
            "[Windows] Checkbox: " + mark + " " + label
        );
    }
}

// ===== Concrete Products: macOS =====

class MacButton implements Button {
    private String label = "";

    @Override
    public void setLabel(String label) {
        this.label = label;
    }

    @Override
    public void render() {
        System.out.println("(macOS) Button: " + label);
    }

    @Override
    public void click() {
        System.out.println("(macOS) Click: " + label);
    }
}

class MacCheckbox implements Checkbox {
    private String label = "";
    private boolean checked;

    @Override
    public void setLabel(String label) {
        this.label = label;
    }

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
        String mark = checked ? "ON" : "OFF";
        System.out.println(
            "(macOS) Checkbox: " + mark + " - " + label
        );
    }
}

// ===== Concrete Factory: Windows =====

class WindowsUIFactory implements UIFactory {
    @Override
    public Button createButton() {
        return new WindowsButton();
    }

    @Override
    public Checkbox createCheckbox() {
        return new WindowsCheckbox();
    }
}

// ===== Concrete Factory: macOS =====

class MacUIFactory implements UIFactory {
    @Override
    public Button createButton() {
        return new MacButton();
    }

    @Override
    public Checkbox createCheckbox() {
        return new MacCheckbox();
    }
}

// ===== Client: depends only on interfaces =====

class SettingsScreen {
    private final Button saveButton;
    private final Checkbox notificationCheckbox;

    SettingsScreen(UIFactory factory) {
        // Both products come from the same factory.
        saveButton = factory.createButton();
        notificationCheckbox = factory.createCheckbox();
    }

    void show() {
        saveButton.setLabel("Lưu thay đổi");
        notificationCheckbox.setLabel("Nhận thông báo");
        notificationCheckbox.setChecked(true);

        saveButton.render();
        notificationCheckbox.render();

        System.out.println(
            "Trạng thái nhận thông báo: "
                + notificationCheckbox.isChecked()
        );

        // Simulate user action in the console.
        saveButton.click();
    }
}

// ===== Composition root: runs both families sequentially =====

public class AbstractFactoryMainDemo {
    private static void runFamily(
            String familyName,
            UIFactory factory) {

        System.out.println("=== " + familyName + " ===");

        // Same client class, only the supplied factory differs.
        SettingsScreen screen = new SettingsScreen(factory);
        screen.show();
    }

    public static void main(String[] args) {
        // Run 1: choose the entire Windows family.
        UIFactory windowsFactory = new WindowsUIFactory();
        runFamily("Windows", windowsFactory);

        System.out.println();

        // Run 2: choose the entire macOS family.
        UIFactory macFactory = new MacUIFactory();
        runFamily("macOS", macFactory);
    }
}
~~~

### 4.1. Compiling and running

Open a terminal in the folder where the file is saved and run:

~~~bash
javac -encoding UTF-8 AbstractFactoryMainDemo.java
java AbstractFactoryMainDemo
~~~

The example uses only basic Java syntax and runs on **JDK 8 or later**. No Swing, JavaFX, Maven, Gradle, or OS SDK dependencies are needed.

Expected output in **a single run**:

~~~text
=== Windows ===
[Windows] Button: Lưu thay đổi
[Windows] Checkbox: [x] Nhận thông báo
Trạng thái nhận thông báo: true
[Windows] Click: Lưu thay đổi

=== macOS ===
(macOS) Button: Lưu thay đổi
(macOS) Checkbox: ON - Nhận thông báo
Trạng thái nhận thông báo: true
(macOS) Click: Lưu thay đổi
~~~

The program runs **Windows first, macOS second**, strictly in the order of statements in `main()`. These are two constructions of **two distinct `SettingsScreen` instances**; it is not a single screen morphing its platform while already displayed.

### 4.2. Reading the output to identify product families

In the Windows section, both the button and checkbox carry the `[Windows]` prefix. In the macOS section, both carry `(macOS)`. Rendering differences are determined by the **Concrete Products**.

At the same time, both sections share the same content and behavior:

- The button carries the label **Lưu thay đổi**.
- The checkbox carries the label **Nhận thông báo**.
- The checkbox state after calling `setChecked(true)` is `true` in both.
- The button can be activated via `click()`.

This demonstrates **polymorphism**: the client invokes the exact same interface methods, and execution depends on the actual runtime instances created by the factory.

## 5. Line-by-line analysis of main

The most important snippet in the lesson:

~~~java
public static void main(String[] args) {
    UIFactory windowsFactory = new WindowsUIFactory();
    runFamily("Windows", windowsFactory);

    System.out.println();

    UIFactory macFactory = new MacUIFactory();
    runFamily("macOS", macFactory);
}
~~~

### 5.1. Creating the Windows factory

~~~java
UIFactory windowsFactory = new WindowsUIFactory();
~~~

The variable's **declared type** is `UIFactory`, while its **actual runtime instance type** is `WindowsUIFactory`. Once this variable exists, code using `windowsFactory` only needs to know `createButton()` and `createCheckbox()`.

Seeing `new WindowsUIFactory()` inside `main()` is intentional: the composition root is the boundary allowed to know implementation classes in order to **assemble the system**. Abstract Factory does not require eliminating every `new` operator everywhere.

### 5.2. Supplying the factory to the client

~~~java
runFamily("Windows", windowsFactory);
~~~

`runFamily()` accepts `UIFactory`. It simply instantiates `SettingsScreen(factory)` and calls `show()`. This helper method does not need to know whether the passed factory is Windows or macOS.

The code in `SettingsScreen`:

~~~java
SettingsScreen(UIFactory factory) {
    saveButton = factory.createButton();
    notificationCheckbox = factory.createCheckbox();
}
~~~

defines **how the factory is used through its contract**. Given `WindowsUIFactory`, Java executes the Windows factory's creation methods and returns `WindowsButton` and `WindowsCheckbox`.

### 5.3. Creating the macOS factory and reusing the same client

~~~java
UIFactory macFactory = new MacUIFactory();
runFamily("macOS", macFactory);
~~~

From here, `SettingsScreen` does not change at all. The two calls `factory.createButton()` and `factory.createCheckbox()` are now handled by `MacUIFactory`.

To change execution order, just swap the `runFamily()` calls in `main()`. No concrete product needs modification.

### 5.4. Meaning of constructing SettingsScreen twice

Both variants are run sequentially to **demonstrate** the design. Calling:

~~~java
new SettingsScreen(windowsFactory);
new SettingsScreen(macFactory);
~~~

creates a new screen along with its matching products each time. Because `label` and `checked` live on each instance, setting state on the Windows screen **does not cause the macOS checkbox to inherit state from the previous screen**. In the example, both display `true` because `show()` explicitly sets `setChecked(true)` for each screen.

This also highlights the difference between **swapping families via a factory when creating objects** and **mutating existing objects in place**. Abstract Factory does not automatically transform an existing `WindowsCheckbox` into a `MacCheckbox`.

## 6. Distinguishing the composition root from concrete factories

Both involve object creation, so they are easily conflated into one responsibility.

| Question | Responsible component |
| --- | --- |
| Should the program run the Windows or macOS family? | `main()` / composition root |
| Which concrete Button class should `WindowsUIFactory` create? | `WindowsUIFactory.createButton()` |
| How is the checkbox toggled on/off? | `SettingsScreen` sets the state; `Checkbox` stores and returns it |
| In what style is the button printed? | `WindowsButton` or `MacButton` |
| When is a new screen created? | Assembly code or lifecycle management layer |
| How does a screen use Button and Checkbox? | `SettingsScreen` through interfaces |

Factory selection can be extracted out of `main()` if configuration logic grows complex:

~~~java
static UIFactory selectFactory(String platform) {
    if ("windows".equalsIgnoreCase(platform)) {
        return new WindowsUIFactory();
    }
    if ("macos".equalsIgnoreCase(platform)) {
        return new MacUIFactory();
    }
    throw new IllegalArgumentException(
        "Unsupported platform: " + platform
    );
}
~~~

This is an **extra discussion snippet**, suitable for a main class in an extended version. The standalone program in section 4 does not need a selector because it **intentionally runs both families in a fixed sequence**.

If a real deployment only picks one family from configuration, resolve the configuration and instantiate the factory **once at the assembly boundary**, then pass that factory to relevant clients. Do not let each screen read configuration and construct factories itself.

## 7. Why use one factory for both Button and Checkbox?

Suppose the client created each product individually:

~~~java
// Violates coordination rules if a consistent Windows UI is desired.
Button button = new WindowsButton();
Checkbox checkbox = new MacCheckbox();
~~~

This code **can compile**, since both implement their respective interfaces. Yet it yields a cross-family pair of products.

With Abstract Factory:

~~~java
UIFactory factory = new WindowsUIFactory();

Button button = factory.createButton();
Checkbox checkbox = factory.createCheckbox();
~~~

both products are created by **the same concrete factory**. This design expresses the rule: a Windows-family screen uses both a Windows Button and a Windows Checkbox.

Understand the limitation: **interfaces do not automatically enforce family consistency**. An implementer could still write a bug:

~~~java
class WrongWindowsFactory implements UIFactory {
    @Override
    public Button createButton() {
        return new WindowsButton();
    }

    @Override
    public Checkbox createCheckbox() {
        return new MacCheckbox(); // Wrong family but valid Checkbox type.
    }
}
~~~

Therefore, beyond structuring code properly, real projects should test that each concrete factory returns matching products. For GUIs, verify rendering behavior, themes, or widget compatibility; for other product families such as encoders/decoders, test **actual interoperability**.

## 8. Checks to perform when wiring the program in main

Do not see a few printed lines and conclude the entire design is sound. Verify the following conditions:

| Check item | Expected result |
| --- | --- |
| `main()` creates `WindowsUIFactory` then `MacUIFactory` | Both families run in order |
| `SettingsScreen` accepts only `UIFactory` | Client does not depend on concrete factory names |
| `WindowsUIFactory.createButton()` | Creates `WindowsButton` |
| `WindowsUIFactory.createCheckbox()` | Creates `WindowsCheckbox` |
| `MacUIFactory.createButton()` | Creates `MacButton` |
| `MacUIFactory.createCheckbox()` | Creates `MacCheckbox` |
| `setChecked(true)` then `isChecked()` | Both families return `true` |
| Windows output | Button and Checkbox share Windows styling |
| macOS output | Button and Checkbox share macOS styling |
| Client's `show()` | Requires no platform/theme conditionals |

### 8.1. Verifying that the client truly knows no concrete classes

Inspect `SettingsScreen` in the example:

~~~java
class SettingsScreen {
    private final Button saveButton;
    private final Checkbox notificationCheckbox;

    SettingsScreen(UIFactory factory) {
        saveButton = factory.createButton();
        notificationCheckbox = factory.createCheckbox();
    }
    // ...
}
~~~

The client references only three abstract names: `UIFactory`, `Button`, and `Checkbox`. There is no `Windows...` or `Mac...` anywhere in this class. This is **evidence of the dependency boundary**, not just different runtime output.

### 8.2. Testing with a fake factory

Because the client receives its factory via constructor, tests can inject a fake factory:

~~~java
// Separate snippet illustrating a testing approach;
// not merged into the demo file in section 4.
class CountingFactory implements UIFactory {
    int buttonCreates;
    int checkboxCreates;

    @Override
    public Button createButton() {
        buttonCreates++;
        return new FakeButton();
    }

    @Override
    public Checkbox createCheckbox() {
        checkboxCreates++;
        return new FakeCheckbox();
    }
}
~~~

`FakeButton` and `FakeCheckbox` are test doubles to be defined in the test suite, implementing the same interfaces without rendering real UI. After constructing `SettingsScreen(fake)`, you can assert the factory was called once per product type.

This lesson focuses on **wiring and running the two real families in the console demo**; testing with fakes is an extension enabled by programming the client against interfaces.

## 9. Common mistakes when finishing main

### 9.1. Choosing one family in main while the client instantiates another

~~~java
// main chose Windows...
UIFactory factory = new WindowsUIFactory();

// ...but the client still instantiates macOS classes inside.
~~~

This signals an **incomplete separation of responsibilities**. Once a factory is passed in, clients must obtain related products from that received factory.

### 9.2. Instantiating a different factory for each product

~~~java
Button button =
        new WindowsUIFactory().createButton();

Checkbox checkbox =
        new MacUIFactory().createCheckbox();
~~~

If the goal is family coordination, this produces a mismatched pair. In `SettingsScreen`, pass one factory and invoke both methods on that factory.

### 9.3. Writing platform-selection logic inside SettingsScreen

~~~java
class SettingsScreen {
    SettingsScreen(String platform) {
        // if ("windows") ...
        // if ("macos") ...
    }
}
~~~

When the client selects implementations itself, adding a new family forces edits to the client. Move selection to the composition root and pass `UIFactory` instead of a platform string.

### 9.4. Confusing "running sequentially" with "switching theme on an existing instance"

In the example, each `runFamily()` call creates **a new `SettingsScreen`**. If an application requires an already-open screen to switch themes live, you must design a mechanism to recreate or update components, preserve state, and handle GUI resources.

Reassigning a factory variable elsewhere **does not automatically alter** previously created products.

### 9.5. Coupling output behavior to a String family label

`runFamily("Windows", windowsFactory)` takes a label solely to **print an illustrative header**. The family name string is never used inside `SettingsScreen` to select products. If display labels serve more critical purposes, avoid passing a separate label and factory that could drift out of sync—for example, bundle configuration into a validated type.

In this demo, the label is hardcoded in `main()` purely to help readers tell the two runs apart.

### 9.6. Falling back silently on any invalid configuration to a default family

Production applications do not run both families like this demo. If switching to reading configuration, avoid:

~~~java
// Can silently pick macOS when "windows" is misspelled.
return "windows".equals(platform)
        ? new WindowsUIFactory()
        : new MacUIFactory();
~~~

If configuration is provided but invalid, report an error or apply an **intentional** fallback per business policy rather than treating every unrecognized string as macOS.

### 9.7. Sharing static state across all products

Concrete product classes in the example store `label` and `checked` in **instance fields**. Replacing them with `static` fields would leak state across independent screens or runs, producing confusing behavior.

Product lifetimes should be chosen deliberately: some products must be created fresh each time, while others can be safely shared. Abstract Factory does not mandate a single lifecycle.

## 10. Extending the example after running both families

### 10.1. Adding a new product family

Suppose the application needs to add Linux. You can declare:

~~~java
class LinuxButton implements Button {
    // Implement setLabel(), render(), click().
}

class LinuxCheckbox implements Checkbox {
    // Implement setLabel(), setChecked(), isChecked(), render().
}

class LinuxUIFactory implements UIFactory {
    @Override
    public Button createButton() {
        return new LinuxButton();
    }

    @Override
    public Checkbox createCheckbox() {
        return new LinuxCheckbox();
    }
}
~~~

This is an **outline**, not complete classes ready to paste into the program. Once fully implemented, `main()` only needs:

~~~java
UIFactory linuxFactory = new LinuxUIFactory();
runFamily("Linux", linuxFactory);
~~~

`SettingsScreen` remains completely untouched if contracts stay the same. This is a major advantage of Abstract Factory: **adding a new family mainly requires adding concrete products and a concrete factory without modifying the client**.

### 10.2. Adding a new product type

If `Dialog` needs to be added, you must:

1. Declare the `Dialog` product interface.
2. Add `Dialog createDialog()` to `UIFactory`.
3. Implement `createDialog()` in **WindowsUIFactory**, **MacUIFactory**, and any other concrete factories.
4. Add concrete products such as `WindowsDialog` and `MacDialog`.
5. Update only the clients that actually need to use Dialog.

Adding a **new product type** takes more work because every concrete factory must adhere to the expanded factory contract. This is Abstract Factory's natural trade-off compared to adding a new family.

### 10.3. Selecting a single family for production

In a production application, `main()` can read an argument and pick just one factory instead of running both sequentially:

~~~java
// Illustrates a different main variant, not a drop-in replacement
// for the program running two families.
static UIFactory selectFactory(String platform) {
    if ("windows".equalsIgnoreCase(platform)) {
        return new WindowsUIFactory();
    }
    if ("macos".equalsIgnoreCase(platform)) {
        return new MacUIFactory();
    }
    throw new IllegalArgumentException("Unsupported platform");
}
~~~

Then use one `SettingsScreen(factory)`. However, that is a **different application goal**: this lesson's test program **intentionally invokes both factories back-to-back** to prove the client is independent of variants.

## 11. Self-check questions

**Question 1.** Why is `main()` allowed to call `new WindowsUIFactory()`, while `SettingsScreen` should not call `new WindowsButton()`?

**Answer:** `main()` is where concrete dependencies are wired and selected. `SettingsScreen` should only consume products through shared contracts; creating `WindowsButton` directly couples the client to one variant.

**Question 2.** When `runFamily("macOS", new MacUIFactory())` runs, does `SettingsScreen` need any edits to display macOS?

**Answer:** No. `SettingsScreen` receives `UIFactory`, calls the same two creation methods, and uses the `Button`/`Checkbox` interfaces. The concrete factory decides which classes are instantiated.

**Question 3.** Why do both runs print `Trạng thái nhận thông báo: true` while displaying different checkbox styles?

**Answer:** The screen invokes the same `setChecked(true)` on each checkbox. Both concrete products obey the same state contract, while `render()` renders according to each family.

**Question 4.** When replacing `windowsFactory` with `macFactory`, does a previously created `SettingsScreen` object change automatically?

**Answer:** To see the new products, you must create a new screen or new widgets from the newly selected factory. Swapping the factory does not turn an existing Windows instance into macOS.

**Question 5.** What happens if `WindowsUIFactory.createCheckbox()` returns `new MacCheckbox()`?

**Answer:** The program may still compile because `MacCheckbox` is a `Checkbox`, yet it breaks the same-family invariant. Fix the factory and test product behavior or types for compatibility.

**Question 6.** Adding a Linux family vs. adding a Dialog type—which direction is usually easier?

**Answer:** Adding a **family** is usually easier because the interfaces stay unchanged. Adding a **product type** requires updating the factory interface and every existing concrete factory.

**Question 7.** Does running Windows and then macOS in one `main()` mean the macOS products inherit state from the Windows instances?

**Answer:** No. Two separate `SettingsScreen` instances use fresh products created by two different factories. The checkbox state matches only because the client sets `true` during each run.

## 12. Summary

When completing an **Abstract Factory** program in Java, `main()` plays a vital role: **selecting and supplying concrete factories to the client**. Running **WindowsUIFactory** followed by **MacUIFactory** with the same `SettingsScreen` demonstrates this clearly: each family supplies matching Button and Checkbox variants, while client code works solely with `UIFactory`, `Button`, and `Checkbox`.

The key principle to remember is: **the composition root decides the family, the concrete factory decides the product classes within that family, and the client decides how to use the products**. This separation lets an application swap entire sets of related objects with minimal changes to usage logic, establishing a clean foundation for variant configuration, testing, and future product-family expansion.
