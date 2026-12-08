# Separating Product Family Selection from Object Creation and Behavior Usage

> **Chapter:** Creation Flow  
> **Module:** `SOFTWARE_DESIGN_DESIGN_PATTERN_CREATIONAL_ABSTRACT_FACTORY` — Learning about the Abstract Factory design pattern.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish **selecting a product family**, **creating objects**, and **using behavior** in the creation flow of Abstract Factory.
- Place the product-family selection decision in one clear location instead of scattering `if/else` statements for each product type across business code.
- Pass the selected factory into the consuming component so that the component depends only on the factory and product interfaces.
- Explain why products created from the same concrete factory must be compatible with one another, and what happens when the product family needs to change.

## 2. Problem: One Screen, Multiple Component Families

Suppose an application has a settings screen containing a **Save** button and an **Enable notifications** checkbox. The application supports two themes:

| Product family | Save button | Notifications checkbox |
| --- | --- | --- |
| `Light` | `LightButton` | `LightCheckbox` |
| `Dark` | `DarkButton` | `DarkCheckbox` |

Components of the same theme must be used together. If each place chooses the product type on its own, the application could accidentally create a `LightButton` next to a `DarkCheckbox`. As more components or themes are added, conditional code also appears in many places.

**Abstract Factory** solves this problem by placing the creation of **a family of related products** into a shared factory. The screen only needs to know that `UIFactory` can create a `Button` and a `Checkbox`; the screen does not need to know the `Light*` or `Dark*` classes.

The most important idea of the creation flow is: **the family selection decision happens first**, while object creation and behavior invocation happen **afterward**, through unified interfaces.

## 3. Three Separated Phases

### Phase A — Selecting the Product Family

An application startup or wiring location (often called the *composition root*) reads the configuration and decides whether to use `LightUIFactory` or `DarkUIFactory`.

```java
UIFactory factory = chooseFactory(theme);
```

Here, the program **does not need to create a button or checkbox yet**. It only selects an object capable of creating the right product family. The place that selects the factory is allowed to know the concrete factories, because its responsibility is precisely to bind configuration to an implementation.

### Phase B — Creating Objects Belonging to the Selected Family

The component that needs products receives `UIFactory` and requests each product type to be created:

```java
Button saveButton = factory.createButton();
Checkbox notificationsCheckbox = factory.createCheckbox();
```

If `factory` is `DarkUIFactory`, both products belong to the `Dark` family. The caller only sees the `Button` and `Checkbox` types; calling the concrete constructor is the responsibility of the concrete factory.

### Phase C — Using Product Behavior

Once created, the screen works with the products through their interfaces:

```java
saveButton.click();
notificationsCheckbox.toggle();
```

The screen does not check `theme`, does not cast to `DarkButton`, and does not reselect the product family before each call. That is the separation between **configuration decision** and **business behavior**.

### Flow Diagram

```mermaid
flowchart TD
    A["1. Read theme configuration"] --> B{"2. Select product family"}
    B -- Light --> C["LightUIFactory"]
    B -- Dark --> D["DarkUIFactory"]
    C --> E["3. Pass UIFactory into SettingsScreen"]
    D --> E
    E --> F["4. Call createButton() and createCheckbox()"]
    F --> G["5. Call click() and toggle() via interfaces"]
```

Both the `Light` and `Dark` branches converge at the step of passing `UIFactory`: from that point onward, the usage flow is identical for every product family.

## 4. Complete Java Example

The example below intentionally places factory selection in `main()`, while product creation and usage live in `SettingsScreen`. Save it to `AbstractFactoryFlowDemo.java`.

```java
public class AbstractFactoryFlowDemo {
    // Abstract products: the contract used by the screen.
    interface Button {
        void click();
    }

    interface Checkbox {
        void toggle();
    }

    // Abstract factory: creates all product types of one family.
    interface UIFactory {
        Button createButton();
        Checkbox createCheckbox();
    }

    // Light family.
    static final class LightButton implements Button {
        @Override
        public void click() {
            System.out.println("Click Save button [Light]");
        }
    }

    static final class LightCheckbox implements Checkbox {
        @Override
        public void toggle() {
            System.out.println("Toggle notifications [Light]");
        }
    }

    static final class LightUIFactory implements UIFactory {
        @Override
        public Button createButton() {
            return new LightButton();
        }

        @Override
        public Checkbox createCheckbox() {
            return new LightCheckbox();
        }
    }

    // Dark family.
    static final class DarkButton implements Button {
        @Override
        public void click() {
            System.out.println("Click Save button [Dark]");
        }
    }

    static final class DarkCheckbox implements Checkbox {
        @Override
        public void toggle() {
            System.out.println("Toggle notifications [Dark]");
        }
    }

    static final class DarkUIFactory implements UIFactory {
        @Override
        public Button createButton() {
            return new DarkButton();
        }

        @Override
        public Checkbox createCheckbox() {
            return new DarkCheckbox();
        }
    }

    // Client: creates products then uses them, without knowing Light/Dark classes.
    static final class SettingsScreen {
        private final Button saveButton;
        private final Checkbox notificationsCheckbox;

        SettingsScreen(UIFactory factory) {
            this.saveButton = factory.createButton();
            this.notificationsCheckbox = factory.createCheckbox();
        }

        void interact() {
            saveButton.click();
            notificationsCheckbox.toggle();
        }
    }

    // Family selection point: only this place needs to know concrete factories.
    static UIFactory chooseFactory(String theme) {
        if ("light".equalsIgnoreCase(theme)) {
            return new LightUIFactory();
        }
        if ("dark".equalsIgnoreCase(theme)) {
            return new DarkUIFactory();
        }
        throw new IllegalArgumentException("Unsupported theme: " + theme);
    }

    public static void main(String[] args) {
        String theme = args.length > 0 ? args[0] : "light";

        // A. Select family.
        UIFactory factory = chooseFactory(theme);
        // B. Create products belonging to the same family.
        SettingsScreen screen = new SettingsScreen(factory);
        // C. Use behavior through interfaces.
        screen.interact();
    }
}
```

Compile and run with the JDK:

```bash
javac AbstractFactoryFlowDemo.java
java AbstractFactoryFlowDemo dark
```

Output:

```text
Click Save button [Dark]
Toggle notifications [Dark]
```

If you change the argument to `light`, **only the decision in phase A changes**. `SettingsScreen` still calls the same two methods and receives two objects from the `Light` family.

## 5. Roles and Dependency Direction

| Component | What does it know about? | Responsibility |
| --- | --- | --- |
| `main()` / `chooseFactory()` | `theme` configuration, `LightUIFactory`, `DarkUIFactory` | Select the product family and assemble the application |
| `UIFactory` | `Button`, `Checkbox` interfaces | Define which products can be requested for creation |
| `LightUIFactory`, `DarkUIFactory` | Corresponding product classes within one family | Provide aligned product creation implementations within the same family |
| `Button`, `Checkbox` | Behavior contract | Allow the client to use products without depending on concrete classes |
| `SettingsScreen` | `UIFactory`, `Button`, `Checkbox` | Request creation and invoke behavior without selecting the product family |

The dependency relationships to maintain are:

- The **family selection** location depends on the concrete factories.
- The **product creation and usage** location depends on `UIFactory` and the product interfaces.
- **Concrete factories** depend on the concrete products of the same family.

Therefore, adding a `HighContrast` family can be done by adding `HighContrastButton`, `HighContrastCheckbox`, `HighContrastUIFactory`, and updating the family selection point. If the `UIFactory`, `Button`, and `Checkbox` contracts remain unchanged, `SettingsScreen` does not need to be modified.

Conversely, if you add a **new product type** such as `Slider`, you usually have to add `createSlider()` to `UIFactory` and implement it in **every** concrete factory. That is the cost of extending Abstract Factory along the product-type dimension.

## 6. Common Mistakes in the Creation Flow

### Selecting the theme separately when creating each product

```java
Button button = theme.equals("dark") ? new DarkButton() : new LightButton();
Checkbox checkbox = otherTheme.equals("dark")
        ? new DarkCheckbox() : new LightCheckbox();
```

Two conditionals can use two different configuration values and produce mismatched-family products. As more products are added, the number of places needing changes keeps growing. Select **one factory for the scope that requires consistency**, then create every product within that scope from that factory.

### Putting the family-selection decision into the client

```java
// Drawback: SettingsScreen knows the concrete class of each family.
if (theme.equals("dark")) {
    button = new DarkButton();
} else {
    button = new LightButton();
}
```

At this point `SettingsScreen` does two jobs at once: making a configuration decision and using products. Adding a new theme will force changes to the screen's code. Passing `UIFactory` through the constructor keeps responsibilities clearly separated.

### Assuming changing the factory automatically replaces already-created products

If the screen has already been created with `LightUIFactory`, reassigning the `factory` variable to `DarkUIFactory` **does not turn** the existing `LightButton` and `LightCheckbox` into Dark products. To switch themes at runtime, the application must have a strategy to recreate components or an update mechanism appropriate for the UI framework. When recreating, use one consistent factory for the same screen scope.

### Using a global factory that can be mutated arbitrarily

In a multi-user or multi-request application, a shared `currentFactory` state can cause one request to accidentally pick up another request's configuration. Select the factory according to the appropriate scope—for example per session, request, or screen—and pass it explicitly to the client.

## 7. When Is Separating These Three Steps Useful?

Abstract Factory fits well when a system has **multiple related product types**, each type has **multiple variants along the same family**, and those variants must stay consistent. Examples include UI component sets for themes, or sets of adapters for different deployment platforms.

If there is only a single object type and no constraint across multiple products of the same family, Abstract Factory can make the design unnecessarily complex. A constructor, Factory Method, or simple factory may suffice, depending on requirements.

With an Abstract Factory design, `SettingsScreen` can be tested using a fake `UIFactory` that returns fake `Button` and `Checkbox` objects that record calls. The test only needs to verify that `interact()` calls `click()` and `toggle()` properly; testing theme selection lives separately in `chooseFactory()`. This separation enables testing each responsibility independently.

## 8. Self-Check Questions

1. Why should selecting `DarkUIFactory` happen before creating `Button` and `Checkbox`? What risk comes with selecting the two products using two separate `if` statements?
2. Which interfaces does `SettingsScreen` need to know in order to work with both themes? Does it need to import `DarkButton`?
3. If the user switches from Light to Dark after the screen has been initialized, which objects need to be recreated and why?
4. To add a `HighContrast` family, which components must be added? To add a `Slider` product type, which contract will change?

**Key takeaway:** In the Abstract Factory creation flow, **select an appropriate family → use that family's concrete factory to create related products → invoke behavior through interfaces**. When these three responsibilities are placed correctly, the code that uses products can stay unchanged when switching between compatible families.
