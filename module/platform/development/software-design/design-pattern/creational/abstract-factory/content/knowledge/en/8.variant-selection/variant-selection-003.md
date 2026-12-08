# Using an Enum and a Registry to Manage the List of Supported Variants

> **Chapter:** Variant Selection  
> **Module:** `SOFTWARE_DESIGN_DESIGN_PATTERN_CREATIONAL_ABSTRACT_FACTORY` — Learning Abstract Factory in Design Patterns.  
> **Goal:** Use an `enum` to identify variants in a type-safe manner, use a *registry* to manage variants that can actually be instantiated, and select the right `AbstractFactory` before creating products of the same family.

## 1. The Problem: Multiple Variants Exist, but Not All Are Ready

Suppose a desktop application uses the **Abstract Factory** pattern to provide UI components per operating system:

| UI Variant | Button | Checkbox | Factory |
| --- | --- | --- | --- |
| Windows | `WindowsButton` | `WindowsCheckbox` | `WindowsFactory` |
| macOS | `MacButton` | `MacCheckbox` | `MacFactory` |
| Linux (planned) | `LinuxButton` | `LinuxCheckbox` | `LinuxFactory` |

The login screen only needs to call:

~~~java
GUIFactory factory = /* factory selected at startup */;
Button button = factory.createButton();
Checkbox checkbox = factory.createCheckbox();
~~~

When a screen uses **the same concrete factory**, both Button and Checkbox belong to one **product family**. The next question is **which factory to choose** when the application runs.

In the current release, the product implements Windows and macOS, but does **not** yet provide Linux. The application needs to:

1. Receive the platform selection from configuration or the runtime environment.
2. Know the exact list of **currently supported** variants.
3. Select the concrete factory matching the requested variant.
4. Report clearly if a variant is not yet supported, instead of silently using another factory.
5. Keep screen code depending on `GUIFactory`, without choosing concrete classes itself.

This is a fitting scenario to combine **enum + registry** at the application's *composition root*.

## 2. Distinguishing Enum, Registry, and Abstract Factory

The three components solve three different responsibilities:

| Component | Responsibility | Example |
| --- | --- | --- |
| `enum Platform` | Identify **variant names known in the source code** | `WINDOWS`, `MACOS`, `LINUX` |
| `FactoryRegistry` | Store mappings from variants to **currently registered** factory creators | `WINDOWS → WindowsFactory::new` |
| `GUIFactory` | Define how to create **product types of the same family** | `createButton()`, `createCheckbox()` |

**An enum is not synonymous with the list of supported variants.** A `LINUX` value can exist in the enum for roadmap planning, yet if a complete `LinuxFactory` is not ready, the registry should not allow selecting Linux.

Conversely, merely adding `LinuxFactory` to the project does not mean the application is ready: the startup code must also register and test that variant.

Example:

~~~java
enum Platform {
    WINDOWS,
    MACOS,
    LINUX
}
~~~

An enum lets the compiler check values within a defined domain, integrates cleanly with `switch` or `EnumMap`, and avoids typos such as `"WINODWS"` when passing strings across code layers. However, an enum is a **set of names defined at compile time**; adding a brand-new value typically requires modifying source code and redeploying the application.

## 3. Why Not Select a Factory with Conditionals in Every Screen?

A naive approach is placing conditionals in business code:

~~~java
GUIFactory factory;

if (platform == Platform.WINDOWS) {
    factory = new WindowsFactory();
} else {
    factory = new MacFactory();
}
~~~

The snippet above hides a policy bug: every value other than `WINDOWS`, including `LINUX`, is treated as macOS. The application could render the wrong UI without reporting an error.

Another variation is writing `switch` statements in many screens. Even if each `switch` is correct, all those locations must be updated whenever an operating system is added or deprecated.

A better structure is:

- **One selection point** for the factory by variant during application startup.
- **One registration list** stating which variants have valid factories.
- **One shared contract** `GUIFactory` so screen code does not need to know Windows or macOS.

> For a small application with only a few fixed variants, **a single centralized `switch` function** can still suffice. A registry becomes useful when you need to query the supported list, enable/disable a subset of variants via configuration, manage factory providers, or extend registration later.

## 4. Designing the Variant Selection Flow

~~~mermaid
flowchart TD
    A["Configuration / OS"] --> B["Convert input to Platform"]
    B --> C["FactoryRegistry"]
    C --> D{"Variant registered?"}
    D -->|Yes| E["Retrieve factory provider"]
    E --> F["Create a GUIFactory"]
    F --> G["Pass factory to screen"]
    G --> H["createButton()"]
    G --> I["createCheckbox()"]
    D -->|No| J["Report unsupported variant"]
~~~

To ensure products on a screen belong to the same family, **select the factory once** and pass that factory into the screen. Do not look up the registry separately every time a Button or Checkbox is created; doing so can easily cause part of the UI to use a new configuration while another part still uses the old one.

Invariants that should be maintained:

~~~text
requestedPlatform must be in registeredPlatforms

selectedFactory = registry.createFactory(requestedPlatform)

button = selectedFactory.createButton()
checkbox = selectedFactory.createCheckbox()

family(button) = family(checkbox) = requestedPlatform
~~~

`family(...)` is notation expressing the same-family constraint; it does not have to be an actual method on the product. The Abstract Factory pattern creates a central place to enforce that constraint, while the development team must ensure every concrete factory returns products of its own family.

## 5. Choosing Data Structures: EnumMap and Supplier

For enum keys, Java provides `EnumMap<Platform, ...>`. This is a natural choice for mapping from `Platform` to a factory provider:

~~~java
Map<Platform, Supplier<GUIFactory>> providers =
        new EnumMap<>(Platform.class);

providers.put(Platform.WINDOWS, WindowsFactory::new);
providers.put(Platform.MACOS, MacFactory::new);
~~~

`Supplier<GUIFactory>` is a functional interface with a `get()` method. With `WindowsFactory::new`, each call to `get()` creates a new `WindowsFactory`.

This separates two moments in time:

1. **Registration**: declaring how to create the factory for each platform when the application starts.
2. **Selection**: once the platform is known, invoking the corresponding provider to create a factory for the screen or usage scope.

You can store `Map<Platform, GUIFactory>` directly if factories have no mutable state and are intentionally shared as single instances. Using `Supplier` is advantageous when you need lazy instantiation, separate instances, or integration with dependency injection. **A `Supplier` does not automatically make the registry thread-safe**; state of the created objects must still be managed according to actual requirements.

## 6. Complete Java Example: Enum + Registry + Abstract Factory

The following example has an enum with three variant names, while the registry registers only the two ready factories. GUI products are simulated by returning strings, so no GUI library is needed to observe the output.

Save the entire code to `VariantSelectionDemo.java`:

~~~java
import java.util.Collections;
import java.util.EnumMap;
import java.util.EnumSet;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.function.Supplier;

public class VariantSelectionDemo {

    enum Platform {
        WINDOWS, MACOS, LINUX
    }

    // Product interfaces
    interface Button {
        String render();
    }

    interface Checkbox {
        String render();
    }

    // Abstract Factory: creates an entire UI family
    interface GUIFactory {
        Button createButton();
        Checkbox createCheckbox();
    }

    static final class WindowsButton implements Button {
        @Override
        public String render() {
            return "[Windows] Button";
        }
    }

    static final class WindowsCheckbox implements Checkbox {
        @Override
        public String render() {
            return "[Windows] Checkbox";
        }
    }

    static final class MacButton implements Button {
        @Override
        public String render() {
            return "[macOS] Button";
        }
    }

    static final class MacCheckbox implements Checkbox {
        @Override
        public String render() {
            return "[macOS] Checkbox";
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

    static final class FactoryRegistry {
        private final EnumMap<Platform, Supplier<GUIFactory>> providers =
                new EnumMap<>(Platform.class);

        FactoryRegistry(Map<Platform, Supplier<GUIFactory>> registrations) {
            Objects.requireNonNull(registrations, "registrations");

            registrations.forEach((platform, supplier) -> {
                Objects.requireNonNull(platform, "platform");
                Objects.requireNonNull(supplier, "supplier");
                providers.put(platform, supplier);
            });

            if (providers.isEmpty()) {
                throw new IllegalArgumentException(
                        "At least one platform must be registered");
            }
        }

        // Returns an externally unmodifiable copy.
        Set<Platform> supportedPlatforms() {
            return Collections.unmodifiableSet(
                    EnumSet.copyOf(providers.keySet()));
        }

        GUIFactory createFactory(Platform platform) {
            Objects.requireNonNull(platform, "platform");

            Supplier<GUIFactory> supplier = providers.get(platform);
            if (supplier == null) {
                throw new IllegalArgumentException(
                        "Unsupported platform: " + platform
                                + "; supported: " + supportedPlatforms());
            }

            return Objects.requireNonNull(
                    supplier.get(), "Factory provider returned null");
        }
    }

    // Composition root: register only variants that already have a factory.
    static FactoryRegistry initializeRegistry() {
        Map<Platform, Supplier<GUIFactory>> registrations =
                new EnumMap<>(Platform.class);

        registrations.put(Platform.WINDOWS, WindowsFactory::new);
        registrations.put(Platform.MACOS, MacFactory::new);
        // LINUX is not registered yet because the Linux family is not fully implemented.

        return new FactoryRegistry(registrations);
    }

    // Client knows only Abstract Factory and product interfaces.
    static void showLoginScreen(GUIFactory factory) {
        Button loginButton = factory.createButton();
        Checkbox rememberLogin = factory.createCheckbox();

        System.out.println(loginButton.render());
        System.out.println(rememberLogin.render());
    }

    public static void main(String[] args) {
        FactoryRegistry registry = initializeRegistry();

        System.out.println("Supported: " + registry.supportedPlatforms());

        showLoginScreen(registry.createFactory(Platform.WINDOWS));
        showLoginScreen(registry.createFactory(Platform.MACOS));

        // Intentionally test a variant present in the enum but not yet supported.
        try {
            registry.createFactory(Platform.LINUX);
        } catch (IllegalArgumentException ex) {
            System.out.println(ex.getMessage());
        }
    }
}
~~~

Use JDK to compile and run:

~~~bash
javac VariantSelectionDemo.java
java VariantSelectionDemo
~~~

Expected output:

~~~text
Supported: [WINDOWS, MACOS]
[Windows] Button
[Windows] Checkbox
[macOS] Button
[macOS] Checkbox
Unsupported platform: LINUX; supported: [WINDOWS, MACOS]
~~~

Observe the following points:

- `Platform.LINUX` is a valid **enum** value but has **no provider** in the registry.
- `supportedPlatforms()` returns the **actually registered list**, not simply `Platform.values()`.
- `createFactory()` returns a `GUIFactory`; the client does not need to instantiate `WindowsButton` or `MacCheckbox` directly.
- All products in each call to `showLoginScreen(...)` come from **one selected factory**.
- When encountering an unsupported variant, the registry throws an error containing information about valid choices. The `try/catch` in `main` only illustrates the output; a real application may halt startup or display an appropriate configuration message.

## 7. Selecting a Variant from External Configuration

In practice, the platform may come from a configuration file, environment variable, command-line argument, or user choice. These sources usually supply **strings**, whereas the registry requires `Platform`.

Convert and validate at the **system boundary**, before handing the enum to the rest of the application:

~~~java
import java.util.Locale;
import java.util.Objects;

static Platform parsePlatform(String raw) {
    Objects.requireNonNull(raw, "raw");

    try {
        return Platform.valueOf(
                raw.trim().toUpperCase(Locale.ROOT));
    } catch (IllegalArgumentException ex) {
        throw new IllegalArgumentException(
                "Unknown platform name: " + raw, ex);
    }
}
~~~

Example:

~~~java
String raw = "windows"; // Read from configuration
Platform requested = parsePlatform(raw);

FactoryRegistry registry = initializeRegistry();
GUIFactory factory = registry.createFactory(requested);
showLoginScreen(factory);
~~~

Here there are **two distinct kinds of errors** that should be reported clearly:

| Input | Step Where Error Occurs | Meaning |
| --- | --- | --- |
| `"winodws"` | `parsePlatform()` | Variant name is not in the enum |
| `"linux"` | `createFactory()` | Valid name, but the application has not registered support yet |
| `"macos"` | No error | Valid name and registered |
| `"windows"` | No error | Valid name and registered |

Do not automatically turn an unsupported value into Windows or macOS unless the product has an explicit *fallback* policy. Silent fallback can hide misconfiguration and cause the UI to diverge from expectations. If fallback is needed, specify exactly when it is used, display an appropriate message, and test that scenario.

### Why Pass the Factory into the Client?

A screen does not need to know the enum name or look up the registry:

~~~java
final class LoginScreen {
    private final Button loginButton;
    private final Checkbox rememberLogin;

    LoginScreen(GUIFactory factory) {
        this.loginButton = factory.createButton();
        this.rememberLogin = factory.createCheckbox();
    }

    void show() {
        System.out.println(loginButton.render());
        System.out.println(rememberLogin.render());
    }
}
~~~

The startup point performs the selection **once**, then passes `GUIFactory` to where it is needed. This lets you change how variants are configured and selected without editing screen-rendering code, and makes it easy to substitute a fake factory in tests.

## 8. Adding or Temporarily Disabling Variant Support

### When Adding Linux Support

Suppose the team finishes `LinuxButton`, `LinuxCheckbox`, and `LinuxFactory`, where creation methods return Linux products. The change at the registration point is:

~~~java
registrations.put(Platform.LINUX, LinuxFactory::new);
~~~

If `LINUX` is already in the enum, no new enum constant is needed. However, you must verify that **every product type** in the `GUIFactory` contract is implemented by `LinuxFactory` and works properly.

With the registry above, `supportedPlatforms()` will automatically include Linux in the supported list once registered. Because the client only receives `GUIFactory`, it needs no new branch to pick each Button or Checkbox.

### When Temporarily Disabling a Variant

If the current release does not permit Linux, simply **do not register** `LINUX` in the deployed registry. The enum can still retain the value; the registry decides the set ready for use.

This is also why two separate concepts can be needed:

- **Known variants:** all values of `Platform.values()`.
- **Supported variants:** the actual keys in `FactoryRegistry.supportedPlatforms()`.

A product with multiple distributions or phased feature rollouts often benefits from this separation.

### The Registry Should Be Immutable After Initialization

In the example, the constructor **copies the registration entries** into an internal `EnumMap`, and the registry **exposes no public methods to add or remove entries** afterward. Therefore, external code cannot accidentally alter the factory selection table while screens are running.

If the system genuinely needs to change supported configuration at runtime, you must explicitly design consistent switching, synchronized access, and lifecycle handling for screens that already received an old factory. Do not casually turn a simple registry into a global mutable state store editable from anywhere.

## 9. Registration Rules: Complete, Unique, and Diagnosable

A registry helps centralize variant selection, yet three requirements still need checking at startup.

**First, family completeness:** every provider must return a concrete factory capable of creating **all product types in `GUIFactory`** belonging to the right family. Registering `LinuxFactory` when only `LinuxButton` exists without `LinuxCheckbox` is incomplete.

**Second, no duplicate registrations:** if multiple modules contribute providers, calling `put(...)` can **overwrite** an earlier provider without warning. When designing a dynamic registration flow, you can use:

~~~java
static void registerUnique(
        Map<Platform, Supplier<GUIFactory>> target,
        Platform platform,
        Supplier<GUIFactory> supplier) {
    Objects.requireNonNull(target);
    Objects.requireNonNull(platform);
    Objects.requireNonNull(supplier);

    if (target.putIfAbsent(platform, supplier) != null) {
        throw new IllegalStateException(
                "Duplicate platform registration: " + platform);
    }
}
~~~

The `registrations.put(...)` statements in the complete example in Section 6 are written statically in one place and have no duplicates. `registerUnique(...)` is more helpful when there are multiple registration sites or a provider-loading mechanism.

**Third, errors must carry context:** error messages should indicate the requested variant and the supported variants. You can add error codes or configuration-fix hints depending on the application. End users do not need to see Java class names; technical details belong in diagnostic logs.

### Do Not Confuse a Registry with a System-Wide Service Locator

A registry should serve only **dependency selection at startup or configuration time**. If every screen queries a global registry to fetch objects on demand, screen dependencies become obscured, harder to test, and harder to keep consistent in variant state. Passing `GUIFactory` through the constructor is a cleaner direction.

## 10. Testing Variant Selection Behavior

You need to test **registration rules** and **same-family products**. For the Section 6 example, you can add the following checks in a test class or verification code:

~~~java
FactoryRegistry registry = initializeRegistry();

if (!registry.supportedPlatforms().equals(
        EnumSet.of(Platform.WINDOWS, Platform.MACOS))) {
    throw new AssertionError("Unexpected supported variants");
}

GUIFactory windows = registry.createFactory(Platform.WINDOWS);
if (!(windows.createButton() instanceof WindowsButton)
        || !(windows.createCheckbox() instanceof WindowsCheckbox)) {
    throw new AssertionError("Windows factory mixes product families");
}

GUIFactory mac = registry.createFactory(Platform.MACOS);
if (!(mac.createButton() instanceof MacButton)
        || !(mac.createCheckbox() instanceof MacCheckbox)) {
    throw new AssertionError("macOS factory mixes product families");
}

try {
    registry.createFactory(Platform.LINUX);
    throw new AssertionError("LINUX should be unsupported");
} catch (IllegalArgumentException expected) {
    // Expected: LINUX is in the enum but not registered yet.
}
~~~

These `instanceof` checks are appropriate when **testing concrete factories**, where you intentionally verify product families. Regular client code should still depend only on the product interfaces.

Minimum test suite:

| Scenario | Expected Result |
| --- | --- |
| Select Windows | Windows factory, Windows Button/Checkbox |
| Select macOS | macOS factory, macOS Button/Checkbox |
| Request unregistered Linux | Clear error, no silent fallback |
| Read invalid enum name from config | Report invalid variant name |
| Registry has no entries | Reject registry initialization |
| Duplicate registration via `registerUnique` | Report error at registration time |
| Add complete Linux provider | Supported list includes Linux; client unchanged |

You can additionally test that `supportedPlatforms()` prevents external code from modifying the variant set, and that a `Supplier` returning `null` is caught explicitly.

## 11. Limitations of Enum + Registry and Alternatives

| Scenario | Suitable Approach | Notes |
| --- | --- | --- |
| Two fixed variants, no need to list capabilities | A centralized `switch` function | Simpler than a registry |
| Many enum values, only a subset implemented in the release | `EnumMap<Platform, Supplier<GUIFactory>>` | Clearly separates known and supported variants |
| Need to load providers at startup across modules | Registry built from provider list with duplicate checks | Still requires same-family consistency rules |
| External plugins allowed to introduce **brand-new variant names** unknown to core | Open identifier key, such as normalized string or value object | A closed enum cannot represent new values without editing core code |
| Only changing colors, fonts, and spacing of the same widget set | Theme / stylesheet | Not necessarily needing multiple concrete factories |

A registry is a **lookup and selection mechanism**, not a replacement for Abstract Factory. After the registry selects the right `GUIFactory`, that factory still has to create Button, Checkbox, and other product types **of the same family**.

For true dynamic plugins, `ServiceLoader` or a module-loading mechanism can discover providers; however, if plugins can bring completely new names, a precompiled enum may not work as the sole key. Before designing a dynamic mechanism, determine whether extensibility means **enabling/disabling an existing enum set** or **adding new variant names at runtime**.

## 12. Practice Exercises

**Exercise 1 — Add Linux.** Implement `LinuxButton`, `LinuxCheckbox`, and `LinuxFactory` in the example. Then register `Platform.LINUX`, rerun the program, and verify both the supported list and the output of both Linux products.

**Exercise 2 — Invalid configuration.** Write a function accepting `"macos"`, `"linux"`, and `"maccos"`. Distinguish valid/supported input, valid/unsupported input, and invalid enum names. Avoid turning all errors into Windows.

**Exercise 3 — Detect duplicate registration.** Replace the `put` calls during initialization with `registerUnique`. Try registering two providers for `WINDOWS` and explain why failing early is better than silently overwriting.

**Exercise 4 — Place responsibilities correctly.** Consider two designs:

~~~text
A. LoginScreen receives Platform, looks up a global Registry itself,
   and creates Button and Checkbox.

B. Startup code looks up the Registry once,
   passing GUIFactory into LoginScreen via constructor.
~~~

Design **B** is usually more suitable when you want explicit dependencies and a stable UI family within the screen. Describe an exceptional case where Design A might still be intentionally chosen, and how to control platform changes while the screen already exists.

### Self-Check Questions

1. Why is `Platform.values()` not always the list of supported variants?
2. Why should the registry return only `GUIFactory`, rather than returning individual Button and Checkbox products from different sources?
3. What roles do `EnumMap` and `Supplier` play?
4. What happens when a variant name is valid in the enum but no factory is registered?
5. When does an enum become a limitation for a plugin ecosystem?
6. Why does keeping the registry at startup and injecting the factory into the client make testing easier?

**Remember:** the **enum** describes the domain of variant names known in code, the **registry** describes the set of variants **ready to be selected**, and **Abstract Factory** guarantees creating a unified product family after selection. Separating these three responsibilities keeps variant management transparent, reports errors in the right place, and keeps screen code focused on its behavior.
