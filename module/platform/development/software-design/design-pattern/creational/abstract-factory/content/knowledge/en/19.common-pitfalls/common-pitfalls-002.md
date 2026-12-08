# Client Instantiating Products Directly with `new` or Mixing Products from Multiple Factories

**Chapter:** Common Pitfalls  
**Topic:** `SOFTWARE_DESIGN_DESIGN_PATTERN_CREATIONAL_ABSTRACT_FACTORY` — Learning About Abstract Factory in Design Patterns.

## Learning Objectives

After this lesson, you will be able to:

- Identify two common design mistakes when using **Abstract Factory**: the client instantiating concrete products directly with `new`, and the client inadvertently mixing products from different families.
- Explain why code can **compile and run** while still breaking product-family consistency.
- Fix the design by selecting **one appropriate factory for a usage scope** and requesting products through that factory.
- Distinguish where creating concrete implementations is permitted from client classes that should know only interfaces.
- Build verification steps to catch errors when adding UI families or changing configuration at runtime.

## 1. Context: One Screen Must Use One Consistent Product Family

Suppose a Java application has a preferences screen (`PreferencesPage`) containing a save button (`Button`) and a notification opt-in checkbox (`Checkbox`). The application supports two UI families: `Light` and `Dark`.

| UI Family | Button (`Button`) | Checkbox (`Checkbox`) | Factory |
| --- | --- | --- | --- |
| Light | `LightButton` | `LightCheckbox` | `LightUiFactory` |
| Dark | `DarkButton` | `DarkCheckbox` | `DarkUiFactory` |

**Product types** are the columns of the table: `Button`, `Checkbox`. **Product families** are the rows: `Light`, `Dark`. A concrete factory creates a set of products belonging to the same row. If `HighContrast` is added later, we add the corresponding products and factory for the new family.

In a proper design, a screen configured for `Dark` receives both `DarkButton` **and** `DarkCheckbox`. If it receives `LightButton` and `DarkCheckbox` together, components may differ in color rules, borders, check icons, focus states, and interaction styling.

Abstract Factory centralizes product-set creation behind a single entry point; however, the pattern **does not automatically prevent** developers from calling constructors directly or pulling products from multiple factories of different families. Those two mistakes must be recognized and prevented in client design.

## 2. First Pitfall: Client Instantiates Concrete Products with `new`

### Problematic Code

Consider the following Java code, assuming the `Button`, `Checkbox` interfaces and product classes already exist:

```java
// Counterexample: the screen knows too many implementation classes.
final class PreferencesPage {
    private final Button saveButton = new LightButton();
    private final Checkbox alertsCheckbox = new LightCheckbox();

    String render() {
        return saveButton.render() + "\n"
             + alertsCheckbox.render(true);
    }
}
```

The danger lies not in the `new` keyword in general, but in **the client directly choosing and creating products belonging to a specific family**. When requirements change to Dark or HighContrast:

1. `PreferencesPage` must modify its code to know about `DarkButton` and `DarkCheckbox` or introduce `theme`-based conditional branches.
2. If multiple screens follow this approach, family-selection logic is duplicated across the system.
3. An out-of-sync edit can cause the button to use Dark while the checkbox remains Light.
4. Testing `PreferencesPage` depends directly on real products, making it harder to substitute fakes (`fake`) to test screen logic in isolation.

The design gradually loses the benefit of **dependency inversion**: the product-consuming client becomes tightly bound to concrete implementation classes instead of abstract interfaces.

### Fix: Inject a `UiFactory`

Have the screen receive an abstract factory via its constructor, and then ask the factory to create all required products:

```java
final class PreferencesPage {
    private final Button saveButton;
    private final Checkbox alertsCheckbox;

    PreferencesPage(UiFactory factory) {
        this.saveButton = factory.createButton();
        this.alertsCheckbox = factory.createCheckbox();
    }

    String render() {
        return saveButton.render() + "\n"
             + alertsCheckbox.render(true);
    }
}
```

This code still performs **product creation**, but the client invokes **abstract methods** on the factory without calling `new LightButton()` or `new DarkCheckbox()`. When swapping families, we only swap the `UiFactory` instance passed in, without changing `PreferencesPage` logic.

Do not interpret this as a rule that “every `new` is wrong.” Statements like `new LightButton()` are **in the right place** inside `LightUiFactory`; `new DarkUiFactory()` is **in the right place** at the application configuration/assembly point (composition root). The client can still `new` objects belonging to its own responsibilities, such as internal value objects independent of product-family selection.

## 3. Second Pitfall: Mixing Products Obtained from Multiple Factories

Even when the client does not directly call `new LightButton()`, factory usage can still go wrong:

```java
// Counterexample: two factories belonging to two different families.
UiFactory lightFactory = new LightUiFactory();
UiFactory darkFactory = new DarkUiFactory();

Button saveButton = lightFactory.createButton();
Checkbox alertsCheckbox = darkFactory.createCheckbox();

System.out.println(saveButton.render());
System.out.println(alertsCheckbox.render(true));
```

As long as the interfaces return the expected `Button` and `Checkbox` types, the snippet above is **accepted by Java**. The compiler does not know that the button and checkbox must share the same theme. The output can be:

```text
[Light] Button: Save, light background
[Dark] Checkbox: Receive alerts [x], dark background
```

This is a **product-family consistency** error: each object works properly on its own, but the overall screen violates UI conventions. The bug is easy to miss because it does not necessarily throw an exception; it surfaces only through behavior, UI appearance, or business tests.

### Why Doesn't the Interface Catch This Error?

`UiFactory` is typically declared as:

```java
interface UiFactory {
    Button createButton();
    Checkbox createCheckbox();
}
```

Both concrete factories return these types. Java's type system checks only **whether an object satisfies the `Button`/`Checkbox` contract**, not whether two results belong to the same family by design. If stronger guarantees are needed, a project can add contract tests, package structure boundaries, or model families using appropriate types/generics; however, those options add complexity. For the basic case, the most effective approach is to **pick exactly one factory for the screen** and obtain all products in that screen solely through that factory.

### Fix: Pass a Single Factory into the Client

```java
UiFactory selectedFactory = new DarkUiFactory();
PreferencesPage page = new PreferencesPage(selectedFactory);

System.out.println(page.render());
```

Now `PreferencesPage` calls `selectedFactory.createButton()` and `selectedFactory.createCheckbox()` from **the same factory**. If Light is chosen, both products are Light; if Dark is chosen, both products are Dark.

“One factory” here means **one family consistently selected within the scope that must stay synchronized**, such as a screen, request, or user session. It does not require the entire application to keep a single global factory or use a Singleton. Two independent screens may use two different families if that is an intentional requirement.

## 4. Runnable Java Example: From Configuration to Screen

The following example focuses on the right flow: the startup point selects one `UiFactory`, and `PreferencesPage` receives only the factory via its constructor and creates both products from the same source. `render()` returns a string for console observation; this simulates UI components without depending on a UI library.

Save the entire code in a single file **`AbstractFactoryPitfallsDemo.java`** (Java 8 or later).

```java
import java.util.Locale;
import java.util.Objects;

// Abstract products
interface Button {
    String render();
}

interface Checkbox {
    String render(boolean checked);
}

// Abstract factory: contract for all product families.
interface UiFactory {
    Button createButton();
    Checkbox createCheckbox();
}

// Products belonging to the Light family
final class LightButton implements Button {
    @Override
    public String render() {
        return "[Light] Button: Save, light background";
    }
}

final class LightCheckbox implements Checkbox {
    @Override
    public String render(boolean checked) {
        return "[Light] Checkbox: Receive alerts "
             + (checked ? "[x]" : "[ ]") + ", light background";
    }
}

final class LightUiFactory implements UiFactory {
    @Override
    public Button createButton() {
        return new LightButton();
    }

    @Override
    public Checkbox createCheckbox() {
        return new LightCheckbox();
    }
}

// Products belonging to the Dark family
final class DarkButton implements Button {
    @Override
    public String render() {
        return "[Dark] Button: Save, dark background";
    }
}

final class DarkCheckbox implements Checkbox {
    @Override
    public String render(boolean checked) {
        return "[Dark] Checkbox: Receive alerts "
             + (checked ? "[x]" : "[ ]") + ", dark background";
    }
}

final class DarkUiFactory implements UiFactory {
    @Override
    public Button createButton() {
        return new DarkButton();
    }

    @Override
    public Checkbox createCheckbox() {
        return new DarkCheckbox();
    }
}

// Client does not know LightButton, DarkCheckbox, or theme names.
final class PreferencesPage {
    private final Button saveButton;
    private final Checkbox alertsCheckbox;

    PreferencesPage(UiFactory factory) {
        Objects.requireNonNull(factory, "factory");
        // Both products are always requested from the same factory.
        this.saveButton = Objects.requireNonNull(
            factory.createButton(), "saveButton");
        this.alertsCheckbox = Objects.requireNonNull(
            factory.createCheckbox(), "alertsCheckbox");
    }

    String render() {
        return saveButton.render() + System.lineSeparator()
             + alertsCheckbox.render(true);
    }
}

// Composition root: chooses the implementation based on input configuration.
public final class AbstractFactoryPitfallsDemo {
    private static UiFactory chooseFactory(String theme) {
        String normalized = Objects.requireNonNull(theme, "theme")
                .trim().toLowerCase(Locale.ROOT);

        switch (normalized) {
            case "light":
                return new LightUiFactory();
            case "dark":
                return new DarkUiFactory();
            default:
                throw new IllegalArgumentException(
                    "Unsupported theme: " + theme);
        }
    }

    public static void main(String[] args) {
        String theme = args.length == 0 ? "light" : args[0];
        UiFactory factory = chooseFactory(theme);
        PreferencesPage page = new PreferencesPage(factory);
        System.out.println(page.render());
    }
}
```

### Compile and Run

```bash
javac -encoding UTF-8 AbstractFactoryPitfallsDemo.java
java AbstractFactoryPitfallsDemo light
java AbstractFactoryPitfallsDemo dark
```

Running with `light`:

```text
[Light] Button: Save, light background
[Light] Checkbox: Receive alerts [x], light background
```

Running with `dark`:

```text
[Dark] Button: Save, dark background
[Dark] Checkbox: Receive alerts [x], dark background
```

Passing `blue` throws `IllegalArgumentException` because no corresponding family exists. Failing loudly helps detect misconfiguration instead of silently mixing or picking an unexpected family.

**The most important lines** in the client are not the `switch` branch, but:

```java
PreferencesPage(UiFactory factory) {
    this.saveButton = factory.createButton();
    this.alertsCheckbox = factory.createCheckbox();
}
```

`PreferencesPage` does not choose the theme; it simply requests two products according to a contract. Choosing `LightUiFactory` or `DarkUiFactory` takes place in `chooseFactory()` at the startup boundary.

## 5. Rules for Object-Creation Ownership

A common point of confusion: when using Abstract Factory, is the entire application forbidden from writing `new`?

**No.** We must distinguish **object creation in general** from **the client choosing concrete product classes itself**:

| Location in program | Example | Assessment |
| --- | --- | --- |
| Concrete factory | `new DarkButton()` inside `DarkUiFactory.createButton()` | Proper responsibility of the factory. |
| Composition root | `new DarkUiFactory()` after reading config | Proper place to pick the application implementation. |
| Client of UI family | `factory.createButton()` | Correct: depends only on abstraction. |
| Client of UI family | `new DarkButton()` inside the screen | Sign of misplaced coupling, losing the ability to swap families. |
| Client creating internal data | `new ArrayList<>()` to store theme-independent state | Not an Abstract Factory pitfall. |

In real projects, the **composition root may pre-create products** and inject `Button` and `Checkbox` into the client; or it may inject `UiFactory` if the client needs to create products on demand or multiple times. What matters is that **family selection still belongs to the composition root or centralized configuration mechanism**, while creating same-family products goes through a single appropriate factory.

If the client receives two pre-created products, the assembly site must ensure both objects come from the same family:

```java
UiFactory factory = chooseFactory(theme);
Button button = factory.createButton();
Checkbox checkbox = factory.createCheckbox();
// Pass both into the constructor of the product-receiving client.
```

Avoid injecting two independent factories only for each component to pick its own family; that pushes the risk of mixing back onto the client.

## 6. Four Scenarios Where the Pitfall Easily Recurs

### 6.1. Adding a New Product Family While Forgetting to Update Instantiation Sites

Suppose `HighContrastButton`, `HighContrastCheckbox`, and `HighContrastUiFactory` are added. If some screens still call `new DarkButton()`, they will not switch to the new family even when system configuration selects `high-contrast`.

**Prevention:** locate concrete product usages in the client layer, eliminate self-selection, and move factory selection into the startup area. When adding a new family, the new factory must create all product types declared in `UiFactory`.

### 6.2. Mixing Products When Assembling a Screen

A hastily written composition root might write:

```java
UiFactory primary = new DarkUiFactory();
UiFactory fallback = new LightUiFactory();

Button button = primary.createButton();
Checkbox checkbox = fallback.createCheckbox(); // Family mismatch
```

Even though the mistake sits in the **composition root** rather than the screen class, the result is still mixed. Thus, centralizing instantiation code **reduces the number of places where errors can happen**, but does not eliminate the need to verify product-family consistency.

### 6.3. Switching Themes Mid-Lifecycle of a Screen

For instance, `Button` is created before the theme switches from Light to Dark, while `Checkbox` is created after the switch. If each factory call looks up a mutable “current theme,” a single screen still risks mixing families.

**Prevention:** define clearly when the theme is chosen for a screen/request scope. When switching themes at runtime, update or recreate **the entire related group of components** under a consistent policy, rather than replacing a few products piecemeal without synchronizing state.

### 6.4. Using Different-Family Factories for Parts of the Same Experience

A screen may be divided into multiple panels. If each panel fetches a factory from a global variable or reads configuration on its own, they might end up picking different families during the same render pass.

**Prevention:** the root selects one factory for the synchronized scope and passes that same choice down to the panels. Using two families in the same application remains valid if their scopes are independent and design requirements allow it.

## 7. Verification After Fixing

You can use the following small test matrix to ensure each family produces the right set of products:

| Input config | Selected factory | Expected `Button` | Expected `Checkbox` |
| --- | --- | --- | --- |
| `light` | `LightUiFactory` | `LightButton` | `LightCheckbox` |
| `dark` | `DarkUiFactory` | `DarkButton` | `DarkCheckbox` |
| `high-contrast` (if supported) | `HighContrastUiFactory` | `HighContrastButton` | `HighContrastCheckbox` |
| Invalid value | Screen not instantiated | None | None |

When testing at the factory level, check the returned product types (for example, `factory.createButton() instanceof DarkButton` and `factory.createCheckbox() instanceof DarkCheckbox` for `DarkUiFactory`). At the UI level, verify **actual display properties and interactions**, because even the right class can have inconsistent colors, focus states, or behaviors.

When writing tests for the client, pass in a fake `UiFactory` to verify that the client calls both `createButton()` and `createCheckbox()` without creating concrete products itself. These checks correspond to three distinct failure modes:

1. **Wrong family chosen:** the root returns a factory that does not match configuration.
2. **Wrong family member returned:** a concrete factory returns a product from another family; Java may still accept the return type.
3. **Client bypasses the factory:** the screen calls `new` itself or fetches additional products from another source.

## 8. Self-Check Exercises

**Question 1.** What is wrong with the snippet below?

```java
final class Toolbar {
    private final Button save = new DarkButton();
}
```

**Suggested answer:** `Toolbar` depends directly on the `DarkButton` product. If the toolbar must vary by theme, inject a `Button` created from a factory or inject an externally selected `UiFactory`.

**Question 2.** Why does the snippet below compile while still being wrong?

```java
Button button = new LightUiFactory().createButton();
Checkbox checkbox = new DarkUiFactory().createCheckbox();
```

**Suggested answer:** Each variable has a valid type (`Button`/`Checkbox`), but the two objects belong to two different families. This is a **semantic** constraint of the screen, not automatically enforced by the basic interfaces.

**Question 3.** If two factories are both `LightUiFactory` but are different instances, is that always wrong?

**Suggested answer:** Not necessarily. The issue is **mixing incompatible families**, not the number of factory instances. Still, using a single factory selection within the screen's scope makes dependencies clearer and prevents configuration mistakes.

**Question 4.** When adding the `HighContrast` family, do you need to modify `PreferencesPage` in the complete example?

**Suggested answer:** No. Create `HighContrastButton`, `HighContrastCheckbox`, and `HighContrastUiFactory`; add the `high-contrast` branch at the startup site. `PreferencesPage` continues to accept `UiFactory`.

**Question 5.** If you want to select different themes for concurrent users, do you have to put `UiFactory` in a global `static` variable?

**Suggested answer:** No. You can select a factory per request/session and pass it into that user's object graph. A global singleton can cause configurations across users to interfere with one another.

## Conclusion

Both pitfalls — **the client instantiating concrete products with `new`** and **mixing products from multiple factories of different families** — defeat the purpose of Abstract Factory. The first couples the client to implementations and scatters family-selection logic across the codebase; the second leaves a component group inconsistent even though the code type-checks and runs. The safe design direction is to choose the factory at the initialization boundary, pass a single appropriate factory selection into the scope requiring consistency, and let products be created via the `UiFactory` contract. Verify both the type contract and the actual consistency of products within the same family.
