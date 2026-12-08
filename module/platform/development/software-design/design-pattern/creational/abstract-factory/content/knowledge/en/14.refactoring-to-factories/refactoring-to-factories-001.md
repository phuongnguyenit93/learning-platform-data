# Identifying Duplicate Instantiation Points and Variant Selection Conditions in Existing Java Code

During the **refactoring** of a Java application, pinpointing exactly where the code creates objects is often more important than rushing to add a class named `Factory`. With the **Abstract Factory** design pattern, what needs to be recognized is **multiple places selecting and instantiating groups of related objects according to the same variant**. When these choices are scattered across business code, adding a new variant easily forces a whole series of classes to be modified.

This lesson belongs to the **Learning Abstract Factory in Design Patterns** track of the `SOFTWARE_DESIGN_DESIGN_PATTERN_CREATIONAL_ABSTRACT_FACTORY` module. The goal here is to **read and diagnose existing Java code**: identify repeated instantiation points, trace variant selection conditions, recognize compatible product groups, and decide when Abstract Factory is a reasonable refactoring direction.

After this lesson, you should be able to answer three questions when examining a piece of code: **where are objects created?**, **where is the variant decided?**, and **which objects must be created under the same selection?**

## 1. Observations from an Existing Java Example

Suppose an application has two views: a dashboard page (`DashboardPage`) and a settings page (`SettingsPage`). Each page needs a button (`Button`) and a dialog (`Dialog`). The application supports two themes, `LIGHT` and `DARK`; the classes `LightButton`, `LightDialog`, `DarkButton`, and `DarkDialog` already exist and implement the corresponding interfaces.

The simplified code below shows how the two pages are currently selecting concrete products themselves:

~~~java
enum Theme {
    LIGHT, DARK
}

interface Button {
    void render();
}

interface Dialog {
    void open();
}

// LightButton and DarkButton implement Button;
// LightDialog and DarkDialog implement Dialog.

final class DashboardPage {
    void show(Theme theme) {
        Button button;
        Dialog dialog;

        if (theme == Theme.LIGHT) {
            button = new LightButton();
            dialog = new LightDialog();
        } else {
            button = new DarkButton();
            dialog = new DarkDialog();
        }

        button.render();
        dialog.open();
    }
}

final class SettingsPage {
    void show(Theme theme) {
        Button button;
        Dialog dialog;

        if (theme == Theme.LIGHT) {
            button = new LightButton();
            dialog = new LightDialog();
        } else {
            button = new DarkButton();
            dialog = new DarkDialog();
        }

        dialog.open();
        button.render();
    }
}
~~~

The code above can still run properly. The problem surfaces when you need to add `HIGH_CONTRAST`, change `DarkDialog`'s constructor, or ensure every screen uses the same theme set.

Observe three distinct signs:

1. **Repeated instantiation:** both pages call `new LightButton()`, `new LightDialog()`, `new DarkButton()`, and `new DarkDialog()`.
2. **Same variant selection condition:** both pages check `theme == Theme.LIGHT` to decide the concrete classes.
3. **Products belong to a family:** if `LIGHT` is selected, both the button and the dialog must belong to the `LIGHT` family; if `DARK` is selected, both must belong to the `DARK` family.

The third sign is the deciding point: the problem involves **a family of related products**. Merely seeing `new` or `if` is not enough to conclude that Abstract Factory is needed.

## 2. Duplicate Instantiation Points Are Not Just Identical Lines

An **instantiation point** is a location responsible for deciding and creating an object, such as calling a constructor, calling a static factory method, or requesting another component to provide an object.

In Java code, watch for the following forms:

| Appearance form | Example | Question to ask |
| --- | --- | --- |
| Direct constructor call | `new LightButton()` | How many places depend on this concrete class? |
| Conditional creation | `theme == LIGHT ? new LightButton() : new DarkButton()` | Is a similar condition repeated elsewhere? |
| Using `switch` to pick a class | `switch (theme) { ... }` | Do multiple products depend on `theme` together? |
| Static creation or helper function | `Widgets.newButton(theme)` | Has the variant selection logic been consolidated or is it still scattered? |
| Configuration or mapping | `creators.get(theme).get()` | Does the mapping produce a consistent product family? |
| Indirect instantiation via DI | `provider.get()` | Are any places still choosing implementations themselves? |

**Syntactic duplication** is easy to spot when the same `if/else` block is copied. **Decision duplication** is subtler: two pieces of code may be written differently yet encode the same rule *"choosing LIGHT creates LightButton and LightDialog"*.

For example, the two snippets below share the same variant selection responsibility, even though they do not duplicate line by line:

~~~java
// Place A: if/else
Button button = theme == Theme.LIGHT
        ? new LightButton()
        : new DarkButton();

// Place B: switch
Dialog dialog = switch (theme) {
    case LIGHT -> new LightDialog();
    case DARK -> new DarkDialog();
};
~~~

If both belong to the same UI creation flow, the rule for selecting the product family is still split in two. Renaming a class, adding a variant, or changing compatibility conventions will impact multiple places.

Conversely, two `new ArrayList<>()` statements in two independent methods **do not automatically** create an Abstract Factory problem. Creating objects frequently is normal; what you are looking for is **repeated dependency on concrete product types and variant selection rules**.

## 3. Tracing Variant Selection Conditions

A **variant** is a choice that changes the created implementation: operating system, UI theme, service provider, integration format, or another compatible product group.

In legacy code, a variant may appear in many forms:

- An `enum`: `Theme.LIGHT`, `Platform.WINDOWS`, `Provider.A`.
- A configuration string: `"dark"`, `"windows"`; also watch for direct string comparisons.
- Environment conditions: operating system, feature flag, deployment configuration.
- A type check: `instanceof`, branching by class name or dependency type.
- A selection chain passed down across multiple layers: `Controller → Service → View`.

You need to distinguish **where the variant is gathered** from **where the implementation is actually chosen**. For example, reading the `theme` configuration at startup makes sense; the problem is each screen using `theme` to decide specific constructors on its own.

When inspecting a conditional branch, ask in order:

1. Does this branch only change **behavior**, or does it actually choose **the class of object to create**?
2. How many product types are chosen based on the same value?
3. Do the chosen products require variant synchronization or compatibility with each other?
4. In what other classes does a similar rule appear?
5. If a new variant is added, how many locations must be modified?

For instance:

~~~java
if (theme == Theme.LIGHT) {
    button = new LightButton();
    dialog = new LightDialog();
}
~~~

This branch simultaneously selects **two products** of the `LIGHT` family. That is a strong candidate for Abstract Factory. However, the branch:

~~~java
if (order.isExpress()) {
    shippingFee += 20_000;
}
~~~

merely expresses a fee calculation rule; there is no evidence of a family of objects to create. Do not put it into an Abstract Factory just because there is an `if`.

## 4. Mapping Instantiation Points Before Modifying Code

To avoid incomplete changes, build an inventory table from the code snippets found:

| Location | Selection value | Created products | Rule to preserve |
| --- | --- | --- | --- |
| `DashboardPage.show()` | `LIGHT` | `LightButton`, `LightDialog` | Same `LIGHT` family |
| `DashboardPage.show()` | `DARK` | `DarkButton`, `DarkDialog` | Same `DARK` family |
| `SettingsPage.show()` | `LIGHT` | `LightButton`, `LightDialog` | Same `LIGHT` family |
| `SettingsPage.show()` | `DARK` | `DarkButton`, `DarkDialog` | Same `DARK` family |

The table reveals **two axes**: product type (`Button`, `Dialog`) and variant (`LIGHT`, `DARK`). Each cell corresponds to a concrete class. Both callers know all four classes, so changing a product family risks propagating to both places.

How to survey a Java codebase:

1. **Find object creation points:** use IDE search for constructors of concrete classes or `new ...` patterns. You can use `rg` to narrow down the initial list, but you must read the context of each result.
2. **Group by responsibility:** classify locations by actual function (screens, data exporters, integrators...), avoiding lumping unrelated `new` calls together.
3. **Trace the selection source:** determine whether `theme` or `provider` comes from configuration, parameters, requests, or runtime state; clearly note the valid decision point.
4. **Build a product × variant matrix:** check which full set of products each variant creates, and whether there are any exceptions or missing cells.
5. **Assess propagation impact:** try answering how many classes must be updated when "adding variant C" or "changing a product's constructor".
6. **Record constraints:** constructor arguments, lifecycle, caching, closeable resources, error handling, and compatibility requirements before proposing a refactoring.

Example search commands used for **exploration**, which cannot replace manual inspection:

~~~bash
rg -n 'new (Light|Dark)(Button|Dialog)' src/main/java
rg -n 'Theme\.LIGHT|Theme\.DARK|switch \(theme\)' src/main/java
~~~

The path `src/main/java` is just an example of the common Maven/Gradle structure. In a real project, you may also need to search test code, other modules, or places creating objects via indirect APIs. Search tools only suggest locations; they do not conclude which design pattern to use.

## 5. Distinguishing Strong Signals from Misleading Signs

| Observation | Assessment | Reason |
| --- | --- | --- |
| Multiple classes create the same **set** of `Button` and `Dialog` by `Theme` | **Strong** | Has a product family, compatibility rules, and duplicated selection |
| A single place creates three products by `Platform`, expected to add a new platform | **Potentially suitable** | Product family creation responsibility is clear; weigh current complexity |
| Multiple places only create one `PaymentClient` type by `Provider` | **Insufficient** | A simple factory or dependency injection may be enough |
| `new User()` appears multiple times with no variant | **Not a signal** | Just normal data instantiation |
| Many `if`s choose calculation logic without creating objects | **Not a signal** | The problem may belong to Strategy or normal business rules |
| Dependency injection already selects implementations in one place | **Needs further check** | Selection rules may already be sufficiently centralized |

Another important sign is the **risk of mixing mismatched variants**:

~~~java
Button button = new LightButton();
Dialog dialog = new DarkDialog(); // Accidentally pairing two different families
~~~

Separate interfaces can still allow the code to compile successfully, yet the UI experience may become inconsistent. Abstract Factory helps a client obtain products from **the same chosen factory**, reducing the places where such mismatches can occur.

## 6. Comparing Structure Before and After Consolidating Object Creation Responsibility

The following diagram depicts the dependency flow before refactoring:

~~~mermaid
flowchart TD
    T["Theme: LIGHT / DARK"] --> A["DashboardPage"]
    T --> B["SettingsPage"]
    A --> C{"Selects variant itself"}
    B --> D{"Selects variant itself"}
    C --> L["LightButton + LightDialog"]
    C --> K["DarkButton + DarkDialog"]
    D --> L
    D --> K
~~~

`DashboardPage` and `SettingsPage` both know the structure of both product families. Once the signals above are confirmed, you can **propose** a `UiFactory` that provides both `Button` and `Dialog`:

~~~java
interface UiFactory {
    Button createButton();
    Dialog createDialog();
}

final class LightUiFactory implements UiFactory {
    @Override
    public Button createButton() {
        return new LightButton();
    }

    @Override
    public Dialog createDialog() {
        return new LightDialog();
    }
}

final class DarkUiFactory implements UiFactory {
    @Override
    public Button createButton() {
        return new DarkButton();
    }

    @Override
    public Dialog createDialog() {
        return new DarkDialog();
    }
}

final class UiFactorySelector {
    static UiFactory forTheme(Theme theme) {
        return switch (theme) {
            case LIGHT -> new LightUiFactory();
            case DARK -> new DarkUiFactory();
        };
    }
}
~~~

This is a structural example using Java 14+ `switch` expressions (standardized since Java 14); for older Java projects, a `switch` statement or `if/else` can be used. `Theme`, `Button`, `Dialog`, and the concrete product classes retain the same meaning as in the initial example.

Then, client code only requests products through `UiFactory`:

~~~java
final class DashboardPage {
    private final UiFactory factory;

    DashboardPage(UiFactory factory) {
        this.factory = factory;
    }

    void show() {
        Button button = factory.createButton();
        Dialog dialog = factory.createDialog();
        button.render();
        dialog.open();
    }
}

final class SettingsPage {
    private final UiFactory factory;

    SettingsPage(UiFactory factory) {
        this.factory = factory;
    }

    void show() {
        Button button = factory.createButton();
        Dialog dialog = factory.createDialog();
        dialog.open();
        button.render();
    }
}

// At application configuration/startup (composition root):
UiFactory factory = UiFactorySelector.forTheme(theme);
new DashboardPage(factory).show();
new SettingsPage(factory).show();
~~~

The final block illustrates statements inside an application startup method where the `theme` variable is already available; those are not top-level Java statements placed directly in a file.

~~~mermaid
flowchart TD
    T["Theme"] --> S["UiFactorySelector"]
    S --> F["Selected UiFactory"]
    F --> A["DashboardPage"]
    F --> B["SettingsPage"]
    F --> P["createButton / createDialog"]
    P --> Q["Products of the same family"]
~~~

The variant selection condition **still exists**, but is placed at an intentional initialization boundary. Pages do not need to know `LightButton`, `DarkButton`, or the `Theme` `if` branches. A concrete factory is responsible for supplying both product types belonging to one family.

The example only illustrates the **refactoring direction** to clearly see where responsibilities sit. In a real system, you must verify the lifetime scope of the factory and products, dynamically changing configuration values, parameters needed at initialization, and constructor side effects before replacing old code.

## 7. When to Choose Abstract Factory, When to Choose a Simpler Solution?

| Situation | Direction to consider |
| --- | --- |
| A family consists of multiple related product types; clients need to pick the same variant | **Abstract Factory** |
| Only one product type varies by parameter | Simple factory, Factory Method, or DI may suffice |
| An algorithm varies by condition, not the creation of an entire object family | **Strategy** or reorganizing business conditions |
| Only need to create a single object depending on many optional parameters | Builder may be more suitable |
| A DI framework already wires the right implementation set per configuration | Keep using the DI mechanism; only add a factory interface when creating product families at runtime is needed |
| Two classes both instantiate simple value objects with no compatibility rules | Keep direct creation if the code is clear |

**Abstract Factory** represents an interface creating **multiple product types belonging to the same family**; each concrete factory represents a variant. **Factory Method** typically delegates to subclasses to decide a single concrete object to create. Both handle instantiation, but apply to different structures and extension needs.

Do not choose a pattern merely because the project has many `new`s or many `switch`es. If there is only one implementation and no constraints between products, a new factory layer can make reading and testing the code more complex without delivering benefits yet.

## 8. Checking Risks When Reading Legacy Code

Consolidating instantiation statements must preserve **semantics**, not just shorten line counts:

- **Constructor arguments:** `new DarkDialog(locale, metrics)` may depend on information only available at the screen. You must determine whether this data should pass through the factory, through `createDialog(...)`, or via an injected dependency.
- **Lifecycle:** objects may need to be created fresh each time, shared in a controlled manner, or closed after use. Do not turn a factory into a cache or singleton without proving safety.
- **Side effects:** a constructor might read files, open connections, register listeners, or throw exceptions. Moving object creation can change when side effects occur.
- **Runtime configuration changes:** if the theme can change during a session, a factory chosen once at startup might not reflect the new theme. You must identify points to re-select the factory and recreate products.
- **Compatibility:** sharing `Button` and `Dialog` types does not prove they belong to a valid family. The "same-set products" convention needs to be documented and tested.
- **Ordering and error handling:** if the application previously created `Button` then `Dialog`, creating early, creating late, or handling exceptions differently can alter behavior.
- **`null` or invalid values:** in the initial example, `theme == Theme.LIGHT` returns `false` when `theme` is `null`, so the `else` branch chooses `DARK`; `switch (theme)` in the later example will throw a `NullPointerException`. Check the input contract and decide explicitly how to handle it before changing structure.

Before actually refactoring, you should have an appropriate behavior-level check:

~~~java
// Illustrates a characteristic test for each product family.
// Uses assertTrue from JUnit 5.
@Test
void lightFactoryCreatesMatchingProducts() {
    UiFactory factory = new LightUiFactory();

    assertTrue(factory.createButton() instanceof LightButton);
    assertTrue(factory.createDialog() instanceof LightDialog);
}
~~~

`@Test` and `assertTrue` must be imported from JUnit 5 in an actual test class. Checking concrete classes here illustrates the rule of creating the right family; in integration tests, prefer observing visible properties or external behavior when possible. Besides product consistency, test the `LIGHT`/`DARK` selection flow, handling of invalid inputs, and page behavior before/after refactoring.

## 9. Code Analysis Exercises

### Scenario A — Multiple Object Sets

~~~java
if (platform == Platform.WEB) {
    menu = new WebMenu();
    toolbar = new WebToolbar();
} else {
    menu = new DesktopMenu();
    toolbar = new DesktopToolbar();
}
~~~

This block appears in three screen classes. This is a **strong candidate** for Abstract Factory if `Menu` and `Toolbar` must follow the same platform. Identify the two-product-type × two-variant matrix, then find where a shared `UiFactory` can be selected.

### Scenario B — Single Object

~~~java
Notifier notifier = channel == Channel.EMAIL
        ? new EmailNotifier()
        : new SmsNotifier();
~~~

Although the implementation selection structure is clear, the snippet creates only **one product type**. There is no evidence of a product family yet; a small factory or DI mechanism may serve better.

### Scenario C — Behavioral Condition

~~~java
if (customer.isVip()) {
    discount = 0.15;
} else {
    discount = 0.05;
}
~~~

This is not an object creation point. If discount rules grow more complex, consider pricing policies or Strategy, rather than reflexively applying Abstract Factory.

## 10. Concluding Checklist After Surveying a Java Module

Before proposing Abstract Factory, verify:

- [ ] Identified locations calling constructors, static factories, or providers responsible for creating concrete products.
- [ ] Found the `if` conditions, `switch` statements, mappings, or configurations deciding variants.
- [ ] Distinguished duplicating **selection rules** from coincidentally similar `new` statements.
- [ ] Built the **product type × variant** matrix, identifying objects that must be compatible.
- [ ] Confirmed a practical reason to consolidate creating **the entire product family**.
- [ ] Identified an appropriate configuration/startup point to select the factory once or per appropriate lifecycle.
- [ ] Recorded constructor arguments, resources, errors, initialization order, and runtime variant changes.
- [ ] Considered a simpler solution when there is only one product type or a business condition.

**Key takeaway:** In a refactoring problem heading toward Abstract Factory, what you are looking for is not the `new` keyword itself; it is **a decision choosing an implementation family that is duplicated or scattered**. Only by accurately identifying that decision do you have the basis to place a reasonable factory boundary and accurately predict the impact of adding variants in the future.
