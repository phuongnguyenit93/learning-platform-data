# Registering a New Factory in Configuration or Variant Discovery Mechanisms

Once an application already uses **Abstract Factory** to create compatible product suites, writing a new concrete factory is only part of the job. The application must also **know that the factory exists** and **be able to select it at runtime**. This lesson in the **Adding Product Families** chapter explains two ways to organize that in Java: explicit registration in a **factory registry** followed by configuration-based selection, or discovering available factories via **Java ServiceLoader**.

The running example is an application with two product types: **Button** and **Checkbox**. Initially, the application supports two UI families: **Light** and **Dark**. Then, we add the **High Contrast** family to serve high-contrast needs without changing the code that uses the products.

## 1. Separating Three Tasks: Implementation, Registration, and Selection

When adding a product family, three tasks that are often lumped together should be kept distinct:

| Task | Question | Example |
| --- | --- | --- |
| **Implementation** | Which products does the new family create? | HighContrastThemeFactory creates HighContrastButton and HighContrastCheckbox |
| **Registration** | Where does the system discover how to create that family? | Mapping the key high-contrast to a factory supplier |
| **Selection** | Which family is used in this run? | Configuration ui.theme=high-contrast |

**Registration is not the same as selection.** Registering the three families Light, Dark, and High Contrast only tells the application that it **can** create all three; the configuration value determines **which family is used** for a specific screen.

The product matrix preserves the Abstract Factory structure:

| Family / Type | Button | Checkbox | Factory |
| --- | --- | --- | --- |
| Light | LightButton | LightCheckbox | LightThemeFactory |
| Dark | DarkButton | DarkCheckbox | DarkThemeFactory |
| High Contrast | HighContrastButton | HighContrastCheckbox | HighContrastThemeFactory |

The client works exclusively through the **Button**, **Checkbox**, and **ThemeFactory** interfaces. The registry or discovery mechanism lives at the **composition root** (where dependencies are wired together), the place allowed to know concrete implementation classes and configuration rules.

### Initialization Flow

~~~mermaid
flowchart LR
    A["Config: ui.theme"] --> B["Select product family key"]
    C["Explicit registration"] --> R["ThemeFactoryRegistry"]
    D["ServiceLoader"] --> R
    B --> R
    R --> F["Selected ThemeFactory"]
    F --> P1["Matching Button"]
    F --> P2["Matching Checkbox"]
    P1 --> U["SettingsPanel"]
    P2 --> U
~~~

**Key design takeaway:** the *registration* branch can use either explicit registration or automatic discovery, while the **SettingsPanel** code and the **ThemeFactory** contract stay unchanged.

## 2. Explicit Registration Using a Factory Registry

A **Factory Registry** is a lookup map from a **family identifier key** to **how to create the concrete factory**. The key can be light, dark, or high-contrast. Rather than putting Java class names in configuration, we use keys meaningful to operators and validate allowed factories at startup.

A registry should enforce at least three rules:

1. **Reject empty or malformed keys.** Whitespace and casing can be normalized in a single place.
2. **Reject duplicate key registrations.** Two providers both claiming high-contrast produce ambiguous behavior if one silently overwrites the other.
3. **Fail clearly when selecting a non-existent key.** Avoid silently falling back to Light when the user requested Dark, which hides misconfiguration.

### 2.1. Complete Java Example

To run standalone, the following example places the interfaces and nested classes in a single file **Main.java**. In a real project, they can be split into separate files and packages by responsibility.

~~~java
import java.util.LinkedHashMap;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.function.Supplier;

public class Main {
    // Two abstract product types.
    interface Button {
        String render();
    }

    interface Checkbox {
        String render();
    }

    // Abstract Factory: creates a suite of products for the same theme.
    interface ThemeFactory {
        Button createButton();
        Checkbox createCheckbox();
    }

    // Light family.
    static final class LightButton implements Button {
        public String render() {
            return "[Light] Button";
        }
    }

    static final class LightCheckbox implements Checkbox {
        public String render() {
            return "[Light] Checkbox";
        }
    }

    static final class LightThemeFactory implements ThemeFactory {
        public Button createButton() {
            return new LightButton();
        }

        public Checkbox createCheckbox() {
            return new LightCheckbox();
        }
    }

    // Dark family.
    static final class DarkButton implements Button {
        public String render() {
            return "[Dark] Button";
        }
    }

    static final class DarkCheckbox implements Checkbox {
        public String render() {
            return "[Dark] Checkbox";
        }
    }

    static final class DarkThemeFactory implements ThemeFactory {
        public Button createButton() {
            return new DarkButton();
        }

        public Checkbox createCheckbox() {
            return new DarkCheckbox();
        }
    }

    // New family: High Contrast.
    static final class HighContrastButton implements Button {
        public String render() {
            return "[High Contrast] Button";
        }
    }

    static final class HighContrastCheckbox implements Checkbox {
        public String render() {
            return "[High Contrast] Checkbox";
        }
    }

    static final class HighContrastThemeFactory implements ThemeFactory {
        public Button createButton() {
            return new HighContrastButton();
        }

        public Checkbox createCheckbox() {
            return new HighContrastCheckbox();
        }
    }

    // Registry stores how to create a factory without instantiating every factory upfront.
    static final class ThemeFactoryRegistry {
        private final Map<String, Supplier<? extends ThemeFactory>>
                registrations = new LinkedHashMap<>();

        void register(String id, Supplier<? extends ThemeFactory> supplier) {
            String key = normalize(id);
            Objects.requireNonNull(supplier, "Factory supplier must not be null");

            if (registrations.putIfAbsent(key, supplier) != null) {
                throw new IllegalStateException(
                        "Duplicate factory key: " + key);
            }
        }

        ThemeFactory create(String id) {
            String key = normalize(id);
            Supplier<? extends ThemeFactory> supplier = registrations.get(key);

            if (supplier == null) {
                throw new IllegalArgumentException(
                        "Unknown family '" + key + "'. Supported families: "
                                + registrations.keySet());
            }

            return Objects.requireNonNull(
                    supplier.get(), "Registered factory returned null: " + key);
        }

        private static String normalize(String id) {
            if (id == null) {
                throw new IllegalArgumentException("Factory key is null");
            }
            String key = id.trim().toLowerCase(Locale.ROOT);
            if (!key.matches("[a-z][a-z0-9-]*")) {
                throw new IllegalArgumentException(
                        "Invalid factory key: " + id);
            }
            return key;
        }
    }

    // Client does not know concrete factories or concrete products.
    static final class SettingsPanel {
        private final Button button;
        private final Checkbox checkbox;

        SettingsPanel(ThemeFactory factory) {
            Objects.requireNonNull(factory, "factory");
            this.button = factory.createButton();
            this.checkbox = factory.createCheckbox();
        }

        String show() {
            return button.render() + System.lineSeparator()
                    + checkbox.render();
        }
    }

    public static void main(String[] args) {
        ThemeFactoryRegistry registry = new ThemeFactoryRegistry();

        // REGISTRATION: three families can be created.
        registry.register("light", LightThemeFactory::new);
        registry.register("dark", DarkThemeFactory::new);
        registry.register("high-contrast", HighContrastThemeFactory::new);

        // SELECTION: change configuration without modifying SettingsPanel.
        String selected = System.getProperty("ui.theme", "light");
        ThemeFactory factory = registry.create(selected);

        System.out.println(new SettingsPanel(factory).show());
    }
}
~~~

The example uses only features available since **Java 8**. Compile with a JDK supporting UTF-8:

~~~text
javac -encoding UTF-8 Main.java
java Main
[Light] Button
[Light] Checkbox

java -Dui.theme=dark Main
[Dark] Button
[Dark] Checkbox

java -Dui.theme=high-contrast Main
[High Contrast] Button
[High Contrast] Checkbox
~~~

Running with the system property **-Dui.theme=high-contrast** demonstrates that the application registered the new family and can select it via configuration, while **SettingsPanel** contains no if/else conditions for the three themes.

### 2.2. Why Does the Registry Store a Supplier Instead of a Factory Instance?

A **Supplier** describes how to instantiate a factory when needed. This is useful when a factory has its own configuration or lifecycle: the registry does not have to construct every factory at registration time. In the example, **HighContrastThemeFactory::new** is a constructor reference, equivalent to a no-argument function returning a new instance.

This is a **design choice**, not a strict requirement of Abstract Factory. If factories are immutable and shareable, the registry can hold instances instead of Suppliers. When a factory manages expensive resources such as connections, its lifecycle and resource closing must be designed properly; a simple registry does not solve that automatically.

### 2.3. How to Add a New Family with Explicit Registration

Suppose later there is a **Sepia** (warm brown-toned) family:

1. Create **SepiaButton** and **SepiaCheckbox**, implementing the two existing product interfaces.
2. Create **SepiaThemeFactory** implementing both createButton() and createCheckbox().
3. Register the key at the composition root:

~~~java
registry.register("sepia", SepiaThemeFactory::new);
~~~

4. Select the new family via configuration:

~~~text
java -Dui.theme=sepia Main
~~~

At this point, **ThemeFactory**, **Button**, **Checkbox**, or **SettingsPanel** do not need edits. What changes is the new family's code, the registration site, and packaging/deployment. If the original product types are no longer enough to describe the new family, the task is no longer merely *adding a family*; you need to consider changing the contract.

## 3. Reading Factory Selection from a Configuration File

The example above uses a Java system property to stay focused on registration. In a deployed application, operators may use a configuration file:

~~~properties
# ui.properties
ui.theme=high-contrast
~~~

You can replace reading **System.getProperty** in Main by loading **Properties**:

~~~java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Paths;
import java.util.Properties;

Properties settings = new Properties();
try (InputStream input = Files.newInputStream(Paths.get("ui.properties"))) {
    settings.load(input);
}

String selected = settings.getProperty("ui.theme", "light");
ThemeFactory factory = registry.create(selected);
~~~

This is a **drop-in snippet at the factory-selection site**, not a standalone program. When using this approach, **ui.properties** must exist at the path the application expects; if missing, opening the file throws IOException and must be handled according to the system's startup policy.

Distinguish clearly between:

- **Registered factories list:** determines **which families the application can provide**.
- **The ui.theme value:** determines **which family is requested** in the current run.
- **Packaged JAR files:** determine **whether the implementation class is actually present** to be instantiated.

If you set ui.theme=sepia without registering SepiaThemeFactory, the registry will **report an unknown-key error**. Merely editing a configuration file does not make a non-existent Java class or plugin appear out of thin air.

### Configuration-Driven Registration and Reflection Trade-offs

Some systems prefer declaring the **key → class name** mapping directly in a configuration file, for example:

~~~properties
ui.theme=sepia
theme.factory.sepia=com.example.theme.SepiaThemeFactory
~~~

To actually support this, the application needs a loader that reads the **theme.factory.** prefix, loads the corresponding class, checks that it implements **ThemeFactory**, instantiates it (or creates a supplier), and puts it into the registry. In Java, such a loader typically uses reflection like **Class.forName**, **asSubclass**, and **getDeclaredConstructor**. The snippet above is an **expected configuration format**, not an existing feature of the Main program written in Section 2.

The class-name approach carries trade-offs to weigh:

- Class names are implementation details leaked into configuration, easily breaking when packages or classes are renamed.
- The class must be present on the classpath/module path and satisfy instantiation conventions.
- Errors may surface late at startup due to wrong class names, inaccessible constructors, or missing dependencies.
- If the configuration source is untrusted, dynamically loading arbitrary classes is a significant security risk.

For small projects or a bounded number of families, **explicit registration** is usually easier to read and control. If the real requirement is loading families developed and packaged as independent plugins, Java's **ServiceLoader** mechanism can be used.

## 4. Discovering Factories with Java ServiceLoader

**ServiceLoader** is Java's built-in SPI (*Service Provider Interface*) mechanism. Instead of the application knowing every implementation class, plugins **declare providers** of an interface. The application calls ServiceLoader to find providers present on the classpath or module path.

ServiceLoader does not work by scanning every class to see if its name ends in Factory. It relies on **valid provider registration**: typically a service file in **META-INF/services** when running on the classpath, or a **provides ... with ...** declaration when running with the Java Platform Module System (JPMS).

### 4.1. Designing the Service Provider Interface

Unlike ThemeFactory (which creates **Button** and **Checkbox**), a **ThemeFactoryProvider** advertises the **family ID** and knows how to **create a ThemeFactory**. Separating these two contracts lets the application discover each plugin without forcing concrete factories themselves to supply registration metadata.

When splitting into a real plugin project, **Button**, **Checkbox**, **ThemeFactory**, and **ThemeFactoryProvider** should be **public top-level** interfaces residing in a shared API JAR. For instance, in package **demo.api**:

~~~java
// File: demo/api/ThemeFactoryProvider.java
package demo.api;

public interface ThemeFactoryProvider {
    String id();
    ThemeFactory createFactory();
}
~~~

The shared API's product interfaces and abstract factory can be declared as follows:

~~~java
// File: demo/api/Button.java
package demo.api;
public interface Button {
    String render();
}

// File: demo/api/Checkbox.java
package demo.api;
public interface Checkbox {
    String render();
}

// File: demo/api/ThemeFactory.java
package demo.api;
public interface ThemeFactory {
    Button createButton();
    Checkbox createCheckbox();
}
~~~

**Note:** the three public declarations above are the contents of **three separate Java files** named in the comments; do not copy all three verbatim into a single Java file. These interfaces ensure the application and plugins share a consistent binary contract.

### 4.2. Creating a Provider for the High Contrast Family

Inside the plugin, implement ThemeFactory and a public provider:

~~~java
// File: demo/highcontrast/HighContrastThemeFactory.java
package demo.highcontrast;

import demo.api.Button;
import demo.api.Checkbox;
import demo.api.ThemeFactory;

public final class HighContrastThemeFactory implements ThemeFactory {
    @Override
    public Button createButton() {
        return () -> "[High Contrast] Button";
    }

    @Override
    public Checkbox createCheckbox() {
        return () -> "[High Contrast] Checkbox";
    }
}
~~~

~~~java
// File: demo/highcontrast/HighContrastProvider.java
package demo.highcontrast;

import demo.api.ThemeFactory;
import demo.api.ThemeFactoryProvider;

public final class HighContrastProvider implements ThemeFactoryProvider {
    public HighContrastProvider() {
        // Public no-arg constructor for classpath ServiceLoader.
    }

    @Override
    public String id() {
        return "high-contrast";
    }

    @Override
    public ThemeFactory createFactory() {
        return new HighContrastThemeFactory();
    }
}
~~~

This provider is the object discovered by ServiceLoader. **HighContrastThemeFactory** remains the concrete factory following Abstract Factory; the provider only handles **putting the factory into the available list**.

### 4.3. Declaring the Provider When Using the Classpath

In the plugin JAR, add a resource file at the exact path:

~~~text
META-INF/services/demo.api.ThemeFactoryProvider
~~~

The file contents are the **fully qualified class names of the providers**, one per line:

~~~text
demo.highcontrast.HighContrastProvider
~~~

This file must be **packaged into the plugin JAR**. Misspelling the interface package, misspelling the provider class name, or omitting the resource during build can prevent ServiceLoader from finding the provider. On the classpath, the provider must be a valid concrete class with a public no-argument constructor so ServiceLoader can instantiate it by standard convention.

### 4.4. Putting Discovered Providers into the Registry

The application can keep core families explicitly registered, then add families from plugins:

~~~java
// Illustrative snippet at the composition root.
// ThemeFactoryRegistry has the register(id, supplier) API as in Section 2;
// the classes and SPI here must be separated into shared public types.
ThemeFactoryRegistry registry = new ThemeFactoryRegistry();
registry.register("light", LightThemeFactory::new);
registry.register("dark", DarkThemeFactory::new);

for (ThemeFactoryProvider provider
        : java.util.ServiceLoader.load(ThemeFactoryProvider.class)) {
    registry.register(provider.id(), provider::createFactory);
}

String selected = System.getProperty("ui.theme", "light");
ThemeFactory factory = registry.create(selected);
SettingsPanel panel = new SettingsPanel(factory);
~~~

This is an **integration snippet** for a multi-JAR architecture; it does not directly replace the single-file Main.java from Section 2 without separating the interfaces/registry into shared public types. With the HighContrastProvider plugin properly packaged and present at runtime, the registry gains the **high-contrast** key; SettingsPanel and the registry loop do not need to know the class name HighContrastThemeFactory.

**Discovery** and **selection** remain independent: having a plugin present does not force the system to use it. Configuration selects high-contrast only when the operator requests it.

### 4.5. Using ServiceLoader with the Java Module System

If the application uses **JPMS** (module-info.java), instead of the classpath META-INF/services file, the application module declares **uses**, while the plugin module declares **provides**:

~~~java
// Application module-info.java
module demo.app {
    requires demo.api;
    uses demo.api.ThemeFactoryProvider;
}
~~~

~~~java
// High Contrast plugin module-info.java
module demo.highcontrast {
    requires demo.api;
    provides demo.api.ThemeFactoryProvider
            with demo.highcontrast.HighContrastProvider;
}
~~~

The **demo.api** module must export the **demo.api** package so the application and plugins can use the interfaces. An application running on the module path needs appropriate configuration/module resolution so the provider module is visible. This is JPMS's registration mechanism; do not assume that merely dropping a JAR on disk causes ServiceLoader to load it automatically.

## 5. Comparing Explicit Registration and Automatic Discovery

| Criterion | Explicit registration registry | ServiceLoader provider discovery |
| --- | --- | --- |
| **Adding a new family** | Add products, concrete factory, and one registration line at the composition root | Develop provider, declare service/module, and package plugin |
| **Compile-time dependencies** | Registration code typically references concrete factory classes | Application needs only the SPI; plugin depends on the shared API |
| **How a family is selected** | Uses a registered configuration key | Still uses a configuration key after provider discovery |
| **Simplicity** | Easy to read, easy to trace instantiation | More moving parts: classpath/module path, resources, SPI versioning |
| **Extensibility via new JARs** | Usually requires updating wiring code and repackaging the app | Compatible plugins can be added without modifying app code, if packaging/loading supports it |
| **Error detection** | Many errors surface during compilation | Some errors appear only when discovering and instantiating providers at runtime |
| **Provider control** | List is explicitly chosen | Must control which plugins are present and allowed to register |

**Selection guidance:** applications with only a few themes developed together usually fit an explicit registry well. Platforms extended by plugins from multiple teams benefit from ServiceLoader, provided there are clear conventions for SPI, versioning, packaging, and error handling.

## 6. Failure Modes to Anticipate When Adding a Product Family

### 6.1. Duplicate, Invalid, or Missing Keys

If two providers both declare **id=dark**, silent overwriting creates behavior dependent on load order. **Never rely on ServiceLoader discovery order** to choose the default factory. The registry in Section 2 rejects duplicate keys, and when an unregistered key is requested, it reports the list of valid keys.

Keys should be short, stable, and decoupled from Java class names. A consistent naming convention like **light**, **dark**, **high-contrast** keeps configuration, testing, and documentation easy to follow.

### 6.2. Provider Named but Fails to Load

Discovery can fail due to:

- Missing or malformed META-INF/services file.
- Provider class missing from the runtime artifact.
- Provider not implementing the SPI interface properly or lacking a valid instantiation mechanism.
- Incompatible library/API versions or missing plugin dependencies.
- Incorrect uses/provides declarations or module path configuration.

Java may throw **ServiceConfigurationError** when handling an invalid provider. The application should report an error with context (provider, JAR, or related key) and explicitly decide whether to **halt startup** or **skip optional plugins**. Do not swallow all errors and silently fall back to another family, as that hides misconfiguration.

### 6.3. New Factory Creates Incomplete or Wrong-Family Products

Successfully loading a provider is **not enough** to prove the concrete factory is correct. For instance, HighContrastThemeFactory might accidentally return LightCheckbox. The Java contract only specifies the return type Checkbox; it does not encode the product family in the type system.

Therefore, each new family must be verified to:

1. Create **all product types** declared by ThemeFactory.
2. Produce products belonging to the **same family** and obeying actual UI/compatibility rules.
3. Allow the client to operate through abstract products without casting to concrete products.
4. Produce a clear error when configuration requests an unavailable family.

### 6.4. Switching Factories While the System Is Already Running

A registry makes family selection easy at initialization time. If **SettingsPanel** has already stored its Button and Checkbox, changing the ui.theme key or adding a new provider **does not automatically convert** existing objects to the other family. To switch themes at runtime, the application must actively recreate the products or have an update mechanism while handling active data and state.

### 6.5. Loading Untrusted Plugins

A provider is executable Java code running inside the application process. Only load plugins from controlled sources and classpaths; never pass a class-name string from an untrusted source into arbitrary reflection. ServiceLoader provides a discovery mechanism; it is **not a security sandbox** for plugin code.

## 7. Verification Process for Registering a New Factory

For both explicit registration and ServiceLoader, verify two layers of behavior: **the registry finds the right factory** and **the factory creates the right product suite**.

| Test scenario | Action | Expected result |
| --- | --- | --- |
| Select existing family | ui.theme=light or dark | Client receives matching Button and Checkbox for that theme |
| Select new family | ui.theme=high-contrast | Client receives both High Contrast products |
| No key provided | Omit ui.theme | Uses the documented default value |
| Non-existent key | ui.theme=unknown | Clear error listing available keys |
| Duplicate key registration | Register the same id twice | Rejects duplicate key, no silent overwrite |
| Unpackaged provider | Omit plugin JAR or service resource | New key not found or provider load error reported as appropriate |
| Contract-violating provider | Factory returns wrong-family product | Compatibility tests catch the mismatch |
| Add family without changing client | Change only registration/packaging and config | SettingsPanel stays untouched |

In the Main program from Section 2, you can test the duplicate-key case by **temporarily** adding this statement after the first light registration:

~~~java
registry.register("LIGHT", DarkThemeFactory::new);
~~~

Because the registry normalizes casing, that line must throw **IllegalStateException** for the key light. This is an example of checking detection of conflicting configuration; do not leave this line in normal builds.

With ServiceLoader, write a dedicated integration test that packages a real plugin JAR, verifies the **META-INF/services** resource is included in the JAR, and confirms discovery/registration works under the exact classpath or module path setup used in production.

## 8. Design Decisions When Using Multiple Factories

### Where Should a Factory Be Selected?

Typically, place discovery, registration, and selection at the **composition root**, where SettingsPanel or similar services are constructed. If different regions of an application use different families (for example, previewing two themes side by side), each region can receive its **own ThemeFactory**; the registry is a catalog of choices rather than forcing the entire process to use only one family.

### Should Every Client Access the Registry Directly?

Not necessarily. In the example, the client receives only the selected **ThemeFactory**. If SettingsPanel directly reads configuration and looks up the registry, it becomes coupled to the selection mechanism, increasing dependencies and making testing harder. Give a client access to the registry only when the business feature itself needs to list and switch families, such as a theme-picker screen for the user.

### Should One Factory Create Every Product in the System?

No. A concrete factory should create a **set of related products governed by the same compatibility rules**. If product groups are completely independent, do not lump them into one huge interface just to have a single registry. Adding a new **product type** forces updates to the factory interface and every concrete factory; adding a new **family** mainly adds a set of implementations conforming to the existing contract.

### When Should Plugin-Based Extension Be Avoided?

If families rarely change and can be compiled and released alongside the application, an explicit registry is usually easier to trace and carries less configuration risk. ServiceLoader pays off when independence in **development, packaging, and deployment** matters enough to justify managing SPIs, dependencies, and provider loading errors.

## 9. Practice Exercises

**Exercise A — Add the Sepia family to the registry:** starting from Main.java in Section 2, create SepiaButton, SepiaCheckbox, and SepiaThemeFactory, register id sepia, and select it via the system property. Verify that both output lines belong to the Sepia family and that SettingsPanel is unmodified.

**Exercise B — Test misconfiguration cases:** test an empty id, an id with spaces, a duplicate id differing only in case, and an unregistered id. Explain when the registry should reject and when it may normalize.

**Exercise C — Turn a family into a plugin:** move HighContrastThemeFactory and HighContrastProvider into a separate JAR, create META-INF/services/demo.api.ThemeFactoryProvider, and invoke ServiceLoader from the application. Verify that without the plugin the high-contrast key is unavailable, and with the plugin the application selects it via ui.theme=high-contrast.

**Exercise D — Analyze runtime changes:** while the application is displaying the Light theme, a new plugin is added. Describe the conditions needed to re-discover providers (if reloading is supported) and the steps required to rebuild the screen with the new family. Do not assume ServiceLoader watches a plugin directory or automatically updates already-created objects.

## 10. Key Takeaways

- **Implementation** creates the products and concrete factory of the new family; **registration** makes that family discoverable; **selection** decides which family to use in a specific run.
- **An explicit registry** fits well when the factory list is controlled within the application. Configuration selects by stable key without exposing concrete class names to the client.
- **ServiceLoader** fits plugin architectures: providers publish an ID and how to create a factory, while the application discovers providers via SPI and packaging metadata.
- **No mechanism automatically guarantees consistency across products** if a concrete factory is implemented wrongly; each family's product suite still needs verification.
- When adding a new family, Abstract Factory's goal is to keep **the contract and client code stable**, concentrating changes in the family implementation, registration or discovery, configuration, and packaging.
