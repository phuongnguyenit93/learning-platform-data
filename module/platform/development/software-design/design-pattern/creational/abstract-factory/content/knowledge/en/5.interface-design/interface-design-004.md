# Passing Shared Configuration and Per-Product Parameters Without Exposing Implementation Classes

In **Abstract Factory**, clients use a set of **abstract product types** (for example, `Button`, `Checkbox`) and select **an implementation family** (Windows or macOS) through a factory. A challenge arises when products need configuration: shared language and theme for the whole screen, individual button labels, initial checkbox states, and sometimes platform-specific options.

A clumsy design forces clients to know `WindowsButtonConfig`, `MacCheckbox`, or native toolkits just to create the right objects. That forfeits most of the benefits of Abstract Factory.

This lesson belongs to the **Interface Design** chapter of the **Learning Abstract Factory in Design Patterns** module. The goal is to build an API that cleanly separates **shared configuration**, **per-product creation parameters**, **runtime state that changes during use**, and **internal implementation details**. This separation lets clients pass all required information while still programming against interfaces.

## 1. Five Categories of Information to Separate

Suppose a settings screen has a Save button and a Receive notifications checkbox. Requirements include:

| Information category | Example | Who decides? | Where it belongs |
| --- | --- | --- | --- |
| **Product family selection** | Windows or macOS | Composition root / application startup | Choose the concrete factory **once** |
| **Family-wide shared configuration** | Light/Dark theme, `Locale`, display density | Application or screen configuration | Provided when creating the factory; factory applies it to products |
| **Per-product parameters** | Button label, enabled, callback; checkbox label, initial value | Client that understands business semantics | Passed via `createButton(ButtonSpec)`, `createCheckbox(CheckboxSpec)` |
| **Runtime usage state** | Whether the checkbox is currently checked or unchecked | User interaction | Methods on `Checkbox`, such as `setChecked()` |
| **Platform-specific details** | Native handle, Win32 style flags, AppKit control, renderer | Concrete factory and concrete product | Hidden inside implementation classes or adapters |

The second and third categories are both “configuration” in a broad sense, yet they have **different lifecycles**. A theme may apply to every widget on a screen; the `"Save"` label belongs to one specific button. Meanwhile, checkbox state can change after the product has already been created.

**Useful rule:** Information shared consistently across the entire family usually goes into the **factory**; information varying per product goes into the **product creation method**; information changing through interaction goes into the **product's behavioral contract**.

## 2. Anti-Example: An API That Exposes Implementation Classes

Consider a supposedly generic factory that requires callers to know platform-specific types:

```java
interface UiFactory {
    WindowsButton createButton(WindowsButtonConfig config);
    WindowsCheckbox createCheckbox(WindowsCheckboxConfig config);
}
```

This API serves Windows only. A `MacUiFactory` cannot return a different `MacButton` type while still satisfying this contract. Clients must import `WindowsButtonConfig`, know Windows-specific details, and rewrite code when switching families.

Another variant mixes family selection and product parameters in every call:

```java
interface UiFactory {
    Button createButton(String platform, String label, int nativeStyle);
    Checkbox createCheckbox(String platform, String label, int nativeFlags);
}
```

Drawbacks:

- Callers could pass `"windows"` for the button and `"mac"` for the checkbox, producing an inconsistent suite.
- `nativeStyle` and `nativeFlags` force shared clients to understand toolkit-specific codes.
- Parameter lists grow long and error-prone; every new option changes the signature.
- Shared settings like theme or locale are duplicated across multiple creation calls.

Extracting a configuration object does not automatically solve the problem if that object is just a concrete implementation class. What matters is that **public data types express the needs the client actually has**, rather than mirroring one platform's internals.

## 3. Sketching a User-Needs-Driven API

In this example, we define:

```java
record UiConfig(Theme theme, Locale locale, int density) {}
record ButtonSpec(String label, boolean enabled, Runnable onClick) {}
record CheckboxSpec(String label, boolean initiallyChecked) {}

interface WidgetFactory {
    Button createButton(ButtonSpec spec);
    Checkbox createCheckbox(CheckboxSpec spec);
}
```

Intent:

- `UiConfig` describes **platform-neutral attributes** shared across products in the same family; the factory holds this configuration.
- `ButtonSpec` and `CheckboxSpec` describe **requirements specific to each instance**. They do not mention `WindowsButton`, `MacCheckbox`, or native controls.
- `WidgetFactory` returns **product interfaces**; callers only know which behaviors buttons and checkboxes support.
- The concrete factory combines the retained `UiConfig` with the received `spec` to select and construct the appropriate implementation class.

Data flow diagram:

```mermaid
flowchart TD
    A["Composition root"] -->|"Selects Platform and UiConfig"| B["Creates one WidgetFactory"]
    B --> C["SettingsPage"]
    C -->|"ButtonSpec: label, enabled, callback"| D["WidgetFactory.createButton"]
    C -->|"CheckboxSpec: label, initial state"| E["WidgetFactory.createCheckbox"]
    B --> D
    B --> E
    D --> F["Button interface"]
    E --> G["Checkbox interface"]
    H["Concrete factory (internal)"] -. "decides concrete class" .-> D
    H -. "decides concrete class" .-> E
```

The decision point for platform and shared configuration sits at the **composition root**. When the page creates products, it supplies only per-type information; choosing `WindowsButton` or `MacButton` is handled by the concrete factory.

## 4. Complete Java 17 Example

This example uses plain Java so it runs standalone without GUI framework dependencies. `render()` returns a string simulating the UI for easy observation; in a real application, each concrete product calls the corresponding native or web rendering API.

Save all of the following code to `Demo.java`:

```java
import java.util.Locale;
import java.util.Objects;

public final class Demo {
    private Demo() {}

    // 1. Two independent axes: product family and shared configuration
    public enum Platform { WINDOWS, MAC }
    public enum Theme { LIGHT, DARK }

    public record UiConfig(Theme theme, Locale locale, int density) {
        public UiConfig {
            Objects.requireNonNull(theme, "theme");
            Objects.requireNonNull(locale, "locale");
            if (density < 1 || density > 3) {
                throw new IllegalArgumentException("density must be 1..3");
            }
        }
    }

    // 2. Per-product parameters for each creation call
    public record ButtonSpec(
        String label, boolean enabled, Runnable onClick
    ) {
        public ButtonSpec {
            if (label == null || label.isBlank()) {
                throw new IllegalArgumentException("button label is blank");
            }
            Objects.requireNonNull(onClick, "onClick");
        }
    }

    public record CheckboxSpec(String label, boolean initiallyChecked) {
        public CheckboxSpec {
            if (label == null || label.isBlank()) {
                throw new IllegalArgumentException("checkbox label is blank");
            }
        }
    }

    // 3. Product interfaces: contracts used by the client
    public interface Button {
        String render();
        void click();
    }

    public interface Checkbox {
        String render();
        void setChecked(boolean value);
        boolean isChecked();
    }

    // 4. Abstract Factory without mentioning concrete classes
    public interface WidgetFactory {
        Button createButton(ButtonSpec spec);
        Checkbox createCheckbox(CheckboxSpec spec);
    }

    // 5. Composition root calls a single public entry point
    public static WidgetFactory createFactory(
        Platform platform, UiConfig config
    ) {
        Objects.requireNonNull(platform, "platform");
        Objects.requireNonNull(config, "config");

        return switch (platform) {
            case WINDOWS -> new WindowsFactory(config);
            case MAC -> new MacFactory(config);
        };
    }

    // Internal helper purely to simulate rendering
    private static String describe(
        String family, UiConfig config, String kind, String label
    ) {
        return "[" + family + "] [" + config.theme()
            + ", " + config.locale().toLanguageTag()
            + ", density=" + config.density() + "] "
            + kind + ": " + label;
    }

    // 6. Concrete factories retain one shared configuration snapshot
    private static final class WindowsFactory implements WidgetFactory {
        private final UiConfig config;

        private WindowsFactory(UiConfig config) {
            this.config = config;
        }

        @Override
        public Button createButton(ButtonSpec spec) {
            return new WindowsButton(config, Objects.requireNonNull(spec));
        }

        @Override
        public Checkbox createCheckbox(CheckboxSpec spec) {
            return new WindowsCheckbox(config, Objects.requireNonNull(spec));
        }
    }

    private static final class MacFactory implements WidgetFactory {
        private final UiConfig config;

        private MacFactory(UiConfig config) {
            this.config = config;
        }

        @Override
        public Button createButton(ButtonSpec spec) {
            return new MacButton(config, Objects.requireNonNull(spec));
        }

        @Override
        public Checkbox createCheckbox(CheckboxSpec spec) {
            return new MacCheckbox(config, Objects.requireNonNull(spec));
        }
    }

    // 7. Concrete products: handle family-specific details
    private static final class WindowsButton implements Button {
        private final UiConfig config;
        private final ButtonSpec spec;

        private WindowsButton(UiConfig config, ButtonSpec spec) {
            this.config = config;
            this.spec = spec;
        }

        @Override
        public String render() {
            return describe("Windows", config, "Button", spec.label());
        }

        @Override
        public void click() {
            if (spec.enabled()) {
                spec.onClick().run();
            }
        }
    }

    private static final class MacButton implements Button {
        private final UiConfig config;
        private final ButtonSpec spec;

        private MacButton(UiConfig config, ButtonSpec spec) {
            this.config = config;
            this.spec = spec;
        }

        @Override
        public String render() {
            return describe("macOS", config, "Button", spec.label());
        }

        @Override
        public void click() {
            if (spec.enabled()) {
                spec.onClick().run();
            }
        }
    }

    private static final class WindowsCheckbox implements Checkbox {
        private final UiConfig config;
        private final CheckboxSpec spec;
        private boolean checked;

        private WindowsCheckbox(UiConfig config, CheckboxSpec spec) {
            this.config = config;
            this.spec = spec;
            this.checked = spec.initiallyChecked();
        }

        @Override
        public String render() {
            return describe("Windows", config, "Checkbox", spec.label())
                + ", checked=" + checked;
        }

        @Override
        public void setChecked(boolean value) {
            checked = value;
        }

        @Override
        public boolean isChecked() {
            return checked;
        }
    }

    private static final class MacCheckbox implements Checkbox {
        private final UiConfig config;
        private final CheckboxSpec spec;
        private boolean checked;

        private MacCheckbox(UiConfig config, CheckboxSpec spec) {
            this.config = config;
            this.spec = spec;
            this.checked = spec.initiallyChecked();
        }

        @Override
        public String render() {
            return describe("macOS", config, "Checkbox", spec.label())
                + ", checked=" + checked;
        }

        @Override
        public void setChecked(boolean value) {
            checked = value;
        }

        @Override
        public boolean isChecked() {
            return checked;
        }
    }

    // 8. Client sees only factory, product interfaces, and specs
    public static final class SettingsPage {
        private final Button saveButton;
        private final Checkbox notifications;
        private int saveCount;

        public SettingsPage(WidgetFactory factory) {
            Objects.requireNonNull(factory, "factory");

            notifications = factory.createCheckbox(
                new CheckboxSpec("Nhận thông báo", false)
            );
            saveButton = factory.createButton(
                new ButtonSpec("Lưu", true, () -> saveCount++)
            );
        }

        public void simulate() {
            notifications.setChecked(true);
            System.out.println(saveButton.render());
            System.out.println(notifications.render());
            saveButton.click();
            System.out.println("saved=" + saveCount);
        }
    }

    public static void main(String[] args) {
        Platform platform =
            args.length > 0 && args[0].equalsIgnoreCase("mac")
                ? Platform.MAC : Platform.WINDOWS;

        UiConfig common = new UiConfig(
            Theme.DARK, Locale.forLanguageTag("vi-VN"), 2
        );
        WidgetFactory factory = createFactory(platform, common);
        new SettingsPage(factory).simulate();
    }
}
```

Run from the directory containing `Demo.java`:

```bash
javac Demo.java
java Demo windows
java Demo mac
```

Sample output with `java Demo mac`:

```text
[macOS] [DARK, vi-VN, density=2] Button: Lưu
[macOS] [DARK, vi-VN, density=2] Checkbox: Nhận thông báo, checked=true
saved=1
```

Running the Windows configuration prints the `[Windows]` prefix while preserving `DARK`, `vi-VN`, `density=2`, and the save rule. Shared settings are selected once; button labels, checkbox state, and callbacks are passed per product at creation time.

### 4.1. Why Doesn't This Example Expose Implementation Classes?

- `WidgetFactory` returns `Button` and `Checkbox`, not `WindowsButton` or `MacCheckbox`.
- `createButton(...)` accepts only the platform-neutral `ButtonSpec`; `createCheckbox(...)` accepts only `CheckboxSpec`.
- `createFactory(platform, common)` selects the family and passes the configuration into the concrete factory. The client never picks widget classes per method call.
- Concrete factories and concrete products are **`private` nested classes**, so callers outside `Demo` cannot reference those classes directly.
- `SettingsPage` works entirely with interfaces. The same client can use either the Windows or macOS factory.

Key insight: code like `new WindowsButton(config, spec)` still exists inside the **concrete factory**. Abstract Factory does not eliminate concrete classes; it places responsibility for choosing and instantiating them in the right location.

## 5. Choosing Where to Pass Parameters Based on Lifecycle

There is no rule forcing every setting into the factory constructor. Distinguish **scope of impact** and **when values change**:

| Information | Needs to change per creation? | Typical appropriate way to pass |
| --- | --- | --- |
| Platform family | No, across the lifetime of a factory | Choose the concrete factory at initialization |
| Screen-wide theme | Usually no | Factory's `UiConfig` |
| Screen-wide locale | Usually no | Factory's `UiConfig` |
| Labels of button A and button B | Yes | `ButtonSpec` on each `createButton()` call |
| Initial enabled state | Yes | `ButtonSpec.enabled` |
| Initial checkbox checked state | Yes | `CheckboxSpec.initiallyChecked` |
| Checkbox state after user clicks | Changes during product lifecycle | `Checkbox.setChecked()` |
| Native style mask, toolkit context | Implementation-dependent | Internal to concrete factory/product |

If a parameter needs to change frequently **between product creations**, do not casually put it inside an immutable-looking factory and mutate it via setters. Determine clearly whether it is a per-creation parameter or whether a new factory is needed for a different shared configuration.

For example, two buttons sharing a theme but having different labels should be created from the **same factory**:

```java
Demo.WidgetFactory factory = Demo.createFactory(
    Demo.Platform.WINDOWS,
    new Demo.UiConfig(
        Demo.Theme.LIGHT, java.util.Locale.forLanguageTag("vi-VN"), 1
    )
);

Demo.Button save = factory.createButton(
    new Demo.ButtonSpec("Lưu", true, () -> System.out.println("Lưu"))
);
Demo.Button cancel = factory.createButton(
    new Demo.ButtonSpec("Hủy", true, () -> System.out.println("Hủy"))
);
```

There is no need to create `WindowsSaveButtonFactory`, `WindowsCancelButtonFactory`, or separate constructors per label.

## 6. Where Should Platform-Specific Features Live?

Sometimes a UI on one platform needs native flags or options that do not exist on another. For example, a macOS button has a specific focus ring style while a Windows button has native style flags.

**Do not** expand the shared contract into:

```java
record ButtonSpec(
    String label,
    int windowsStyleFlags,
    MacFocusRing macFocusRing
) {}
```

macOS clients would have to know about Windows, and Windows clients would have to know about macOS. Every time a new family is added, `ButtonSpec` swells.

Instead, consider these approaches based on requirements:

1. **Map from shared attributes to native attributes:** if clients want buttons representing `PRIMARY` or `DANGER`, declare a neutral type like `ButtonRole`; concrete products translate it to the appropriate native style.
2. **Keep configuration inside the adapter/concrete factory:** if an attribute is strictly a technical rendering detail, do not require clients to declare it. The concrete factory knows how to build the native control.
3. **Separate capability interfaces:** if only certain platforms support a feature meaningful to clients, extract an optional contract with explicit capability discovery; do not force every `Button` to implement meaningless operations.
4. **Platform-level extension points:** if a library serves Windows-only code, you can expose a specialized API in the Windows module. Cross-platform clients continue using only the shared `WidgetFactory`.

Example upgrading `ButtonSpec` to reflect product semantics:

```java
enum ButtonRole { PRIMARY, SECONDARY, DANGER }

record ButtonSpec(String label, ButtonRole role, Runnable onClick) {}
```

`WindowsButton` and `MacButton` may render `PRIMARY` differently. What must remain consistent is the **business meaning of the role**, not pixels or native API names. The sample in Section 4 uses `enabled` for simplicity; real projects can combine `role` with other validated parameters.

## 7. Designing Safe Configuration Objects

### 7.1. Prefer Immutable Configuration and Boundary Validation

When multiple products share a configuration, immutable objects prevent situations where button A is created with the old theme while checkbox B uses a new theme because the caller mutated `config` in between.

`UiConfig` in the example is a Java `record` containing `Theme`, `Locale`, and `int`; these types do not carry externally mutable state, making them suitable as an **immutable snapshot**. A `record` is only immutable in terms of its field references—it does not deep-copy mutable structures automatically. If you add a `List`, `Map`, or stateful object, protect it defensively using `List.copyOf`, `Map.copyOf`, or appropriate copying.

Validation should be placed where errors are caught early:

- `UiConfig`: theme and locale are non-null; density is within the supported range.
- `ButtonSpec`: label is non-blank; required callbacks are non-null if mandated by the contract.
- `CheckboxSpec`: valid label; boolean state already has a well-defined domain.
- Concrete factory: verify internal preconditions (such as platform resource availability) and report meaningful errors.

Avoid accepting a parameter in the public API only to trigger a cryptic failure inside a native renderer several steps later.

### 7.2. Distinguish Initial Configuration from Current State

`CheckboxSpec.initiallyChecked` determines only the state **at creation time**. Afterward, `Checkbox.setChecked(boolean)` updates the current state. A common mistake is reading `initiallyChecked` repeatedly inside `isChecked()`, preventing the checkbox from ever retaining user changes.

For `ButtonSpec.enabled`, if the application needs to enable/disable a button based on form validation after creation, the `Button` contract can add `setEnabled(boolean)` with consistent semantics. Clients should not have to recreate the entire factory just to change one runtime property of a single button.

### 7.3. Changing Shared Configuration at Runtime

Suppose the theme changes from `LIGHT` to `DARK` while a screen is displayed. Two common approaches are:

- **Snapshot and rebuild the product suite:** create a new `UiConfig` and a new factory, then rebuild the widget group that needs the theme change. This makes it easy to guarantee all products share the configuration at build time.
- **Controlled mutable configuration source:** products receive an interface that observes theme changes and updates on events. This is more complex: synchronization, subscription lifecycles, concurrent updates, and error handling must all be defined.

Do not casually mutate a shared `UiConfig` between `createButton()` and `createCheckbox()` calls, as the two products could capture two different versions. If themes must update together, establish a **consistent update boundary** for the entire suite.

## 8. Testing the API, Parameters, and Contract

When writing tests, verify behaviors observable by clients **through interfaces**—for example, disabled buttons do not invoke callbacks, checkboxes start in the declared initial state, and both factories apply configuration and labels with the same meaning.

JUnit 5 example for the public interfaces in Section 4 (requires JUnit Jupiter configured in the project):

```java
import org.junit.jupiter.api.Test;
import java.util.Locale;
import java.util.concurrent.atomic.AtomicInteger;

import static org.junit.jupiter.api.Assertions.*;

class WidgetFactoryTest {
    private static Demo.UiConfig config() {
        return new Demo.UiConfig(
            Demo.Theme.DARK, Locale.forLanguageTag("vi-VN"), 2
        );
    }

    @Test
    void buttonUsesPerProductOptionsWithoutExposingConcreteClass() {
        var presses = new AtomicInteger();
        Demo.WidgetFactory factory = Demo.createFactory(
            Demo.Platform.WINDOWS, config()
        );

        Demo.Button disabled = factory.createButton(
            new Demo.ButtonSpec("Đăng ký", false, presses::incrementAndGet)
        );
        disabled.click();
        assertEquals(0, presses.get());
        assertTrue(disabled.render().contains("Đăng ký"));

        Demo.Button enabled = factory.createButton(
            new Demo.ButtonSpec("Tiếp tục", true, presses::incrementAndGet)
        );
        enabled.click();
        assertEquals(1, presses.get());
    }

    @Test
    void checkboxUsesInitialStateThenChangesIndependently() {
        Demo.WidgetFactory factory = Demo.createFactory(
            Demo.Platform.MAC, config()
        );
        Demo.Checkbox first = factory.createCheckbox(
            new Demo.CheckboxSpec("Nhận thông báo", true)
        );
        Demo.Checkbox second = factory.createCheckbox(
            new Demo.CheckboxSpec("Đồng ý", false)
        );

        assertTrue(first.isChecked());
        assertFalse(second.isChecked());
        first.setChecked(false);
        assertFalse(first.isChecked());
        assertFalse(second.isChecked());
    }

    @Test
    void invalidCommonConfigIsRejectedEarly() {
        assertThrows(IllegalArgumentException.class,
            () -> new Demo.UiConfig(Demo.Theme.DARK, Locale.ROOT, 0));
    }
}
```

In the simulated example, `render()` makes labels observable; tests can assert on label content instead of casting to `WindowsButton`. With a real UI, verify appropriate observable outputs or user-facing behavior. You can add parameterized tests applying the same contract to both families, combined with integration tests verifying the platform instantiates the right widget types.

**Note:** `ButtonSpec` is a record holding a `Runnable` reference. A record preserves the callback reference rather than making side effects of the callback immutable; clicking the button can still update external state such as `AtomicInteger` in tests.

## 9. Common Mistakes and How to Fix Them

| Symptom | Consequence | Improvement |
| --- | --- | --- |
| `createButton(WindowsButtonConfig)` in a shared factory | Client depends on Windows; hard to swap families | Use platform-neutral `ButtonSpec` |
| `createButton(platform, ...)` and `createCheckbox(platform, ...)` | Callers can mix different families | Select the family when creating the factory |
| Passing the same theme/locale every time a button is created | Duplicate data, easy to pass mismatched settings | Let the factory retain shared `UiConfig` |
| One `GenericOptions` holding every field for button/checkbox/dialog | Many meaningless fields, branches, and nulls | Split specs by **product type** |
| Spec contains a native handle or toolkit enum | Exposes implementation classes in public API | Internal mapping or separate extension point |
| Factory keeps a mutable `CheckboxSpec` shared across widgets | State can leak across instances | Immutable snapshot and per-product state |
| Calling `setTheme` partway through creating a widget suite | Products may pick up different configurations | Snapshot config and update the whole suite consistently |
| Throwing `UnsupportedOperationException` on a common option in one family | Contract is not substitutable across families | Define truly shared capabilities or split capabilities |
| Adding 10 positional parameters to `createButton()` | Hard to read and easy to misorder | Spec with named fields, validation, and clear defaults |

## 10. When Not to Use a Shared Configuration Object?

`UiConfig` should hold only what is genuinely **shared by multiple products with the same semantics**. Do not stuff parameters into it that appear on only one product:

- The maximum length of a specific `TextField` should be `TextFieldSpec.maxLength`, not `UiConfig.globalMaxLength`, unless it truly is a global policy.
- An image URL for a thumbnail belongs solely to the thumbnail product, not every factory.
- A Save click callback usually belongs in `ButtonSpec` or is registered by the client on `Button`, not `UiConfig.onAnyButtonClicked`.

Conversely, infrastructure services shared across products should not appear in business specs either: for example, a native resource manager, telemetry, or font resolver. Wiring code can pass these dependencies into concrete factories via **internal** constructors, keeping the client API simple.

The number of records/specs should reflect **real behavioral groups**, rather than one DTO per platform variant. Abstract Factory can support many families without duplicating `ButtonSpec` into `WindowsButtonSpec`, `MacButtonSpec`, and `LinuxButtonSpec`.

## 11. Interface Design Review Checklist

Before accepting an Abstract Factory API, verify:

1. **What does the client need?** Are product family, shared attributes, per-product attributes, and current runtime state clearly separated?
2. **Who chooses the family?** Is there a single place picking `Platform` and supplying the factory, or can callers pick the platform per method?
3. **Are product interfaces platform-neutral?** Do return types and methods avoid `WindowsButton` or `MacCheckbox`?
4. **Are specs aligned with product types?** Does `ButtonSpec` hold only button data, and `CheckboxSpec` hold only checkbox data?
5. **Where is validation placed?** Are nulls, blank labels, and out-of-range values caught before reaching native APIs?
6. **Is shared configuration immutable?** When creating multiple products in the same family, do all of them receive the intended snapshot?
7. **Is runtime state separated from initial configuration?** Can clients update state properly without breaking factory consistency?
8. **Are platform-specific options hidden in the right place?** Can a new family be added without forcing clients to change imports or pass native flags?
9. **Do tests use abstractions?** Can tests verify behavior via `Button`, `Checkbox`, and `WidgetFactory` instead of casting to concrete products?

## 12. Practice Exercise

**Scenario:** A sales application exports reports in PDF and HTML. Both product families have `Header` and `Table`. Documents share locale and branding, but each header has a different title, and each table receives a different dataset.

Design on your own:

1. `ReportConfig` containing **shared** information, passed when creating `ReportFactory`.
2. `HeaderSpec` containing title and subtitle; `TableSpec` containing row data and format-neutral presentation options.
3. `ReportFactory.createHeader(HeaderSpec)` and `createTable(TableSpec)` returning `Header` and `Table` interfaces; `PdfReportFactory` and `HtmlReportFactory` creating the corresponding concrete products.
4. A `ReportScreen` that takes only `ReportFactory`, without importing `PdfHeader` or `HtmlTable`.

**Follow-up questions:** If PDF requires font embedding while HTML requires CSS classes, where will you place those details so `ReportFactory` and `ReportScreen` do not leak implementation classes? If a user changes the locale between two report exports, will you create a new factory or use a dynamic configuration mechanism, and why?

**Takeaway:** in Abstract Factory, good parameter passing starts with **the scope and lifecycle of each piece of information**. Put shared configuration into the factory, put per-product parameters into a `Spec` of the corresponding type, place runtime state in the product interface, and keep platform details inside concrete factories and products. That way, clients can configure exactly what they need while still swapping an entire product family with a single decision at the object-creation boundary.
