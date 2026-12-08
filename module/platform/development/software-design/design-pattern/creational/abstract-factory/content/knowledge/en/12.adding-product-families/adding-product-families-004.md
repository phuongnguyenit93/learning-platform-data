# Verifying That Clients Continue Working Through Existing Interfaces

In the module `SOFTWARE_DESIGN_DESIGN_PATTERN_CREATIONAL_ABSTRACT_FACTORY` — **Learning about the abstract factory in design patterns** — a key benefit of **Abstract Factory** is allowing a new **product family** to be added without forcing most client code to change. However, merely creating additional product and factory classes is not enough: we must **verify that existing clients still compile, behave properly, and depend only on existing interfaces**.

This lesson belongs to the **Adding Product Families** chapter. Suppose an application has two UI families, Windows and macOS, and has just added the Linux family. The focus is on **verifying client compatibility after extension**, from type contracts to behavior, selecting the new family, and regression checks.

## 1. What Does "Clients Continue Working" Mean?

Suppose a settings screen (`SettingsScreen`) always needs a `Button` to save configuration and a `Checkbox` to enable notifications. It receives a `GUIFactory` and knows only these contracts:

```java
interface Button {
    String render(String label);
}

interface Checkbox {
    String render(String label, boolean checked);
}

interface GUIFactory {
    Button createButton();
    Checkbox createCheckbox();
}
```

The two product types and three families are laid out as follows:

| Product type | Windows (existing) | macOS (existing) | Linux (new) |
| --- | --- | --- | --- |
| `Button` | `WindowsButton` | `MacButton` | **`LinuxButton`** |
| `Checkbox` | `WindowsCheckbox` | `MacCheckbox` | **`LinuxCheckbox`** |
| Factory | `WindowsFactory` | `MacFactory` | **`LinuxFactory`** |

In this scenario, **adding the Linux family** must satisfy these criteria:

1. **Preserve existing contracts:** do not change the methods of `Button`, `Checkbox`, and `GUIFactory` just to add Linux.
2. **Keep client code unchanged:** `SettingsScreen` does not need `if (linux)`, `switch (platform)`, casts, or `new LinuxButton()`.
3. **Correct behavior:** for every concrete factory, `SettingsScreen` creates and uses the products through the interfaces without errors.
4. **Same family:** `LinuxFactory` creates both `LinuxButton` and `LinuxCheckbox`; existing factories continue returning products from their own families.
5. **Properly integrated:** the application's configuration point allows selecting `LinuxFactory` when the user requests Linux; unsupported values must be handled clearly.
6. **No regressions:** the Windows and macOS flows continue working as before.

**Note:** "Not modifying the client" **does not mean** "not modifying a single line of code in the application." The startup or factory-registration point may need to change so Linux can be selected. The guarantee here is that **business code using products does not need to know about or change for specific variants**.

## 2. Which Boundary Is Allowed to Know the New Product Family?

```mermaid
flowchart TD
    A["main() receives platform config"] --> B{"Select factory"}
    B -->|windows| C["WindowsFactory"]
    B -->|mac| D["MacFactory"]
    B -->|linux| E["New LinuxFactory"]
    C --> F["new SettingsScreen(factory)"]
    D --> F
    E --> F
    F --> G["SettingsScreen.render()"]
    G --> H["GUIFactory.createButton()"]
    G --> I["GUIFactory.createCheckbox()"]
    H --> J["Button via interface"]
    I --> K["Checkbox via interface"]
```

In the diagram, `main()` is the **composition root**, which knows the concrete factories and is responsible for picking a family. `SettingsScreen` holds only a reference of type `GUIFactory`. Once the factory is passed in, the client does not need an extra `platform` parameter to decide how to create products.

We can read the dependency structure in two directions:

- **Initialization flow:** configuration → concrete factory → client constructor → product creation methods.
- **Client source-code dependencies:** `SettingsScreen` → `GUIFactory`, `Button`, `Checkbox`. There is no direct dependency from `SettingsScreen` to `LinuxFactory` or `LinuxButton`.

A critical condition is that **every concrete factory implements the contract properly**. Shared interfaces allow the client to work with different factories, while **the correctness of each family** still has to be verified.

## 3. Complete Java Example: Re-running the Same Client with Three Families

The code below simulates UI components with output strings. The goal is to observe the **product creation path and interface usability**, not to build real native widgets. In a real GUI application, concrete products use the appropriate toolkit and have additional visual tests.

Save everything into `VerifyClientAfterNewFamily.java`:

```java
import java.util.Locale;
import java.util.Objects;

public class VerifyClientAfterNewFamily {

    // Contracts that existed before Linux was added.
    interface Button {
        String render(String label);
    }

    interface Checkbox {
        String render(String label, boolean checked);
    }

    interface GUIFactory {
        Button createButton();
        Checkbox createCheckbox();
    }

    // Windows family: existing classes.
    static final class WindowsButton implements Button {
        @Override
        public String render(String label) {
            return "[Windows] Button: " + label;
        }
    }

    static final class WindowsCheckbox implements Checkbox {
        @Override
        public String render(String label, boolean checked) {
            return "[Windows] Checkbox: " + label
                    + (checked ? " [checked]" : " [unchecked]");
        }
    }

    static final class WindowsFactory implements GUIFactory {
        @Override
        public Button createButton() {
            return new WindowsButton();
        }

        @Override
        public Checkbox createCheckbox() {
            return new WindowsCheckbox();
        }
    }

    // macOS family: existing classes.
    static final class MacButton implements Button {
        @Override
        public String render(String label) {
            return "[macOS] Button: " + label;
        }
    }

    static final class MacCheckbox implements Checkbox {
        @Override
        public String render(String label, boolean checked) {
            return "[macOS] Checkbox: " + label
                    + (checked ? " [checked]" : " [unchecked]");
        }
    }

    static final class MacFactory implements GUIFactory {
        @Override
        public Button createButton() {
            return new MacButton();
        }

        @Override
        public Checkbox createCheckbox() {
            return new MacCheckbox();
        }
    }

    // Linux family: new concrete products.
    static final class LinuxButton implements Button {
        @Override
        public String render(String label) {
            return "[Linux] Button: " + label;
        }
    }

    static final class LinuxCheckbox implements Checkbox {
        @Override
        public String render(String label, boolean checked) {
            return "[Linux] Checkbox: " + label
                    + (checked ? " [checked]" : " [unchecked]");
        }
    }

    // New concrete factory: fully implements the existing contract.
    static final class LinuxFactory implements GUIFactory {
        @Override
        public Button createButton() {
            return new LinuxButton();
        }

        @Override
        public Checkbox createCheckbox() {
            return new LinuxCheckbox();
        }
    }

    // SHARED CLIENT: unaware of Windows, macOS, or Linux.
    static final class SettingsScreen {
        private final GUIFactory factory;

        SettingsScreen(GUIFactory factory) {
            this.factory = Objects.requireNonNull(factory, "factory");
        }

        String render() {
            Button save = factory.createButton();
            Checkbox notifications = factory.createCheckbox();

            return save.render("Save settings")
                    + "\n"
                    + notifications.render("Receive notifications", true);
        }
    }

    // Factory selection point; this is where the Linux branch is added.
    static GUIFactory selectFactory(String platform) {
        String key = Objects.requireNonNull(platform, "platform")
                .trim().toLowerCase(Locale.ROOT);

        switch (key) {
            case "windows":
                return new WindowsFactory();
            case "mac":
            case "macos":
                return new MacFactory();
            case "linux":
                return new LinuxFactory();
            default:
                throw new IllegalArgumentException(
                        "Unsupported platform: " + platform);
        }
    }

    // Check client behavior on any given factory.
    static void verifyScreen(String name, GUIFactory factory,
                             String expected) {
        String actual = new SettingsScreen(factory).render();
        if (!expected.equals(actual)) {
            throw new AssertionError(
                    name + " is incompatible: " + actual);
        }
    }

    // Regression and new-family compatibility checks.
    static void verifyAllFamilies() {
        verifyScreen(
                "Windows", new WindowsFactory(),
                "[Windows] Button: Save settings\n"
                + "[Windows] Checkbox: Receive notifications [checked]");

        verifyScreen(
                "macOS", new MacFactory(),
                "[macOS] Button: Save settings\n"
                + "[macOS] Checkbox: Receive notifications [checked]");

        verifyScreen(
                "Linux", new LinuxFactory(),
                "[Linux] Button: Save settings\n"
                + "[Linux] Checkbox: Receive notifications [checked]");

        // Catch a Linux factory accidentally mixing families.
        GUIFactory linux = new LinuxFactory();
        if (!(linux.createButton() instanceof LinuxButton)
                || !(linux.createCheckbox() instanceof LinuxCheckbox)) {
            throw new AssertionError(
                    "LinuxFactory returned a product from the wrong family");
        }

        System.out.println("PASS: client is compatible with all 3 families");
    }

    public static void main(String[] args) {
        verifyAllFamilies();

        String platform = args.length == 0 ? "windows" : args[0];
        GUIFactory factory = selectFactory(platform);
        SettingsScreen screen = new SettingsScreen(factory);

        System.out.println(screen.render());
    }
}
```

Compile and run in the directory containing the file:

```bash
javac -encoding UTF-8 VerifyClientAfterNewFamily.java
java VerifyClientAfterNewFamily windows
java VerifyClientAfterNewFamily mac
java VerifyClientAfterNewFamily linux
```

With the `linux` argument, **expected output**:

```text
PASS: client is compatible with all 3 families
[Linux] Button: Save settings
[Linux] Checkbox: Receive notifications [checked]
```

With `mac` or `windows`, the `PASS` line still appears before the two product lines corresponding to the selected family. `verifyAllFamilies()` always checks all three families before displaying the screen for the input platform.

This is a simulation example and reference code for learners to compile themselves. The expected strings in `verifyScreen()` are written explicitly, so if a factory alters behavior or returns the wrong product, the check can detect the observable difference.

## 4. Proving That the Client Did Not Need Modification

The core client code remains:

```java
final class SettingsScreen {
    private final GUIFactory factory;

    SettingsScreen(GUIFactory factory) {
        this.factory = java.util.Objects.requireNonNull(factory);
    }

    String render() {
        Button button = factory.createButton();
        Checkbox checkbox = factory.createCheckbox();
        return button.render("Save settings") + "\n"
                + checkbox.render("Receive notifications", true);
    }
}
```

The snippet above re-illustrates the client structure within the complete program. To understand a real change, compare the codebase **before Linux** and **after adding Linux**:

| Component | Must it change when adding Linux? | Reason |
| --- | --- | --- |
| `Button` interface | No, if the old contract meets requirements | Every button provides `render(label)` |
| `Checkbox` interface | No, if the old contract meets requirements | Every checkbox provides `render(label, checked)` |
| `GUIFactory` interface | No | The product types to create are still Button and Checkbox |
| `SettingsScreen` | No | References only the three interfaces above |
| `WindowsFactory` and `MacFactory` | No | Neither the contract nor the existing families changed |
| `LinuxButton`, `LinuxCheckbox` | **Added** | Implementations needed for the new family |
| `LinuxFactory` | **Added** | Must create all Linux products |
| `selectFactory()` or DI configuration | **May need updating** | Register/enable selection of the new factory |

This is the practical meaning of **extending along the product family dimension**: add new implementation classes and update the configuration point, while client logic and abstractions continue to be reused. The phrase "may need updating" applies when a system already has plugin auto-registration or factory discovery; in the `switch` example, we **must add the Linux branch**.

## 5. Verification Layers: Compilation Alone Is Not Enough

### 5.1. Type Contract

`LinuxButton implements Button`, `LinuxCheckbox implements Checkbox`, and `LinuxFactory implements GUIFactory`. The Java compiler can catch missing required methods or incompatible return types.

However, `LinuxFactory.createButton()` returning `new WindowsButton()` **still compiles** because `WindowsButton` also implements `Button`. Therefore, family correctness and behavior must also be checked.

### 5.2. Interchangeability and Business Output

The snippet below shows a basic check:

```java
GUIFactory[] factories = {
    new WindowsFactory(),
    new MacFactory(),
    new LinuxFactory()
};

for (GUIFactory factory : factories) {
    SettingsScreen screen = new SettingsScreen(factory);
    String output = screen.render();
    if (output == null || output.isEmpty()) {
        throw new AssertionError("Screen rendered no content");
    }
}
```

This illustration can be placed **inside** `VerifyClientAfterNewFamily`. It proves the client runs across all factories, yet the "non-empty" condition is still **too weak** to verify the right family or content. For that reason, `verifyAllFamilies()` in Section 3 also compares expected results and checks the product classes created by `LinuxFactory`.

### 5.3. Verifying Product Origin

You should confirm:

- The Linux factory returns both Linux products and does not silently return Windows/macOS products.
- The Windows/macOS factories continue returning products from their existing families.
- The client does not cast to `LinuxButton`, does not use `instanceof` to branch behavior, and does not invoke concrete product constructors.

Using `instanceof` **in factory test code** is appropriate to verify family rules. Putting it **into client business code** creates a dependency on concrete classes and undermines family substitutability.

### 5.4. Verifying Selection and Configuration Errors

Running `java VerifyClientAfterNewFamily linux` must select `LinuxFactory`. With an unsupported argument, such as `freebsd`, `selectFactory()` throws `IllegalArgumentException` rather than silently choosing Windows. In a real application, the exception can be replaced with a clear configuration error message and an agreed fallback strategy.

### 5.5. Regression Testing

Adding Linux must not break Windows/macOS. At a minimum, check the previously working flows and re-run existing tests. In this program, `verifyAllFamilies()` re-verifies both existing families even when the command-line argument is `linux`.

## 6. Using a Fake Factory to Test the Client Boundary

A good test can verify **which products the client requests** without depending on concrete Windows/macOS/Linux types. Create a fake factory that simply counts product requests:

```java
// The class and method below can be placed inside
// VerifyClientAfterNewFamily.
static final class RecordingFactory implements GUIFactory {
    int buttonCalls;
    int checkboxCalls;

    @Override
    public Button createButton() {
        buttonCalls++;
        return label -> "[Fake] Button: " + label;
    }

    @Override
    public Checkbox createCheckbox() {
        checkboxCalls++;
        return (label, checked) ->
                "[Fake] Checkbox: " + label + " = " + checked;
    }
}

static void verifyClientUsesFactory() {
    RecordingFactory fake = new RecordingFactory();
    SettingsScreen screen = new SettingsScreen(fake);

    String output = screen.render();
    if (fake.buttonCalls != 1 || fake.checkboxCalls != 1) {
        throw new AssertionError("Client did not request all required products");
    }
    if (!output.contains("[Fake] Button:")
            || !output.contains("[Fake] Checkbox:")) {
        throw new AssertionError("Client did not use products from the factory");
    }
}
```

To run this test, call `verifyClientUsesFactory()` from `main()`; no edit to `SettingsScreen` is needed. A **fake factory** confirms the client depends on `GUIFactory` and uses the supplied products, while **concrete factory tests** confirm each family creates the right real components. The two test levels complement each other.

In a real project, place tests in JUnit or the appropriate test suite instead of keeping them in `main()`. All snippets in this section only illustrate verification approaches with the defined interfaces.

## 7. Scenarios That Break Compatibility

**Case 1 — The client directly instantiates a family's product.**

```java
// Design that couples the client to a concrete class:
Button button = new WindowsButton();

// Design that allows switching families via a factory:
Button buttonFromFactory = factory.createButton();
```

If the client uses `new WindowsButton()`, passing `LinuxFactory` to the client **is not enough** to switch the entire screen to Linux. Audit any product instantiations outside factories.

**Case 2 — The client branches behavior on concrete classes.**

```java
// Example to avoid in the client:
if (button instanceof MacButton) {
    // macOS-specific handling.
}
```

This check may not cause an immediate error, yet it shows the client knows concrete classes. When Linux is added, a handling branch can easily be missed. If behavior genuinely differs by family, consider moving it into the product contract, an appropriate abstraction, or an externally supplied policy mechanism.

**Case 3 — The interface stays the same, but behavior is wrong.** A `LinuxCheckbox` might return the wrong checked/unchecked state or fail keyboard accessibility requirements. Successful compilation only proves matching method signatures, not correct behavior. Test contract semantics and real UI scenarios.

**Case 4 — The new factory does not return all products.** Returning `null`, throwing `UnsupportedOperationException` in `createCheckbox()`, or mixing products from other families causes the client to fail at runtime even though the interface is nominally implemented.

**Case 5 — The family is added but not registered.** `LinuxFactory` exists in the codebase, yet `selectFactory()` has no Linux option. In that case, client code may be completely compatible with the new factory, but users **cannot reach the new execution path**.

**Case 6 — The abstract factory itself is altered.** If while adding Linux you rename `createButton()`, delete `createCheckbox()`, or change method signatures, existing clients may stop compiling. That is a **contract change**, distinct from merely adding a family. Adding a new **product type** (such as `Slider`) is a different kind of change: it usually requires adding a new creation method to the factory interface and updating every concrete factory.

## 8. Verification Process in a Real Project

| Step | Action | Evidence to collect |
| --- | --- | --- |
| 1. Compare contracts | Inspect product and factory interfaces before/after adding the family | Public signatures remain unchanged within this scope |
| 2. Compare clients | Review diffs of screens/services using the factory | No Linux class names or variant branches added |
| 3. Compile the whole system | Build client code and concrete factories | Implementing classes match the contracts |
| 4. Verify the new factory | Confirm every method creates the right product in the family | Both LinuxButton and LinuxCheckbox are created |
| 5. Verify interchangeability | Run the same client with Windows, macOS, and Linux factories | Client behavior is valid for every family |
| 6. Verify registration | Select Linux via real configuration | Startup flow actually uses LinuxFactory |
| 7. Run regression tests | Re-run Windows/macOS tests | Existing functionality is unbroken |
| 8. Check real UI | Test focus, disabled, contrast, keyboard states, etc. | New family's products meet UI requirements |

When running tests in CI, distinguish three failure sources: **client violating the abstraction**, **factory creating the wrong product**, and **configuration failing to select the factory**. Separating these helps pinpoint the root cause instead of patching individual screens.

## 9. Practice Exercises

**Exercise 1 — Add another family without editing the client.** Add `WebButton`, `WebCheckbox`, and `WebFactory`, then update `selectFactory()` to accept `web`. Extend `verifyAllFamilies()` with Web expectations. Check whether `SettingsScreen` needed a single line changed.

**Exercise 2 — Intentionally break the factory.** In `LinuxFactory.createCheckbox()`, try returning `new WindowsCheckbox()`. Does the program compile? Which check detects the wrong family? Fix it and re-run the test suite.

**Exercise 3 — Verify behavior.** Change the `true` passed to the checkbox to `false` in the client. Define expectations for all three families and add checks for `[unchecked]`. Discuss why both states must be verified rather than only checking product classes.

**Exercise 4 — Analyze a contract change.** If a new screen needs `Slider`, list which interfaces and factories must change. Explain why this differs from merely adding the Linux family and why you cannot promise that all existing code needs no recompilation/retesting.

**Self-assessment:** If the Linux factory has been written and the program compiles, is that enough basis to say `SettingsScreen` still works properly? Why must the same client be tested across existing families, the new family, and the configuration-selection path?

## Conclusion

Verifying Abstract Factory's extensibility along the **product family** dimension requires more than seeing the new classes compile. We must prove that **clients still use the existing interfaces**, every concrete factory creates complete products belonging to the same family, configuration can select the new family, and existing families suffer no regressions. In the example, the same `SettingsScreen` runs with `WindowsFactory`, `MacFactory`, and `LinuxFactory` without containing platform-selection conditionals. That is practical proof of **adding a new family while reusing the client through existing abstractions**.
