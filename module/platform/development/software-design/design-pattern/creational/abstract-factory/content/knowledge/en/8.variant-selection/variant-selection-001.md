# Selecting a Factory from Command-Line Arguments, Config Files, or Environment Variables

## 1. The Problem: Choosing a Family of Objects at Application Startup

**Abstract Factory** is a creational design pattern that provides an interface for creating **entire families of related and compatible objects**, without requiring client code to know the concrete classes of individual objects. Once multiple concrete factories exist, the application must decide **which factory will be used**. This decision often depends on the runtime environment, deployment setup, or operator requirements.

Suppose an application supports two themes:

- `LightFactory` creates `LightButton` and `LightCheckbox`.
- `DarkFactory` creates `DarkButton` and `DarkCheckbox`.

`SettingsScreen` works only with `WidgetFactory`, `Button`, and `Checkbox`. It does not read environment variables itself, parse command-line arguments, or directly instantiate `Light*`/`Dark*` classes.

The concrete requirement: whoever runs the application can select the theme using one of three configuration sources:

1. Command-line arguments, for example `--theme=dark`.
2. Environment variables, for example `APP_THEME=dark`.
3. Configuration files, for example `theme=dark` in `app.properties`.

If none of the sources specifies a value, the application uses the default variant `light`. **Selecting the concrete factory happens at the application's startup entry point** (*composition root*); the rest of the application only receives and uses the factory interface.

## 2. Separation of Responsibilities

| Component | Responsibility | Should Not Do |
| --- | --- | --- |
| Command-line args / env vars / config file | Provide the variant name according to how the app is operated | Contain creation logic for `Button`, `Checkbox` |
| `Theme` and config-reading logic | Normalize, validate values, and determine the effective variant | Create individual UI products |
| `createFactory(Theme)` | Map a valid variant to a concrete factory | Re-read multiple configuration sources |
| `WidgetFactory` | Declare creation methods for products in the same family | Decide whether to use `light` or `dark` |
| `SettingsScreen` | Use products through abstractions | Call `new LightButton()` or inspect `APP_THEME` |

```mermaid
flowchart TD
    CLI["CLI: --theme=dark"] --> SELECT["Read sources by precedence"]
    ENV["Environment: APP_THEME"] --> SELECT
    FILE["app.properties: theme"] --> SELECT
    DEFAULT["Default: light"] --> SELECT
    SELECT --> VALIDATE["Validate and normalize Theme"]
    VALIDATE --> CHOOSE{"Variant?"}
    CHOOSE -->|LIGHT| LIGHT["LightFactory"]
    CHOOSE -->|DARK| DARK["DarkFactory"]
    LIGHT --> SCREEN["SettingsScreen uses WidgetFactory"]
    DARK --> SCREEN
```

The diagram shows that **configuration sources only decide the variant**, whereas the concrete factory decides how to create *the entire product family*. As a result, changing the theme does not scatter `if (theme == ...)` statements across individual screens.

## 3. Variant Selection Rules and Precedence

An application should publish a clear precedence order, because multiple sources can coexist. In this example:

**Command-line arguments > Environment variables > Configuration file > Default value.**

| Source | How It Is Specified | Precedence | Typical Use |
| --- | --- | --- | --- |
| CLI | `--theme=light` or `--theme=dark` | 1 — highest | Manual runs, testing, single-run overrides |
| Environment variable | `APP_THEME=light` or `APP_THEME=dark` | 2 | Containers, CI/CD, deployment-environment config |
| Configuration file | `theme=light` or `theme=dark` in `app.properties` | 3 | Default configuration of a deployment |
| Default value | `light` | 4 — lowest | Quick runs without configuration |

For example, if `app.properties` says `theme=dark` but `APP_THEME=light`, the result is `light`. If `--theme=dark` is also passed, the final result is `dark`. A higher-precedence source **overrides the entire variant selection**, rather than creating part of the products from one factory and the rest from another.

An important distinction: **not specified** is different from **specifying an invalid value**. If `--theme=blue` is passed or `APP_THEME` is set to an empty string, the application should report a clear error instead of silently falling back to a lower-precedence source. This catches configuration mistakes early and prevents the application from running with an unintended UI.

## 4. Standalone Runnable Java 17 Example

Create a file named `VariantSelectionDemo.java` with the code below. The example uses string output from `render()` to observe the product family; in a real UI application, products can be widgets, renderers, or platform integration objects.

```java
import java.io.IOException;
import java.io.Reader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Locale;
import java.util.Properties;

public final class VariantSelectionDemo {

    // Abstract products: client code only knows these interfaces.
    interface Button {
        String render();
    }

    interface Checkbox {
        String render();
    }

    // Abstract factory: creates a compatible product family.
    interface WidgetFactory {
        Button createButton();
        Checkbox createCheckbox();
    }

    // Products of the Light family.
    static final class LightButton implements Button {
        public String render() { return "[Light] Button: Save"; }
    }

    static final class LightCheckbox implements Checkbox {
        public String render() { return "[Light] Checkbox: Agree"; }
    }

    // Products of the Dark family.
    static final class DarkButton implements Button {
        public String render() { return "[Dark] Button: Save"; }
    }

    static final class DarkCheckbox implements Checkbox {
        public String render() { return "[Dark] Checkbox: Agree"; }
    }

    static final class LightFactory implements WidgetFactory {
        public Button createButton() { return new LightButton(); }
        public Checkbox createCheckbox() { return new LightCheckbox(); }
    }

    static final class DarkFactory implements WidgetFactory {
        public Button createButton() { return new DarkButton(); }
        public Checkbox createCheckbox() { return new DarkCheckbox(); }
    }

    // Client knows neither concrete products nor configuration sources.
    static final class SettingsScreen {
        private final WidgetFactory factory;

        SettingsScreen(WidgetFactory factory) {
            this.factory = factory;
        }

        void render() {
            System.out.println(factory.createButton().render());
            System.out.println(factory.createCheckbox().render());
        }
    }

    enum Theme {
        LIGHT, DARK;

        static Theme parse(String raw) {
            String normalized = raw.strip().toLowerCase(Locale.ROOT);
            return switch (normalized) {
                case "light" -> LIGHT;
                case "dark" -> DARK;
                default -> throw new IllegalArgumentException(
                    "Invalid theme: '" + raw + "' (only light or dark is accepted)"
                );
            };
        }
    }

    record Options(String themeFromCli, Path configPath, boolean explicitConfig) {}

    // Example accepts --theme=... and --config=... syntax.
    static Options parseArgs(String[] args) {
        String theme = null;
        Path config = Path.of("app.properties");
        boolean explicitConfig = false;

        for (String arg : args) {
            if (arg.startsWith("--theme=")) {
                if (theme != null) {
                    throw new IllegalArgumentException("--theme specified multiple times");
                }
                theme = arg.substring("--theme=".length());
            } else if (arg.startsWith("--config=")) {
                if (explicitConfig) {
                    throw new IllegalArgumentException("--config specified multiple times");
                }
                String value = arg.substring("--config=".length());
                if (value.isBlank()) {
                    throw new IllegalArgumentException("--config requires a file path");
                }
                config = Path.of(value);
                explicitConfig = true;
            } else {
                throw new IllegalArgumentException("Unsupported argument: " + arg);
            }
        }
        return new Options(theme, config, explicitConfig);
    }

    static Properties loadConfig(Path path, boolean required) throws IOException {
        Properties properties = new Properties();
        if (Files.notExists(path)) {
            if (required) {
                throw new IOException("Configuration file not found: " + path);
            }
            return properties; // Default file is optional.
        }
        try (Reader reader = Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
            properties.load(reader);
        }
        return properties;
    }

    static Theme resolveTheme(Options options, Properties properties) {
        String value;
        if (options.themeFromCli() != null) {
            value = options.themeFromCli();
        } else if (System.getenv("APP_THEME") != null) {
            value = System.getenv("APP_THEME");
        } else {
            value = properties.getProperty("theme", "light");
        }
        return Theme.parse(value);
    }

    // Only map Theme -> concrete factory at the composition root.
    static WidgetFactory createFactory(Theme theme) {
        return switch (theme) {
            case LIGHT -> new LightFactory();
            case DARK -> new DarkFactory();
        };
    }

    public static void main(String[] args) {
        try {
            Options options = parseArgs(args);
            Properties properties = loadConfig(options.configPath(), options.explicitConfig());
            Theme theme = resolveTheme(options, properties);
            WidgetFactory factory = createFactory(theme);

            System.out.println("Selected theme: " + theme);
            new SettingsScreen(factory).render();
        } catch (IllegalArgumentException | IOException ex) {
            System.err.println("Configuration error: " + ex.getMessage());
            System.exit(2);
        }
    }
}
```

Key points in the code:

- `parseArgs` only parses arguments and detects duplicate/unsupported arguments; it does not create UI objects.
- `loadConfig` reads the default file `app.properties` if it exists. When the user explicitly specifies `--config=...`, a missing file becomes an error.
- `resolveTheme` applies a single precedence order and uses `Theme.parse` to validate the value. Uppercase/lowercase values such as `DARK` and leading/trailing whitespace are still accepted.
- `createFactory` centralizes concrete factory selection in one place. `SettingsScreen` depends only on `WidgetFactory`, so it requires no changes when switching between the two product families.

### Trying It Out

Compile (JDK 17 or later):

```bash
javac -encoding UTF-8 VariantSelectionDemo.java
java VariantSelectionDemo --theme=dark
```

Expected output:

```text
Selected theme: DARK
[Dark] Button: Save
[Dark] Checkbox: Agree
```

Create `app.properties` in the same directory where the program runs:

```properties
theme=dark
```

Then running `java VariantSelectionDemo` will select `DARK`, provided neither `APP_THEME` nor `--theme` overrides it. You can specify another file with `java VariantSelectionDemo --config=config/production.properties` (path relative to the current working directory). Example of setting an environment variable in PowerShell:

```powershell
$env:APP_THEME = 'light'
java VariantSelectionDemo
Remove-Item Env:APP_THEME
```

On Linux/macOS, you can apply an environment variable for a single command with `APP_THEME=light java VariantSelectionDemo`.

## 5. Scenarios to Verify

| `app.properties` File | `APP_THEME` | CLI | Factory Created |
| --- | --- | --- | --- |
| No file | Not set | Not set | `LightFactory` (default) |
| `theme=dark` | Not set | Not set | `DarkFactory` |
| `theme=dark` | `light` | Not set | `LightFactory` |
| `theme=light` | `light` | `--theme=dark` | `DarkFactory` |
| `theme=dark` | `unknown` | Not set | Configuration error, no factory created |
| `theme=dark` | `unknown` | `--theme=light` | `LightFactory` because CLI has higher precedence |
| `theme=dark` | Not set | `--theme=` | Configuration error, does not fall back to `dark` |

This example intentionally **reads configuration at startup and selects one factory for the session**. Changing the file or environment variable after the program has started will not automatically change the factory. Supporting dynamic changes requires additionally designing state update mechanisms, object lifecycle management, and consistent recreation of related products.

## 6. Common Design Mistakes

**Scattering variant selection across multiple places.** If `SettingsScreen`, `ProfileScreen`, and `Dialog` all read `APP_THEME` and pick classes individually, precedence rules can easily drift and products can go out of sync. Select `WidgetFactory` once, then pass it via constructor or a dependency injection mechanism.

**Mixing two product families.** For instance, using `LightButton` with `DarkCheckbox` can make the UI inconsistent. A concrete factory must be responsible for creating all product types that the client needs. If the product family gains a `Menu`, add `createMenu()` to the factory contract and implement it in the corresponding concrete factories.

**Parsing variant names inside concrete factories.** Factories like `DarkFactory` should know *how to create* Dark products, without needing to know environment variable names, config file paths, or CLI syntax. This separation allows the same factory to be reused in desktop apps, services, or tests.

**Silently falling back to the default on invalid configuration.** `darkk` is very likely a typo. Fail early with a message containing the configuration key and the allowed set of values. The default should only apply when no source provides a value.

**Tightly coupling the client to the number of variants.** Code like `if (theme == DARK) new DarkButton()` in the client causes every new variant to trigger widespread changes. The client should depend on the abstract factory; only the mapping logic and new concrete classes need to be extended. If the number of variants is large or provided via plugins, the centralized `switch` can be replaced with a `Map<Theme, Supplier<WidgetFactory>>` registry.

## 7. When Should You Use This Selection Approach?

Selecting from CLI/config file/environment variables is useful when an application has **interchangeable component families**: light/dark themes, adapters for multiple providers, compatible encoders/decoders, or staging/production storage layers. It is especially suitable when the variant is decided at deployment or startup time.

However, **having a configuration flag alone does not automatically create a need for Abstract Factory**. If a variant only changes a single value, an enum or regular configuration may suffice. Abstract Factory is useful when one choice must determine **multiple related products** and ensure the client uses them as a consistent set.

**Remember:** configuration sources answer the question *"which variant should be selected?"*; Abstract Factory answers *"how do we create the entire family of objects for that variant?"*. Keeping these two responsibilities separate enables the application to swap implementations without modifying the business logic that uses the products.
