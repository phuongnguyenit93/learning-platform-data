# Testing Variant Selection, Invalid Configuration, and Unsupported Products

> **Chapter:** Testing  
> **Module:** `SOFTWARE_DESIGN_DESIGN_PATTERN_CREATIONAL_ABSTRACT_FACTORY` — Learning about Abstract Factory in Design Patterns.  
> **Objective:** Design and execute tests for configuration-driven product-family selection, distinguish types of invalid configurations, verify behavior when a variant or product is unsupported, and ensure a `ConcreteFactory` never mixes products across multiple families.

## 1. Why Is Choosing the Right Factory Not Enough to Conclude the System Is Correct?

Suppose an application builds UI according to the Windows or macOS platform. Each screen requires two mandatory components:

- `Button` to trigger actions.
- `Checkbox` to toggle options.

The application uses a `UiFactory`:

~~~java
interface UiFactory {
    Button createButton();
    Checkbox createCheckbox();
}
~~~

When Windows is selected, the system must use `WindowsFactory` and receive **both** `WindowsButton` and `WindowsCheckbox`; when macOS is selected, it must use both macOS products. A bug like the following still compiles:

~~~java
// Wrong family, even though the Checkbox type matches.
final class WindowsFactory implements UiFactory {
    public Button createButton() {
        return new WindowsButton();
    }

    public Checkbox createCheckbox() {
        return new MacCheckbox();
    }
}
~~~

The compiler knows `MacCheckbox` is a `Checkbox`, yet **does not automatically prove it belongs to the same family as `WindowsButton`**. Furthermore, factories themselves can be implemented properly while the variant-selection point misreads configuration, falls back to an unintended default branch, or picks an unregistered variant.

Therefore, a strong testing strategy must answer **three independent questions**:

1. **Variant selection:** Does a valid configuration point to the right factory?
2. **Configuration error handling:** Are missing, blank, unrecognized, or unsupported inputs handled per an explicit policy?
3. **Product support:** Does the factory create all mandatory products and transparently reject unsupported optional products?

Each question needs appropriate test conditions and error messages rather than merely checking that the screen "does not crash."

## 2. Recognizing Three Distinct Support Levels

Before writing tests, agree on terminology:

| Concept | Example | Meaning |
| --- | --- | --- |
| **Known variant** | `Platform.LINUX` exists in the enum | The application has an identifier name, **not necessarily implemented yet** |
| **Supported variant** | Registry has providers for `WINDOWS`, `MACOS` | A factory can be selected to create the mandatory product family |
| **Supported product type** | Windows has Slider, macOS does not yet | A capability present only in some families, if the contract **allows optionality** |

Consider a contract where `Button` and `Checkbox` are **mandatory** across all families, while `Slider` is an **optional** extension capability:

| Family | Name Declared | Has Factory in Registry | Button | Checkbox | Optional Slider |
| --- | --- | --- | --- | --- | --- |
| Windows | Yes | Yes | Yes | Yes | Yes |
| macOS | Yes | Yes | Yes | Yes | Not yet |
| Linux | Yes | Not yet | — | — | — |

The test conclusions differ sharply:

- Configuration `linux` is a **valid name**, yet an **unsupported variant**.
- Configuration `android` is an **unrecognized name**, as it is absent from the enum.
- Selecting `macos` and then requesting `Slider` is an **unsupported optional product**, even though macOS still fully supports Button/Checkbox.
- A registered factory returning `null` from `createCheckbox()` is a **mandatory-contract implementation bug**, not an "optional Checkbox."

**Important rule:** If `Slider createSlider()` is a mandatory method on `UiFactory` itself, every factory must implement it. Arbitrarily returning `null` or throwing `UnsupportedOperationException` breaks client expectations. In the example below, we use a **separate capability extension interface** to make Slider's optionality explicit.

## 3. Configuration Input Test Matrix

Suppose the application reads the `ui.platform` property. The team decides on a specific policy:

- **Configuration omitted:** default to `WINDOWS`, and document this policy clearly.
- **Name provided:** trim outer whitespace, case-insensitive.
- **Empty or whitespace-only string:** reject as invalid configuration.
- **Name absent from enum:** report **invalid variant name**.
- **Name present in enum but unregistered in registry:** report **unsupported variant**.
- **Registered name:** select the right factory; never silently switch to another family.

| Raw Configuration Value | After Normalization | Expected Outcome |
| --- | --- | --- |
| Property absent (`null`) | Default `WINDOWS` | Select WindowsFactory |
| `"WINDOWS"` | `WINDOWS` | Select WindowsFactory |
| `" windows "` | `WINDOWS` | Select WindowsFactory |
| `"macos"` | `MACOS` | Select MacFactory |
| `""` | Blank | Blank configuration error |
| `"   "` | Blank | Blank configuration error |
| `"android"` | Not in enum | Invalid variant name error |
| `"linux"` | `LINUX` but unregistered | Unsupported variant error |

These are the **input equivalence classes**. Testing only a single `WINDOWS` case is insufficient: the system must also prove invalid inputs **do not silently fall back into macOS or Windows**.

If another application **requires** `ui.platform` to be supplied, then `null` must also raise an error instead of defaulting. What matters is that **tests adhere to the published policy**, rather than assuming fallback is always permitted.

## 4. Designing Boundaries for Testability

The factory-selection flow should be separated into steps with clear responsibilities:

~~~mermaid
flowchart TD
    A["Read configuration string"] --> B["Normalize / parse Platform"]
    B --> C{"Valid name?"}
    C -->|No| D["Report InvalidConfiguration"]
    C -->|Yes| E["Look up Registry"]
    E --> F{"Registered?"}
    F -->|No| G["Report UnsupportedVariant"]
    F -->|Yes| H["Create and verify UiFactory"]
    H --> I["Create same-family Button + Checkbox"]
    I --> J{"Request Slider?"}
    J -->|No| K["Screen operates"]
    J -->|Yes| L{"Factory has Slider capability?"}
    L -->|Yes| M["Create same-family Slider"]
    L -->|No| N["Report UnsupportedProduct"]
~~~

Separate where **real configuration is read** from a pure function taking a string and returning `Platform`. Tests can then pass `"windows"`, `"macos"`, `""`, and `"linux"` directly without mutating global properties between test runs.

Likewise, instead of letting every screen query the registry directly, select a `UiFactory` at the **composition root** and inject the factory via the constructor. Screen tests can supply a fake factory to test scenarios where wrong-family or missing mandatory products are returned.

### Boundaries of Each Test Type

| Layer Under Test | Input Data | Primary Assertion |
| --- | --- | --- |
| Configuration parser | String or `null` | Enum value or appropriate error |
| Registry | Enum, provider map | Returns right factory, rejects unregistered names |
| ConcreteFactory | Windows/macOS factory | Creates products belonging to the right family |
| Screen client | Injected `UiFactory` | No family mixing, fails fast on missing product |
| Optional extension | Factory with/without `Slider` | Creates Slider or explicitly reports unsupported |

The code in the next section brings these test levels together into a small, self-contained example.

## 5. Complete Java Example: Testing Success and Failure Cases

Save the code as `ProductFamilySelectionTestDemo.java`. The example uses standard Java without JUnit dependencies. To focus on architecture, widgets are simulated using display strings and a family attribute rather than calling native GUI libraries.

~~~java
import java.util.Collections;
import java.util.EnumMap;
import java.util.EnumSet;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.function.Supplier;

public class ProductFamilySelectionTestDemo {
    enum Platform { WINDOWS, MACOS, LINUX }

    // Mandatory product interfaces.
    interface Button {
        Platform family();
        String render();
    }

    interface Checkbox {
        Platform family();
        String render();
    }

    // Optional product interface.
    interface Slider {
        Platform family();
        String render();
    }

    // Base Abstract Factory: every family must provide Button and Checkbox.
    interface UiFactory {
        Platform family();
        Button createButton();
        Checkbox createCheckbox();
    }

    // Optional capability: implemented only by factories supporting Slider.
    interface SliderCapableFactory extends UiFactory {
        Slider createSlider();
    }

    // ConcreteProducts: Windows widgets.
    static final class WindowsButton implements Button {
        public Platform family() { return Platform.WINDOWS; }
        public String render() { return "[Windows] Button"; }
    }

    static final class WindowsCheckbox implements Checkbox {
        public Platform family() { return Platform.WINDOWS; }
        public String render() { return "[Windows] Checkbox"; }
    }

    static final class WindowsSlider implements Slider {
        public Platform family() { return Platform.WINDOWS; }
        public String render() { return "[Windows] Slider"; }
    }

    // ConcreteProducts: macOS widgets.
    static final class MacButton implements Button {
        public Platform family() { return Platform.MACOS; }
        public String render() { return "[macOS] Button"; }
    }

    static final class MacCheckbox implements Checkbox {
        public Platform family() { return Platform.MACOS; }
        public String render() { return "[macOS] Checkbox"; }
    }

    static final class WindowsFactory implements SliderCapableFactory {
        public Platform family() { return Platform.WINDOWS; }

        public Button createButton() {
            return new WindowsButton();
        }

        public Checkbox createCheckbox() {
            return new WindowsCheckbox();
        }

        public Slider createSlider() {
            return new WindowsSlider();
        }
    }

    static final class MacFactory implements UiFactory {
        public Platform family() { return Platform.MACOS; }

        public Button createButton() {
            return new MacButton();
        }

        public Checkbox createCheckbox() {
            return new MacCheckbox();
        }
        // Slider is not a mandatory part of UiFactory.
    }

    static final class UnsupportedVariantException
            extends IllegalArgumentException {
        UnsupportedVariantException(String message) {
            super(message);
        }
    }

    static final class UnsupportedProductException
            extends IllegalStateException {
        UnsupportedProductException(String message) {
            super(message);
        }
    }

    // Converts raw configuration string into an enum value.
    static Platform parsePlatform(String raw) {
        if (raw == null) {
            return Platform.WINDOWS; // Published default.
        }

        String normalized = raw.trim().toUpperCase(Locale.ROOT);
        if (normalized.isEmpty()) {
            throw new IllegalArgumentException(
                    "ui.platform is blank");
        }

        try {
            return Platform.valueOf(normalized);
        } catch (IllegalArgumentException ex) {
            throw new IllegalArgumentException(
                    "Unknown ui.platform: " + raw, ex);
        }
    }

    static final class FactoryRegistry {
        private final EnumMap<Platform, Supplier<UiFactory>> providers =
                new EnumMap<>(Platform.class);

        FactoryRegistry(
                Map<Platform, Supplier<UiFactory>> registrations) {
            Objects.requireNonNull(registrations, "registrations");

            registrations.forEach((platform, supplier) -> {
                Objects.requireNonNull(platform, "platform");
                Objects.requireNonNull(supplier, "supplier");
                providers.put(platform, supplier);
            });

            if (providers.isEmpty()) {
                throw new IllegalArgumentException(
                        "At least one variant must be registered");
            }
        }

        Set<Platform> supported() {
            return Collections.unmodifiableSet(
                    EnumSet.copyOf(providers.keySet()));
        }

        UiFactory select(Platform requested) {
            Objects.requireNonNull(requested, "requested");

            Supplier<UiFactory> provider = providers.get(requested);
            if (provider == null) {
                throw new UnsupportedVariantException(
                        "Variant " + requested
                        + " is unsupported; supported: " + supported());
            }

            UiFactory factory = Objects.requireNonNull(
                    provider.get(), "Provider returned null");

            if (factory.family() != requested) {
                throw new IllegalStateException(
                        "Provider family mismatch: requested "
                        + requested + " but got " + factory.family());
            }

            return factory;
        }
    }

    static FactoryRegistry standardRegistry() {
        Map<Platform, Supplier<UiFactory>> registrations =
                new EnumMap<>(Platform.class);

        registrations.put(Platform.WINDOWS, WindowsFactory::new);
        registrations.put(Platform.MACOS, MacFactory::new);
        // LINUX exists in the enum but is not yet registered.

        return new FactoryRegistry(registrations);
    }

    static UiFactory choose(String raw, FactoryRegistry registry) {
        return registry.select(parsePlatform(raw));
    }

    static final class LoginScreen {
        private final UiFactory factory;
        private final Button button;
        private final Checkbox checkbox;

        LoginScreen(UiFactory factory) {
            this.factory = Objects.requireNonNull(factory, "factory");
            this.button = factory.createButton();
            this.checkbox = factory.createCheckbox();

            // Both mandatory products must be non-null and of the same family.
            ensureProduct(button == null ? null : button.family(),
                    factory.family(), "Button");
            ensureProduct(checkbox == null ? null : checkbox.family(),
                    factory.family(), "Checkbox");
        }

        private static void ensureProduct(
                Platform actual, Platform expected, String product) {
            if (actual == null) {
                throw new IllegalStateException(
                        "Missing " + product + " for " + expected);
            }
            if (actual != expected) {
                throw new IllegalStateException(
                        product + " family mismatch: expected "
                        + expected + " but got " + actual);
            }
        }

        String render() {
            return button.render() + " / " + checkbox.render();
        }

        // Usable only when the factory declares support for this product type.
        Slider slider() {
            if (!(factory instanceof SliderCapableFactory)) {
                throw new UnsupportedProductException(
                        "Slider is unsupported for " + factory.family());
            }

            Slider slider =
                    ((SliderCapableFactory) factory).createSlider();

            ensureProduct(slider == null ? null : slider.family(),
                    factory.family(), "Slider");

            return slider;
        }
    }

    // Simple test harness requiring no external library.
    private static int passed;

    static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
        passed++;
    }

    static void expectException(
            Class<? extends Throwable> expectedType,
            String messageFragment,
            Runnable operation) {
        try {
            operation.run();
        } catch (Throwable actual) {
            if (!expectedType.isInstance(actual)) {
                throw new AssertionError(
                        "Wrong exception type: " + actual, actual);
            }
            if (!String.valueOf(actual.getMessage())
                    .contains(messageFragment)) {
                throw new AssertionError(
                        "Unexpected error message: " + actual.getMessage());
            }
            passed++;
            return;
        }
        throw new AssertionError(
                "Expected " + expectedType.getSimpleName());
    }

    static void runTests() {
        FactoryRegistry registry = standardRegistry();

        // 1. Variants that are actually supported.
        check(registry.supported().equals(
                EnumSet.of(Platform.WINDOWS, Platform.MACOS)),
                "Wrong supported variants");

        // 2. Default applies only when configuration is absent.
        check(choose(null, registry).family() == Platform.WINDOWS,
                "Wrong default");

        // 3. Case and whitespace normalization.
        check(choose(" windows ", registry).family()
                == Platform.WINDOWS, "Cannot select Windows");
        check(choose("macos", registry).family()
                == Platform.MACOS, "Cannot select macOS");

        LoginScreen windows =
                new LoginScreen(choose("WINDOWS", registry));
        LoginScreen mac =
                new LoginScreen(choose("MACOS", registry));

        // 4. Client receives the right products for each family.
        check(windows.render().equals(
                "[Windows] Button / [Windows] Checkbox"),
                "Wrong Windows family");
        check(mac.render().equals(
                "[macOS] Button / [macOS] Checkbox"),
                "Wrong macOS family");

        // 5. Optional product supported on Windows.
        check(windows.slider().family() == Platform.WINDOWS,
                "Wrong Slider family");

        // 6. Optional product unsupported on macOS.
        expectException(UnsupportedProductException.class,
                "Slider", () -> mac.slider());

        // 7. Name absent from enum must be rejected.
        expectException(IllegalArgumentException.class,
                "Unknown", () -> choose("android", registry));

        // 8. Blank configuration must be rejected without fallback.
        expectException(IllegalArgumentException.class,
                "blank", () -> choose("   ", registry));

        // 9. Valid name but unregistered: distinct error from Unknown.
        expectException(UnsupportedVariantException.class,
                "unsupported", () -> choose("linux", registry));

        // 10. Registry registered the wrong concrete factory.
        Map<Platform, Supplier<UiFactory>> wrongRegistration =
                new EnumMap<>(Platform.class);
        wrongRegistration.put(Platform.WINDOWS, MacFactory::new);

        expectException(IllegalStateException.class, "mismatch",
                () -> new FactoryRegistry(wrongRegistration)
                        .select(Platform.WINDOWS));

        // 11. Factory returns a Checkbox from a different family.
        UiFactory mixedFamilyFactory = new UiFactory() {
            public Platform family() { return Platform.WINDOWS; }
            public Button createButton() {
                return new WindowsButton();
            }
            public Checkbox createCheckbox() {
                return new MacCheckbox();
            }
        };

        expectException(IllegalStateException.class, "Checkbox",
                () -> new LoginScreen(mixedFamilyFactory));

        // 12. Missing mandatory product is not "optional".
        UiFactory missingCheckboxFactory = new UiFactory() {
            public Platform family() { return Platform.WINDOWS; }
            public Button createButton() {
                return new WindowsButton();
            }
            public Checkbox createCheckbox() {
                return null;
            }
        };

        expectException(IllegalStateException.class, "Missing Checkbox",
                () -> new LoginScreen(missingCheckboxFactory));

        // 13. Cannot initialize a registry with zero variants.
        expectException(IllegalArgumentException.class,
                "At least one variant",
                () -> new FactoryRegistry(
                        new EnumMap<Platform, Supplier<UiFactory>>(
                                Platform.class)));

        System.out.println("PASS: " + passed + " checks");
    }

    public static void main(String[] args) {
        if (args.length == 1 && "--test".equals(args[0])) {
            runTests();
            return;
        }

        // Demo part: run with system property ui.platform.
        if (args.length != 0) {
            throw new IllegalArgumentException(
                    "Use --test or supply -Dui.platform");
        }

        FactoryRegistry registry = standardRegistry();
        UiFactory factory = choose(
                System.getProperty("ui.platform"), registry);

        System.out.println("Selected: " + factory.family());
        System.out.println(new LoginScreen(factory).render());
    }
}
~~~

### Explaining Two Design Choices in the Example

**First, keep `parsePlatform` and `FactoryRegistry.select` separate.** Both error types are caught at the right place: strings absent from the enum are rejected during parsing, whereas `LINUX` has a valid name yet is unregistered and rejected in the registry.

**Second, use `SliderCapableFactory` to represent optional capability.** `MacFactory` remains a valid factory because it creates both `Button` and `Checkbox`. When the client attempts to use `Slider`, the screen throws an explicit `UnsupportedProductException`. If the product requires every family to have a Slider, move `createSlider()` into the mandatory contract and update all concrete factories instead of keeping an optional policy.

For testing purposes, `family()` supplies family metadata on each product. In a real application, a test can also inspect the ConcreteProduct type or family-specific behavior. Relying solely on a self-reported `family()` value is not enough to catch an implementation that intentionally mislabels itself.

## 6. Running the Example and Reading Output

If saved as UTF-8 as described in section 5, run with the JDK:

~~~bash
javac -encoding UTF-8 ProductFamilySelectionTestDemo.java
java ProductFamilySelectionTestDemo --test
~~~

The checks in `runTests()` count every passing assertion and every expected exception. With the code above, the expected output is:

~~~text
PASS: 15 checks
~~~

Fifteen checks span variant selection, same-family product rendering, optional products, invalid configuration, miswired registry, missing mandatory product, and an empty provider registry.

Run the application with a valid variant:

~~~bash
java -Dui.platform=WINDOWS ProductFamilySelectionTestDemo
java -Dui.platform=MACOS ProductFamilySelectionTestDemo
~~~

Expected output for Windows:

~~~text
Selected: WINDOWS
[Windows] Button / [Windows] Checkbox
~~~

And macOS:

~~~text
Selected: MACOS
[macOS] Button / [macOS] Checkbox
~~~

Run with a variant that is **valid by name yet unsupported**:

~~~bash
java -Dui.platform=LINUX ProductFamilySelectionTestDemo
~~~

The application terminates with an error clearly stating the unsupported variant, such as:

~~~text
UnsupportedVariantException: Variant LINUX is unsupported; supported: [WINDOWS, MACOS]
~~~

The line above illustrates the **core error message**; on a real JVM run, the exception name may include the enclosing class name and stack trace. This is the expected outcome of a negative test, not a compilation error.

Run with an invalid name:

~~~bash
java -Dui.platform=ANDROID ProductFamilySelectionTestDemo
~~~

Core error:

~~~text
IllegalArgumentException: Unknown ui.platform: ANDROID
~~~

In a real project, an error-handling layer at startup can translate exceptions into exit codes or friendlier configuration messages. Avoid catching all exceptions and falling back to a default factory without an explicit product policy.

## 7. Reading Each Test's Meaning Properly

### Test 1: Valid Variant Selection

~~~java
UiFactory factory = choose("macos", registry);
check(factory.family() == Platform.MACOS,
        "macOS selection returned wrong factory");
~~~

This test verifies the **selection rule**. It catches `MACOS` accidentally being registered as WindowsFactory if the registry checks `factory.family()`. However, this test alone **does not prove** that `MacFactory.createButton()` and `createCheckbox()` instantiate the right classes or exhibit the right behavior.

### Test 2: Factory Does Not Mix Families

~~~java
UiFactory factory = new WindowsFactory();

check(factory.createButton() instanceof WindowsButton,
        "Wrong concrete Button");
check(factory.createCheckbox() instanceof WindowsCheckbox,
        "Wrong concrete Checkbox");
~~~

This test uses `instanceof` inside the **factory test suite** to prove wiring. That is the proper place to know concrete classes; ordinary production clients should interact only with interfaces.

The test suite should also verify **shared behavior** of Button/Checkbox, such as checked state and click events, when the application has those operations. Returning the right class from a factory does not guarantee that class implements the contract properly.

### Test 3: Injecting Faults into a Fake Factory

A fake factory returning `WindowsButton` yet `MacCheckbox` produces a compile-time-valid `UiFactory`. The negative test in the example must fail during `LoginScreen` construction, preventing mixed-family UI from propagating deeper into the application.

That is an **invariant test**: once a family is chosen, every product in the mandatory set must match that family.

### Test 4: Missing Mandatory Product

For the base `UiFactory`, `createCheckbox()` must return a valid Checkbox. If it returns `null`, `LoginScreen` reports `Missing Checkbox`.

This differs from attempting to use Slider on MacFactory: Slider is explicitly declared as an **optional capability** and rejected via a distinct exception. Tests should protect this distinction; if a factory were allowed to arbitrarily omit Button or Checkbox, Abstract Factory would no longer guarantee a complete product family as designed.

### Test 5: Invalid Configuration Must Fail Explicitly

Three cases to distinguish:

| Input | Error Type | Why No Silent Fallback? |
| --- | --- | --- |
| `"  "` | Blank configuration | Could be a miswritten configuration value |
| `"ANDROID"` | Unrecognized name | Could be a typo or a software version unaware of the variant |
| `"LINUX"` | Known variant but unregistered | User requested a capability the release does not yet provide |

**Defaulting when configuration is absent** is a separate policy. It does not mean permission to ignore a supplied yet invalid configuration.

## 8. What Does Testing Optional Products Mean?

The code using `SliderCapableFactory` illustrates the principle:

~~~java
UiFactory factory = choose("macos", registry);

if (factory instanceof SliderCapableFactory) {
    Slider slider =
            ((SliderCapableFactory) factory).createSlider();
    // Use Slider...
} else {
    // Business/UI policy: hide the feature or show a clear message.
}
~~~

Having the client check for an **extension capability** is intentional when a product type is genuinely optional. However, a consistent policy must be decided:

- **Hide the feature** if omitting Slider is acceptable?
- **Show disabled** with an explanation?
- **Refuse to open the screen** because Slider is mandatory for this screen?
- **Use a fallback widget** only when a verified equivalent exists?

The complete example chooses to **throw an explicit error** from `LoginScreen.slider()`. That is a valid policy for a screen requiring Slider; another application might proactively hide or disable the control.

Tests must assert the chosen policy itself, not merely check whether an exception occurs. For example, for an optional feature, verifying that the volume slider is hidden on macOS may be more appropriate than expecting an exception at the screen layer.

### When Product Support Is Mandatory

If both Windows and macOS must provide `Slider`, the contract changes to:

~~~java
interface UiFactory {
    Button createButton();
    Checkbox createCheckbox();
    Slider createSlider();
}
~~~

Now, `MacFactory` is no longer allowed to treat Slider as optional. Tests should verify that **every factory implements and creates a same-family Slider**, and catch build-time or startup errors when a provider fails to meet the contract.

Separating `SliderCapableFactory` is just an example illustrating **conditional capability**, not a mandatory rule of Abstract Factory.

## 9. Testing Configuration Without Leaking Global State

A common testing mistake is calling `System.setProperty("ui.platform", ...)` across multiple tests and forgetting to restore it. Because system properties are **JVM-wide state**, parallel tests can interfere with each other.

Bad example:

~~~java
System.setProperty("ui.platform", "MACOS");
// Test ...
// Forgot to restore the property.
~~~

A simpler approach is moving the string-parsing logic into a pure function:

~~~java
Platform chosen = parsePlatform("macos");
UiFactory factory = registry.select(chosen);
~~~

Tests can exercise the parser and registry directly without modifying global state. Only a small number of integration tests need to read real `System.getProperty`, saving/restoring the previous value or running in a separate JVM.

For applications reading config files or environment variables, the same principle applies: **separate reading the configuration source from normalization and selection**, keeping most tests simple, repeatable, and independent of the host runner environment.

## 10. Designing a Test Matrix for Each Release

With multiple platforms and product types, you can build a two-dimensional table:

| Scenario | Windows | macOS | Linux (unregistered) |
| --- | --- | --- | --- |
| Select factory by configuration | Succeeds | Succeeds | Reports unsupported |
| Create mandatory Button | WindowsButton | MacButton | No factory |
| Create mandatory Checkbox | WindowsCheckbox | MacCheckbox | No factory |
| Use optional Slider | Succeeds | Reports unsupported | No factory |
| Valid config name? | Yes | Yes | Yes |
| Factory actually registered? | Yes | Yes | No |

This table prevents two misconceptions:

1. **Testing all enum values does not mean every enum value must succeed.** Each variant can have different expectations depending on support status.
2. **Testing each product interface does not replace testing family uniformity.** `WindowsButton` and `MacCheckbox` can each pass individual tests, yet placing them together on the same screen is still wrong.

If the application expands from two families to three, add a Linux column and update expectations from "unregistered" to "supported" **once the Linux provider is complete and included in the release**.

### Additional Tests as the Number of Factories Grows

For registries with many providers, also test: duplicate ID registrations, providers returning `null`, providers returning factories reporting the wrong family, incompatible API versions, and plugin loading failures. These cases are especially valuable when using Java ServiceLoader, dependency injection, or standalone plugins.

Such tests belong at the **registry integration boundary**, not necessarily inside every screen unit test.

## 11. When a Negative Test Fails to Fail as Expected

Suppose a developer changes the selection logic to:

~~~java
// Anti-pattern: every variant other than Windows becomes macOS.
UiFactory factory = platform == Platform.WINDOWS
        ? new WindowsFactory()
        : new MacFactory();
~~~

Running with `Platform.LINUX` returns MacFactory. If the test suite checks only Windows/macOS, the bug slips through. However, the **known-but-unregistered** test will fail because it expects `UnsupportedVariantException`.

Similarly, if someone changes:

~~~java
public Checkbox createCheckbox() {
    return new MacCheckbox(); // inside WindowsFactory
}
~~~

Tests for `select(WINDOWS)` may still pass because the factory reports the Windows family. Yet **same-family screen** tests or **ConcreteFactory-specific** tests will catch the mistake.

Finally, if `MacFactory` is turned into a `SliderCapableFactory` yet `createSlider()` returns `null`, tests must report a **missing product in an advertised capability**, rather than reporting "macOS does not support Slider." Once a factory claims a capability, its implementation must fulfill it.

Intentionally introducing faults to check whether tests catch them is a useful form of **manual mutation testing** for learning. In large projects, this can be automated with mutation testing tools to evaluate the test suite's fault-detection strength.

## 12. Practical Test Implementation Checklist

When reviewing an Abstract Factory system, verify:

1. **Explicit contract:** which products are mandatory and which are optional?
2. **Explicit configuration policy:** what happens when missing, blank, misnamed, or unsupported?
3. **Separated parser and registry:** can they be tested without mutating global properties?
4. **Accurate support list:** based on registered providers, not conflated with all enum constants?
5. **Right factory selected:** does variant `X` return `X`'s factory?
6. **No family mixing:** does every concrete factory create all of its products from the same family?
7. **No missing mandatory products:** can creation methods return `null` or violate the contract with unexpected exceptions?
8. **Intentional handling of optionals:** do unsupported products produce clear messages or UI behavior?
9. **Diagnostic failure messages:** are variant name, product type, and supported list included?
10. **Integration tests:** when run with real config or plugins, does the supported list match the release?

A test suite with strong negative cases catches **routing bugs** and **contract violations** early, before users see wrong-platform UI or missing components.

## 13. Practice Exercises

**Exercise 1 — Adding Linux to the registry.** Implement `LinuxButton`, `LinuxCheckbox`, `LinuxFactory`, and register `LINUX`. Change the `"linux"` test from expecting an exception to verifying success, while ensuring Button/Checkbox belong to the right family. Do the Windows/macOS tests need to change?

**Exercise 2 — Blank configuration.** Replace the "absent config defaults to Windows" policy with a "required declaration" policy. Update the parser so `null` throws an error; write tests distinguishing `null`, `""`, and `"  "`.

**Exercise 3 — Factory returns the wrong family.** Intentionally change `MacFactory.createCheckbox()` to `new WindowsCheckbox()`. Predict which test fails and why. Explain why the `Checkbox` return type fails to prevent the bug.

**Exercise 4 — Adding a mandatory product.** Move Slider from `SliderCapableFactory` into `UiFactory`. Update every concrete factory and rewrite the tests. Why is the "Slider unsupported on macOS" test no longer appropriate?

**Exercise 5 — Unexpected configuration.** Consider `"macOS"`, `"  MACOS  "`, `"mac os"`, `"LINUX"`, and `"ANDROID"`. Classify each input as valid/supported, valid/unsupported, or invalid. Propose error messages suitable for a real product.

### Reflection Questions

- Why should the parser and registry be tested separately rather than testing only `main()`?
- Is an enum constant alone enough to conclude that a variant is supported?
- What is the difference between a factory **returning the wrong family** and a factory **lacking a provider**?
- When is failing to support a product type valid, and when is it a contract violation?
- Why is a passing test for `WindowsButton` insufficient to prove the entire Windows screen works?
- How can configuration be tested without calling `System.setProperty` repeatedly?

**Key takeaway:** To test Abstract Factory thoroughly, separate **valid variant names**, **registered variants**, **mandatory products per family**, and **optional capabilities**. Unsupported cases must have well-defined outcomes, and every selected factory must supply the exact product family it promised. Negative tests are essential to prove the system does not silently pick the wrong variant or accept invalid products.
