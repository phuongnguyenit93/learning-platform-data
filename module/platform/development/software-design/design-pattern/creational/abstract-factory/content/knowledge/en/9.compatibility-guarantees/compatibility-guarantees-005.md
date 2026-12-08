# Runtime Compatibility Checks When Dynamic Configuration or Plugins Cannot Be Verified at Compile Time

**Chapter:** Compatibility Guarantees  
**Topic:** `SOFTWARE_DESIGN_DESIGN_PATTERN_CREATIONAL_ABSTRACT_FACTORY` — Learning Abstract Factory in Design Patterns.

## Learning objectives

After this lesson, you will be able to:

- Explain the boundary between what the **Java compiler** guarantees and what can only be decided when a **factory is selected or loaded at runtime**.
- Identify the compatibility conditions to check when using Abstract Factory with dynamic configuration or a plugin system.
- Design a **pre-handoff verification step before delivering products to the client**: factory exists, matches family, products are complete, contract version is compatible, and shared rules are satisfied.
- Handle contract-violating plugins by failing clearly at the initialization boundary, avoiding building a screen with a mixed product set.
- Distinguish **metadata checks**, **contract tests**, **integration checks**, and **safety when loading plugin code**.

## 1. Why might compile-time checks not be enough?

Suppose a Java application has a settings screen containing two product types: `Button` and `Checkbox`. Each UI family is represented by a concrete factory: `LightUiFactory`, `DarkUiFactory`, or a factory supplied by an external plugin.

In a simple application, the composition root can pick a factory already known in source code:

```java
UiFactory factory = new DarkUiFactory();
Button button = factory.createButton();
Checkbox checkbox = factory.createCheckbox();
```

However, in systems with **dynamic configuration**, the theme name may come from a config file, environment variable, tenant, or user choice. In **plugin** systems, a `UiFactory` implementation may be registered at startup or loaded from a JAR that was not present when compiling the main application.

For example:

```text
application.theme = dark
plugins.enabled   = [light, dark, partner-theme]
                       |
                       v
             Registry / plugin loader
                       |
                       v
             UiFactory selected at runtime
                       |
                       v
            Button + Checkbox for the screen
```

At compile time for the main application, Java does not know for certain:

- What value `application.theme` will hold when the application actually runs.
- Whether a plugin is registered, or whether its code and dependencies can be loaded in the current environment.
- Whether a factory registered under `dark` **actually** creates two Dark products or merely returns products with valid interface types.
- Whether a plugin returns `null`, products from an older contract version, or products using incompatible rule sets.

This is a problem of **verifying compatibility when resolving dependencies at runtime**, not evidence that Abstract Factory lacks value. Abstract Factory still provides a stable contract so clients can swap an entire product family; when implementation sources change dynamically, the system must **validate the actual factory** before using it.

## 2. Compiler guarantees and runtime gaps

Suppose the application declares:

```java
interface Button {
    String render(String label);
}

interface Checkbox {
    String render(String label, boolean checked);
}

interface UiFactory {
    Button createButton();
    Checkbox createCheckbox();
}
```

For a **concrete class** that compiles cleanly and declares `implements UiFactory`, the compiler checks that it implements all required methods with compatible return types. If `createCheckbox()` is missing or returns a type incompatible with `Checkbox`, a standard concrete class will not compile.

However, the following factories **can still compile**:

```java
// Product classes are assumed to implement Button/Checkbox.
final class MixedDarkFactory implements UiFactory {
    public Button createButton() {
        return new DarkButton();
    }

    public Checkbox createCheckbox() {
        return new LightCheckbox(); // Valid type; wrong family for Dark.
    }
}

final class EmptyDarkFactory implements UiFactory {
    public Button createButton() {
        return new DarkButton();
    }

    public Checkbox createCheckbox() {
        return null; // Valid reference type; missing product.
    }
}
```

| Question to Answer | Java Compiler | Runtime Check |
| --- | --- | --- |
| Does the concrete factory have all `UiFactory` methods? | **Yes**, when the class is compiled and implements the interface properly. | No need to recheck just to confirm signatures already checked, though plugin loading errors must still be handled. |
| Does a config key like `dark` have a registered provider? | No. | **Yes**, registry lookup. |
| Does the provider load successfully and instantiate a factory? | Not guaranteed for dynamically loaded plugins. | **Yes**, checked at load/instantiation time. |
| Does `createCheckbox()` avoid returning `null`? | No. | **Yes**, check the result. |
| Do products genuinely belong to the `dark` family? | Not by default. | **Yes**, based on contract/metadata or observable behavior. |
| Does the plugin share the same protocol/behavioral contract version? | Incomplete, especially when compiled separately. | **Yes**, verify version/capabilities and run appropriate contract tests. |
| Are all UI behaviors and accessibility requirements correct? | No. | **Can only be assessed through proper testing and observation**; a single startup check is not enough. |

Note: saying a plugin “cannot be guaranteed at compile time” does not mean the plugin skipped compilation altogether. A plugin may have been compiled separately against an older version of the API; when loaded into the current application, it can still hit binary issues like `LinkageError` or fail to meet new semantic conventions. Runtime validation aims to catch conditions the application can inspect early, **not to replace binary and behavioral compatibility testing**.

## 3. Defining the compatibility contract before writing checks

A runtime check is meaningful only when “compatible” is clearly defined. For our UI example, we choose these conditions:

1. **Factory identity:** a factory fetched from the registry under the `dark` key must identify itself as the `dark` family. The registry must not silently fall back to another family when configuration is invalid.
2. **Completeness:** both `createButton()` and `createCheckbox()` return non-`null` objects.
3. **Family consistency:** `Button` and `Checkbox` carry the selected family identifier without mixing `dark` and `light`.
4. **Contract version:** the host requires `apiMajor = 1`; products matching the interface yet advertising an unsupported semantic version must be rejected.
5. **UI convention schema:** products support the `ui-tokens-v1` token format expected by the host; matching family names with an old or unrecognized schema are also rejected.
6. **Minimum behavior:** products respond to operations required by the client in a safe probe without returning empty data contrary to contract.

This is an **illustrative contract for this application**, not a universal rule mandated by Abstract Factory. Another piece of software might require a protocol version, locale, permissions, transaction scope, or other capabilities.

### “Same family” is necessary, not sufficient

Two plugins can both declare the `dark` family and `apiMajor = 1` yet render under completely different rules, or one plugin may have a bug in its disabled state. Incorrectly declared metadata can also fool checks. Therefore, bootstrap checks help **fail fast on detectable violations**; comprehensive correctness also requires contract tests, inspection of real components, and integration tests.

For example, if both products report `tokenSchema = "ui-tokens-v1"`, we only know they claim to use the same **token contract type**. We have not proven text contrast is sufficient or focus styling meets requirements. Proving that requires inspecting actual token data, UI states, and corresponding rules.

## 4. Placing the compatibility gate at the assembly boundary

Each screen should not read configuration, pick plugins, and verify compatibility on its own. Doing so scatters validation logic and allows some clients to skip checks.

In an architecture with a **composition root**, place the check in the initialization path:

```mermaid
flowchart TD
    Config["Runtime theme configuration"] --> Registry["Registry / plugin loader"]
    Registry --> Found{"Factory found?"}
    Found -->|No| Reject["Reject config / report error"]
    Found -->|Yes| Gate["Compatibility gate"]
    Gate --> Check{"Right family, complete products, version & conventions?"}
    Check -->|No| Reject
    Check -->|Yes| Bundle["ValidatedUi: Button + Checkbox"]
    Bundle --> Client["PreferencesScreen"]
```

**Principle:** only hand over a **validated product bundle** to the client. If one product has the wrong family, do not construct the screen with the remaining product in a “best-effort” mode. A system may have a fallback policy, but fallback must be **specified and executed for the whole family**, avoiding swapping just one component and causing family mixing.

With dynamically loaded plugins, authenticating/authorizing plugin sources, loading providers, and selecting factories occur at the application's outer boundary. The compatibility gate runs **before the client receives products**. When configuration changes at runtime, create and validate a new bundle before replacing the active one.

## 5. Complete Java example: checking a factory selected at runtime

The example below uses a `Map<String, Supplier<UiFactory>>` registry to **simulate runtime provider registration**. It does not physically load external JARs yet; the next section shows how to extend this to `ServiceLoader`. Everything sits in one file to run easily on Java 8.

Two standard families `light` and `dark` are accepted. Next, the program replaces the `dark` registration with faulty factories to demonstrate violations that **pass the compiler** yet are rejected by the compatibility gate.

Save the code to **`RuntimeCompatibilityDemo.java`**:

```java
import java.util.HashMap;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.function.Supplier;

// Metadata published by products according to the application's contract.
final class ProductContract {
    final String family;
    final int apiMajor;
    final String tokenSchema;

    ProductContract(String family, int apiMajor, String tokenSchema) {
        this.family = Objects.requireNonNull(family, "family");
        this.apiMajor = apiMajor;
        this.tokenSchema = Objects.requireNonNull(tokenSchema, "tokenSchema");
    }
}

// Two abstract products.
interface Button {
    ProductContract contract();
    String render(String label);
}

interface Checkbox {
    ProductContract contract();
    String render(String label, boolean checked);
}

// Abstract Factory: client does not need concrete product classes.
interface UiFactory {
    String familyId();
    Button createButton();
    Checkbox createCheckbox();
}

// Concrete products for illustration; a real app renders UI.
final class DemoButton implements Button {
    private final ProductContract info;

    DemoButton(ProductContract info) {
        this.info = Objects.requireNonNull(info, "info");
    }

    @Override
    public ProductContract contract() {
        return info;
    }

    @Override
    public String render(String label) {
        return "Button[" + info.family + "]: " + label;
    }
}

final class DemoCheckbox implements Checkbox {
    private final ProductContract info;

    DemoCheckbox(ProductContract info) {
        this.info = Objects.requireNonNull(info, "info");
    }

    @Override
    public ProductContract contract() {
        return info;
    }

    @Override
    public String render(String label, boolean checked) {
        return "Checkbox[" + info.family + "]: " + label
             + (checked ? " [x]" : " [ ]");
    }
}

// Two valid factories.
final class LightUiFactory implements UiFactory {
    private final ProductContract info =
            new ProductContract("light", 1, "ui-tokens-v1");

    public String familyId() {
        return "light";
    }

    public Button createButton() {
        return new DemoButton(info);
    }

    public Checkbox createCheckbox() {
        return new DemoCheckbox(info);
    }
}

final class DarkUiFactory implements UiFactory {
    private final ProductContract info =
            new ProductContract("dark", 1, "ui-tokens-v1");

    public String familyId() {
        return "dark";
    }

    public Button createButton() {
        return new DemoButton(info);
    }

    public Checkbox createCheckbox() {
        return new DemoCheckbox(info);
    }
}

// Wrong family: factory claims Dark, but Checkbox belongs to Light.
final class MixedDarkPluginFactory implements UiFactory {
    public String familyId() {
        return "dark";
    }

    public Button createButton() {
        return new DemoButton(new ProductContract("dark", 1, "ui-tokens-v1"));
    }

    public Checkbox createCheckbox() {
        return new DemoCheckbox(
                new ProductContract("light", 1, "ui-tokens-v1"));
    }
}

// Wrong version: both products advertise an old API major version.
final class LegacyDarkPluginFactory implements UiFactory {
    public String familyId() {
        return "dark";
    }

    public Button createButton() {
        return new DemoButton(new ProductContract("dark", 0, "ui-tokens-v1"));
    }

    public Checkbox createCheckbox() {
        return new DemoCheckbox(
                new ProductContract("dark", 0, "ui-tokens-v1"));
    }
}

// Missing product: Java permits returning null for a reference type.
final class NullDarkPluginFactory implements UiFactory {
    public String familyId() {
        return "dark";
    }

    public Button createButton() {
        return new DemoButton(new ProductContract("dark", 1, "ui-tokens-v1"));
    }

    public Checkbox createCheckbox() {
        return null;
    }
}

// Validated bundle; client does not pick or mix factories.
final class ValidatedUi {
    private final Button button;
    private final Checkbox checkbox;

    ValidatedUi(Button button, Checkbox checkbox) {
        this.button = Objects.requireNonNull(button, "button");
        this.checkbox = Objects.requireNonNull(checkbox, "checkbox");
    }

    String renderScreen() {
        return button.render("Save") + System.lineSeparator()
             + checkbox.render("Receive notifications", true);
    }
}

// Compatibility gate executed at the application initialization boundary.
final class RuntimeCompatibilityGate {
    private static final int SUPPORTED_API_MAJOR = 1;
    private static final String SUPPORTED_TOKENS = "ui-tokens-v1";

    private RuntimeCompatibilityGate() { }

    private static void ensure(boolean condition, String message) {
        if (!condition) {
            throw new IllegalStateException(message);
        }
    }

    private static void validateProduct(
            ProductContract info, String expectedFamily, String productName) {
        ensure(info != null, productName + " is missing metadata");
        ensure(expectedFamily.equals(info.family),
                productName + " belongs to family " + info.family
                + "; expected " + expectedFamily);
        ensure(info.apiMajor == SUPPORTED_API_MAJOR,
                productName + " API major " + info.apiMajor
                + "; expected " + SUPPORTED_API_MAJOR);
        ensure(SUPPORTED_TOKENS.equals(info.tokenSchema),
                productName + " does not support token schema: "
                + info.tokenSchema);
    }

    static ValidatedUi resolve(
            String requestedTheme,
            Map<String, Supplier<UiFactory>> providers) {
        Objects.requireNonNull(requestedTheme, "requestedTheme");
        Objects.requireNonNull(providers, "providers");
        String family = requestedTheme.trim().toLowerCase(Locale.ROOT);

        Supplier<UiFactory> provider = providers.get(family);
        if (provider == null) {
            throw new IllegalArgumentException(
                    "No provider for theme: " + family);
        }

        UiFactory factory = provider.get();
        ensure(factory != null, "Provider failed to create factory");
        ensure(family.equals(factory.familyId()),
                "Factory does not match registered family: " + factory.familyId());

        Button button = factory.createButton();
        Checkbox checkbox = factory.createCheckbox();
        ensure(button != null, "Button is null");
        ensure(checkbox != null, "Checkbox is null");
        validateProduct(button.contract(), family, "Button");
        validateProduct(checkbox.contract(), family, "Checkbox");

        // Hand over the bundle only after all checks pass.
        return new ValidatedUi(button, checkbox);
    }
}

public final class RuntimeCompatibilityDemo {
    private static void showRejected(
            String reason, String theme, Map<String, Supplier<UiFactory>> providers) {
        try {
            RuntimeCompatibilityGate.resolve(theme, providers);
            throw new AssertionError("Should have rejected: " + reason);
        } catch (IllegalArgumentException | IllegalStateException violation) {
            System.out.println("REJECT " + reason + ": "
                    + violation.getMessage());
        }
    }

    public static void main(String[] args) {
        // Simulate a registry configured at runtime.
        Map<String, Supplier<UiFactory>> providers = new HashMap<>();
        providers.put("light", LightUiFactory::new);
        providers.put("dark", DarkUiFactory::new);

        for (String theme : new String[] {"light", "dark"}) {
            ValidatedUi screen = RuntimeCompatibilityGate.resolve(theme, providers);
            System.out.println("ACCEPT " + theme);
            System.out.println(screen.renderScreen());
        }

        // Simulate other plugins replacing the provider registered under key dark.
        providers.put("dark", MixedDarkPluginFactory::new);
        showRejected("mixed", "dark", providers);

        providers.put("dark", LegacyDarkPluginFactory::new);
        showRejected("legacy", "dark", providers);

        providers.put("dark", NullDarkPluginFactory::new);
        showRejected("missing", "dark", providers);

        showRejected("unknown", "solarized", providers);
    }
}
```

### Compile and run

```bash
javac -encoding UTF-8 RuntimeCompatibilityDemo.java
java RuntimeCompatibilityDemo
```

Expected output:

```text
ACCEPT light
Button[light]: Save
Checkbox[light]: Receive notifications [x]
ACCEPT dark
Button[dark]: Save
Checkbox[dark]: Receive notifications [x]
REJECT mixed: Checkbox belongs to family light; expected dark
REJECT legacy: Button API major 0; expected 1
REJECT missing: Checkbox is null
REJECT unknown: No provider for theme: solarized
```

The failure cases are an **intentional part of the example**: the program still terminates normally because `showRejected(...)` catches the exceptions raised by the gate to print illustrative messages. In a real application, when a provider is invalid, bootstrap typically **halts initialization of the affected scope** and routes the error to controlled logging/configuration handling rather than swallowing the error and returning an unvalidated UI bundle.

### Why does the example create products only once?

`RuntimeCompatibilityGate.resolve()` invokes each `create...()` method once, validates **those exact instances**, and wraps them inside `ValidatedUi`. If it created sample products just to inspect them and then let the client call the factory again later, subsequent results could differ (stateful factory, plugin mutating config, or randomized logic). When products must be created on demand throughout the client's lifecycle, the application needs a **validated factory wrapper** that keeps enforcing checks on every creation, or stronger creation constraints inside the implementation.

A similar issue arises when the UI can switch themes while running: you must create and validate **the new bundle** before swapping out the entire old bundle, instead of replacing widgets one by one and leaving the screen in a mixed-family state.

## 6. From a simulated registry to real plugins with `ServiceLoader`

In Java, `ServiceLoader` can discover providers on the classpath/module path. An extensible design declares a dedicated **provider contract**:

```java
interface UiFactoryProvider {
    String id();
    UiFactory createFactory();
}
```

At the bootstrap boundary, provider-discovery code can follow this pattern:

```java
// Illustrative snippet for bootstrap integration, not a complete program.
Map<String, Supplier<UiFactory>> providers = new HashMap<>();
for (UiFactoryProvider discovered
        : java.util.ServiceLoader.load(UiFactoryProvider.class)) {
    String id = discovered.id().trim().toLowerCase(Locale.ROOT);
    if (id.isEmpty() || providers.putIfAbsent(id, discovered::createFactory) != null) {
        throw new IllegalStateException("Missing or duplicate plugin ID: " + id);
    }
}

ValidatedUi selected =
        RuntimeCompatibilityGate.resolve(configuredTheme, providers);
```

For `ServiceLoader` to discover external providers, the JAR must declare service metadata properly (`META-INF/services/...` on the classpath) or use the matching `provides ... with ...` clause in the Java module system. The provider must also meet visibility and instantiation requirements for the loading mechanism in use.

Key points to keep in mind:

- **Duplicate ID registrations** should be rejected or resolved by a clearly defined precedence policy; avoid letting discovery order accidentally decide the final theme.
- **Mismatched binary APIs** or malformed provider declarations can cause loading errors such as `ServiceConfigurationError` or `LinkageError` **before** `resolve()` runs. This is a distinct class of bootstrap failure requiring contextual error reporting.
- **`ServiceLoader` is not a security sandbox.** Loading a plugin class can execute plugin code. Apply source verification, deployment permissions, dependency audits, and security policies commensurate with trust levels; self-declared plugin metadata does not prove a plugin is safe.
- **`ServiceLoader` does not automatically resolve binary version differences.** If an API changes in a binary-incompatible way, packaging/release compatibility checks and a versioning strategy are required prior to runtime product checks.

The `ServiceLoader` snippet illustrates **one integration option**; not every application needs a plugin framework. With dynamic configuration where all factories are packaged inside the application, a registry or dependency injection container can suffice.

## 7. Designing version and capability policies

The example uses `apiMajor == 1` and `tokenSchema == "ui-tokens-v1"` as an **exact-match** policy. Real systems often need to distinguish:

| Compatibility Aspect | Example | Appropriate Check |
| --- | --- | --- |
| **Binary/API** | Which interface version was the plugin compiled against? | Artifact/metadata checks, dependency verification, loadability, integration tests; handle load errors. |
| **Semantic version/protocol** | Host requires major 2; plugin supports only major 1. | Reject or insert a proven adapter layer if supported. |
| **Capabilities** | Host needs `focus-visible`, but plugin does not advertise support. | Verify the required capability set; run contract tests for each capability. |
| **Family compatibility** | Button reports `dark`, Checkbox reports `light`. | Check all products against the family ID and specified invariants. |
| **Lifecycle** | Plugin creates a new product per call, while client assumes singleton. | Lifecycle contracts and tests under realistic usage scenarios. |
| **Configuration** | Requested theme is absent from the registry. | Fail fast or fall back as a whole family per documented policy. |

Do not assume minor versions are always compatible or that version strings “looking similar” suffice. Semver rules help only when teams **actually follow them** and back them with tests. When a plugin offers optional capabilities, negotiate based on **the capabilities the client requires** rather than checking a single version name.

Conceptual capability example when the contract adds a `capabilities()` method:

```java
// Assumes UiFactory provides capabilities() returning Set<String>.
// Set<String> required = new HashSet<>(Arrays.asList("focus-visible", "checked-state"));
// if (!factory.capabilities().containsAll(required)) {
//     throw new IllegalStateException("Plugin is missing required capabilities");
// }
```

This is **illustrative policy code**, not a snippet to copy into Section 5's program without modifying the interface. Capabilities advertised by a plugin must be backed by corresponding tests; checking capability names alone does not guarantee real behavior.

## 8. Runtime checks do not replace other test layers

A plugin or dynamic configuration system should combine multiple evaluation layers:

| Stage | Primary Checks | Bugs Caught |
| --- | --- | --- |
| **Build and compile** | Interfaces, implementations, and dependencies of modules present at build time. | Wrong method signatures, missing methods, type errors. |
| **Plugin packaging** | API version, metadata, dependencies, and loadability against supported host versions. | Bad JARs, binary errors, missing dependencies. |
| **Bootstrap / runtime gate** | Selected ID, factory presence, non-null products, matching family, valid schema/version. | Misconfiguration, missing providers, mixed families, wrong versions. |
| **Contract tests** | Implementations respond accurately to the specified behavioral suite. | Wrong state, broken semantics despite valid metadata. |
| **Integration / UI tests** | Real components work together on screen, including theme switches and resource errors. | Broken focus, state, lifecycle, accessibility, integration bugs. |
| **Operations** | Logs for plugin load/selection events, error alerts, safe rollback capability. | Issues triggered only by production configs or real data. |

In particular, do not validate merely by checking whether a class name contains `Dark` or checking `instanceof Button`. Those checks do not prove a product belongs to the right family or satisfies compatibility rules. Contract-driven metadata makes validation clearer; **actual behavior and compatibility** still require testing.

If `Button` and `Checkbox` are interfaces whose behavior varies with state, running once at bootstrap checks only the observed state. After a theme change or plugin update, existing objects do not automatically transform into products of the new family.

## 9. Common mistakes in dynamic compatibility checking

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| Assuming `implements UiFactory` guarantees the whole family is compatible | The factory can still return `null` or wrong-family products. | Validate each product and shared rules at runtime. |
| Letting every client fetch providers from the registry | Selection and validation logic scatter; family mixing becomes easy. | Resolve in the composition root and give clients a validated bundle. |
| Checking only factory ID without checking products | A factory declaring `dark` while returning a Light Checkbox still slips through. | Check every actual product in the family. |
| Treating version metadata as complete proof of behavior | Plugins can declare wrong metadata or have implementation bugs. | Combine with contract tests and integration tests. |
| Switching to Light only for a missing Dark Checkbox | Screen mixes components from two families. | If falling back, re-select and validate **the entire family**. |
| Validating sample instances while the client calls the factory again later | New products may differ from the validated samples. | Provide a validated bundle, or gate every creation call. |
| Changing themes gradually while a screen is live | Temporary incompatible states can occur. | Prepare a complete new bundle and swap via a consistent update policy. |
| Treating `ServiceLoader` as protection against untrusted plugins | Loading a class can execute external code. | Control plugin sources and enforce separate security processes. |
| Catching all `Throwable` and continuing execution | Masks serious failures and can keep a broken object graph alive. | Handle errors intentionally at bootstrap; halt or roll back the failed scope. |

## 10. Practice exercises

**Question 1.** Why does `MixedDarkPluginFactory` in Section 5 compile yet get rejected at runtime?

**Suggested answer:** `DemoCheckbox` is still a `Checkbox`, so the method signature is type-correct. The compatibility gate detects that the Checkbox's metadata carries the `light` family while configuration requires `dark`.

**Question 2.** Why can a plugin returning two products of the right `dark` family still be rejected?

**Suggested answer:** A product could be missing, use an unsupported major version, lack a required schema/capability, or fail behavioral contract rules. Matching the family solves only part of compatibility.

**Question 3.** When configuration requests `solarized` and the registry has no provider, should every screen fall back to `light` on its own?

**Suggested answer:** Individual clients should not fall back independently. If the application supports fallback, define the policy at the initialization boundary: select a complete alternative family, validate that entire family, log/record the reason for the choice, and deliver a consistent bundle to clients.

**Question 4.** If a plugin passes bootstrap validation, can all UI integration tests be skipped?

**Suggested answer:** No. A runtime gate checks only the programmed invariants and observed objects/states. Real UIs have many states, interactions, and accessibility requirements that still need verification.

**Hands-on A.** Add `WrongSchemaDarkPluginFactory` to the example, returning `ProductContract("dark", 1, "ui-tokens-v0")` for both products. Replace the `dark` registration with this factory and predict the gate's message. Then restore `DarkUiFactory` and confirm it is accepted.

**Hands-on B.** Update `RuntimeCompatibilityGate.resolve()` to accept a set of required capabilities once `UiFactory` publishes capabilities. Test a plugin missing `focus-visible`. Accept only when the plugin provides the required capabilities and a contract test verifies the corresponding behavior.

**Hands-on C.** Suppose a factory can create new products on every user event. Explain why validating only the first product is insufficient; propose a wrapper that validates every newly created result, or design the client to use a screen-scoped validated bundle.

## Conclusion

When **configuration is selected at runtime** or an **Abstract Factory comes from a plugin**, the compiler still protects the type contract of properly compiled code, yet cannot guarantee that **the provider actually exists, loads cleanly, returns a complete same-family product set, and meets the application's compatibility rules**. A **compatibility gate at the initialization boundary** should check IDs, products, version/schema metadata, and baseline conditions before handing the product bundle to the client. This validation enables fail-fast error detection and prevents family mixing; it must be paired with binary checks, contract tests, integration tests, and secure plugin-loading policies to achieve the reliability needed for production systems.
