# Grouping Same-Family Creation Operations into ConcreteFactory, Then Extracting AbstractFactory

## Objectives

In the **Abstract Factory** pattern from the *Creational Design Patterns* group, a factory supplies **a family of related products** through shared contracts. When refactoring existing source code, you do not necessarily have to start by writing an `AbstractFactory` right away. A more controllable approach is to **group the creation operations of each family into a `ConcreteFactory`**, verify that behavior remains correct, and then **extract a shared interface** for the concrete factories.

This lesson belongs to the **Refactoring** chapter and focuses on the process of migrating from client code that instantiates multiple products itself to an Abstract Factory structure. After this lesson, you will be able to:

- Recognize groups of `new` calls creating **the same family** of products.
- Move instantiation responsibility into a `ConcreteFactory` in small steps.
- Extract an `AbstractFactory` with methods returning **product interfaces**.
- Move concrete factory selection to the **application entry/wiring point** (*composition root*).
- Use behavioral tests to distinguish **refactoring** from functional changes.

## 1. Signs That Refactoring Is Needed

Suppose an application has two UI themes: **Light** and **Dark**. Each theme consists of two product types:

| Product type | Light family | Dark family |
|---|---|---|
| Button | `LightButton` | `DarkButton` |
| Checkbox | `LightCheckbox` | `DarkCheckbox` |

A settings screen needs both a button and a checkbox. Initially, client code decides which concrete classes to use based on configuration:

```java
final class SettingsScreen {
    String render(String theme) {
        Button save;
        Checkbox notifications;

        if ("light".equals(theme)) {
            save = new LightButton("Save");
            notifications = new LightCheckbox(true);
        } else if ("dark".equals(theme)) {
            save = new DarkButton("Save");
            notifications = new DarkCheckbox(true);
        } else {
            throw new IllegalArgumentException("Unknown theme: " + theme);
        }

        return save.render() + "\n" + notifications.render();
    }
}
```

In this snippet, `Button` and `Checkbox` are already **product interfaces**; `LightButton`, `DarkButton`, `LightCheckbox`, and `DarkCheckbox` are **concrete products**. These interfaces and classes are assumed to already exist before refactoring; a complete runnable program will be presented in Section 5.

When multiple screens or services also write branches like this, adding a new product family forces edits across many clients. Typical symptoms:

- Clusters of `new LightButton(...)` and `new LightCheckbox(...)` always appear together; similarly for the Dark family.
- Clients have to know the concrete class names of every family.
- Product selection points can drift out of sync: a screen accidentally mixes `LightButton` with `DarkCheckbox`.
- Theme selection conditions are duplicated, increasing the number of places to update whenever a family is added.
- If product creation gains extra configuration or resources (e.g., theme tokens, UI library handles), the client ends up absorbing configuration logic as well.

**The key sign** is the requirement to **select a compatible set of products**, not merely having many `new` statements. If only a single product type is created with no related family, a small factory or Factory Method may already suffice.

### Defining the Boundary of a Family

A family is a set of variants designed to **work together consistently**. For example, `LightButton` and `LightCheckbox` share Light UI tokens. Therefore, the Light factory is responsible for creating **both**. Do not group creation operations merely because they appear near each other in a file or share the Java language.

```mermaid
flowchart TD
    A["Client has multiple product creation branches"] --> B{"Are there product groups that must be compatible?"}
    B -->|"Yes: Light/Dark"| C["Group each family into a ConcreteFactory"]
    B -->|"No"| X["Consider a simple factory / direct constructor"]
    C --> D["Verify behavior is unchanged"]
    D --> E["Extract shared AbstractFactory"]
    E --> F["Inject factory into client"]
    F --> G["Select concrete factory at composition root"]
```

## 2. Preparing Before Moving Code

Refactoring means changing **internal structure while preserving observable behavior**. Before editing, list the existing contract.

In the example, we want to preserve:

1. The `light` configuration creates Light button and checkbox; `dark` creates both Dark products.
2. The button label remains `"Save"`; the initial checkbox state remains `true`.
3. The result string of `render()` is unchanged for the same input.
4. Invalid themes are still rejected with `IllegalArgumentException`.
5. Product creation semantics (fresh every time, reused, or cached) are not unintentionally changed.

Here is the baseline behavior table used for verification:

| Input | Expected result | Notes |
|---|---|---|
| `light` | `Light button: Save` and `Light checkbox: checked` | Both products from Light family |
| `dark` | `Dark button: Save` and `Dark checkbox: checked` | Both products from Dark family |
| `other` | `IllegalArgumentException` | No silent fallback to Light |

You can write characterization tests for these outcomes before moving constructors. If existing code contains bugs, document the observed behavior and decide to fix bugs in a separate change; that way, if refactoring breaks something, you know where the cause came from.

**Change scope:** first move only where **objects are created**; do not simultaneously swap UI libraries, data structures, state types, or rendering rules.

## 3. Step One: Group Creation Operations into Each ConcreteFactory

Keep the two product interfaces currently used by the client:

```java
interface Button {
    String render();
}

interface Checkbox {
    String render();
}
```

Now create two classes, **each responsible for one family**. At this stage, we **do not yet need** to extract `AbstractFactory`:

```java
final class LightUiFactory {
    Button createButton(String label) {
        return new LightButton(label);
    }

    Checkbox createCheckbox(boolean checked) {
        return new LightCheckbox(checked);
    }
}

final class DarkUiFactory {
    Button createButton(String label) {
        return new DarkButton(label);
    }

    Checkbox createCheckbox(boolean checked) {
        return new DarkCheckbox(checked);
    }
}
```

These two classes are **ConcreteFactories by responsibility**: each centralizes creating all products belonging to one family. There is no shared interface yet, so Java cannot yet use both through a single factory type.

In the intermediate stage, the client can replace direct constructors with factory calls:

```java
// Intermediate snippet; goal is moving constructors out of client.
if ("light".equals(theme)) {
    LightUiFactory factory = new LightUiFactory();
    save = factory.createButton("Save");
    notifications = factory.createCheckbox(true);
} else if ("dark".equals(theme)) {
    DarkUiFactory factory = new DarkUiFactory();
    save = factory.createButton("Save");
    notifications = factory.createCheckbox(true);
} else {
    throw new IllegalArgumentException("Unknown theme: " + theme);
}
```

The snippet above **still has selection branches in the client**, but achieves an important milestone: each factory handles **the constructors of one family**. You can verify the mapping between factories and products before extracting a new abstraction.

### Why Group by Family Instead of by Product Type?

If split into independent `ButtonFactory` and `CheckboxFactory`, the client still has to coordinate picking Light/Dark for two factories. This does not guarantee they belong to the same family:

```java
// Defeats family consistency goal: client can pair mismatched families.
Button button = lightButtonFactory.createButton("Save");
Checkbox box = darkCheckboxFactory.createCheckbox(true);
```

A `LightUiFactory` creating both `Button` and `Checkbox` can centrally manage theme tokens, UI conventions, and Light-specific dependencies. This is why **Abstract Factory organizes by product family**.

### Checks After Step One

- `LightUiFactory` returns both `LightButton` and `LightCheckbox`.
- `DarkUiFactory` returns both `DarkButton` and `DarkCheckbox`.
- No changes to labels, state, or `render()` output.
- The client no longer calls concrete product constructors at migrated sites.
- Method names or signatures are not changed unless genuinely necessary.

If multiple places in the system create the same family, migrate one site at a time in testable steps. Only once all callers have been migrated should unreferenced legacy creation helpers be deleted.

## 4. Step Two: Extract AbstractFactory from the Shared API

Compare the public APIs of the two concrete factories:

| LightUiFactory | DarkUiFactory | Shared meaning |
|---|---|---|
| `createButton(String) : Button` | `createButton(String) : Button` | Creates a button matching the factory's family |
| `createCheckbox(boolean) : Checkbox` | `createCheckbox(boolean) : Checkbox` | Creates a checkbox matching the factory's family |

Because the methods share **the same meaning, parameters, and return types**, extract a common interface:

```java
interface UiFactory {
    Button createButton(String label);
    Checkbox createCheckbox(boolean checked);
}
```

This is the **AbstractFactory**. The return types `Button` and `Checkbox` are **AbstractProducts** (product interfaces). AbstractFactory **does not know** how `LightButton` or `DarkCheckbox` are concretely instantiated.

Have the two concrete factories implement the new interface:

```java
final class LightUiFactory implements UiFactory {
    @Override
    public Button createButton(String label) {
        return new LightButton(label);
    }

    @Override
    public Checkbox createCheckbox(boolean checked) {
        return new LightCheckbox(checked);
    }
}

final class DarkUiFactory implements UiFactory {
    @Override
    public Button createButton(String label) {
        return new DarkButton(label);
    }

    @Override
    public Checkbox createCheckbox(boolean checked) {
        return new DarkCheckbox(checked);
    }
}
```

**Benefit of extracting after grouping:** the interface is derived from behaviors **actually shared** by working concrete factories. You avoid guessing an overly broad interface upfront just because you assume many product types might be needed later.

### Conditions for Safe Extraction

- Every factory supports **all required methods** of the interface.
- Each method has **the same semantics** across all families: `checked=true` must not be interpreted inversely in the Dark family.
- Parameter and result types can be expressed using the corresponding product interfaces.
- Do not collapse methods into `Object create(String type)`, forcing the client to cast.
- Do not add a creation method for a product that one family **does not support**, only to write `throw new UnsupportedOperationException()` to satisfy the interface.

In Java, a concrete factory can override with a **covariant return type** such as `LightButton createButton(String)` if `LightButton implements Button`. However, clients using `UiFactory` still see the return type `Button`. Declaring `Button` directly in the factories keeps the API comparison in this example clearer.

## 5. Step Three: Move Factory Selection Out of the Client

Once `UiFactory` exists, the client only needs to receive an implementation of that interface via its constructor:

```java
final class SettingsScreen {
    private final UiFactory factory;

    SettingsScreen(UiFactory factory) {
        this.factory = factory;
    }

    String render() {
        Button save = factory.createButton("Save");
        Checkbox notifications = factory.createCheckbox(true);
        return save.render() + "\n" + notifications.render();
    }
}
```

Here `SettingsScreen` no longer knows `light`, `dark`, or any concrete factory. Selection happens at the **composition root**, typically application initialization:

```java
static UiFactory selectFactory(String theme) {
    if (theme == null) {
        throw new IllegalArgumentException("Unknown theme: null");
    }
    return switch (theme) {
        case "light" -> new LightUiFactory();
        case "dark" -> new DarkUiFactory();
        default -> throw new IllegalArgumentException(
                "Unknown theme: " + theme);
    };
}

// Usage:
UiFactory factory = selectFactory("dark");
SettingsScreen screen = new SettingsScreen(factory);
System.out.println(screen.render());
```

Once a factory is selected, products requested by the client are supplied through **the same concrete factory instance**. This centralizes family synchronization rules: configuration, theme tokens, shared resources, and lifecycle policies.

Selecting the factory at the composition root **does not require using `switch`**. In larger systems, you can use dependency injection, configuration, a registry, or input parameters. What matters is that **business clients do not repeat family selection conditions**.

## 6. Complete Code After Refactoring (Java 17+)

Place all code below in a single file **`Demo.java`**. It runs standalone and includes product interfaces, concrete products, AbstractFactory, ConcreteFactories, the client, and the composition root.

```java
import java.util.Objects;

// AbstractProducts: contracts for each product type.
interface Button {
    String render();
}

interface Checkbox {
    String render();
}

// ConcreteProducts: Light family.
record LightButton(String label) implements Button {
    @Override
    public String render() {
        return "Light button: " + label;
    }
}

record LightCheckbox(boolean checked) implements Checkbox {
    @Override
    public String render() {
        return "Light checkbox: "
                + (checked ? "checked" : "unchecked");
    }
}

// ConcreteProducts: Dark family.
record DarkButton(String label) implements Button {
    @Override
    public String render() {
        return "Dark button: " + label;
    }
}

record DarkCheckbox(boolean checked) implements Checkbox {
    @Override
    public String render() {
        return "Dark checkbox: "
                + (checked ? "checked" : "unchecked");
    }
}

// AbstractFactory: provides product types belonging to one family.
interface UiFactory {
    Button createButton(String label);
    Checkbox createCheckbox(boolean checked);
}

// ConcreteFactory: groups constructors of the entire Light family.
final class LightUiFactory implements UiFactory {
    @Override
    public Button createButton(String label) {
        return new LightButton(label);
    }

    @Override
    public Checkbox createCheckbox(boolean checked) {
        return new LightCheckbox(checked);
    }
}

// ConcreteFactory: groups constructors of the entire Dark family.
final class DarkUiFactory implements UiFactory {
    @Override
    public Button createButton(String label) {
        return new DarkButton(label);
    }

    @Override
    public Checkbox createCheckbox(boolean checked) {
        return new DarkCheckbox(checked);
    }
}

// Client depends only on UiFactory, Button, and Checkbox.
final class SettingsScreen {
    private final UiFactory factory;

    SettingsScreen(UiFactory factory) {
        this.factory = Objects.requireNonNull(factory, "factory");
    }

    String render() {
        Button save = factory.createButton("Save");
        Checkbox notifications = factory.createCheckbox(true);
        return save.render() + "\n" + notifications.render();
    }
}

// Composition root decides concretely which family is used.
public class Demo {
    static UiFactory selectFactory(String theme) {
        if (theme == null) {
            throw new IllegalArgumentException("Unknown theme: null");
        }
        return switch (theme) {
            case "light" -> new LightUiFactory();
            case "dark" -> new DarkUiFactory();
            default -> throw new IllegalArgumentException(
                    "Unknown theme: " + theme);
        };
    }

    public static void main(String[] args) {
        String theme = args.length == 0 ? "light" : args[0];
        UiFactory factory = selectFactory(theme);
        System.out.println(new SettingsScreen(factory).render());
    }
}
```

Run the program:

```powershell
javac -encoding UTF-8 Demo.java
java Demo light
java Demo dark
```

Expected output:

```text
Light button: Save
Light checkbox: checked
```

```text
Dark button: Save
Dark checkbox: checked
```

**Why is this Abstract Factory?** `UiFactory` declares how to provide **multiple product types** (`Button`, `Checkbox`); each concrete factory creates **a same-variant product family** (Light or Dark). `SettingsScreen` works with both the factory and the products through interfaces, so swapping factories requires no changes to screen logic.

## 7. Tracking Changes and Determining When Refactoring Is Complete

A good practice is to log the locations whose instantiation responsibility has been moved:

| Phase | Changes | Completion criteria |
|---|---|---|
| Initial | Client calls `new LightButton`, `new DarkCheckbox`... | Baseline outputs or characterization tests exist |
| Group by family | Add `LightUiFactory`, `DarkUiFactory`, and move constructors | Concrete product constructors live inside factories |
| Extract interface | Add `UiFactory`; both concrete factories implement it | Both fulfill shared API and return product interfaces |
| Inject factory | Client accepts `UiFactory` instead of theme | Client does not need to know concrete factory/products |
| Centralize factory selection | Composition root selects Light or Dark | One place decides family and manages factory provision |
| Clean up legacy code | Delete unused branches/constructors/helpers | No orphaned legacy product creation paths remain |

### Do Not Confuse Counting Classes with Counting Edit Sites

In the standard model with \(F\) families and \(P\) product types:

- Abstract product interfaces: \(P\).
- Abstract factory interface: \(1\).
- Concrete factories: \(F\).
- Concrete products: \(F\times P\), if each matrix cell has its own class.

For example, \(F=2\), \(P=2\) corresponds to **2 product interfaces + 1 AbstractFactory + 2 ConcreteFactories + 4 ConcreteProducts = 9 types** participating in the pattern. `SettingsScreen` and `Demo` are the client/integration point and are not counted among these nine types.

However, **the number of code locations to modify during refactoring** depends on existing clients, constructor sites, configuration code, file layout, and tests. For instance, if an application has ten screens all creating buttons and checkboxes themselves, even though you only add two concrete factories, you still need to migrate **ten usage sites** (or wrap them via an intermediate adapter).

Never claim "refactoring only requires editing three files" without checking actual callers and dependency management.

## 8. Verifying That Behavior Is Unchanged

A safe refactoring must be verified at the **behavioral boundary**, not just whether the code compiles. For the `Demo` example, you can write simple checks as follows (placed in a separate test class, or run as an additional verification method):

```java
static void assertEquals(String expected, String actual) {
    if (!expected.equals(actual)) {
        throw new AssertionError(
                "Expected: " + expected + ", actual: " + actual);
    }
}

static void verifyRefactor() {
    UiFactory light = new LightUiFactory();
    UiFactory dark = new DarkUiFactory();

    assertEquals(
            "Light button: Save\nLight checkbox: checked",
            new SettingsScreen(light).render());

    assertEquals(
            "Dark button: Save\nDark checkbox: checked",
            new SettingsScreen(dark).render());

    assertEquals("Light checkbox: unchecked",
            light.createCheckbox(false).render());
    assertEquals("Dark checkbox: unchecked",
            dark.createCheckbox(false).render());

    try {
        Demo.selectFactory("unknown");
        throw new AssertionError("Invalid theme was accepted");
    } catch (IllegalArgumentException expected) {
        // Matches contract: invalid theme is rejected.
    }

    try {
        Demo.selectFactory(null);
        throw new AssertionError("Null theme was accepted");
    } catch (IllegalArgumentException expected) {
        // Preserves behavior of if/else branches in original code.
    }
}
```

These cases verify:

1. **Rendered output** still matches the previous version.
2. **Two same-family products** are created by each concrete factory.
3. **The other state** of Checkbox still works (`false` is not mistaken for `true`).
4. **Invalid input** is not silently replaced with a fallback.

If the legacy system uses products with mutable state, closeable resources, or caches, you must also check **identity, state isolation, initialization order, and `close()` responsibility**. Moving constructors from client to factory can accidentally change creation timing or sharing scope if you introduce caching/singletons in the same refactoring pass.

## 9. Risks When Grouping and Extracting

### Risk 1 — Grouping Wrongly by Product Type

If you only create separate `ButtonFactory` and `CheckboxFactory`, the client still has to coordinate them to match Light/Dark. That fails the goal of providing **a consistent family**; it is only suitable if products are genuinely independent with no coordination requirement.

### Risk 2 — Extracting an Interface Too Early or Too Broadly

A `UiFactory` interface with many methods not supported by every family leads to dummy implementations, returning `null`, or throwing `UnsupportedOperationException`. Cross-check creation operations that **truly share common meaning** before declaring the contract.

### Risk 3 — AbstractFactory Returning Concrete Products

```java
// Unsuitable if the client needs to swap families through the same interface.
interface BadUiFactory {
    LightButton createButton(String label);
    LightCheckbox createCheckbox(boolean checked);
}
```

The client gets locked into the Light family where products are used. Return `Button` and `Checkbox`, i.e., the AbstractProducts.

### Risk 4 — Changing Both Behavior and Structure

If before refactoring each `createButton` call corresponded to an independent `new Button`, and after refactoring the factory caches the same stateful instance, clients may unintentionally share data. It is best to preserve lifecycle policies during the refactoring phase, then optimize separately with tests protecting behavior.

### Risk 5 — Putting Every Dependency onto AbstractFactory

AbstractFactory describes **how to request products**, not necessarily all configuration specific to each family. For instance, `DarkUiFactory` can receive `DarkThemeTokens` in its constructor, while `UiFactory` only declares `createButton` and `createCheckbox`. Pushing every concrete configuration detail onto `UiFactory` destabilizes the shared interface.

### Risk 6 — Still Selecting the Theme Inside Each Client

If `SettingsScreen` has `switch(theme)` just to pick a factory, and other screens repeat it, the impact of adding a family remains scattered. Provide the factory from the composition root or DI configuration, then pass it via constructor.

### Risk 7 — One Factory Creating Mixed-Family Products

`LightUiFactory` returning `LightButton` and `DarkCheckbox` can still be **type-valid** because both implement the right product interfaces. The compiler does not know Light/Dark compatibility rules; you must verify **the right family**, not just `instanceof Button` or `instanceof Checkbox`.

## 10. When Should You Stop at ConcreteFactory?

Not every constructor consolidation needs to progress all the way to Abstract Factory.

**Stopping at a simple concrete factory** can make sense if the system has only one stable family, products do not need to change in lockstep, or clients have no need to choose among concrete factories.

**Extracting AbstractFactory** is more appropriate when:

- At least two families must supply **the same set of product types**.
- Clients need to swap an entire family without modifying product-consuming code.
- Concrete factories share a meaningful API and products have suitable product interfaces.
- The system is likely to add new families, or you want to test clients using a fake factory.

The effort of extracting interfaces, extra classes, and wiring steps is a real cost. The main payoff is **isolating family selection and ensuring clients depend only on abstractions**.

## 11. Practice Exercise

A program currently supports two database management systems, **PostgreSQL** and **MySQL**, each with two coordinated product types: `QueryBuilder` and `TypeMapper`. Services currently call each type's constructors directly based on database configuration.

Outline the refactoring without writing full code yet:

1. Identify the two families and two product types; draw the \(2\times2\) matrix.
2. Group creation of `PostgresQueryBuilder`/`PostgresTypeMapper` into `PostgresDialectFactory`, and similarly for MySQL.
3. Extract the `DialectFactory` interface with two methods returning `QueryBuilder` and `TypeMapper`.
4. Move factory selection by database type to the initialization point; services hold only `DialectFactory`.
5. List test cases ensuring query builder and type mapper always use **the same dialect** and existing results remain unchanged.

<details>
<summary>Suggested answer structure</summary>

```java
interface QueryBuilder {
    String selectAll(String table);
}

interface TypeMapper {
    String sqlTypeForString();
}

interface DialectFactory {
    QueryBuilder createQueryBuilder();
    TypeMapper createTypeMapper();
}

final class PostgresDialectFactory implements DialectFactory {
    @Override
    public QueryBuilder createQueryBuilder() {
        return new PostgresQueryBuilder();
    }

    @Override
    public TypeMapper createTypeMapper() {
        return new PostgresTypeMapper();
    }
}
```

`MySqlDialectFactory` works similarly with the two MySQL concrete products. The service receives `DialectFactory` via its constructor. This is an **interface/factory sketch**: concrete products and specific SQL outputs need to be implemented in practice, and using real MySQL/PostgreSQL requires integration tests to verify valid SQL.

</details>

### Refactoring Completion Checklist

- [ ] Clearly identified product types and compatible product families.
- [ ] Each concrete factory owns the creation operations for **one family**.
- [ ] AbstractFactory contains only methods with shared meaning.
- [ ] Every method on AbstractFactory returns the appropriate **product interface**.
- [ ] Clients receive AbstractFactory from outside and do not instantiate concrete products directly.
- [ ] Family selection decisions reside at the composition root or centralized configuration mechanism.
- [ ] No unused legacy instantiation branches or parallel paths are left behind.
- [ ] Tested outputs, errors, state, and same-family rules before/after refactoring.
- [ ] Resource ownership and create-new/reuse/caching policies did not change unintentionally.

**Takeaway:** The sequence **group same-family constructors into ConcreteFactory → extract shared AbstractFactory → switch clients to depend on abstractions** gives each step a clear, testable objective. The end goal is not just reducing `new` statements in clients, but ensuring clients use **an entire compatible product family** through stable contracts while concrete class decisions are centralized in concrete factories.
