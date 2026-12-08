# Repeating `if` or `switch` Variant Selection in Every Business Method

In the `SOFTWARE_DESIGN_DESIGN_PATTERN_CREATIONAL_ABSTRACT_FACTORY` module (*Learning About Abstract Factory in Design Patterns*), an easy-to-make mistake is letting each business method pick the object variant to instantiate using identical `if` or `switch` branches. This style often appears before applying **Abstract Factory**, yet it can also linger even after factory classes have been created.

In the **Common Pitfalls** chapter, this lesson examines the symptoms, drawbacks, and fixes for **repeating variant-selection conditionals**. The goal is to move the **product family** decision to a single clear configuration site, and then let business methods work with **abstract products** from the same **abstract factory**.

## 1. Scenario: Multiple Operations Independently Choosing Windows or macOS

A desktop application has three operations: showing an edit-profile button, showing a save-settings button, and opening a logout confirmation dialog. The application supports two UI families: Windows and macOS.

| Product Type | Windows Family | macOS Family |
| --- | --- | --- |
| `Button` | `WindowsButton` | `MacButton` |
| `Dialog` | `WindowsDialog` | `MacDialog` |

Assume the concrete product classes already exist. The client code below illustrates the pitfall: **each method checks the platform itself to decide which object to instantiate**.

```java
// Illustrates the anti-pattern; assumes concrete product classes already exist.
class AppActionsBefore {
    private final String platform;

    AppActionsBefore(String platform) {
        this.platform = platform;
    }

    String showProfile() {
        Button button;
        if (platform.equalsIgnoreCase("mac")) {
            button = new MacButton();
        } else {
            button = new WindowsButton();
        }
        return button.render("Edit profile");
    }

    String showSettings() {
        Button button;
        if (platform.equalsIgnoreCase("mac")) {
            button = new MacButton();
        } else {
            button = new WindowsButton();
        }
        return button.render("Save settings");
    }

    String confirmLogout() {
        Dialog dialog;
        if (platform.equalsIgnoreCase("mac")) {
            dialog = new MacDialog();
        } else {
            dialog = new WindowsDialog();
        }
        return dialog.render("Do you want to log out?");
    }
}
```

All three methods ask the exact same question: **“Which UI family is the application running with?”**. This is not a business decision specific to `showProfile()`, `showSettings()`, or `confirmLogout()`; it is a **variant configuration** decision. Repeating it inside every operation increases the number of places needing updates and raises the risk of creating mismatched products.

> Heuristic: when multiple methods differ only in which concrete class name is instantiated for the same variant, check whether selecting **one product family** can be centralized in an Abstract Factory.

## 2. Why Does the Code Still Run While the Design Is Flawed?

### 2.1. Adding a New Family Triggers Cascading Edits

If Linux support is needed, we have to find and edit every matching `if`/`switch` branch, adding `LinuxButton` and `LinuxDialog` at each site. Missing just `confirmLogout()` causes the Linux app to display Linux-styled buttons alongside a Windows dialog.

This defect slips easily past the compiler: `WindowsDialog` and `LinuxDialog` both implement `Dialog`, so picking the wrong family is a **behavioral/design bug**, not necessarily a type error.

### 2.2. Business Logic Knows Too Many Instantiation Details

`showProfile()` needs a `Button` capable of rendering the “Edit profile” label; it does not need to know how `MacButton` and `WindowsButton` are constructed. By calling `new MacButton()` or `new WindowsButton()`, the client depends directly on concrete classes.

As a result, changing how widgets are constructed, constructor parameters, or platform configuration mechanisms can force code edits across many screens.

### 2.3. The Same Rule Is Copied and Can Drift Out of Sync

One method uses `platform.equalsIgnoreCase("mac")`, another uses `platform.equals("macOS")`, and a third forgets to check for an empty string. Operations can then create objects from different families even when there is only **one** platform configuration.

Particularly dangerous is an `else` branch that implicitly treats every non-`mac` value as Windows. A typo like `"linux"` or `"mca"` will silently produce a Windows UI instead of reporting an invalid configuration.

### 2.4. Testing Becomes Fragmented

Instead of testing one variant-selection point alongside each factory, we have to test similar branches across multiple methods. The more places contain conditionals, the greater the risk of **fixing one place and forgetting another**.

## 3. Refactoring: Pick One Factory, Use Through Interfaces

Abstract Factory splits responsibilities into three parts:

1. **Abstract products** (`Button` and `Dialog`) declare the behavior the client needs.
2. **Concrete factories** (`WindowsUiFactory`, `MacUiFactory`) create the complete set of products belonging to the right family.
3. **Composition root** (the application initialization point) picks a factory based on configuration and passes it to the client.

The client simply calls `factory.createButton()` or `factory.createDialog()` in each operation. The platform-selection condition appears at initialization time, **not repeated inside screen rendering logic**.

```mermaid
flowchart TD
    A["Startup point: read platform"] --> B{"Choose family"}
    B -->|Windows| C["WindowsUiFactory"]
    B -->|macOS| D["MacUiFactory"]
    C --> E["new AppActions(factory)"]
    D --> E
    E --> F["showProfile(): createButton()"]
    E --> G["showSettings(): createButton()"]
    E --> H["confirmLogout(): createDialog()"]
    F --> I["Products from same family"]
    G --> I
    H --> I
```

**Note:** `AppActions` has no `platform` field or variant-selection branch. It holds a `UiFactory` reference provided via constructor injection. The conditional at the composition root is still necessary to pick the variant; the problem being solved is **duplicating the same decision across multiple business methods**.

## 4. Complete Java Example After Refactoring

The following program replaces the three duplicated conditional blocks with a single `UiFactory`. The `render()` methods return strings for easy observation without creating actual GUI windows. Save the entire code in `VariantSelectionPitfallDemo.java`:

```java
import java.util.Locale;
import java.util.Objects;

public class VariantSelectionPitfallDemo {

    // Abstract products: contracts used by the client.
    interface Button {
        String render(String label);
    }

    interface Dialog {
        String render(String message);
    }

    // Abstract factory: supplies a complete set of product types.
    interface UiFactory {
        Button createButton();
        Dialog createDialog();
    }

    // Concrete products for the Windows family.
    static final class WindowsButton implements Button {
        @Override
        public String render(String label) {
            return "[Windows] Button: " + label;
        }
    }

    static final class WindowsDialog implements Dialog {
        @Override
        public String render(String message) {
            return "[Windows] Dialog: " + message;
        }
    }

    // Concrete products for the macOS family.
    static final class MacButton implements Button {
        @Override
        public String render(String label) {
            return "[macOS] Button: " + label;
        }
    }

    static final class MacDialog implements Dialog {
        @Override
        public String render(String message) {
            return "[macOS] Dialog: " + message;
        }
    }

    // Concrete factories: decide which classes get instantiated.
    static final class WindowsUiFactory implements UiFactory {
        @Override
        public Button createButton() {
            return new WindowsButton();
        }

        @Override
        public Dialog createDialog() {
            return new WindowsDialog();
        }
    }

    static final class MacUiFactory implements UiFactory {
        @Override
        public Button createButton() {
            return new MacButton();
        }

        @Override
        public Dialog createDialog() {
            return new MacDialog();
        }
    }

    // Client: no variant-based if/switch inside business operations.
    static final class AppActions {
        private final UiFactory factory;

        AppActions(UiFactory factory) {
            this.factory = Objects.requireNonNull(factory, "factory");
        }

        String showProfile() {
            Button button = factory.createButton();
            return button.render("Edit profile");
        }

        String showSettings() {
            Button button = factory.createButton();
            return button.render("Save settings");
        }

        String confirmLogout() {
            Dialog dialog = factory.createDialog();
            return dialog.render("Do you want to log out?");
        }
    }

    // Composition root selects the factory once during initialization.
    static UiFactory selectFactory(String platform) {
        String normalized = Objects.requireNonNull(
                platform, "platform").trim().toLowerCase(Locale.ROOT);

        switch (normalized) {
            case "windows":
                return new WindowsUiFactory();
            case "mac":
            case "macos":
                return new MacUiFactory();
            default:
                throw new IllegalArgumentException(
                        "Unsupported platform: " + platform);
        }
    }

    public static void main(String[] args) {
        String platform = args.length == 0 ? "windows" : args[0];
        UiFactory factory = selectFactory(platform);
        AppActions app = new AppActions(factory);

        System.out.println(app.showProfile());
        System.out.println(app.showSettings());
        System.out.println(app.confirmLogout());
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 VariantSelectionPitfallDemo.java
java VariantSelectionPitfallDemo windows
java VariantSelectionPitfallDemo mac
```

With `windows`, the program prints:

```text
[Windows] Button: Edit profile
[Windows] Button: Save settings
[Windows] Dialog: Do you want to log out?
```

With `mac`, the program prints:

```text
[macOS] Button: Edit profile
[macOS] Button: Save settings
[macOS] Dialog: Do you want to log out?
```

If run with `linux`, the program throws `IllegalArgumentException` in `selectFactory()`, because no factory has been configured for Linux yet. This is intentional to catch unsupported configurations rather than silently using the wrong product family.

The key point is not that the program **has zero `switch` statements left**. It still has one `switch` at the factory-selection boundary. What changed is that **the three business methods no longer repeat variant selection**, and every call obtains products from the same factory.

## 5. Before-and-After Change Analysis

| Aspect | Before: scattered conditionals | After: Abstract Factory |
| --- | --- | --- |
| Where Windows/macOS is chosen | Every client method | One configuration site (`selectFactory()`) |
| Client dependencies | `WindowsButton`, `MacButton`, `WindowsDialog`, `MacDialog` | `UiFactory`, `Button`, `Dialog` |
| Adding Linux family | Must edit every variant-selection block | Add `LinuxButton`, `LinuxDialog`, `LinuxUiFactory`, and register the option |
| Guaranteeing same family | Relies on every branch being written identically | Concrete factory centralizes the rule of products belonging together |
| Testing client | Must test multiple variant-selection branches | Can swap the factory with a fake to verify calls |
| Adding a product type | Can add branches at usage sites | Must add a product interface and a method to all factories |

Abstract Factory improves extensibility **along the product-family axis** when the list of product types is relatively stable. If a new type like `Slider` is added, every concrete factory must still be updated to provide `createSlider()`. Thus, the pattern does not eliminate all cost of change; it **reorganizes change according to proper responsibilities**.

## 6. How to Detect the Pitfall in a Codebase

Look for methods exhibiting one or more of the following signs:

- The same `theme`, `platform`, `provider`, or `variant` variable is repeatedly compared against the same values.
- Each branch instantiates a different concrete object, yet the result is used through the same interface.
- Multiple operations contain nearly identical `if (isMac) new MacX() else new WindowsX()` blocks.
- When adding a new variant, developers must search and edit numerous branches scattered across screens, services, or controllers.
- Variant-selection branches appear mixed with unrelated business logic, tangling testing and maintenance.

A safe refactoring process:

1. **Identify the axis of variation.** For example, `platform` has Windows/macOS. Check whether these choices genuinely determine **a set of same-family products**.
2. **List the product types.** For example, `Button` and `Dialog`. Define the `render()` contracts needed by the client.
3. **Define the abstract factory.** Create `UiFactory` with the corresponding product-creation methods.
4. **Implement a concrete factory for each family.** `WindowsUiFactory` creates only Windows products; `MacUiFactory` creates only macOS products.
5. **Pass the factory into the client.** Replace concrete-class selection blocks inside business methods with calls on `UiFactory`.
6. **Move variant selection to the composition root.** Read configuration once when initializing the client and handle unsupported values explicitly.
7. **Verify behavior.** Compare before/after outputs for each family, test invalid variant inputs, and ensure products do not mix families.

In real projects, refactor one client or one business flow at a time to limit the scope of changes, then consolidate everything onto a shared factory-creation mechanism.

## 7. Testing: Focus on Rules Rather Than Just Counting `if`s

Do not judge a fix solely by how many `if` statements were removed. Two more important properties are that **the client does not need to know concrete products** and **the selected factory creates a consistent set of products**.

### 7.1. Verify Each Factory Produces the Right Family

The following snippet can be placed inside `VariantSelectionPitfallDemo` to verify the family rule:

```java
static void verifyFactories() {
    UiFactory windows = new WindowsUiFactory();
    UiFactory mac = new MacUiFactory();

    if (!(windows.createButton() instanceof WindowsButton)
            || !(windows.createDialog() instanceof WindowsDialog)) {
        throw new AssertionError("Windows factory mixed products");
    }

    if (!(mac.createButton() instanceof MacButton)
            || !(mac.createDialog() instanceof MacDialog)) {
        throw new AssertionError("macOS factory mixed products");
    }
}
```

If `MacUiFactory.createDialog()` accidentally returns `WindowsDialog`, this check catches the defect even though the code compiles. In business code, the client generally **should not** use `instanceof` to select behavior; this is strictly a check at the factory boundary.

### 7.2. Verify the Client with a Fake Factory

A fake factory returning simple products confirms that each operation requests the right product type without instantiating real widgets:

```java
static final class RecordingUiFactory implements UiFactory {
    int buttonsCreated;
    int dialogsCreated;

    @Override
    public Button createButton() {
        buttonsCreated++;
        return label -> "[Fake] Button: " + label;
    }

    @Override
    public Dialog createDialog() {
        dialogsCreated++;
        return message -> "[Fake] Dialog: " + message;
    }
}

static void verifyClient() {
    RecordingUiFactory fake = new RecordingUiFactory();
    AppActions app = new AppActions(fake);

    app.showProfile();
    app.showSettings();
    app.confirmLogout();

    if (fake.buttonsCreated != 2 || fake.dialogsCreated != 1) {
        throw new AssertionError("Client requested wrong number of product types");
    }
}
```

Both verification methods can be called from `main()` after the application runs. In a real project, place them in a dedicated test suite; combine factory tests, client tests, and actual UI tests if a GUI is present.

## 8. When Is Refactoring to Abstract Factory Unnecessary?

Not every `if`/`switch` in business logic is a bug, and not every variant selection needs an Abstract Factory.

| Situation | Consideration |
| --- | --- |
| Multiple product types (Button, Dialog, Checkbox) vary together by one family | Abstract Factory can centralize creating the entire set |
| Only one object type with multiple algorithms | Strategy, Factory Method, or a simple factory may be easier to understand |
| `if` decides **business rules** (e.g., only authorized users can delete) | Keep the necessary condition; it is not product-family selection |
| Only changing widget colors/themes without changing object creation | Design tokens, a theme provider, or framework built-in config may suffice |
| Variant selection occurs per runtime request (e.g., different tenants have different themes) | Choose or pass the factory at the appropriate **request scope**; avoid a global variable shared across tenants |
| Theme must switch live while the screen is already displayed | Requires a mechanism to update/recreate widgets; Abstract Factory itself does not mutate already-created products |

Conditionals used to **choose a factory at the configuration point** remain appropriate. Conditionals used to handle **different business rules** can also be appropriate. Extract only branches that perform **selecting which object variant to instantiate** when repeated across multiple methods and reflecting a consistent product family.

## 9. Hands-On Exercises

**Exercise 1 — Spot the duplication.** Add a `showHelp()` method to the pre-refactor example to display a “Help” `Button`. Count how many new conditional blocks you have to write. Then implement `showHelp()` in `AppActions` where `UiFactory` is injected, and compare the changes.

**Exercise 2 — Add Linux.** Write `LinuxButton`, `LinuxDialog`, and `LinuxUiFactory`, then add the `linux` option in `selectFactory()`. Run all three operations and verify they all use Linux products without editing `AppActions`.

**Exercise 3 — Intentionally mix families.** Modify `MacUiFactory.createDialog()` to return `WindowsDialog`. Predict the compilation outcome; then run `verifyFactories()` to observe the failure. Explain why the `Dialog` return type is not enough to guarantee **same-family consistency**.

**Exercise 4 — Evaluate variant selection.** Suppose an application has 20 UI-handling methods, two product types, and three UI families. Analyze the impact when all 20 methods contain `switch(platform)` versus when all of them receive `UiFactory` through a constructor. Also give an example where some methods still need an `if` due to different business rules.

**Self-check question:** After applying Abstract Factory, where should the Windows/macOS selection statement live? Why should the client depend only on `UiFactory` and the abstract products? If a concrete factory returns a product from the wrong family, will the compiler always catch it?

## Conclusion

The pitfall of **repeating `if` or `switch` variant selection in every business method** scatters configuration decisions, increases modification effort, and easily leads to inconsistent products. When multiple objects belonging to **the same family** must be instantiated, centralize concrete factory selection at the application initialization point, pass it to the client, and let business methods call the **abstract factory** to create products. Variant-selection conditionals still exist in the right place, while business logic no longer carries the burden of choosing concrete classes.
