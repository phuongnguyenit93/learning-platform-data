# Combining Abstract Factory with a Dependency Injection Container When the Application Already Uses a Container

## 1. Placing Responsibilities Properly in the Architecture

In Java applications already using a **dependency injection (DI) container** like Spring, services are typically created by the container and injected via constructors. However, some components must create **multiple related products belonging to the same family**. For example, an application has two UI styles, Windows and macOS, each consisting of:

- **Button**: a button to save settings.
- **Checkbox**: a checkbox to enable or disable auto-save.

The application needs a consistent pair of components: when Windows is selected, both the button and the checkbox have the Windows style. If the client directly calls `new WindowsButton()` and `new MacOSCheckbox()`, the UI can end up mixing families. The **Abstract Factory** design pattern consolidates the rule for creating a product family into a common factory interface.

When a container is already present, the question is not choosing between DI and Abstract Factory. The two mechanisms handle **two complementary responsibilities**:

| Component | Question it answers | Example |
| --- | --- | --- |
| DI container | When assembling the application, which object is injected into the client? | Spring registers a `GUIFactory` bean matching the configuration. |
| Abstract Factory | When products are needed, which variants are supplied to form a consistent family? | `createButton()` and `createCheckbox()` both yield Windows or macOS products. |
| Concrete Factory | How are products of a specific family created or provided? | `WindowsFactory` provides `WindowsButton` and `WindowsCheckbox`. |
| Product | Through what contract does the client use the product? | `Button` and `Checkbox` are interfaces; variants are implementation classes. |
| Client | For what functionality are the products used? | `SettingsScreen` uses the button and checkbox to render the settings screen. |

The standard design is: **the container selects the factory, the factory provides the products, and the client uses the products**. Thus, choosing the product ecosystem sits in the assembly configuration, while business code does not need to know concrete product classes.

## 2. Dependency Boundary Diagram

```mermaid
flowchart TD
    Profile["Spring profile configuration<br/>windows or macos"] --> Container["Spring DI container"]
    Container --> Factory["Bean GUIFactory<br/>WindowsFactory or MacOSFactory"]
    Container --> Client["Bean SettingsScreen"]
    Factory -->|"constructor injection"| Client
    Client -->|"createButton()"| Button["Button"]
    Client -->|"createCheckbox()"| Checkbox["Checkbox"]
    Factory -.->|"determines product family"| Button
    Factory -.->|"determines product family"| Checkbox
```

There are two phases:

1. **Startup:** The container reads configuration, instantiates a concrete factory, and wires the client with the factory typed as `GUIFactory`.
2. **Product creation:** The client calls methods on the injected factory; the factory supplies `Button` and `Checkbox` variants from the same family. The client only invokes methods declared on the product interfaces.

**Note:** The factory being a Spring bean does not mean every product returned by the factory is a Spring bean. If the factory uses `new WindowsButton()`, Spring does not automatically manage that product object's lifecycle, dependency injection, or proxies. A later section explains when you can keep this simple instantiation and when the container should supply the products.

## 3. Spring Boot Example: Injecting a `GUIFactory` by Profile

The example simulates the two GUI families using text strings, so the output can be observed even on machines without a graphical system. It illustrates the Abstract Factory structure rather than creating real GUI windows.

Place all the code into **`src/main/java/demo/abstractfactory/DemoApplication.java`** of a Spring Boot project with `spring-boot-starter`. The types are not declared `public` so they can coexist in one file; real projects should split them into multiple files/packages.

```java
package demo.abstractfactory;

import org.springframework.boot.CommandLineRunner;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;

// Abstract Products: contracts the client needs.
interface Button {
    String render(String text);
}

interface Checkbox {
    String render(String text, boolean checked);
}

// Abstract Factory: declares both product types in a family.
interface GUIFactory {
    Button createButton();
    Checkbox createCheckbox();
}

// Concrete Products belonging to the Windows family.
final class WindowsButton implements Button {
    @Override
    public String render(String text) {
        return "Windows button: [" + text + "]";
    }
}

final class WindowsCheckbox implements Checkbox {
    @Override
    public String render(String text, boolean checked) {
        return "Windows checkbox: [" + (checked ? "x" : " ") + "] " + text;
    }
}

// Concrete Products belonging to the macOS family.
final class MacOSButton implements Button {
    @Override
    public String render(String text) {
        return "macOS button: (" + text + ")";
    }
}

final class MacOSCheckbox implements Checkbox {
    @Override
    public String render(String text, boolean checked) {
        return "macOS checkbox: (" + (checked ? "x" : " ") + ") " + text;
    }
}

// Concrete Factories: each factory supplies the matching pair of same-family products.
final class WindowsFactory implements GUIFactory {
    @Override
    public Button createButton() {
        return new WindowsButton();
    }

    @Override
    public Checkbox createCheckbox() {
        return new WindowsCheckbox();
    }
}

final class MacOSFactory implements GUIFactory {
    @Override
    public Button createButton() {
        return new MacOSButton();
    }

    @Override
    public Checkbox createCheckbox() {
        return new MacOSCheckbox();
    }
}

// Client: uses interfaces, does not choose the platform itself.
final class SettingsScreen {
    private final Button saveButton;
    private final Checkbox autoSaveCheckbox;

    SettingsScreen(GUIFactory factory) {
        this.saveButton = factory.createButton();
        this.autoSaveCheckbox = factory.createCheckbox();
    }

    void show() {
        System.out.println(saveButton.render("Save"));
        System.out.println(autoSaveCheckbox.render("Auto-save", true));
    }
}

// Configuration: the container selects and injects the factory.
@Configuration(proxyBeanMethods = false)
class UiConfiguration {
    @Bean
    @Profile("windows")
    GUIFactory windowsFactory() {
        return new WindowsFactory();
    }

    @Bean
    @Profile("macos")
    GUIFactory macosFactory() {
        return new MacOSFactory();
    }

    @Bean
    SettingsScreen settingsScreen(GUIFactory factory) {
        return new SettingsScreen(factory);
    }
}

@SpringBootApplication
public class DemoApplication {
    public static void main(String[] args) {
        SpringApplication.run(DemoApplication.class, args);
    }

    @Bean
    CommandLineRunner showSettings(SettingsScreen screen) {
        return args -> screen.show();
    }
}
```

### 3.1. Why Inject the Factory via the Container

- `UiConfiguration` is the configuration class authorized to know about `WindowsFactory` and `MacOSFactory`. The `GUIFactory` bean is chosen when creating the application context based on the active profile.
- `settingsScreen(GUIFactory factory)` receives an **interface**-typed parameter provided by Spring. It does not need to know which concrete factory class was selected.
- `SettingsScreen` receives the factory via its constructor, requests both products, and holds them in interface-typed fields. It needs no Spring annotations or APIs at all.
- `CommandLineRunner` only triggers the display work after Spring has wired the beans.

This preserves clear boundaries: **Spring at the assembly layer**, **Abstract Factory at the product-family creation layer**, and **client logic at the product-consumption layer**. The client can still be instantiated manually in unit tests.

### 3.2. Running with Both UI Families

To select Windows by default when no other profile is passed, put the following in **`src/main/resources/application.properties`**:

```properties
spring.profiles.default=windows
```

With a Maven project that has the Spring Boot Maven Plugin and Maven Wrapper:

```bash
# Use the default profile.
./mvnw spring-boot:run

# Select macOS at startup.
./mvnw spring-boot:run -Dspring-boot.run.arguments=--spring.profiles.active=macos
```

On Windows, you can use `mvnw.cmd` instead of `./mvnw`. With an application packaged as `app.jar`, you can pass the profile similarly:

```bash
java -jar app.jar --spring.profiles.active=macos
```

Aside from Spring's logs, with the macOS configuration the two expected application lines are:

```text
macOS button: (Save)
macOS checkbox: (x) Auto-save
```

With the Windows configuration:

```text
Windows button: [Save]
Windows checkbox: [x] Auto-save
```

In both runs, **the `SettingsScreen` code does not change at all**. This is the core benefit of injecting a factory: changing product families in configuration without platform branching inside the client.

### 3.3. Conditions for the Container to Inject the Right Factory

The two profiles `windows` and `macos` are **not mutually exclusive by themselves**. If both are activated, the application can register two beans of type `GUIFactory`, and Spring will not know which bean to inject into `SettingsScreen` (multiple-candidate error). If no profile is active and there is no suitable default profile, Spring will be missing a `GUIFactory` bean.

Therefore, the design needs a **configuration rule that selects exactly one family** per application context. Besides `@Profile`, a project can use conditional beans or explicit qualifiers; pick the approach that matches the existing configuration system. Do not use `@Primary` merely to mask a conflicting configuration without having clearly decided the intended UI family.

## 4. Tracing the Initialization and Usage Flow

When running with the `macos` profile, you can trace it as follows:

```mermaid
sequenceDiagram
    participant Spring as Spring container
    participant Config as UiConfiguration
    participant Factory as MacOSFactory
    participant Client as SettingsScreen
    participant Btn as MacOSButton
    participant Cbx as MacOSCheckbox
    Spring->>Config: macosFactory()
    Config-->>Spring: GUIFactory bean
    Spring->>Config: settingsScreen(factory)
    Config->>Client: new SettingsScreen(factory)
    Client->>Factory: createButton()
    Factory->>Btn: new MacOSButton()
    Btn-->>Client: Button
    Client->>Factory: createCheckbox()
    Factory->>Cbx: new MacOSCheckbox()
    Cbx-->>Client: Checkbox
    Client-->>Spring: SettingsScreen bean
    Spring->>Client: show() via CommandLineRunner
```

Checkpoints for understanding:

1. Spring creates the `MacOSFactory` bean and injects it under the type `GUIFactory`.
2. `SettingsScreen` calls `createButton()` and `createCheckbox()` on **the same factory**.
3. `MacOSFactory` executes `new MacOSButton()` and `new MacOSCheckbox()`.
4. `SettingsScreen.show()` only uses methods of `Button` and `Checkbox`; it does not need to know the active profile.

Thus, the container does not "replace" Abstract Factory: the container **selects the factory**, while the factory **enforces how the entire product family is supplied**.

## 5. Distinguishing Bean Lifecycle from Product Lifecycle

The easiest mistake during integration is assuming that because the factory is a Spring bean, the products it creates are also managed by Spring.

| Way of supplying products | Performed by | Lifecycle consequence |
| --- | --- | --- |
| `return new WindowsButton();` in factory | Factory code | The product is a plain Java object; it does not automatically get DI, bean callbacks, or Spring proxies. |
| `@Bean GUIFactory windowsFactory()` | Spring | The factory is a bean; singleton by default, and can be shared across clients. |
| `ObjectProvider<WindowsButton>.getObject()` in factory | Spring supplies product according to bean scope | The product can receive DI and bean mechanisms; whether each call gets a new or existing instance depends on scope. |

In the Section 3 example, the factory is a singleton bean by default. The two products are created with `new` once when the `SettingsScreen` constructor runs; `SettingsScreen` is also a singleton bean by default, so it retains those two products. If you want the screen to have different products after a theme change, you cannot just mutate a configuration variable and expect already-created objects to transform themselves.

### 5.1. When Products Also Need DI: Using `ObjectProvider`

If `WindowsButton` and `WindowsCheckbox` need Spring-managed dependencies (for example localization services, theme settings, logging/metrics) or need their own scope, the factory can **delegate product creation to the container**. The example below is an **alternative configuration approach** for the Windows beans in Section 3; you should not register two `windowsFactory` bean creation methods simultaneously in the same context.

This snippet assumes the interfaces and products from the main example are already present:

```java
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.beans.factory.config.ConfigurableBeanFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;
import org.springframework.context.annotation.Scope;

@Configuration(proxyBeanMethods = false)
@Profile("windows")
class WindowsUiBeans {
    @Bean
    @Scope(ConfigurableBeanFactory.SCOPE_PROTOTYPE)
    WindowsButton windowsButton() {
        return new WindowsButton();
    }

    @Bean
    @Scope(ConfigurableBeanFactory.SCOPE_PROTOTYPE)
    WindowsCheckbox windowsCheckbox() {
        return new WindowsCheckbox();
    }

    @Bean
    GUIFactory windowsFactory(
            ObjectProvider<WindowsButton> buttons,
            ObjectProvider<WindowsCheckbox> checkboxes) {
        return new GUIFactory() {
            @Override
            public Button createButton() {
                return buttons.getObject();
            }

            @Override
            public Checkbox createCheckbox() {
                return checkboxes.getObject();
            }
        };
    }
}
```

- `@Scope("prototype")` instructs the container to create a new product instance each time the provider requests the bean.
- `ObjectProvider` avoids pre-injecting a prototype into a singleton factory at initialization time and holding onto the exact same instance forever.
- Container-created products can use Spring's bean injection and initialization mechanisms. With prototypes, Spring **does not automatically manage the full destruction step** when the product is no longer used, so resources that need closing must have an appropriate cleanup strategy.

**Abstract Factory is a contract for supplying a product family; it does not require every method to call `new` directly.** A factory can use constructors, providers, pools, or caches as long as it honors return types, lifecycle semantics, and family consistency.

### 5.2. When You Do Not Need to Make Products Beans

If a product is a small object with no dependencies, no lifecycle callbacks, or no proxies requiring Spring, having the factory instantiate it with `new` is usually clearer and saves configuration. Only register products as beans when there is a real need for DI, scoping, or lifecycle management.

With a singleton client, you also need to ask **when the products are created**: in the constructor like `SettingsScreen`, or each time the user opens a screen? Choose the timing that matches the UI lifecycle and state data, rather than assuming all products are singletons by default.

## 6. Common Integration Mistakes

### 6.1. Client Both Receives a Factory and Instantiates Concrete Products

```java
// Incorrect example regarding family consistency (assuming types are declared).
final class BadScreen {
    private final Button button;
    private final Checkbox checkbox;

    BadScreen(GUIFactory factory) {
        button = factory.createButton();
        checkbox = new WindowsCheckbox(); // Wrong when factory is MacOSFactory.
    }
}
```

This class still compiles, but the client depends directly on a Windows product and can mix two families. Fix it by calling `factory.createCheckbox()` so both products come from the same factory.

### 6.2. Container Has Multiple Factories Without Selecting One

```java
// Configuration sketch that can cause ambiguity if both are active.
@Bean
GUIFactory windowsFactory() { return new WindowsFactory(); }

@Bean
GUIFactory macosFactory() { return new MacOSFactory(); }
```

If a constructor requires exactly one `GUIFactory`, configure it so only one candidate matches or explicitly specify which bean to use. You can use profiles, conditional configuration, qualifiers, or a centralized factory selector; **the selection rule must correspond to business requirements**, not rely on arbitrary declaration order.

### 6.3. Assuming Changing a Profile Immediately Changes the Theme

Profiles are usually evaluated when creating the Spring application context. If `SettingsScreen` has already retrieved the products and stored them in `final` fields, changing a configuration value later will not automatically switch existing products from Windows to macOS. Runtime theme switching requires a mechanism to actively recreate products/clients or designing components that support theme updates.

### 6.4. Using the Container as a Service Locator Throughout Clients

If every screen calls `applicationContext.getBean(...)` or reads bean names to decide the product family itself, dependencies on the container and configuration spread across the application. For problems involving multiple product types in a shared family, injecting `GUIFactory` into the client keeps the product-creation contract clearer and keeps unit tests independent of Spring.

## 7. Trade-offs When Choosing Abstract Factory in a DI Application

Not every situation with multiple implementations needs Abstract Factory.

| Requirement | Sensible approach | Why |
| --- | --- | --- |
| Only selecting **one** email-sending service implementation per environment. | Inject the service interface directly via the container. | There is no family of multiple related product types. |
| Need to synchronize `Button`, `Checkbox`, and `Menu` for Windows/macOS. | Inject a `GUIFactory` via the container. | The factory expresses and centralizes the same-family rule. |
| Client needs to create multiple new products upon events. | Hold the factory in the client and call it when needed. | Allows creation at the right time and within the same family. |
| Products have Spring-managed dependencies or scopes. | Use a provider or container mechanism inside the concrete factory. | Combines bean lifecycle properly with the Abstract Factory contract. |
| Products are all fixed in configuration with no same-family constraint. | Consider injecting products directly. | Avoids adding factory classes when there is no clear design value. |

Abstract Factory is usually **favorable when adding a new family**: add new concrete products and a new concrete factory, then update DI configuration to select that factory. However, when adding **a new product type**, such as `Slider`, you must add `createSlider()` to `GUIFactory` and update **every** concrete factory and related product class. That is a trade-off you must recognize before choosing the pattern.

## 8. Two-Tier Testing: Client and Integration Configuration

Because `SettingsScreen` does not depend on Spring APIs, you can create a fake factory to test product-usage logic without booting the application context:

```java
GUIFactory fakeFactory = new GUIFactory() {
    @Override
    public Button createButton() {
        return text -> "Fake button: " + text;
    }

    @Override
    public Checkbox createCheckbox() {
        return (text, checked) ->
                "Fake checkbox: " + text + "=" + checked;
    }
};

new SettingsScreen(fakeFactory).show();
```

Illustrative output:

```text
Fake button: Save
Fake checkbox: Auto-save=true
```

You should distinguish:

1. **Unit tests:** Verify the client uses the product contracts properly with a fake factory; no container run needed.
2. **Integration tests:** For each profile, confirm the context selects the right factory, injects it into the client, and creates products of the right family.
3. **Contract tests for concrete factories:** Verify `WindowsFactory` returns both `WindowsButton` and `WindowsCheckbox`, and likewise for macOS. Checking that the code compiles is not enough, because `WindowsFactory.createCheckbox()` returning `MacOSCheckbox` is still valid for the `Checkbox` type while violating the family-consistency rule.

These tests evaluate three independent responsibilities: **the client uses the abstraction properly**, **the container selects the right factory**, and **the factory supplies the right product family**.

## 9. Architecture Decision Checklist

Before integrating Abstract Factory into an application that already has a DI container, ask yourself:

1. Is there truly a **family of multiple related product types** that must be created consistently together?
2. Does the client receive `GUIFactory` via constructor and use `Button`/`Checkbox` only through interfaces?
3. Is the Windows/macOS selection logic centralized in configuration rather than repeated inside each client?
4. Does the configuration guarantee exactly one matching factory per context?
5. Does the factory always supply **the exact same product family**, even when returning Spring-created products?
6. Should products be created fresh per call, per screen open, or live alongside a singleton client? Who manages their resources?
7. Can the client be tested with a fake factory while factory selection is tested in a separate integration test?
8. When adding a new family or a new product type, which classes and configurations must change?

A design with clearly separated responsibilities follows the flow: **DI container wires the factory → client requests products through the factory → factory supplies same-family products → client uses products through interfaces**. This combination is useful when a Java application already uses a container yet needs rules for creating consistent product families that injecting each product directly cannot express clearly.
