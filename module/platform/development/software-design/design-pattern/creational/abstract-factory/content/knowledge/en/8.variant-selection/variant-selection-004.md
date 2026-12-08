# Detecting Invalid Configuration and Deciding Between Fail-Fast and Default Fallback

## 1. Why Does Variant Selection Require Configuration Validation?

In **Abstract Factory**, an application typically selects a **concrete factory** based on configuration, then uses that factory to create same-family products. For example, a theme setting `APP_THEME=dark` may lead to `DarkUIFactory`, creating both `DarkButton` and `DarkDialog`.

This process appears simple:

~~~java
UIFactory factory = darkMode
        ? new DarkUIFactory()
        : new LightUIFactory();
~~~

However, if `darkMode` comes from an external configuration string, the critical question is: **is that string actually valid?**

Consider the following code:

~~~java
String raw = System.getenv("APP_THEME");
UIFactory factory = "dark".equalsIgnoreCase(raw)
        ? new DarkUIFactory()
        : new LightUIFactory();
~~~

When `APP_THEME=drak` (a typo), the program silently selects the Light theme. Operators think they deployed Dark, while the application runs with a different configuration than intended. For a more critical choice such as a payment provider or storage format, silently selecting the wrong variant can cause severe errors.

**The job of variant selection** is not just mapping `dark → DarkUIFactory`. It must also:

1. Read the right configuration source and determine whether a value was provided.
2. Distinguish **missing configuration**, **blank configuration**, **unsupported configuration**, and **valid configuration**.
3. Decide according to an explicit policy: **fail fast** or **fall back to a default variant**.
4. Select **one consistent factory for the entire product family**, after configuration has been processed.
5. Leave appropriate diagnostic information if misconfiguration occurs.

This lesson belongs to the **Variant Selection** chapter of the **Abstract Factory** topic in *Creational Design Patterns*. Its focus is detecting invalid configuration and building deliberate handling policies in Java.

## 2. Correctly Identifying Configuration States

Suppose the application supports two UI families, `light` and `dark`, with `light` as the default when the user **does not specify** a theme.

| `APP_THEME` Input | Classification | Reasonable Interpretation |
| --- | --- | --- |
| Absent (`null` when reading env var) | **Missing** | User did not choose; if the option is not required, default may apply |
| `"light"` | **Valid** | Select Light |
| `"dark"` | **Valid** | Select Dark |
| `" DARK "` | **Valid after normalization** | Trim leading/trailing whitespace and normalize letter case |
| `""` or `"   "` | **Blank** | A value was supplied without naming a variant; treated as invalid configuration in this lesson's design |
| `"drak"` | **Unsupported** | Likely a typo; should report an error or fall back with a warning |
| `"blue"` | **Unsupported** | No corresponding factory exists in this application version |
| `"light,dark"` | **Malformed** | One setting must select one family, not a list |

**Missing** and **blank** can carry different meanings. If `APP_THEME` is optional, not setting a value can mean "use default." Yet setting it to an empty string can indicate a bug in a deployment script, so it should be detected rather than implicitly treating every unfamiliar string as Light.

This is **a rule of this example**, not a mandate of Abstract Factory itself. If business rules define a blank value as equivalent to "unset," that should be documented in the configuration contract and applied consistently. If `APP_THEME` is a required field, even `null` must be treated as invalid.

### 2.1. Normalize Just Enough—Do Not Guess on Behalf of the User

For a typical theme name, you can normalize as follows:

~~~java
String normalized = raw.trim().toLowerCase(java.util.Locale.ROOT);
~~~

`trim()` strips leading and trailing ASCII whitespace characters, and `toLowerCase(Locale.ROOT)` applies stable rules independent of the host machine's default locale.

Then compare **exactly** against `"light"` and `"dark"`. Do not use rules like `contains("dark")` or `startsWith("dark")` to "fix" configuration: they can accept values that were never supported.

If the application intentionally supports aliases, such as `"night"` as another name for `"dark"`, explicitly record the alias in the accepted value set and test it. An alias is a **configuration API convention**, not a reason to accept arbitrary similar-looking strings.

### 2.2. Lexically Valid Configuration That Is Unavailable at Runtime

Not every error is an unfamiliar value. For instance, `APP_THEME=dark` is in the valid list, yet the deployed application build **does not package `DarkUIFactory`**. In that case, the configuration is **syntactically valid but unsupported by the runtime**.

Factory selection needs to check both:

- **Configuration validity:** the value corresponds to a defined variant.
- **Deployment availability:** a concrete factory exists for that variant along with its required dependencies.

If a factory cannot be created due to a program bug, dependency failure, or missing implementation, do not automatically handle it as a typo in the theme name. That may be a deployment error requiring separate reporting.

## 3. Two Policies for Handling Invalid Configuration

When input is invalid, the two common approaches are **failing fast** and **falling back to a default variant**.

### 3.1. Fail Fast: Abort Initialization and Report Misconfiguration

In strict mode (*strict / fail fast*), an invalid value causes initialization to fail before creating dependent components.

~~~text
APP_THEME=drak
→ Check: not in {light, dark}
→ Error: APP_THEME must be 'light' or 'dark'
→ Do not create GUIFactory, do not launch screen
~~~

Benefits:

- Detects misconfiguration at the source, avoiding silently running with an unintended variant.
- Enables automated deployments to detect failure via error output and a **non-zero exit code**.
- Fits configurations that must be exact to guarantee behavior, compatibility, or system constraints.

Cost: the application cannot start even though a working default variant exists. This is intentional when running with the wrong configuration is riskier than stopping to fix it.

### 3.2. Fallback: Use Default, but with Policy and Traceability

In fallback mode, the application may continue with a published default variant:

~~~text
APP_THEME=drak
→ Check: invalid
→ [WARN] Invalid APP_THEME; using default variant 'light'
→ Select LightUIFactory
→ Create all GUI products of the Light family
~~~

Fallback is appropriate when:

- The variant is an **experience preference**, such as display theme.
- A **safe and user-acceptable** default exists.
- Running with the default causes less harm than failing to start the application.
- Warnings can be monitored and the misconfiguration can be corrected.

Fallback **does not mean swallowing errors**. If defaulting on an invalid value, emit logs or diagnostic signals so operations teams do not miss the misconfiguration.

Do not casually fall back for data-partitioning configs, security parameters, payment providers, or protocols with strict compatibility requirements. Selecting the wrong product family in those domains can be more dangerous than refusing to start.

### 3.3. Decision Matrix

| Scenario | Typically Appropriate Policy | Reason |
| --- | --- | --- |
| Light/Dark theme is optional and not provided | Default to Light per spec | This is not necessarily an error |
| Theme is provided but misspelled, in dev environment | Fail fast | Catch config errors immediately |
| Theme typo in an app that must keep serving users | Fallback with warning, if permitted | Maintain baseline user experience |
| Wrong payment provider selected | Usually fail fast | Avoid executing on an unintended processing path |
| Required secret or certificate missing | Fail fast | No safe default exists |
| Selected factory fails to initialize due to bug or dependency | Report appropriate technical error | Do not confuse deployment errors with theme typos |
| The `strict/fallback` policy setting itself is misspelled | Fail fast | Never silently alter the error-handling policy |

**Principle:** base fallback decisions on **business risk and operational commitments**, not on which `if/else` is more convenient to write.

## 4. Where Should Validation Live in an Abstract Factory Architecture?

A clear separation of responsibilities is:

~~~mermaid
flowchart TD
    Source["Read CLI / ENV / config file"] --> Parse["Normalize and validate variant"]
    Parse --> Valid{"Valid value?"}
    Valid -->|Yes| Theme["Theme: LIGHT or DARK"]
    Valid -->|No| Policy{"Error policy?"}
    Policy -->|Fail fast| Error["Report error and abort startup"]
    Policy -->|Fallback| Warning["Warn, use default Theme"]
    Warning --> Theme
    Theme --> Selector["Select a concrete GUIFactory"]
    Selector --> Client["Client receives GUIFactory"]
    Client --> Products["Create same-family Button + Dialog"]
~~~

This can be divided into four boundaries:

1. **Configuration source:** reads strings from command-line arguments, environment variables, or a config system.
2. **Configuration resolver:** converts strings into a **type-safe** value—such as enum `Theme.LIGHT` / `Theme.DARK`—or returns an error according to policy.
3. **Factory selector:** maps a valid `Theme` to `LightUIFactory` or `DarkUIFactory`.
4. **Client:** receives only `GUIFactory` and invokes creation methods through the interface.

This separation avoids putting configuration validation logic inside every screen:

~~~java
// Design smell: client reads configuration and selects variant itself.
class Screen {
    void render() {
        String theme = System.getenv("APP_THEME");
        // ... every screen writes its own if/switch and instantiates concrete classes
    }
}
~~~

Instead, configuration decisions should be handled at the **composition root**, where dependencies are wired at application startup (or when a new UI scope is created).

**What makes Abstract Factory special:** once the factory is chosen, obtain **all same-family products** through that factory. Do not let each product re-read configuration independently, as that could produce a Light button and a Dark dialog if configuration changes between reads.

## 5. Complete Java Example: Strict and Fallback

The example uses **two product types**, `Button` and `Dialog`, and **two families**, Light and Dark. The code can be placed in a single file `VariantSelectionDemo.java` and run with a standard JDK; rendering behavior is simulated on the console.

Conventions of the example:

- `APP_THEME` is **optional**. If no theme argument is passed and the environment variable is unset, use `light`.
- When a value is present, only `light` and `dark` are accepted (case-insensitive, leading/trailing whitespace trimmed).
- Blank or unsupported values are **invalid configuration**.
- The default policy is `strict`, i.e., **fail fast** on invalid values.
- `fallback` can be enabled **explicitly**, producing a warning and the default Light family.
- If the policy name itself is misspelled, the program always fails with an error.
- The first argument (if present) takes precedence over `APP_THEME`; the second argument is `strict` or `fallback`.

~~~java
import java.util.Locale;

// ==== Abstract Products ====
interface Button {
    void render();
}

interface Dialog {
    void render();
}

// ==== Abstract Factory ====
interface GUIFactory {
    Button createButton();
    Dialog createDialog();
}

// ==== Concrete Products ====
class LightButton implements Button {
    @Override
    public void render() {
        System.out.println("Light Button");
    }
}

class LightDialog implements Dialog {
    @Override
    public void render() {
        System.out.println("Light Dialog");
    }
}

class DarkButton implements Button {
    @Override
    public void render() {
        System.out.println("Dark Button");
    }
}

class DarkDialog implements Dialog {
    @Override
    public void render() {
        System.out.println("Dark Dialog");
    }
}

// ==== Concrete Factories ====
class LightGUIFactory implements GUIFactory {
    @Override
    public Button createButton() {
        return new LightButton();
    }

    @Override
    public Dialog createDialog() {
        return new LightDialog();
    }
}

class DarkGUIFactory implements GUIFactory {
    @Override
    public Button createButton() {
        return new DarkButton();
    }

    @Override
    public Dialog createDialog() {
        return new DarkDialog();
    }
}

// ==== Typed configuration ====
enum Theme {
    LIGHT, DARK
}

enum InvalidThemePolicy {
    FAIL_FAST, FALLBACK_TO_DEFAULT
}

class ThemeConfigException extends RuntimeException {
    ThemeConfigException(String message) {
        super(message);
    }
}

// Handles only configuration parsing/validation.
class ThemeResolver {
    private static final Theme DEFAULT_THEME = Theme.LIGHT;

    static InvalidThemePolicy parsePolicy(String rawPolicy) {
        if (rawPolicy == null) {
            return InvalidThemePolicy.FAIL_FAST;
        }

        String value = rawPolicy.trim()
                .toLowerCase(Locale.ROOT);

        switch (value) {
            case "strict":
                return InvalidThemePolicy.FAIL_FAST;
            case "fallback":
                return InvalidThemePolicy.FALLBACK_TO_DEFAULT;
            default:
                // An invalid policy must never silently turn into fallback.
                throw new ThemeConfigException(
                    "Invalid policy; choose 'strict' or 'fallback'."
                );
        }
    }

    static Theme resolve(String rawTheme, InvalidThemePolicy policy) {
        // APP_THEME is optional: missing configuration -> default.
        if (rawTheme == null) {
            return DEFAULT_THEME;
        }

        String value = rawTheme.trim()
                .toLowerCase(Locale.ROOT);

        switch (value) {
            case "light":
                return Theme.LIGHT;
            case "dark":
                return Theme.DARK;
            default:
                // Covers both blank strings and unsupported variant names.
                if (policy == InvalidThemePolicy.FAIL_FAST) {
                    throw new ThemeConfigException(
                        "Invalid APP_THEME; allowed values: "
                        + "'light', 'dark'."
                    );
                }

                if (policy == InvalidThemePolicy.FALLBACK_TO_DEFAULT) {
                    // Do not echo untrusted raw input verbatim.
                    System.err.println(
                        "[WARN] Invalid APP_THEME; "
                        + "using default 'light'."
                    );
                    return DEFAULT_THEME;
                }

                throw new ThemeConfigException(
                    "Unsupported APP_THEME handling policy."
                );
        }
    }
}

// Factory selector accepts only a resolved value.
class GUIFactorySelector {
    static GUIFactory create(Theme theme) {
        if (theme == null) {
            throw new IllegalArgumentException(
                "Resolved Theme must not be null."
            );
        }

        switch (theme) {
            case LIGHT:
                return new LightGUIFactory();
            case DARK:
                return new DarkGUIFactory();
            default:
                // Case where a new enum constant was added without a factory.
                throw new IllegalStateException(
                    "No GUIFactory registered for theme: " + theme
                );
        }
    }
}

// Client uses a single selected factory.
class SettingsScreen {
    private final GUIFactory factory;

    SettingsScreen(GUIFactory factory) {
        this.factory = factory;
    }

    void show() {
        Button button = factory.createButton();
        Dialog dialog = factory.createDialog();

        button.render();
        dialog.render();
    }
}

public class VariantSelectionDemo {
    public static void main(String[] args) {
        try {
            if (args.length > 2) {
                throw new ThemeConfigException(
                    "Usage: java VariantSelectionDemo "
                    + "[light|dark] [strict|fallback]"
                );
            }

            // CLI takes precedence; read APP_THEME only if not passed.
            String rawTheme = args.length >= 1
                    ? args[0]
                    : System.getenv("APP_THEME");

            String rawPolicy = args.length == 2
                    ? args[1]
                    : null;

            InvalidThemePolicy policy =
                    ThemeResolver.parsePolicy(rawPolicy);

            Theme theme = ThemeResolver.resolve(rawTheme, policy);

            // Only select the factory after configuration is valid.
            GUIFactory factory = GUIFactorySelector.create(theme);
            new SettingsScreen(factory).show();

        } catch (ThemeConfigException ex) {
            System.err.println("[ERROR] " + ex.getMessage());
            System.exit(2); // Report configuration error to the caller.
        }
    }
}
~~~

### 5.1. How to Compile and Run

Save as `VariantSelectionDemo.java` and run:

~~~bash
javac -encoding UTF-8 VariantSelectionDemo.java

# Valid Dark selection
java VariantSelectionDemo dark

# Typo with strict policy
java VariantSelectionDemo drak strict

# Typo with fallback allowed
java VariantSelectionDemo drak fallback

# Invalid policy name: must still report an error
java VariantSelectionDemo drak fallbak
~~~

**Case 1 — Valid `dark`:**

~~~text
Dark Button
Dark Dialog
~~~

**Case 2 — `drak strict`:**

~~~text
[ERROR] Invalid APP_THEME; allowed values: 'light', 'dark'.
~~~

The program terminates with exit code **2** per the demo's convention; no screen is created.

**Case 3 — `drak fallback`:**

~~~text
[WARN] Invalid APP_THEME; using default 'light'.
Light Button
Light Dialog
~~~

The warning line is written to `stderr`, while the two UI lines go to `stdout`. When a runner merges these two streams, line ordering may depend on the environment; the content and the decision to use Light remain as shown above.

**Case 4 — `drak fallbak`:**

~~~text
[ERROR] Invalid policy; choose 'strict' or 'fallback'.
~~~

This case also exits with code **2**, because error-handling behavior cannot be decided based on a policy that is itself misconfigured.

### 5.2. Resolver Behavior Verification Table

Assume the `APP_THEME` environment variable is unset when running commands with arguments:

| Command or Input | Policy | Expected Result |
| --- | --- | --- |
| `java VariantSelectionDemo light` | Strict (default) | Light Button + Light Dialog |
| `java VariantSelectionDemo DARK` | Strict (default) | Dark Button + Dark Dialog |
| `java VariantSelectionDemo drak` | Strict (default) | Error; exit code 2 |
| `java VariantSelectionDemo drak fallback` | Fallback | Warning; Light family used |
| `java VariantSelectionDemo drak strict` | Strict | Error; exit code 2 |
| `java VariantSelectionDemo drak fallbak` | Invalid policy | Error; exit code 2 |
| No arguments and no `APP_THEME` | Strict (default) | Light family per "missing optional config" rule |
| `APP_THEME=dark`, no arguments | Strict (default) | Dark family |
| Empty theme argument with `APP_THEME=dark` | Strict (default) | Error: present argument takes precedence, not skipped to read ENV |

This table represents **design expectations to verify**, not a substitute for running automated tests in a real project.

### 5.3. Why Does the Example Separate ThemeResolver and GUIFactorySelector?

`ThemeResolver` handles **input strings and policy**. It returns a strongly typed `Theme` or reports an error. `GUIFactorySelector` receives a **valid `Theme`** and creates the corresponding concrete factory.

This design has three advantages:

- Eliminates repeating string comparisons in multiple places.
- Allows unit testing missing, blank, invalid, and valid values separately.
- The client depends only on `GUIFactory`, `Button`, and `Dialog`; it does not need to know whether configuration came from CLI or environment variables.

Note: `GUIFactorySelector` may contain a `switch`. Abstract Factory **does not require eliminating every `switch` from the program**. What matters is that family-selection rules are centralized at a clear boundary.

## 6. Common Configuration-Handling Mistakes

### 6.1. Mistaking "Not Dark" for "Definitely Light"

~~~java
// Wrong when configuration can be invalid:
if ("dark".equalsIgnoreCase(raw)) {
    return new DarkGUIFactory();
}
return new LightGUIFactory();
~~~

This code does not distinguish `"light"`, `"drak"`, and `null`. Even if `null` is allowed to use the default, that should be **an intentional branch**, while invalid values must pass through the error policy.

A clearer way:

~~~java
Theme theme = ThemeResolver.resolve(raw, policy);
GUIFactory factory = GUIFactorySelector.create(theme);
~~~

### 6.2. Creating Products First and Detecting Bad Config Later

The following example mixes variant decisions into each creation site:

~~~java
Button button = "dark".equals(raw)
        ? new DarkButton()
        : new LightButton();

// Another place normalizes or re-reads configuration differently.
Dialog dialog = "DARK".equals(raw)
        ? new DarkDialog()
        : new LightDialog();
~~~

With `raw = "dark"`, the two conditions produce **different results**: a Dark button but a Light dialog. This violates the goal of creating same-family products.

**Fix:** resolve configuration **once**, choose **one `GUIFactory`**, and create all related product types through that factory.

### 6.3. Catching All Exceptions and Falling Back

~~~java
// Do not do this:
try {
    return new DarkGUIFactory();
} catch (Exception ex) {
    return new LightGUIFactory();
}
~~~

This turns programming bugs, dependency creation failures, and unexpected errors into a switch to Light. The application may keep running in a state whose cause operators cannot diagnose.

**Fix:** only apply fallback to a **well-defined category of configuration errors**, during variant resolution. Factory initialization failures or other runtime errors should be reported and handled through appropriate mechanisms, not treated as theme-name typos.

### 6.4. Falling Back Without Recording the Event

~~~java
// Hard to investigate because invalid config is hidden.
return DEFAULT_THEME;
~~~

When an invalid value occurs and the system agrees to fall back, emit a helpful warning: config key name, error category, selected default, and how to fix it. In a production application with monitoring, you can add a **metric** counting fallback occurrences by reason (without labeling by arbitrary config values that cause high cardinality).

Do not log passwords, tokens, or sensitive values verbatim just for diagnostics. The Java example logs the key name and allowed values, avoiding printing untrusted input strings directly.

### 6.5. Not Publishing Configuration Source Precedence

Suppose both command-line arguments and environment variables have values. The application must clearly define which source wins.

The current example applies:

~~~text
First argument (if present) → APP_THEME → Default Light (if both are missing)
~~~

**An empty argument still counts as "provided"**, so blank values must be checked rather than silently falling through to `APP_THEME`. If a system wants to ignore empty values and fall through to a lower-precedence source, that must be an explicit, documented, and tested policy.

If conflicting configuration sources are considered an error in a specific product, add a conflict-detection step before selecting the factory; that rule depends on operational requirements.

## 7. How to Decide Between Fail-Fast and Fallback in a Real System

No single policy fits every variant. Evaluate using these criteria:

| Criterion | Favors Fail-Fast | Favors Fallback with Warning |
| --- | --- | --- |
| **Criticality** | Involves money, data, security, protocols | Primarily affects presentation |
| **Safety of default** | No guaranteed safe default | A verified default variant exists |
| **Consequence of wrong family** | Can produce incompatible data or incorrect behavior | UI remains usable, only differs in preference |
| **Recoverability** | Requires operator to fix config | Can keep operating and be fixed later |
| **Observability needs** | Needs clear error and non-zero exit code | Needs warnings/metrics so misconfig is not hidden |
| **Deployment contract** | Must strictly match declared variant | Allows using a substitute variant when needed |

You can assign policies by input category rather than one rule for every error:

- **Missing optional field:** use default when configuration docs specify so.
- **Blank / malformed / unsupported:** fail fast or intentional fallback.
- **Missing required field:** fail fast.
- **Missing factory implementation or dependency error:** report initialization error; never equate with a bad variant name.
- **Invalid fallback policy:** fail fast so the system does not choose an unrequested mode on its own.

Some systems vary the policy by deployment environment, such as strict in CI and fallback in a desktop app. However, the configuration that selects the policy must also **be validated strictly**; otherwise, the system will not know which rule it is operating under.

## 8. When Configuration Can Change While the Application Is Running

The example above reads configuration at startup. Many systems allow switching themes while the application is running; that introduces two additional issues:

1. **Reading a consistent snapshot:** select the variant from a consistent configuration snapshot, avoiding different components reading different values at different times.
2. **Product lifecycle:** swapping the factory only affects **newly created products**. Existing buttons and dialogs do not automatically morph from Light to Dark.

A design-safe update flow can be:

~~~text
New configuration arrives
→ Validate / apply policy
→ Create new factory if valid
→ Recreate related components or apply a designed theme-switching mechanism
→ Switch UI to the new set
~~~

If the new configuration is invalid, the application may **keep the currently running theme** instead of resetting to the default, if that is the published runtime-switching policy. This differs from startup fallback: **retaining the previous state** is sometimes safer than abruptly switching to Light.

For real UI frameworks like Swing/JavaFX, updating components must follow the framework's event and GUI threading model. Abstract Factory only organizes how product families are created; it does not perform the UI transition itself.

## 9. Test Scenarios You Should Have

Before putting a variant selector into an application, test the main decision branches rather than checking only two valid names.

| Test Group | Example | What to Verify |
| --- | --- | --- |
| Valid values | `light`, `dark` | Selects the right factory and the right entire product family |
| Normalization | `" DARK "` | Selects Dark; not treated as an error |
| Missing optional config | `null` | Uses default Light per contract |
| Blank values | `""`, `"   "` | Recognized as invalid, handled according to policy |
| Misspelling | `drak` | Strict fails; fallback warns then uses Light |
| Unknown value | `blue` | Does not guess Dark/Light |
| Invalid policy | `fallbak` | Always fails, never silently uses another policy |
| Unregistered factory | Enum has new value unhandled by selector | Reports missing factory, does not switch families |
| Product consistency | Same `GUIFactory` creates Button and Dialog | Both belong to the same variant |
| Warnings | Fallback occurs | Warning describes cause and aids remediation |
| Multiple config sources | CLI differs from ENV | Respects published precedence order |

With automated tests, you can unit test `ThemeResolver.resolve()` with independent inputs and test `GUIFactorySelector.create()` across enum values. With integration tests, verify exit codes on failure, logging behavior, and that **the entire product family** is created properly. If products communicate with external systems, add real compatibility checks rather than only comparing class names.

## 10. Self-Check Questions

**Question 1.** Why can `"dark".equalsIgnoreCase(raw) ? darkFactory : lightFactory` be dangerous?

**Answer:** Any value other than `dark`, including `drak` or malformed values, silently selects Light. It does not distinguish valid configuration from errors that need handling.

**Question 2.** Must a completely absent `APP_THEME` and `APP_THEME=""` always be handled identically?

**Answer:** No. In the example, `null` means "unset" so the default applies; an empty string is a provided but invalid value. A product may specify otherwise, as long as it is consistent and explicit.

**Question 3.** When is falling back to Light reasonable?

**Answer:** When Light is a safe substitute variant, the risk of choosing Light is acceptable, and the policy includes warnings/monitoring. Automatic fallback should not be used for critical business or security settings.

**Question 4.** Why not let each `Button` and `Dialog` read `APP_THEME` itself?

**Answer:** They could read different values or implement validation differently, leading to mixed-family products. Configuration must be resolved once and products created through a uniformly selected factory.

**Question 5.** If `GUIFactorySelector.create()` encounters a new enum value without a factory, should it catch all exceptions and return `LightGUIFactory`?

**Answer:** No. That is a factory registration/implementation bug, distinct from a user mistyping a theme name. It should be detected and reported clearly rather than hiding the bug.

**Question 6.** When a user switches the running UI from Light to Dark, is replacing the `factory` variable enough?

**Answer:** Not yet. The new factory determines subsequent instances created. Existing UI components must be recreated or updated via a separate mechanism; the new configuration must also be validated before applying.

## 11. Remember

In **Abstract Factory**, choosing a variant is a decision affecting **the entire product family**. Therefore, **validate configuration first, create the factory second**, and let clients obtain related products from that factory.

Distinguish **missing values**, **blank values**, **unsupported values**, and **unavailable factories**. For invalid configuration, **fail fast** makes errors obvious; **fallback with warning** fits when a safe default exists and the application is permitted to continue. What matters is that the policy is explicit and testable, so the application never silently runs with a product family different from the configuration intent.
