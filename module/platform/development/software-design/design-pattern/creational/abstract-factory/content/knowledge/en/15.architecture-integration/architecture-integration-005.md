# Discovering ConcreteFactory via Java ServiceLoader for Plugin Architecture

> **Chapter:** Architecture Integration  
> **Module:** `SOFTWARE_DESIGN_DESIGN_PATTERN_CREATIONAL_ABSTRACT_FACTORY` — Learning about Abstract Factory in Design Patterns.  
> **Goal:** Use `java.util.ServiceLoader` to discover `ConcreteFactory` implementations packaged as plugins, select the right product family through a shared contract, and evaluate the limits of this integration approach.

## 1. From Abstract Factory to Plugin Extensibility

Suppose a desktop application already uses Abstract Factory to create two kinds of widgets:

- `Button`: an interactive button.
- `Checkbox`: a selection box.

Each UI family provides corresponding versions:

| Widget family | ConcreteFactory | Button | Checkbox |
| --- | --- | --- | --- |
| Windows | `WindowsUiFactory` | `WindowsButton` | `WindowsCheckbox` |
| macOS | `MacUiFactory` | `MacButton` | `MacCheckbox` |

In a typical implementation, the entry point might select the factory with a `switch`:

~~~java
UiFactory factory;
switch (platform) {
    case "windows":
        factory = new WindowsUiFactory();
        break;
    case "macos":
        factory = new MacUiFactory();
        break;
    default:
        throw new IllegalArgumentException("Unsupported platform");
}
~~~

This snippet illustrates the idea of choosing a variant, yet **the core application must know the concrete factory class names**. If the development team wants to distribute an independent Linux plugin, the startup code must be modified to recognize `LinuxUiFactory`, and the core application must be repackaged or recompiled.

With a **plugin architecture**, the goal changes: the core application only knows **the `UiFactory` contract**, while independent plugins supply concrete implementations. At startup, the application **discovers** available factories on the classpath or module path, then selects a factory via an identifier such as `"windows"` or `"macos"`.

That requirement fits Java's `ServiceLoader`.

> **Distinction:** Abstract Factory decides *how to create a compatible product family*; `ServiceLoader` decides *how to locate implementations of a service interface*. The two mechanisms work together, but neither replaces the other.

## 2. What Is ServiceLoader, and What Does It Find?

`java.util.ServiceLoader<S>` is Java's convention-based *service provider* discovery mechanism. The application defines a **service type** (usually an interface), while libraries/plugins advertise implementation classes (*providers*) of that service.

In this lesson:

| ServiceLoader concept | Role in Abstract Factory |
| --- | --- |
| Service type | `UiFactory` — AbstractFactory |
| Provider class | `WindowsUiFactory`, `MacUiFactory` — ConcreteFactory |
| Provider instance | Factory object instantiated by ServiceLoader during iteration |
| Plugin JAR | Package containing the ConcreteFactory and ConcreteProducts of one family |
| Client | Screen using `UiFactory` and the product interfaces |

Flow diagram:

~~~mermaid
flowchart TD
    subgraph Host["Core application"]
        A["Main / Composition root"]
        B["ServiceLoader<UiFactory>"]
        C["Registry by id"]
        D["LoginScreen"]
    end
    subgraph Plugins["Plugin JAR"]
        E["WindowsUiFactory"]
        F["MacUiFactory"]
    end
    A --> B
    B -->|discovers provider| E
    B -->|discovers provider| F
    E --> C
    F --> C
    A -->|selects id| C
    C -->|selected UiFactory| D
    D -->|createButton and createCheckbox| G["Same widget family"]
~~~

The program does not need to import `WindowsUiFactory` or `MacUiFactory`. Those classes only need to implement the service interface properly and be declared according to ServiceLoader rules.

### Two Ways to Declare Providers

Java supports two main forms:

1. **On the traditional classpath:** inside the plugin JAR, include the file `META-INF/services/<fully qualified name of the service interface>`. Each non-comment line specifies the fully qualified name of a provider class.
2. **In named modules (JPMS):** the plugin uses the `provides ... with ...` clause in `module-info.java`, while the module consuming the service declares `uses ...`.

This lesson implements **classpath + `META-INF/services`** first, then explains the differences when using Java modules.

## 3. Designing the API Boundary Between Host and Plugins

A plugin can only integrate with the host when both know **the shared contract**. The contract must reside in an API library that both the host and plugins depend on.

We place the API in package `demo.api`:

~~~java
// api/src/demo/api/UiFactory.java
package demo.api;

public interface UiFactory {
    // Identifier used to select a discovered provider.
    String id();

    // Product interfaces belonging to the shared contract.
    Button createButton();
    Checkbox createCheckbox();

    interface Button {
        String render();
    }

    interface Checkbox {
        String render();
    }
}
~~~

In this example, `Button` and `Checkbox` are **nested interfaces inside `UiFactory`** to keep the file count smaller. They remain two separate product interfaces in terms of responsibility. In large projects, they can easily be separated into `demo.api.Button` and `demo.api.Checkbox`.

API rules:

- `id()` returns a **stable, unique** identifier for each family. For example: `"windows"` or `"macos"`.
- `createButton()` and `createCheckbox()` return **interfaces**, avoiding coupling the host to concrete product classes.
- Every ConcreteFactory must create two products **belonging to the same family**.
- The host does **not** need to know the class names of any plugin's Button, Checkbox, or factory implementations.

Note that using `String` lets a new plugin introduce an identifier that did not exist in the core code; if a fixed enum is used for all variants, the system may have to modify the API to add a new enum constant. When the set of variants is centrally managed and fixed, an enum remains a sensible choice. When external plugins can introduce new identifiers, a normalized string or a value object is usually more flexible.

## 4. Splitting the Project Structure into API, Application, and Plugins

The example uses a minimal directory structure:

~~~text
plugin-demo/
├── api/
│   └── src/demo/api/UiFactory.java
├── app/
│   └── src/demo/app/Main.java
├── windows/
│   ├── src/demo/plugins/windows/WindowsUiFactory.java
│   └── resources/META-INF/services/demo.api.UiFactory
└── mac/
    ├── src/demo/plugins/mac/MacUiFactory.java
    └── resources/META-INF/services/demo.api.UiFactory
~~~

Dependency split:

~~~mermaid
flowchart LR
    APP["app.jar"] --> API["api.jar"]
    WIN["windows-plugin.jar"] --> API
    MAC["mac-plugin.jar"] --> API
    APP -. "no compile-time dependency" .-> WIN
    APP -. "no compile-time dependency" .-> MAC
~~~

`app.jar` only needs `api.jar` to **compile**. At **runtime**, whichever plugin JARs are provided on the classpath, ServiceLoader can discover the providers inside them.

Plugins can be developed, tested, and packaged separately as long as they adhere to a compatible API version. This places the extension point at **an architectural boundary**, rather than adding `if` statements by plugin name inside screen code.

## 5. Writing ConcreteFactory and ConcreteProducts in the Windows Plugin

Create `windows/src/demo/plugins/windows/WindowsUiFactory.java`:

~~~java
package demo.plugins.windows;

import demo.api.UiFactory;

public final class WindowsUiFactory implements UiFactory {

    // Classpath providers require a public class and a public no-arg constructor.
    public WindowsUiFactory() {
    }

    @Override
    public String id() {
        return "windows";
    }

    @Override
    public UiFactory.Button createButton() {
        return new WindowsButton();
    }

    @Override
    public UiFactory.Checkbox createCheckbox() {
        return new WindowsCheckbox();
    }

    private static final class WindowsButton implements UiFactory.Button {
        @Override
        public String render() {
            return "[Windows] Button";
        }
    }

    private static final class WindowsCheckbox
            implements UiFactory.Checkbox {
        @Override
        public String render() {
            return "[Windows] Checkbox";
        }
    }
}
~~~

This is a provider of the `UiFactory` service. The provider class is **public**, implements `UiFactory`, and has a **public no-argument constructor** so the classpath ServiceLoader mechanism can instantiate it.

The ConcreteProducts here are written as `private static` classes nested inside the factory to keep the example compact. Products are returned via `UiFactory.Button` and `UiFactory.Checkbox`, so the host never needs access to those private classes.

The `render()` strings only simulate display output, not real Windows widgets.

### Advertising the Windows Provider via Metadata

Create a UTF-8 text file at the exact path:

~~~text
windows/resources/META-INF/services/demo.api.UiFactory
~~~

**The file content** consists solely of the fully qualified name of the provider class:

~~~text
demo.plugins.windows.WindowsUiFactory
~~~

Here:

- `demo.api.UiFactory` in the **filename** is the fully qualified name of the *service interface*.
- `demo.plugins.windows.WindowsUiFactory` in the **content** is the fully qualified name of the *provider class*.

Do not write `WindowsUiFactory.class`, do not write slash-separated paths, and do not write JAR names. Comment lines starting with `#` are allowed, though unnecessary in this example.

This file must reside **inside the JAR at the exact path `META-INF/services/demo.api.UiFactory`** after packaging. Leaving the file in the source directory without including it in the JAR is a mistake that prevents ServiceLoader from finding the provider.

## 6. Writing an Independent macOS Plugin

Create `mac/src/demo/plugins/mac/MacUiFactory.java`:

~~~java
package demo.plugins.mac;

import demo.api.UiFactory;

public final class MacUiFactory implements UiFactory {

    public MacUiFactory() {
    }

    @Override
    public String id() {
        return "macos";
    }

    @Override
    public UiFactory.Button createButton() {
        return new MacButton();
    }

    @Override
    public UiFactory.Checkbox createCheckbox() {
        return new MacCheckbox();
    }

    private static final class MacButton implements UiFactory.Button {
        @Override
        public String render() {
            return "[macOS] Button";
        }
    }

    private static final class MacCheckbox implements UiFactory.Checkbox {
        @Override
        public String render() {
            return "[macOS] Checkbox";
        }
    }
}
~~~

Create the second metadata file:

~~~text
mac/resources/META-INF/services/demo.api.UiFactory
~~~

With the content:

~~~text
demo.plugins.mac.MacUiFactory
~~~

The system now has **two separate plugin JARs**, each advertising a provider for the same service interface. The filename `META-INF/services/demo.api.UiFactory` in both JARs is **identical**; when ServiceLoader scans the JARs on the classpath, it reads all matching service configuration resources.

If a Linux plugin is added later, developers can create `LinuxUiFactory` and a new descriptor inside the Linux JAR. Since the host already knows `UiFactory`, it **does not need to import the Linux class name**.

## 7. Discovering, Registering, and Selecting ConcreteFactory in the Core Application

Create `app/src/demo/app/Main.java`:

~~~java
package demo.app;

import demo.api.UiFactory;
import java.util.Collections;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.ServiceLoader;
import java.util.TreeMap;

public final class Main {
    private Main() {
    }

    // Normalize both provider ids and user configuration ids.
    static String normalizeId(String value) {
        Objects.requireNonNull(value, "variant id");
        String id = value.trim().toLowerCase(Locale.ROOT);
        if (id.isEmpty()) {
            throw new IllegalArgumentException("Variant id is empty");
        }
        return id;
    }

    // Discover providers and build a read-only registry by id.
    static Map<String, UiFactory> discoverFactories() {
        Map<String, UiFactory> factories = new TreeMap<>();

        ServiceLoader<UiFactory> loader =
                ServiceLoader.load(UiFactory.class);

        // ServiceLoader instantiates providers as they are iterated.
        for (UiFactory candidate : loader) {
            String id = normalizeId(candidate.id());
            UiFactory previous = factories.putIfAbsent(id, candidate);

            if (previous != null) {
                throw new IllegalStateException(
                        "Duplicate UiFactory id: " + id);
            }
        }

        if (factories.isEmpty()) {
            throw new IllegalStateException(
                    "No UiFactory provider was discovered");
        }

        return Collections.unmodifiableMap(factories);
    }

    // Client knows neither ConcreteProducts nor ConcreteFactories.
    static final class LoginScreen {
        private final UiFactory.Button button;
        private final UiFactory.Checkbox checkbox;

        LoginScreen(UiFactory factory) {
            Objects.requireNonNull(factory, "factory");
            this.button = factory.createButton();
            this.checkbox = factory.createCheckbox();
        }

        void show() {
            System.out.println(button.render());
            System.out.println(checkbox.render());
        }
    }

    public static void main(String[] args) {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Usage: Main <variant-id>");
        }

        Map<String, UiFactory> factories = discoverFactories();
        String selectedId = normalizeId(args[0]);

        UiFactory selected = factories.get(selectedId);
        if (selected == null) {
            throw new IllegalArgumentException(
                    "Unsupported variant: " + selectedId
                            + "; supported: " + factories.keySet());
        }

        System.out.println("Supported: " + factories.keySet());
        System.out.println("Selected: " + selectedId);

        // The same factory creates both Button and Checkbox.
        new LoginScreen(selected).show();
    }
}
~~~

### Why Is a Registry Needed After Discovery?

`ServiceLoader` itself allows **iterating over the list of providers**. It does not decide which provider to use for the application's `"windows"` or `"macos"` configuration.

`discoverFactories()` does three additional things:

1. Iterates over the `UiFactory` instances supplied by ServiceLoader.
2. Builds an `id → factory` table while rejecting two providers sharing the same id.
3. Exposes the list of **variants that are actually available** for selection.

`TreeMap` keeps the displayed id list stable in lexicographical order; **you should not rely on the order in which ServiceLoader discovers providers** to give one factory priority over another.

The code does not use a `switch` enumerating plugins. Given a registered id, the host retrieves the `UiFactory` and creates the Button and Checkbox in the exact same way as before.

### Why Not Return Button/Checkbox Directly from ServiceLoader?

The service type here is `UiFactory`, **not** `Button` or `Checkbox`. Discovering each product type separately would force the application back into pairing a Windows Button with a Windows Checkbox itself. By discovering **one ConcreteFactory per family**, the responsibility for producing a **compatible product suite** stays inside Abstract Factory.

## 8. Compiling, Packaging, and Running on Windows PowerShell

The following commands assume you are in the `plugin-demo` directory and have created all **six files** from the previous sections: four Java files and two service descriptors.

You need a JDK supporting `javac` and the `jar --create` syntax (JDK 9 or later). The PowerShell commands below work with the described directory layout:

~~~powershell
New-Item -ItemType Directory -Force -Path out/api,out/app,out/windows,out/mac,dist | Out-Null

javac -encoding UTF-8 -d out/api api/src/demo/api/UiFactory.java

javac -encoding UTF-8 -cp out/api -d out/app app/src/demo/app/Main.java

javac -encoding UTF-8 -cp out/api -d out/windows windows/src/demo/plugins/windows/WindowsUiFactory.java

javac -encoding UTF-8 -cp out/api -d out/mac mac/src/demo/plugins/mac/MacUiFactory.java

Copy-Item -Path windows/resources/META-INF -Destination out/windows -Recurse -Force
Copy-Item -Path mac/resources/META-INF -Destination out/mac -Recurse -Force

jar --create --file dist/ui-api.jar -C out/api .
jar --create --file dist/ui-app.jar -C out/app .
jar --create --file dist/ui-windows.jar -C out/windows .
jar --create --file dist/ui-mac.jar -C out/mac .
~~~

Inspect the contents of the Windows plugin JAR:

~~~powershell
jar --list --file dist/ui-windows.jar
~~~

The listing should include paths equivalent to:

~~~text
META-INF/services/demo.api.UiFactory
demo/plugins/windows/WindowsUiFactory.class
~~~

The JAR also contains the nested classes for the Windows Button and Checkbox. If `META-INF/services/demo.api.UiFactory` is missing, check the resource copy step.

Run with **both plugins** on the classpath:

~~~powershell
java -cp 'dist/*' demo.app.Main windows
java -cp 'dist/*' demo.app.Main macos
~~~

`dist/*` is expanded by the Java launcher to include JARs located in the `dist` directory. This is Java's classpath wildcard feature; you do not use `*` to specify class names.

Expected output for the Windows selection:

~~~text
Supported: [macos, windows]
Selected: windows
[Windows] Button
[Windows] Checkbox
~~~

For the macOS selection:

~~~text
Supported: [macos, windows]
Selected: macos
[macOS] Button
[macOS] Checkbox
~~~

The exact same `ui-app.jar` and `ui-api.jar` run in both cases. The difference comes from **the selected provider**, not from `LoginScreen` code.

## 9. Demonstrating That Plugins Can Be Added or Removed from a Release

You do not need to delete JARs on disk to test this. Simply pass a classpath containing **one plugin**:

~~~powershell
java -cp 'dist/ui-api.jar;dist/ui-app.jar;dist/ui-windows.jar' demo.app.Main windows
~~~

Output:

~~~text
Supported: [windows]
Selected: windows
[Windows] Button
[Windows] Checkbox
~~~

If you request `macos` with the same launch classpath:

~~~powershell
java -cp 'dist/ui-api.jar;dist/ui-app.jar;dist/ui-windows.jar' demo.app.Main macos
~~~

The application reports an error similar to:

~~~text
java.lang.IllegalArgumentException: Unsupported variant: macos; supported: [windows]
~~~

This is **the expected result**: macOS is not considered supported if the macOS JAR is absent from the classpath. You should not silently fall back to Windows for an unregistered id unless the product has an explicit fallback policy.

In PowerShell, the classpath entry separator is `;`. On Linux/macOS, when listing JARs individually, the separator is typically `:`. The wildcard expression `dist/*` in the earlier example avoids listing individual JARs in both cases.

### Adding a New Plugin Without Modifying Core Code

To add Linux under this model:

1. Implement `LinuxUiFactory implements UiFactory`, where `id()` returns `"linux"`.
2. Ensure `createButton()` and `createCheckbox()` both instantiate Linux ConcreteProducts.
3. Package the plugin with `META-INF/services/demo.api.UiFactory` containing the fully qualified name of `LinuxUiFactory`.
4. Place the Linux JAR on the classpath at **the next startup**; launch the application with id `linux`.

`Main.java` does not need a `case "linux"` branch, and `LoginScreen` does not need to know any Linux classes.

However, **the new plugin must be compatible with the host's API**. If the plugin was compiled against a different, incompatible version of `UiFactory`, discovery may fail or linkage errors may occur at runtime.

## 10. Common Integration Errors and Diagnostics

| Symptom | Common cause | How to check |
| --- | --- | --- |
| No providers discovered | Missing descriptor or plugin JAR is not on the classpath | `jar --list --file ...`, inspect classpath |
| `ServiceConfigurationError` | Wrong class name, class cannot be loaded, not a subtype of service, missing appropriate constructor, initialization failure… | Check the error message and nested cause |
| Provider exists, but id cannot be selected | `id()` differs from the configured id | Print the normalized `supported` list |
| Two providers share the same id | Two plugins declare the same variant name | Reject immediately on registration; require unique identifiers |
| Client sees a Windows Button and a macOS Checkbox | A ConcreteFactory returned products from the wrong family | Test each factory against its same-family contract |
| Works from the IDE but fails from JAR | `META-INF/services` resources were not packaged | Check actual file listing inside the JAR |
| Only one provider seen in an uber-JAR | When building a *fat JAR*, service descriptors with the same name overwrite each other | Configure the packaging tool to **merge** service descriptor contents |
| `NoClassDefFoundError` or linkage error | Plugin missing a dependency or incompatible API | Check library versions and runtime classpath |

### Should `ServiceConfigurationError` Be Ignored?

Usually you **should not silently swallow the error** just to keep starting up. `ServiceConfigurationError` indicates that provider metadata or loading/instantiating a provider failed. In a system that requires the UI corresponding to the configured variant, ignoring the error can leave the registry missing a provider without anyone noticing.

In the example, errors from ServiceLoader are allowed to propagate, failing startup early. If plugins are optional and the system has fault-isolation mechanisms, you can design a policy to disable invalid plugins, provided you **log the cause**, identify the exact failing plugin, and report the remaining available list.

### Should You Register a Single Instance or a Factory-Creating Provider?

The example uses `Map<String, UiFactory>`: when iterating ServiceLoader, each factory is instantiated and stored by id. This suits **factories that hold no mutable state**.

If every request/screen needs a fresh factory or the factory holds unshareable state, define the lifecycle explicitly:

- One option is using `ServiceLoader.Provider<UiFactory>` (Java 9+) via `ServiceLoader.stream()` so `get()` can be called when needed.
- Another option is having the provider act as a *factory provider* dedicated to supplying new `UiFactory` instances.

Do not assume that calling `factory.createButton()` makes a factory automatically safe to share across multiple threads. Lifecycle and thread safety depend on the concrete implementation.

## 11. Classpath ServiceLoader vs. the Java Module System

The example ran via **classpath**. With the **Java Platform Module System (JPMS)**, service declarations live in `module-info.java`.

Suppose the modules are named:

- `demo.ui.api`: contains interface `demo.api.UiFactory`.
- `demo.ui.app`: contains the application code that discovers and uses it.
- `demo.ui.windows`: contains the Windows plugin.
- `demo.ui.mac`: contains the macOS plugin.

The minimal module descriptors look like:

**API module:**

~~~java
module demo.ui.api {
    exports demo.api;
}
~~~

**Application module:**

~~~java
module demo.ui.app {
    requires demo.ui.api;
    uses demo.api.UiFactory;
}
~~~

**Windows plugin module:**

~~~java
module demo.ui.windows {
    requires demo.ui.api;
    provides demo.api.UiFactory
        with demo.plugins.windows.WindowsUiFactory;
}
~~~

**macOS plugin module:**

~~~java
module demo.ui.mac {
    requires demo.ui.api;
    provides demo.api.UiFactory
        with demo.plugins.mac.MacUiFactory;
}
~~~

With **named modules**, the `provides ... with ...` clause replaces relying solely on `META-INF/services` descriptors; the consuming module must declare `uses`. Provider modules also need **to be resolved into the module layer** searched by ServiceLoader. Merely placing a JAR file on the module path does not guarantee that the module is resolved; when necessary, you may need to adjust module roots depending on the launch setup.

Using named modules also comes with its own rules for provider accessibility. For instance, a provider class can be instantiated according to module rules rather than relying exclusively on a public constructor as in the classpath example. Choose **one explicit packaging mode** and test that exact execution setup.

> Do not mix instructions arbitrarily: `META-INF/services` files in the runnable example are a **classpath** mechanism; `uses/provides` is the provider declaration mechanism of **JPMS**.

## 12. Does ServiceLoader Automatically Load Plugins Added at Runtime?

`ServiceLoader` locates providers based on the relevant class loader or module layer. During iteration, it instantiates providers and maintains an internal cache; `reload()` can clear that cache so subsequent iterations rediscover providers within **the existing class-loading environment**.

However:

- `reload()` **does not automatically add a new JAR** to the running JVM's classpath.
- `reload()` **does not automatically create a new module layer** for a newly downloaded plugin.
- `ServiceLoader` is not a full lifecycle-management, hot-update, or dependency-isolation system.
- A `ServiceLoader` instance **is not thread-safe** for arbitrary concurrent iteration and reloading by multiple threads.

Therefore, in this learning example, adding or removing plugins is done **at packaging time and restart**. If an application requires hot plugin loading, you must additionally design dedicated class loaders, module layers, JAR-loading mechanisms, resource teardown, API compatibility checks, and state transitions. ServiceLoader is only **one part of such a system**.

## 13. Testing Plugins at Three Levels

### Level 1 — Contract Testing Each ConcreteFactory

Each plugin should have tests verifying:

- `id()` is non-empty and matches the declared identifier.
- `createButton()` and `createCheckbox()` return valid products.
- Both products belong to the factory's family.
- Product behavior satisfies the product interfaces.

Conceptual test example for Windows:

~~~java
UiFactory factory = new WindowsUiFactory();

if (!"windows".equals(factory.id())) {
    throw new AssertionError("Wrong provider id");
}

if (!"[Windows] Button".equals(factory.createButton().render())) {
    throw new AssertionError("Wrong Windows Button");
}

if (!"[Windows] Checkbox".equals(factory.createCheckbox().render())) {
    throw new AssertionError("Wrong Windows Checkbox");
}
~~~

This test belongs in the **Windows plugin's test suite**, where referencing `WindowsUiFactory` directly is permitted. The core application still does not import concrete providers.

### Level 2 — Post-Packaging Discovery Testing

Run the application with a specific set of JARs:

| JARs present on classpath | Expected `supported` |
| --- | --- |
| API + app + Windows | `[windows]` |
| API + app + macOS | `[macos]` |
| API + app + Windows + macOS | `[macos, windows]` |
| API + app, no plugins | Startup fails with a no-provider error |

This is an important **integration test**. A provider can be completely valid in Java code yet still go undiscovered due to a missing or malformed descriptor during packaging.

### Level 3 — Failure and Resilience Testing

Cases to cover:

1. Configuration requests an unsupported id.
2. Two plugins return the same id after case normalization.
3. Wrong provider class name in the descriptor.
4. A plugin whose creation method returns a wrong-family product.
5. Swapping a set of plugins on the classpath without modifying `app.jar`.
6. A new plugin compiled against an incompatible API, to test versioning policies and error messages.

These tests expose risks **at the boundary between host and plugin** — where bugs are not always visible through unit tests of individual classes alone.

## 14. Architectural Decisions to Consider

### Should Plugins Decide Their Own IDs?

Having `id()` return a string makes it possible to add new variants without updating an enum in the host. However, the system must establish a policy:

- Normalize ids with a consistent rule (`trim` and `Locale.ROOT` in the example).
- Enforce non-empty and unique ids.
- Decide whether names need namespacing, such as `"vendor.theme"` when multiple parties develop plugins.
- Specify **the API version** that plugins support.

If plugins live within the same organization and the set of variants is finite, an enum in the API can enforce validity more strictly, at the cost of updating the API library whenever a new name is added.

### Should One Plugin Take Precedence on Duplicate IDs?

In the example, **duplicate ids are an error**. This policy is easy to test and avoids depending on provider iteration order. If you want to allow one plugin to override another, you must explicitly define precedence rules, log the selected provider, and write tests for conflict cases. Never rely on "whichever provider is discovered first" as an implicit policy.

### Should Plugins from Untrusted Sources Run Inside the Host?

ServiceLoader **does not create a security sandbox**. Loaded provider JARs can execute Java code with the privileges of the host process. Only load plugins that have been approved and whose source/distribution is controlled. For untrusted third-party plugins, process isolation or a more secure extension architecture may be required.

### Are Plugins Always Necessary?

No. If an application only has two families, Windows and macOS, developed and released together, a centralized `switch` creating the factory can be simpler and clear enough. ServiceLoader fits better when you need **independent provider packaging**, reduced coupling of the host to implementations, or multiple teams developing plugins against a shared contract.

## 15. Practice Exercises

**Exercise 1 — Add Linux.** Create `LinuxUiFactory`, the Linux ConcreteProducts, and the descriptor `META-INF/services/demo.api.UiFactory`. Package `ui-linux.jar`, add the JAR to the classpath, and run with id `linux`. Do not edit `Main.java`. Confirm the screen creates both Linux products.

**Exercise 2 — Detect a Missing Descriptor.** Remove the `META-INF/services` resource from a test build of the macOS plugin while keeping the `MacUiFactory` class intact. Why does ServiceLoader fail to discover it automatically on the classpath even though the class exists in the JAR?

**Exercise 3 — Duplicate IDs.** Create a second provider returning `"WINDOWS"`. After normalization, both have id `"windows"`. Observe the error and explain why rejecting registration is better than picking by iteration order.

**Exercise 4 — Contrast with an Enum Registry.** Compare a hardcoded `EnumMap<Platform, Supplier<UiFactory>>` registry inside the host against `ServiceLoader<UiFactory>`. Which approach fits if an external developer wants to release an additional Linux plugin without modifying the core application?

**Exercise 5 — Experiment with Module Path.** Write `module-info.java` files for the API, app, and Windows modules. Configure the service-providing module to be resolved, then call `ServiceLoader.load(UiFactory.class)` and verify the provider is discovered.

### Self-Check Questions

1. What information does `ServiceLoader` use to locate `ConcreteFactory` when using the classpath?
2. Why must the descriptor filename be the fully qualified name of the **service interface**, while its content is the fully qualified name of the **provider class**?
3. Why should `UiFactory` and the product interfaces be placed in a shared API?
4. If the Windows plugin contains the factory class without packaging the descriptor, what will the host observe?
5. Why does the host need an id-selection step after ServiceLoader discovers providers?
6. Does `ServiceLoader.reload()` automatically load a new JAR copied into a directory at runtime?
7. When adding a Linux plugin, which parts must still be written fresh and which parts of the host can remain unchanged?

## 16. Summary of Responsibilities

| Component | Actual responsibility |
| --- | --- |
| `UiFactory` | Shared AbstractFactory contract |
| `WindowsUiFactory`, `MacUiFactory` | ConcreteFactory creating the matching Button/Checkbox family |
| `META-INF/services` or `provides` | Declares ConcreteFactory as a service provider |
| `ServiceLoader` | Discovers and instantiates available providers via class loading |
| Registry by id | Prevents duplicates, lists and selects supported variants |
| Composition root | Selects one factory and passes it to the client |
| `LoginScreen` | Calls product interfaces without depending on concrete plugins |

When combined properly, **Abstract Factory preserves product-family consistency**, while **Java ServiceLoader decouples ConcreteFactory discovery from core code**. As a result, an application can ship additional or fewer plugins by swapping deployment artifacts at startup while keeping contracts and client code intact. Ensuring valid descriptors, compatible APIs, unique ids, and clear plugin lifecycles are the prerequisites for this integration style to operate reliably.
