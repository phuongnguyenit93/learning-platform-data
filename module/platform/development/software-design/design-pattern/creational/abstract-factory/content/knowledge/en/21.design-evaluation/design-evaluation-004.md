# Proving Variant Switching via Configuration and Testing Without Modifying Business Logic

> **Chapter:** Design Evaluation  
> **Module:** `SOFTWARE_DESIGN_DESIGN_PATTERN_CREATIONAL_ABSTRACT_FACTORY` — Learning about Abstract Factory in Design Patterns.  
> **Objective:** Prove through a runnable example and test checks that an application can swap **product families** via configuration, while business code continues operating under the same rules and needs no edits when switching variants.

## 1. What Evidence Does Design Evaluation Require?

A commonly cited benefit of the **Abstract Factory** design pattern is that when an application needs different families of objects, calling code can work against shared interfaces instead of depending on concrete classes. However, merely looking at a class diagram and saying "easy to extend" is not enough to evaluate a solution.

We need to prove three observable and testable facts:

1. **Change configuration → switch to the right object family:** Windows configuration must create `WindowsButton` and `WindowsCheckbox`; macOS configuration must create `MacButton` and `MacCheckbox`.
2. **Change configuration → expected behavioral difference:** the UI is created and rendered according to the selected variant.
3. **Change configuration → business rules remain unchanged:** identical input data must yield identical business results, regardless of whether the UI uses Windows or macOS.

In addition, to claim **business logic does not need modification**, we must inspect dependency separation: reading configuration and selecting the concrete factory must live in the **application wiring point** (*composition root*); business classes do not know platform names and do not call `new` on concrete products themselves.

This is a design evaluation criterion, not a claim that every variant change is always free. A new variant still requires matching concrete products and a concrete factory; the goal is to **keep those changes out of stable business logic**.

## 2. Scenario: Windows and macOS Checkout Screen

A sales application has a checkout screen consisting of:

- A **Thanh toán** (Pay) button (`Button`).
- An **Xuất hóa đơn** (Issue invoice) checkbox (`Checkbox`).
- A rule calculating the payable total (`CheckoutService`).

UI requirements:

| `ui.platform` Config | Button Created | Checkbox Created |
| --- | --- | --- |
| `WINDOWS` | `WindowsButton` | `WindowsCheckbox` |
| `MACOS` | `MacButton` | `MacCheckbox` |

Business requirements of the example:

- `unitPrice` is a non-negative unit price.
- `quantity` is a positive integer quantity.
- When purchasing **3 or more items**, apply a **10%** discount on the subtotal before discount (rounding the discount amount down to whole currency units).
- This rule **does not depend** on the UI platform.

With unit price **100,000** and quantity **3**, the result must be:

~~~text
Tạm tính = 100.000 × 3 = 300.000
Giảm giá = 300.000 × 10% = 30.000
Thành tiền = 270.000
~~~

Both Windows and macOS runs must return `270000`. Only how Button and Checkbox are presented may vary with configuration.

> The widgets in the example below are simulated classes returning strings. They illustrate the Abstract Factory structure, **not real native widgets**, and they do not execute real payment transactions.

## 3. Separating Three Responsibility Zones So Config Changes Do Not Leak into Business Logic

~~~mermaid
flowchart TD
    C["Startup configuration: ui.platform"] --> R["Composition root: parse + select factory"]
    R --> W["WindowsFactory"]
    R --> M["MacFactory"]
    W --> A["GUIFactory interface"]
    M --> A
    A --> S["CheckoutScreen receives GUIFactory"]
    S --> B["Button"]
    S --> X["Checkbox"]
    S --> D["CheckoutService: computes subtotal and discount"]
    D --> O["Business result"]
~~~

The diagram expresses the required roles:

| Code Zone | What It Knows | What It Should Not Have to Know |
| --- | --- | --- |
| **Composition root** | `ui.platform` value, how to select `WindowsFactory` or `MacFactory` | Pricing calculation rules |
| **GUIFactory and ConcreteFactory** | How to create Button/Checkbox of each family | Discounts, unit price, quantity |
| **CheckoutScreen** | How to invoke factory and service via contracts | Rules for choosing a factory from a config string |
| **CheckoutService** | How to compute subtotal and discount | `Platform`, `WindowsButton`, `MacCheckbox`, and concrete factory names |

In the Abstract Factory pattern, the screen needs a **consistent product set**. It receives one `GUIFactory`, then calls `createButton()` and `createCheckbox()` on **that same factory**.

The design rule is described as follows:

~~~text
factory = resolveFactory(readConfiguration())

button   = factory.createButton()
checkbox = factory.createCheckbox()

family(button) == family(checkbox) == selectedPlatform
businessResult(input, WINDOWS) == businessResult(input, MACOS)
~~~

The `family(...)` notation expresses the same-family requirement and is not required to be a Java method present in product interfaces.

The final condition on business results **holds only when differences between variants are not required to alter business rules**. In this problem, Windows and macOS are display widget families, so the discount rule must stay consistent.

## 4. Using JVM Configuration to Select the Variant

Instead of writing factory-creation conditionals inside the screen, the application reads the **`ui.platform`** configuration parameter at startup.

Example of two commands running the application with two different configurations:

~~~bash
java -Dui.platform=WINDOWS VariantConfigEvaluationDemo
java -Dui.platform=MACOS VariantConfigEvaluationDemo
~~~

`-Dui.platform=...` is a **JVM system property**. This is a form of configuration external to the source code: the exact same compiled Java build can receive different values on each launch.

Advantages of this approach in the lesson:

- No need to edit or recompile `CheckoutService` to switch from Windows to macOS.
- No separate config file required for a small example.
- Verifiable simply by re-running the program with a different value.
- Easy to test invalid configurations, such as `-Dui.platform=LINUX` when Linux support does not exist yet.

Real applications can also read from `.properties` files, environment variables, or a configuration manager. Regardless of source, **convert the config value into a valid enum or identifier at the application boundary**, then select the factory once for the scope in which it is used.

### Avoiding Wrong Fallbacks on Unknown Variants

Do not write:

~~~java
GUIFactory factory = "WINDOWS".equals(rawPlatform)
        ? new WindowsFactory()
        : new MacFactory();
~~~

This snippet silently turns every value other than `"WINDOWS"`, including `"LINUX"` or typos, into macOS.

The solution should distinguish:

- **Configuration not provided**: may use a documented default, such as Windows.
- **Configuration provided but invalid or unsupported**: report a clear error, avoiding creating an unexpected UI.

## 5. Complete Java Example: Switching Configuration, Keeping Business Code Untouched

Save the entire code below as `VariantConfigEvaluationDemo.java`. The example uses standard Java and requires no external libraries. It also includes a `--test` mode to self-verify the required evidence.

~~~java
import java.util.Locale;
import java.util.Objects;

public class VariantConfigEvaluationDemo {

    // 1. Variants supported by the application.
    enum Platform {
        WINDOWS, MACOS
    }

    // 2. AbstractProduct: shared UI contract.
    interface Button {
        String render();
    }

    interface Checkbox {
        String render();
    }

    // 3. ConcreteProducts belonging to the Windows family.
    static final class WindowsButton implements Button {
        private final String label;

        WindowsButton(String label) {
            this.label = Objects.requireNonNull(label);
        }

        @Override
        public String render() {
            return "Windows Button: " + label;
        }
    }

    static final class WindowsCheckbox implements Checkbox {
        private final String label;

        WindowsCheckbox(String label) {
            this.label = Objects.requireNonNull(label);
        }

        @Override
        public String render() {
            return "Windows Checkbox: " + label;
        }
    }

    // 4. ConcreteProducts belonging to the macOS family.
    static final class MacButton implements Button {
        private final String label;

        MacButton(String label) {
            this.label = Objects.requireNonNull(label);
        }

        @Override
        public String render() {
            return "macOS Button: " + label;
        }
    }

    static final class MacCheckbox implements Checkbox {
        private final String label;

        MacCheckbox(String label) {
            this.label = Objects.requireNonNull(label);
        }

        @Override
        public String render() {
            return "macOS Checkbox: " + label;
        }
    }

    // 5. AbstractFactory: creates a complete widget family.
    interface GUIFactory {
        Button createButton(String label);
        Checkbox createCheckbox(String label);
    }

    // 6. ConcreteFactory: right products of each family.
    static final class WindowsFactory implements GUIFactory {
        @Override
        public Button createButton(String label) {
            return new WindowsButton(label);
        }

        @Override
        public Checkbox createCheckbox(String label) {
            return new WindowsCheckbox(label);
        }
    }

    static final class MacFactory implements GUIFactory {
        @Override
        public Button createButton(String label) {
            return new MacButton(label);
        }

        @Override
        public Checkbox createCheckbox(String label) {
            return new MacCheckbox(label);
        }
    }

    // 7. Business logic: completely independent of the UI platform.
    static final class CheckoutService {
        int calculateTotal(int unitPrice, int quantity) {
            if (unitPrice < 0 || quantity <= 0) {
                throw new IllegalArgumentException(
                        "Price must be nonnegative; quantity must be positive");
            }

            long subtotal = (long) unitPrice * quantity;
            long discount = quantity >= 3 ? subtotal / 10 : 0;

            // Non-negative due to input check; detects int overflow explicitly.
            return Math.toIntExact(subtotal - discount);
        }
    }

    // 8. Client: knows interfaces, does not choose the platform.
    static final class CheckoutScreen {
        private final Button payButton;
        private final Checkbox invoiceCheckbox;
        private final CheckoutService service;

        CheckoutScreen(GUIFactory factory, CheckoutService service) {
            Objects.requireNonNull(factory);
            this.service = Objects.requireNonNull(service);

            // Both products come from the same factory.
            this.payButton = factory.createButton("Thanh toán");
            this.invoiceCheckbox = factory.createCheckbox("Xuất hóa đơn");
        }

        String render() {
            return payButton.render() + "\n" + invoiceCheckbox.render();
        }

        int checkout(int unitPrice, int quantity) {
            return service.calculateTotal(unitPrice, quantity);
        }
    }

    // 9. Composition root: only here is config read and the variant selected.
    static Platform parsePlatform(String raw) {
        Objects.requireNonNull(raw, "ui.platform");

        try {
            return Platform.valueOf(
                    raw.trim().toUpperCase(Locale.ROOT));
        } catch (IllegalArgumentException e) {
            throw new IllegalArgumentException(
                    "Unsupported ui.platform: " + raw, e);
        }
    }

    static GUIFactory resolveFactory(Platform platform) {
        Objects.requireNonNull(platform, "platform");

        switch (platform) {
            case WINDOWS:
                return new WindowsFactory();
            case MACOS:
                return new MacFactory();
            default:
                throw new IllegalArgumentException(
                        "No factory for platform: " + platform);
        }
    }

    // 10. Checks without needing JUnit or external libraries.
    private static int passed;

    static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
        passed++;
    }

    static void selfTest() {
        GUIFactory windowsFactory = resolveFactory(Platform.WINDOWS);
        GUIFactory macFactory = resolveFactory(Platform.MACOS);

        // Evidence A: factory creates the right product family.
        check(windowsFactory.createButton("test")
                instanceof WindowsButton, "Wrong Windows Button");
        check(windowsFactory.createCheckbox("test")
                instanceof WindowsCheckbox, "Wrong Windows Checkbox");
        check(macFactory.createButton("test")
                instanceof MacButton, "Wrong macOS Button");
        check(macFactory.createCheckbox("test")
                instanceof MacCheckbox, "Wrong macOS Checkbox");

        CheckoutService sameBusinessService = new CheckoutService();

        CheckoutScreen windows = new CheckoutScreen(
                windowsFactory, sameBusinessService);
        CheckoutScreen mac = new CheckoutScreen(
                macFactory, sameBusinessService);

        // Evidence B: UI output differs by variant.
        check(windows.render().contains("Windows Button:"),
                "Windows UI is missing its Button");
        check(windows.render().contains("Windows Checkbox:"),
                "Windows UI is missing its Checkbox");
        check(mac.render().contains("macOS Button:"),
                "macOS UI is missing its Button");
        check(mac.render().contains("macOS Checkbox:"),
                "macOS UI is missing its Checkbox");
        check(!windows.render().equals(mac.render()),
                "UI should be different between the families");

        // Evidence C: same data, same business rule.
        int windowsTotal = windows.checkout(100_000, 3);
        int macTotal = mac.checkout(100_000, 3);

        check(windowsTotal == 270_000,
                "Wrong Windows checkout total");
        check(macTotal == 270_000,
                "Wrong macOS checkout total");
        check(windowsTotal == macTotal,
                "Business behavior changed with UI platform");

        // Case below the discount threshold.
        check(windows.checkout(100_000, 2) == 200_000,
                "Wrong Windows non-discount total");
        check(mac.checkout(100_000, 2) == 200_000,
                "Wrong macOS non-discount total");

        // Evidence D: configuration is parsed correctly.
        check(parsePlatform(" windows ") == Platform.WINDOWS,
                "Cannot parse Windows platform");
        check(parsePlatform("macos") == Platform.MACOS,
                "Cannot parse macOS platform");

        boolean rejectedUnknown = false;
        try {
            parsePlatform("LINUX");
        } catch (IllegalArgumentException expected) {
            rejectedUnknown = true;
        }
        check(rejectedUnknown, "Unknown platform was accepted");

        boolean rejectedInvalidOrder = false;
        try {
            windows.checkout(100_000, 0);
        } catch (IllegalArgumentException expected) {
            rejectedInvalidOrder = true;
        }
        check(rejectedInvalidOrder,
                "Invalid order was not rejected");

        System.out.println("PASS: " + passed + " checks");
    }

    public static void main(String[] args) {
        if (args.length == 1 && "--test".equals(args[0])) {
            selfTest();
            return;
        }

        // Default value applies only when the property is not provided.
        String raw = System.getProperty("ui.platform", "WINDOWS");
        Platform platform = parsePlatform(raw);

        GUIFactory factory = resolveFactory(platform);
        CheckoutScreen screen = new CheckoutScreen(
                factory, new CheckoutService());

        System.out.println("selected=" + platform);
        System.out.println(screen.render());
        System.out.println("total=" + screen.checkout(100_000, 3));
    }
}
~~~

### Points to Observe in the Source Code

**`CheckoutService` contains not a single reference to `Platform`, `GUIFactory`, `WindowsButton`, or `MacButton`.** Its inputs are `unitPrice` and `quantity`; its output is the total computed under a fixed rule.

**`CheckoutScreen` has no `switch(platform)` and does not call `new WindowsButton(...)`.** It creates products through the `GUIFactory` passed into its constructor.

**Only `parsePlatform(...)`, `resolveFactory(...)`, and `main(...)` know how configuration is converted into a concrete factory.** Product classes are still created in the right family under the factory's responsibility.

This allows switching variants via configuration without touching business classes. The checks right inside the file are **illustrative verification code**, invoked separately with `--test`; normal application execution does not need to check concrete types with `instanceof`.

## 6. Performing the Proof in Three Runs

Save the file in UTF-8 and compile once with the JDK:

~~~bash
javac -encoding UTF-8 VariantConfigEvaluationDemo.java
~~~

### Run 1 — Windows Configuration

~~~bash
java -Dui.platform=WINDOWS VariantConfigEvaluationDemo
~~~

Expected output:

~~~text
selected=WINDOWS
Windows Button: Thanh toán
Windows Checkbox: Xuất hóa đơn
total=270000
~~~

### Run 2 — macOS Configuration

~~~bash
java -Dui.platform=MACOS VariantConfigEvaluationDemo
~~~

Expected output:

~~~text
selected=MACOS
macOS Button: Thanh toán
macOS Checkbox: Xuất hóa đơn
total=270000
~~~

Both commands run **the exact same `.class` files** compiled from the same source code; only the JVM property value differs.

| Verified Value | Windows Run | macOS Run | Observation |
| --- | --- | --- | --- |
| Selected config | `WINDOWS` | `MACOS` | Different |
| Button render string | Windows | macOS | Changes with variant |
| Checkbox render string | Windows | macOS | Changes with variant |
| `unitPrice` | `100000` | `100000` | Unchanged |
| `quantity` | `3` | `3` | Unchanged |
| `total` | `270000` | `270000` | **Platform-invariant** |
| `CheckoutService` code | One implementation | Same implementation | **No modification needed** |

Here "without modifying business logic" is proven from two angles: **the same compiled artifact** runs under two configurations, and **the same business rule** returns the same result.

Comparing just one pair of outputs does not prove every case; therefore, the tests in the next section are also needed.

### Run 3 — Running the Tests

~~~bash
java VariantConfigEvaluationDemo --test
~~~

Expected output:

~~~text
PASS: 18 checks
~~~

The checks use `AssertionError` to halt when a condition fails; if no exception occurs and the PASS message prints, the conditions in `selfTest()` have passed. This is a self-contained test suite for demonstration; in real projects, move them into automated tests using your testing framework.

> If you test with `-Dui.platform=LINUX`, `parsePlatform(...)` will reject it because the application has not declared a Linux variant. Running with an invalid config must not silently switch to macOS.

## 7. Test Matrix: Separating the Right Types of Evidence

A good test suite must examine more than "runs without crashing." It can be split by independent goals:

| Goal | How to Verify | Defects Caught |
| --- | --- | --- |
| **Config resolution** | `" windows "` → `WINDOWS`, `"macos"` → `MACOS` | Normalization/name-conversion bugs |
| **Rejecting unknown config** | `"LINUX"` when unsupported → exception | Silent fallback to the wrong family |
| **Within-family consistency** | `WindowsFactory` returns WindowsButton and WindowsCheckbox | Factory mixing families |
| **Variants genuinely differ** | Render outputs of the two screens differ | Factory creating wrong variant or accidentally sharing one implementation |
| **Business invariance** | `calculateTotal(100000, 3)` → `270000` for both screens | Logic coupled to platform |
| **Non-discount branch** | `calculateTotal(100000, 2)` → `200000` for both | Wrong business conditional branch |
| **Invalid data** | `quantity=0` must be rejected | Missing business validation |
| **Dependency boundary** | Code review: `CheckoutService` does not import/receive `Platform` or concrete GUI | Unwanted coupling |

These goals answer different questions:

- Testing the factory for the right family states that **object creation** is consistent.
- Testing rendering states that **variant switching takes effect**.
- Testing totals states that **business results do not change** for the same data.
- Reviewing dependencies helps prove that **business logic needs no edits** because architectural boundaries are sound.

Seeing one test pass with the right result does not by itself prove the entire architecture is platform-independent. Conversely, seeing clean interfaces does not guarantee a concrete factory cannot accidentally return the wrong product. **Behavioral testing must be combined with dependency inspection.**

### How to Upgrade This to Automated Project Tests

If the project uses JUnit, you can write parameterized tests over `WINDOWS` and `MACOS` and assert equal business results on the same dataset. For family creation tests, place tests in a package with access to concrete products to verify wiring. For structural tests, use dependency-analysis rules or review conventions to ensure business packages do not depend on concrete GUI packages.

This lesson uses `selfTest()` without external libraries so learners can reproduce the results themselves before integrating into test infrastructure.

## 8. Checking Source Code Changes When Switching Variants

With an application designed like the example, switching from Windows to macOS **in a new launch** is merely changing a parameter:

~~~text
Before: java -Dui.platform=WINDOWS VariantConfigEvaluationDemo
After:  java -Dui.platform=MACOS VariantConfigEvaluationDemo
~~~

There are no changes in any of these classes:

~~~text
CheckoutService
CheckoutScreen
Button
Checkbox
GUIFactory
WindowsFactory
MacFactory
~~~

When evaluating a real codebase, this can be verified by inspecting changes in version control. For example, if configuration is stored in a file and two deployments differ only in `ui.platform`, comparing commits or release configs should show **zero diff in business code**.

However, two cases must be kept distinct:

**Switching between two already-supported variants.** Usually only requires changing configuration and reinitializing components from the chosen factory. This is the case being proven.

**Adding a completely new variant.** Still requires writing matching concrete products, a concrete factory, and registering it at the composition root. The benefit is that `CheckoutService` and `CheckoutScreen` **do not need to add platform-selection branches**. In the current example, `Platform` and `resolveFactory` will need to be extended if Linux is added.

A regression test should verify business rules for **every supported variant**, especially after adding a new factory.

## 9. Evaluating the Architectural Impact of How the Factory Is Selected

### Unsuitable Approach: Business Logic Reads Configuration Directly

~~~java
// Anti-pattern illustration: mixing variant decision into business logic.
final class CheckoutServiceWithPlatform {
    int calculateTotal(int unitPrice, int quantity) {
        String platform = System.getProperty("ui.platform");

        if ("WINDOWS".equals(platform)) {
            // A Windows-specific branch...
        } else {
            // A macOS-specific branch...
        }

        // The total rule now depends on UI configuration.
        return unitPrice * quantity;
    }
}
~~~

This is not a complete implementation of the discount rule in Section 2. The snippet merely illustrates a **design flaw**: the pricing class now directly knows the UI platform. It both alters responsibilities and creates the risk of the two business branches behaving differently.

### Suitable Approach: Wiring at the Boundary

~~~java
Platform chosen = parsePlatform(
        System.getProperty("ui.platform", "WINDOWS"));
GUIFactory factory = resolveFactory(chosen);
CheckoutService service = new CheckoutService();
CheckoutScreen screen = new CheckoutScreen(factory, service);
~~~

Here, platform selection happens in one place. Afterward:

- `CheckoutScreen` uses the factory via a shared interface.
- `CheckoutService` executes business logic using business data.
- `WindowsFactory` and `MacFactory` decide concrete classes of the GUI products.

This dependency direction simplifies testing: a fake factory can be passed when testing the screen, and `CheckoutService` can be tested directly without launching a GUI or simulating an OS.

## 10. Common Misunderstandings When Reading Results

### 10.1. Equal Totals Alone Do Not Prove Absence of Coupling

An implementation might contain `if (platform == WINDOWS)` and `else` while both branches temporarily still return the same value. Thus, matching numerical outputs **only prove behavior on tested data**; proving design boundaries requires inspecting code and dependency directions.

### 10.2. Do Not "Switch Families" Mid-Run Without Recreating the Screen

In the example, the factory is selected when `main()` runs and each `CheckoutScreen` holds the products it created. Changing the JVM property after a screen already exists **does not automatically turn a `WindowsButton` into a `MacButton`**.

If an application requires switching themes at runtime, you must specify how to recreate the screen, replace the entire product group, or use a dedicated dynamic theme mechanism. Do not create a new macOS Button while keeping an old Windows Checkbox.

### 10.3. Right Product Type Does Not Guarantee Right Family

A factory could return `WindowsButton` and `MacCheckbox` and still compile because the methods return `Button` and `Checkbox`. Therefore, testing **same-family** consistency is a necessary part of proving correct variant switching.

### 10.4. Abstract Factory Does Not Automatically Guarantee Business Invariance

If a business product intentionally supports different discount rules by country, membership tier, or contract, identical input data may not yield identical results across those variants. In that case, tests must verify the rules defined for each variant.

In this lesson, the variant is **Windows/macOS for the UI**, so invariant pricing calculation is a reasonable and testable requirement.

### 10.5. Do Not Pass a Platform Enum Throughout the Business Layer

Even though an enum is safer than raw strings, passing `Platform` into every class does not automatically create independence. A design only truly benefits when consuming classes receive **the exact contract they need**, such as `GUIFactory` or created `Button` and `Checkbox` instances, while `CheckoutService` receives order data.

### 10.6. Abstract Factory Is Not Needed for Every UI Change

If Windows and macOS only differ in colors and fonts and can share one widget implementation with stylesheets, theme switching can be simpler. Abstract Factory is useful when you need to create **multiple products belonging to compatible implementation families**, especially when behavior or integration of each product genuinely differs.

## 11. Design Evaluation Exercises

**Exercise 1 — Add Linux.** Extend the enum, write `LinuxButton`, `LinuxCheckbox`, `LinuxFactory`, and add a branch to `resolveFactory`. Predict the result of `checkout(100_000, 3)`, write a new test confirming the Linux UI, and point out which classes **do not need to be modified**.

**Exercise 2 — Test family-mixing error.** Intentionally make `MacFactory.createCheckbox()` return `WindowsCheckbox`. Run `--test` and explain why factory tests need to inspect concrete types even when client code uses only interfaces.

**Exercise 3 — Test business branches.** Add cases: `quantity=1`, `quantity=3`, `quantity=10`, `unitPrice=0`, and `unitPrice=-1`. Verify that both UI variants return the same result or the same business error type.

**Exercise 4 — Invalid configuration.** Try `-Dui.platform=ANDROID`. Explain why the application should reject it rather than silently picking Windows/macOS. If the product allows a fallback, design the policy and add corresponding tests.

**Exercise 5 — Evaluate dependency boundaries.** A teammate adds `String platform = System.getProperty("ui.platform")` inside `CheckoutService` to make it "easy to customize." Identify why that change conflicts with this lesson's objective, and propose the right place to handle configuration.

### Self-Check Questions

1. Which three pieces of evidence show that changing configuration takes effect without changing business results?
2. Why is it necessary to test both right-family creation and product usage outcomes?
3. What is the difference between **switching an existing variant** and **adding a completely new variant**?
4. Why does passing `GUIFactory` through the constructor make dependency evaluation easier?
5. If two runs return the same total, what else must be checked to confirm the design does not couple business logic to the OS?

## 12. Evaluation Conclusion

| Criterion | Evidence in the Example | Conclusion Within Lesson Scope |
| --- | --- | --- |
| Switch family via config | Two `-Dui.platform` commands running on the same compiled build | Met |
| Factory supplies right-family products | Checks on `WindowsButton/WindowsCheckbox` and `MacButton/MacCheckbox` | Met when tests PASS |
| Variant affects UI | Windows and macOS render outputs differ | Met |
| Business consistency | Same input returns `270000`; non-discount branch also tested | Met for tested data |
| Business logic independent of UI | `CheckoutService` uses only unit price and quantity | Met per presented code structure |
| Invalid config detected | Variants outside enum are rejected | Met when tests PASS |

**Core takeaway:** A good Abstract Factory design for this problem lets configuration decide the **product family at the composition root**, lets the client operate via **product interfaces**, and keeps business rules inside an independent business class. Conclusions must be verified by **running two configurations, testing right-family creation, testing business outputs, and reviewing dependency directions**, not merely by checking for the presence of an `AbstractFactory` class name.
