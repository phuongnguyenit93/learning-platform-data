# Identifying Creation Paths That Can Introduce Products from Different Families into a Client

## 1. Why inspect *creation paths*?

In the **Abstract Factory** design pattern, a *product family* is a set of products designed to be used together. For example, a UI system provides two product roles, `Button` and `Checkbox`, with two families:

| Role | Classic Family | Modern Family |
| --- | --- | --- |
| `Button` | `ClassicButton` | `ModernButton` |
| `Checkbox` | `ClassicCheckbox` | `ModernCheckbox` |

A screen using `ClassicButton` together with `ClassicCheckbox` is variant-consistent. If it receives `ClassicButton` and `ModernCheckbox`, the screen has **mixed products from different families**, even though both objects still conform to their own interfaces.

Abstract Factory helps organize creation by family:

```java
interface UIFactory {
    Button createButton();
    Checkbox createCheckbox();
}
```

However, **the mere existence of `UIFactory` does not guarantee that every product entering the client belongs to the same family**. The client might still receive a `Button` via a constructor, fetch a `Checkbox` from a cache, call `new` directly, or receive a product from another factory. To uncover risks, you must trace **every path by which an object can be created, retrieved, and passed into the client**.

> **Inspection principle:** For a group of products that must be compatible, determine who selects the family, who creates each product, where the products travel, and whether they all originate from a single family-selection decision.

## 2. What does a “creation path” include?

Within the scope of this lesson, a **creation path** is the sequence of operations leading to the client receiving and using a product. That sequence can include:

1. **Family selection:** reading configuration, choosing a platform, choosing a tenant, or choosing a theme.
2. **Creation-mechanism selection:** picking a `ConcreteFactory`, constructor, builder, dependency injection, or registry.
3. **Creating or restoring the product:** `new`, factory method, retrieving from a pool/cache, cloning, or deserializing data.
4. **Delivering the product to the client:** constructor injection, setter, method parameter, event/callback, or reading from a shared holder.

An object that already existed before the client received it still has a **product-family origin** that needs to be checked; examining only `new` call sites will miss caches and restored objects.

The following diagram shows the actively controlled path and the paths that can bypass the single factory:

```mermaid
flowchart TD
    A["Configuration / composition root"] --> B["Select one ConcreteFactory"]
    B --> C["createButton()"]
    B --> D["createCheckbox()"]
    C --> E["Same-family Button"]
    D --> F["Same-family Checkbox"]
    E --> G["Client: SettingsScreen"]
    F --> G
    H["Direct new ConcreteProduct"] -. "bypass path" .-> G
    I["Registry / DI with different scope"] -. "bypass path" .-> G
    J["Cache / deserialize / plugin"] -. "bypass path" .-> G
```

The solid path has a **shared factory-selection decision**; the dashed paths must be inspected because they can introduce a product from another family into the client. They are not inherently wrong: risk arises when products come from inconsistent family decisions.

## 3. Map of sources that cause product-family mixing

| Source / Path | Example | Why Is It Risky? | Signs to Look For |
| --- | --- | --- | --- |
| **Direct instantiation inside client** | `new ModernCheckbox()` while the client uses `ClassicFactory` | Bypasses the agreed-upon family selection | Concrete product constructors appearing in business/UI classes |
| **Receiving two products from two factories** | `factoryA.createButton()`, `factoryB.createCheckbox()` | Two factories may represent two families | A client object receiving multiple `UIFactory` instances or two different product sources |
| **Re-querying the factory selector per creation** | `registry.current().createButton()` then `registry.current().createCheckbox()` | Selection may change between calls | Repeated config/registry lookups during a single component assembly |
| **Mismatched dependency injection scopes** | Stale singleton `Button`, fresh request-scoped `Checkbox` | Different lifetimes and configuration values | Mixed singleton/request/session scopes, bindings changing at runtime |
| **Service locator or utility functions** | `UiServices.getCheckbox()` | Hides factory selection inside a helper class | Global services, static helpers, fallbacks not using the client's factory |
| **Cache, pool, prototype, clone** | Fetching `ClassicButton` from cache after switching to Modern | Reuses a product created under an old configuration | Cache keys missing `family`, pools shared across variants |
| **Deserialization / state restoration** | Reading an object saved under the Classic schema | Stored data may carry a different variant | Deserializers instantiating concrete classes or restoring class names |
| **Plugins, adapters, or external dependencies** | Plugin returning `ModernCheckbox` | External source has its own family-selection policy | APIs returning concrete products or plugin-chosen factories |
| **Runtime configuration updates** | Changing theme between two creation calls | Client holds old and new products simultaneously | Live reload, hot swap, callbacks, or asynchronous threads |
| **Error fallback paths** | Modern fails and falls back to `ClassicButton` | Fallback changes the family for only one role | `catch`/retry/fallback creating a different variant from the remaining products |

This list consists of **checkpoints**, not a conclusion that DI, caches, plugins, or fallbacks are always dangerous. You must verify in practice which family's product a given path can end up producing.

## 4. Java example: mixing families while staying type-correct

The following program models two product families. `Screen(UIFactory)` creates both products through **one selected factory**. The `Screen(Button, Checkbox)` constructor is kept in the example to illustrate when two objects arrive from two different paths. A `family()` check catches mismatched pairs.

```java
// Save as CompatibilityPathDemo.java
public class CompatibilityPathDemo {
    enum Family { CLASSIC, MODERN }

    interface Button {
        Family family();
        String render();
    }

    interface Checkbox {
        Family family();
        String render();
    }

    interface UIFactory {
        Button createButton();
        Checkbox createCheckbox();
    }

    static final class ClassicButton implements Button {
        public Family family() { return Family.CLASSIC; }
        public String render() { return "Classic button"; }
    }

    static final class ClassicCheckbox implements Checkbox {
        public Family family() { return Family.CLASSIC; }
        public String render() { return "Classic checkbox"; }
    }

    static final class ModernButton implements Button {
        public Family family() { return Family.MODERN; }
        public String render() { return "Modern button"; }
    }

    static final class ModernCheckbox implements Checkbox {
        public Family family() { return Family.MODERN; }
        public String render() { return "Modern checkbox"; }
    }

    static final class ClassicFactory implements UIFactory {
        public Button createButton() { return new ClassicButton(); }
        public Checkbox createCheckbox() { return new ClassicCheckbox(); }
    }

    static final class ModernFactory implements UIFactory {
        public Button createButton() { return new ModernButton(); }
        public Checkbox createCheckbox() { return new ModernCheckbox(); }
    }

    static final class Screen {
        private final Button button;
        private final Checkbox checkbox;

        // Standard path: the same factory creates both products.
        Screen(UIFactory factory) {
            this(factory.createButton(), factory.createCheckbox());
        }

        // Flexible path: allows the caller to pass two separate products.
        // Therefore, compatibility boundaries must be checked here.
        Screen(Button button, Checkbox checkbox) {
            if (button == null || checkbox == null) {
                throw new IllegalArgumentException("Missing product");
            }
            if (button.family() != checkbox.family()) {
                throw new IllegalArgumentException(
                        "Mixed families: " + button.family()
                        + " and " + checkbox.family());
            }
            this.button = button;
            this.checkbox = checkbox;
        }

        String render() {
            return button.render() + " + " + checkbox.render();
        }
    }

    public static void main(String[] args) {
        UIFactory selected = new ClassicFactory();
        System.out.println(new Screen(selected).render());

        // Two separate creation paths; the interfaces are still type-correct:
        Button fromAnotherFactory = new ModernFactory().createButton();
        Checkbox fromSelectedFactory = selected.createCheckbox();

        try {
            new Screen(fromAnotherFactory, fromSelectedFactory);
        } catch (IllegalArgumentException ex) {
            System.out.println("Rejected: " + ex.getMessage());
        }

        System.out.println(new Screen(new ModernFactory()).render());
    }
}
```

Run:

```bash
javac CompatibilityPathDemo.java
java CompatibilityPathDemo
```

Expected output:

```text
Classic button + Classic checkbox
Rejected: Mixed families: MODERN and CLASSIC
Modern button + Modern checkbox
```

**Takeaway:** `Button` and `Checkbox` are two valid interfaces, so the Java compiler reports no error when combining `ModernButton` with `ClassicCheckbox`. That is a **product-family compatibility error**, not a return-type error. The example uses `family()` as a runtime check to make the error explicit; this is a defensive choice, **not a required part of Abstract Factory**.

In applications where creation paths can be fully controlled, a stricter approach is to expose only the constructor taking `UIFactory` and restrict the path that accepts two products directly. However, if the client also receives products from external data, plugins, or caches, checks are needed right at the corresponding boundary.

## 5. Identifying bugs by factory-selection timing

### 5.1. Selecting the factory once for a product group

A sound creation flow typically looks like this:

```java
UIFactory selected = resolveFactory(configuration);
Button button = selected.createButton();
Checkbox checkbox = selected.createCheckbox();
```

`selected` is a **snapshot of the family selection** at the time the product group is constructed. Using the same factory object unifies the origin, **provided the concrete factory actually creates the right family and does not switch variants between calls**.

### 5.2. Re-calling a factory provider can change the result

Consider a provider that can change with configuration:

```java
Button button = provider.currentFactory().createButton();
// User changes the theme, or configuration is updated on another thread.
Checkbox checkbox = provider.currentFactory().createCheckbox();
```

`provider.currentFactory()` may return `ClassicFactory` the first time and `ModernFactory` the next. When that happens, the products are no longer from the same family.

Reduce the risk by capturing a chosen factory for **the entire build cycle**:

```java
UIFactory factoryForThisScreen = provider.currentFactory();
Button button = factoryForThisScreen.createButton();
Checkbox checkbox = factoryForThisScreen.createCheckbox();
```

If the factory itself is an object whose family can change at runtime, the approach above is still not enough. You can use a per-family immutable factory or create a **locked configuration/version** object before constructing products. For long-lived UIs, a theme change typically requires rebuilding the product group or applying a unified transition mechanism rather than swapping a single button.

### 5.3. Creating via a factory, then modifying part of it from another path

Even when a screen is initially created consistently, an update path can break compatibility:

```java
// Initially has ClassicButton and ClassicCheckbox.
screen.setCheckbox(new ModernCheckbox()); // Attaches a product from another family.
```

Setters, callbacks, event handlers, and product-update flows are all **paths that bring objects into the client**. If the client supports replacing individual components, restrict the allowed sources or verify the family of the new object before assigning it.

## 6. Inspecting indirect creation paths

### Dependency injection

Check whether a `Screen` receives `Button` and `Checkbox` from two independent bindings. If so, both bindings need to obtain products from **a single family configuration**; their scopes must also align. For instance, a singleton `Button` created while the app was on Classic and a per-request `Checkbox` created after switching to Modern can become mixed. There is no automatic guarantee that sharing a DI container means sharing a family.

A clearer option is to inject `UIFactory` or a `ProductBundle` object that has already been consistently created and verified. Choose the scope according to the product group's lifecycle: application, window, user session, or request.

### Cache and object pool

A `cache.get("button")` call carries no variant information. After a theme switch, it may return a stale product. If a cache stores products from different families, the cache key typically needs to distinguish by `family` and any configuration values affecting compatibility, such as `(family, themeVersion, role)`.

Adding keys alone is still insufficient if the object holds state tied to old resources; upon configuration changes, you may need to invalidate or refresh the cache. For pools, rules are needed so products from another group are never handed out by mistake.

### Deserializer, plugin, and adapter

Deserialization can directly reconstruct `ClassicButton` without going through the current factory. Plugins can also choose concrete products on their own. At the point where data is received, verify family/compatibility information, or **map the data into an intermediate model and then create new products through the selected factory**.

Do not treat a class-name string stored in external data as proof that an object is compatible. Beyond the product family, you may also need to check the API version, protocol, or resources the product uses.

### Fallback and retry

If `ModernFactory.createButton()` fails and silently falls back to creating `ClassicButton` while `createCheckbox()` still creates `ModernCheckbox`, consistency is broken. When falling back to another family is necessary, you should normally **re-select the entire factory and rebuild the whole group**, or explicitly specify that certain variants are allowed to be mixed and verify that fact.

## 7. How to audit the codebase

You do not necessarily have to start from every constructor in the project. Pick **one client that requires multiple compatible products** and trace each of its fields backward:

1. **List the products held:** e.g., `Button`, `Checkbox`, `Menu`; distinguish products that must share a family from independent products.
2. **List every entry point for objects:** constructors, factory methods, setters, callbacks, DI bindings, registries, caches, deserialization, and runtime update paths.
3. **Trace back to the creation source:** which concrete factory name, concrete product constructor, provider, or adapter supplied the object?
4. **Determine family-selection timing and scope:** do the sources share a locked-in choice? Can it change between two creation calls or while the client holds the objects?
5. **Check error and fallback paths:** could exceptions, default values, retries, or cache misses/hits switch families?
6. **Verify at boundaries:** remove unguarded bypass paths or add appropriate checks; test both same-family and mixed-family cases.

Terms often useful when searching the codebase: `new ConcreteProduct`, `createButton`, `createCheckbox`, `getBean`, `getInstance`, `currentFactory`, `getFromCache`, `deserialize`, `clone`, `fallback`, `setButton`, and `setCheckbox`. These are **search hints**—no single syntax covers every system.

### Example provenance audit table for a screen

| Product Received by Client | Current Path | Where Is Family Selected? | Is Same Family Guaranteed? |
| --- | --- | --- | --- |
| `Button` | `factory.createButton()` | Factory selected when opening the screen | Yes, if the factory honors its contract |
| `Checkbox` | `registry.currentFactory().createCheckbox()` | Registry is queried on every call | **Uncertain**: may differ from `Button`'s selection |
| `Menu` | `menuCache.get(...)` | When the cache was populated | **Uncertain**: must check cache keys and lifecycle |

This table yields concrete action items: **move `Checkbox` onto the same locked-in factory, and ensure `Menu`'s cache is partitioned by family or recreated on configuration changes**.

## 8. Verification: what can and cannot be guaranteed?

| Mechanism | What Does It Help Control? | Limitations |
| --- | --- | --- |
| `AbstractProduct` + `AbstractFactory` return types | Correct product **role** (`Button` vs. `Checkbox`) | Does not prove on its own that two products belong to the same family |
| One immutable `ConcreteFactory` used for the whole group | Centralizes the family decision in one place | Still requires implementing the creation methods correctly |
| Restricting constructors/setters and update paths | Reduces opportunities for out-of-factory products to enter the client | Cannot control every plugin/external data source unless verified |
| Family ID or boundary checks | Detects certain family-mixing cases at runtime | Metadata can be wrong; same ID is insufficient to guarantee behavioral compatibility |
| Contract tests and integration tests | Verifies product mappings, combined behavior, and fallback paths | Test scope is finite; must cover realistic execution paths |

Recommended tests should include:

- For each `ConcreteFactory`, create **all** product roles and confirm they belong to the expected family.
- Create the client from **one factory** and verify that the products can work together.
- Intentionally supply `Button` and `Checkbox` from different families via direct-injection paths and verify that the application rejects or handles them according to policy.
- Change configuration while the client is alive; verify that old and new components are not mixed.
- Simulate cache hits, data restoration, or fallbacks; verify these paths do not cross compatibility boundaries.

**Do not equate “same family” with “always compatible.”** Two products created by the same factory can still fail at the data, API-version, or resource level. Abstract Factory provides a **structure to manage consistency**, while practical guarantees must be backed by product contracts, factory implementations, and behavioral verification.

## Takeaways

When identifying family-mixing risks in Abstract Factory, do not look only at which classes `ConcreteFactory` instantiates. **Trace all paths by which a product can enter the client**, including direct creation, DI, registries, caches, data restoration, and runtime updates. Lock in **one family-selection decision** for the group of products that must be used together, keep the boundaries for delivering products into the client explicit, and audit bypass paths. This is the foundation for ensuring `AbstractFactory` truly delivers compatible products to the client.
