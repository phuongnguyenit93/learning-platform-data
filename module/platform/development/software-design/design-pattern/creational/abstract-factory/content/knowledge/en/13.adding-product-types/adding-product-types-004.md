# Analyzing Impact on Source Code, API Contracts, and Factory Implementers

**Abstract Factory** belongs to the **Creational Design Pattern** group: a client asks a factory to create multiple product types belonging to the same family, such as `Button` and `Checkbox` for a light or dark theme. This pattern makes **adding a new product family** relatively convenient, but comes with an important trade-off: when **adding a new product type** to the factory contract, the change typically propagates to **all Concrete Factories**, including implementations written by other teams or partners.

This lesson belongs to the **Adding Product Types** chapter of the **SOFTWARE_DESIGN_DESIGN_PATTERN_CREATIONAL_ABSTRACT_FACTORY** module (learning about Abstract Factory in Design Patterns). The focus is on pinpointing which files and components are affected, distinguishing **source compatibility** from **binary compatibility** in Java, and planning API evolution so each family still produces a consistent product suite.

## 1. Distinguishing the two change directions in Abstract Factory

Suppose an application has two UI families `light` and `dark`, each creating two product types `Button` and `Checkbox`:

| Product family | `Button` | `Checkbox` |
| --- | --- | --- |
| `light` | `LightButton` | `LightCheckbox` |
| `dark` | `DarkButton` | `DarkCheckbox` |

There are two different kinds of changes:

1. **Adding a product family**: adding a `highContrast` theme with `HighContrastButton` and `HighContrastCheckbox`. Typically you create a new `HighContrastUiFactory`, keeping the factory contract and most clients unchanged.
2. **Adding a product type**: every theme now needs `Slider`. The `UiFactory` contract must express the ability to create `Slider`; **both `LightUiFactory` and `DarkUiFactory` must be reviewed and updated**.

The following matrix illustrates the second change:

| Product family | `Button` (existing) | `Checkbox` (existing) | `Slider` (new) |
| --- | --- | --- | --- |
| `light` | `LightButton` | `LightCheckbox` | **`LightSlider`** |
| `dark` | `DarkButton` | `DarkCheckbox` | **`DarkSlider`** |

In a typical Abstract Factory design, `UiFactory` has one creation method per **product type**. Therefore, adding `Slider` is not just creating two new classes: the change also touches API signatures, implementers, and tests.

```mermaid
flowchart TD
    Requirement["New requirement: add Slider"]
    Contract["API: Slider + UiFactory.createSlider"]
    Light["LightUiFactory + LightSlider"]
    Dark["DarkUiFactory + DarkSlider"]
    Clients["Clients needing Slider"]
    Tests["Tests, fakes, mocks, integration"]
    External["Plugin / third-party factories"]

    Requirement --> Contract
    Contract --> Light
    Contract --> Dark
    Contract --> External
    Contract --> Clients
    Light --> Tests
    Dark --> Tests
    External --> Tests
```

The diagram depicts **the blast radius of modifying the API**; it does not mean clients directly import Concrete Factories. Clients should still operate through interfaces.

## 2. Initial contract: why don't clients need to know concrete classes?

Before adding `Slider`, the Java 17 contract might look like this:

`Button.java`:

```java
package com.example.ui.api;

public interface Button {
    String render();
}
```

`Checkbox.java`:

```java
package com.example.ui.api;

public interface Checkbox {
    String render();
}
```

`UiFactory.java` (initial version):

```java
package com.example.ui.api;

public interface UiFactory {
    Button createButton();
    Checkbox createCheckbox();
}
```

Example of a client that only needs to use two products:

```java
// Illustrative body inside a class that received UiFactory via its constructor.
Button button = factory.createButton();
Checkbox checkbox = factory.createCheckbox();
System.out.println(button.render() + " | " + checkbox.render());
```

`factory` can be `LightUiFactory` or `DarkUiFactory`; the client does not need edits when switching themes. However, **this contract does not yet have a way to create `Slider`**, so a client wanting to use the new product type needs an additional API.

## 3. What does adding a new product type change?

### 3.1. Adding the abstract product

Create `Slider.java`:

```java
package com.example.ui.api;

public interface Slider {
    String render();
}
```

In a real UI library, the interface might provide `setValue`, `getValue`, value-change events, or accessibility attributes. The illustration keeps only `render()` to highlight the factory evolution problem.

### 3.2. Extending the Abstract Factory signature

`UiFactory.java` (new version):

```java
package com.example.ui.api;

public interface UiFactory {
    Button createButton();
    Checkbox createCheckbox();

    // Every family must define how to create a compatible Slider.
    Slider createSlider(int initialValue);
}
```

The `createSlider` method is **abstract** (since it has no `default` body). When recompiling from source, every Java `concrete` class declaring `implements UiFactory` must provide this method or inherit a valid implementation from a superclass. Otherwise, the compiler reports an error.

Example of an old class:

```java
// Previously this class was valid; after adding createSlider() it no longer
// compiles from source unless the new method is implemented.
public final class LegacyUiFactory implements UiFactory {
    @Override
    public Button createButton() { /* ... */ return null; }

    @Override
    public Checkbox createCheckbox() { /* ... */ return null; }
}
```

`return null` above is only **abbreviated code to pinpoint the missing method**, not an instruction to return `null` from a factory. A proper factory must return valid products according to the contract. This is an *incomplete API implementation* error, distinct from having a `Slider` class name that clients have not used yet.

### 3.3. Updating every Concrete Factory and concrete product

`LightUiFactory` needs to create `LightSlider`; `DarkUiFactory` needs to create `DarkSlider`. The new classes may need theme tokens, value validation, UI library adapters, and dedicated tests. Simply adding the new method to the interface without creating products for all families is **an incomplete change**.

### 3.4. Reviewing supporting components

The impact does not stop at production implementation files:

| Component | When does it need changes? | Example |
| --- | --- | --- |
| Abstract product API | When exposing a new product type | Add `Slider` |
| Abstract factory API | When every family must be able to create the new type | Add `createSlider(int)` |
| Every Concrete Factory | When the new contract has an abstract method | Add method implementation |
| Concrete products per family | When each family needs different behavior/rendering | `LightSlider`, `DarkSlider` |
| **Existing** clients | **Not necessarily**; if they only use old products they can stay untouched | `LoginScreen` only uses `Button` |
| Clients **needing the new feature** | When they need to create and use the new product | `SettingsScreen` calls `createSlider` |
| Test doubles / fakes | When a fake class directly implements the new interface | `FakeUiFactory.createSlider` |
| Tests or mock frameworks | When tests depend on the behavior of the new method | Stub `factory.createSlider(50)` |
| API docs, integration examples, SDK | When the factory is a contract published to users | Custom factory guide for plugins |
| Composition root, DI | When configuration must select an implementation matching the new contract | Verify registered factory for each theme |

A `mock` created by a framework using a runtime proxy might not cause the same compilation error as a hand-written fake, but **an unstubbed new method might return default values** or prevent the test from accurately modeling behavior. Related tests therefore still need review.

## 4. Complete Java 17 example: before and after adding Slider

This example puts all types into a single file `ProductTypeEvolutionDemo.java` so it can be run immediately. In a real application, `UiFactory`, product interfaces, and each concrete factory live in appropriate packages/files; the main difference remains that **every factory must implement the added method**.

```java
import java.util.Locale;

public final class ProductTypeEvolutionDemo {
    interface Button {
        String render();
    }

    interface Checkbox {
        String render();
    }

    // New product type in the extended version.
    interface Slider {
        String render();
    }

    interface UiFactory {
        Button createButton();
        Checkbox createCheckbox();
        Slider createSlider(int initialValue); // New API
    }

    record LightButton() implements Button {
        @Override
        public String render() { return "LIGHT button"; }
    }

    record LightCheckbox() implements Checkbox {
        @Override
        public String render() { return "LIGHT checkbox"; }
    }

    record LightSlider(int value) implements Slider {
        LightSlider {
            checkValue(value);
        }

        @Override
        public String render() { return "LIGHT slider=" + value; }
    }

    record DarkButton() implements Button {
        @Override
        public String render() { return "DARK button"; }
    }

    record DarkCheckbox() implements Checkbox {
        @Override
        public String render() { return "DARK checkbox"; }
    }

    record DarkSlider(int value) implements Slider {
        DarkSlider {
            checkValue(value);
        }

        @Override
        public String render() { return "DARK slider=" + value; }
    }

    static void checkValue(int value) {
        if (value < 0 || value > 100) {
            throw new IllegalArgumentException("Slider must be from 0 to 100");
        }
    }

    static final class LightUiFactory implements UiFactory {
        @Override
        public Button createButton() { return new LightButton(); }

        @Override
        public Checkbox createCheckbox() { return new LightCheckbox(); }

        @Override
        public Slider createSlider(int initialValue) {
            return new LightSlider(initialValue);
        }
    }

    static final class DarkUiFactory implements UiFactory {
        @Override
        public Button createButton() { return new DarkButton(); }

        @Override
        public Checkbox createCheckbox() { return new DarkCheckbox(); }

        @Override
        public Slider createSlider(int initialValue) {
            return new DarkSlider(initialValue);
        }
    }

    static final class SettingsScreen {
        private final UiFactory factory;

        SettingsScreen(UiFactory factory) {
            this.factory = java.util.Objects.requireNonNull(factory);
        }

        String render() {
            Button save = factory.createButton();
            Checkbox remember = factory.createCheckbox();
            Slider volume = factory.createSlider(35);

            return save.render() + " | " + remember.render()
                    + " | " + volume.render();
        }
    }

    public static void main(String[] args) {
        if (args.length > 1) {
            throw new IllegalArgumentException("Expected zero or one theme argument");
        }

        String theme = args.length == 0
                ? "light"
                : args[0].trim().toLowerCase(Locale.ROOT);

        // Choose the factory at the composition root, not per individual product.
        UiFactory factory = switch (theme) {
            case "light" -> new LightUiFactory();
            case "dark" -> new DarkUiFactory();
            default -> throw new IllegalArgumentException("Unsupported theme: " + theme);
        };

        System.out.println(new SettingsScreen(factory).render());
    }
}
```

Compile/run using JDK 17 or later:

```bash
javac -encoding UTF-8 ProductTypeEvolutionDemo.java
java ProductTypeEvolutionDemo light
java ProductTypeEvolutionDemo dark
```

Corresponding output:

```text
LIGHT button | LIGHT checkbox | LIGHT slider=35
DARK button | DARK checkbox | DARK slider=35
```

In the extended design, `SettingsScreen` uses only `Button`, `Checkbox`, `Slider`, and `UiFactory`. Product-suite consistency is each concrete factory's responsibility. The crucial part is **not adding a separate `if (theme)` condition for `Slider` inside the client**: doing so could produce a slider from a different family than the button and checkbox.

## 5. Source and binary compatibility of a Java contract

When modifying a Java interface used by multiple modules, separate two questions:

- **Source compatibility:** does the source code of old implementers still compile when using the new API?
- **Binary compatibility:** do previously compiled `.class`/JAR files continue linking and running against the new API library?

With the action of **adding a new abstract method** to an interface like `UiFactory`, the typical consequences are:

| Component | Compiling from source with new API | Running old binary with new API |
| --- | --- | --- |
| Clients calling only `createButton()` and `createCheckbox()` | Usually no edits needed | Old calls usually continue working |
| Old concrete factory missing `createSlider()` | **Compile error** if the concrete class does not inherit a valid implementation | Class loading / old calls may still work, but **calling the new method** on the old implementation may throw `AbstractMethodError` |
| Concrete factory that added `createSlider()` | Valid if signature and return type match | Needs packaging and deploying the matching new version |
| New client calling `createSlider()` | Compiles when seeing the new API | Must ensure the factory supplied at runtime actually has the new implementation |

In Java, **adding a method to an interface does not mean every old binary immediately fails to load**. However, this cannot be considered a behaviorally safe change: a call to the new abstract method on an instance created from an old implementation can fail at runtime. Special cases such as inherited or `default` method conflicts also need checking according to actual usage.

### 5.1. Why is a compilation error sometimes a good signal?

When all source code lives in a monorepo and builds together, errors in `LightUiFactory`, `DarkUiFactory`, or `FakeUiFactory` help surface **implementers that have not updated to the contract** right at integration time. If you relied only on a default fallback, the program might build successfully while failures appear only when a user opens the screen containing `Slider`.

### 5.2. Do not "patch" with a `default` that pretends to support it

A common way to dodge compile errors is:

```java
public interface UiFactory {
    Button createButton();
    Checkbox createCheckbox();

    default Slider createSlider(int value) {
        throw new UnsupportedOperationException("Slider is not supported");
    }
}
```

This **can** be an intentional decision if the API explicitly defines `Slider` as an **optional** capability. However, it **does not fulfill** the promise that "every factory can create `Slider`." Implementers who forget to update will not be reminded by the compiler; clients calling the new method will discover the failure only then. Similarly, `return null` or returning an off-theme `GenericSlider` can mask contract mismatches.

A `default` method is valuable when there is **genuinely valid shared behavior** across implementations or a documented transition step is needed. If the new requirement is mandatory for all families, explicit implementation in each factory is usually easier to control.

## 6. How are factory implementers affected?

In a small project, the contract owner and all implementations may belong to the same team. In plugin systems, libraries, or independent services, **the owner defining `UiFactory` may not control each implementer's source code**.

| Stakeholder | What can be affected | Coordination needed |
| --- | --- | --- |
| API library owner team | Public interface version, docs, changelog | Announce changes and versioning policy |
| Theme / provider dev teams | Concrete products and new product creation methods | Add `createSlider`, test same-family products |
| Application team using factory | New clients need `Slider`; old clients are minimally affected | Only enable new features when the corresponding factory supports them |
| Plugin / third-party integrators | Classes implementing factory and separately released JARs | Update SDK, rebuild, test compatibility |
| QA / testing team | Fake factories, fixtures, mocks, contract tests | Expand test suite to cover the new product type |
| Ops / release team | Deployed versions of API, plugins, and application | Avoid running new clients with outdated implementations |

If `UiFactory` is a **public extension point**, adding an abstract method is a change that **breaks source recompilation** for un-updated implementers. For libraries following Semantic Versioning, this kind of change typically needs to be treated as a **breaking API change** and scheduled for a version bump consistent with project policy. You should not declare it safe merely because some old binaries still load.

## 7. Three API evolution strategies

No single option fits every system. The decision depends on whether `Slider` is **mandatory** for all families or only supported by certain variants.

### Strategy A: edit `UiFactory` directly and update in lockstep

Suitable when **all factories are within your control** and can be upgraded in the same release cycle.

1. Add `Slider` and the abstract method `createSlider()`.
2. Update all concrete factories along with fakes used in tests.
3. Run the shared build/tests and verify each family returns the right product type.
4. Release the API, implementations, and clients using the new feature together.

Pros: clear contract, compiler catches missing implementations. Cons: change ripples to all implementers; unsuitable if the system has plugins that cannot update simultaneously.

### Strategy B: publish a versioned extension interface

If you must preserve the old `UiFactory` for already-released plugins, you can create a successor contract:

```java
public interface UiFactory {
    Button createButton();
    Checkbox createCheckbox();
}

public interface UiFactoryV2 extends UiFactory {
    Slider createSlider(int initialValue);
}
```

This is a **snippet illustrating the relationship between two interfaces**; in production Java, each top-level `public interface` typically resides in its own file. Old implementers can still provide `UiFactory`; new implementers supporting the feature implement `UiFactoryV2`. Clients that **strictly** need `Slider` must accept `UiFactoryV2` (or an equivalent capability contract). The composition root must check/select the right implementation; **do not arbitrarily cast** an old `UiFactory` to `UiFactoryV2`.

Pros: avoids forcing all old plugins to implement the new method immediately. Cons: introduces two capability levels, adds wiring work, and requires clear rules on when the old API can be deprecated/retired.

### Strategy C: split factory groups by meaningful independent capabilities

If `Slider` is an independent feature needed by only some products, you can separate out `SliderFactory` or an `AdvancedUiFactory` group. This makes sense **when there is no mandatory requirement for all products to share one family** or when a mechanism exists to maintain unified context.

The risk is a client obtaining `Button` from `LightUiFactory` while getting `Slider` from a different factory configured for the `dark` theme. Therefore, if splitting interfaces, the composition root must still ensure factories are wired for the **same theme/tenant/provider**, or design a context object wrapping related capabilities.

| Criterion | Direct API edit | Versioned / capability API | Independent split factory |
| --- | --- | --- | --- |
| `Slider` mandatory for all families | Best fit when deploying in lockstep | Can be used for transition | Often increases family-mixing risk without constraints |
| Third parties unable to update yet | Easily causes source breakage | Allows retaining old implementers | Can reduce upgrade scope |
| Simplicity for new clients | Single unified interface | Clients need an explicit `V2` contract | May require injecting multiple dependencies |
| Long-term cost | Every new product type touches every factory | Must manage API versions and lifecycles | Must manage cross-factory compatibility |

## 8. Safe change workflow from requirement to release

Suppose the application has two internal themes and a `PartnerUiFactory` plugin developed by a partner. You can roll out in these steps:

1. **Clarify the business contract:** Is `Slider` mandatory across all themes? What are the valid values? How must each family create a slider? If optional, how should clients check capability?
2. **Inventory implementers:** find classes with `implements UiFactory`, factory subclasses, test fakes, runtime proxy/DI registrations, and plugins published outside the repository. Searching inside a single module is insufficient when contracts are shared.
3. **Choose the API evolution path:** edit directly if implementers can update synchronously; use `UiFactoryV2` or a capability interface if older plugins need support during a transition period.
4. **Add right-family concrete products:** `LightSlider`, `DarkSlider`, and variant-specific adapters/renderers; verify constraints such as value range, theme, and accessibility.
5. **Update factories and test doubles:** implement `createSlider` in every factory obligated to support it; avoid `null` and undefined fallbacks.
6. **Verify mapping at the composition root:** the `light` configuration must choose a factory creating `LightButton`, `LightCheckbox`, and `LightSlider`; likewise for `dark`. With legacy plugins, reject or disable the new feature for implementations lacking the capability.
7. **Build and run integration tests:** compile all controllable modules, run contract tests against each concrete factory, and verify product combinations in realistic flows. For third-party plugins, prepare a compatibility test suite runnable upon SDK upgrade.
8. **Release in the proper order:** ensure compatible API, factory, and client versions are deployed; document breaking changes and deprecation plans if any.

You do not need to turn every change into a massive migration; the workflow can be streamlined in small projects. What matters is that **the new contract and all factories required to support it evolve together**.

## 9. Writing contract tests across multiple factories simultaneously

For the requirement "every family has `Slider`," testing `LightSlider` in isolation is insufficient. You should have tests applied to every active factory.

The following example uses **JUnit 5** and the `ProductTypeEvolutionDemo` class from Section 4. Create `ProductTypeEvolutionDemoTest.java` in the same default package as the example (a real project should place tests in an appropriate package):

```java
import java.util.List;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

class ProductTypeEvolutionDemoTest {
    @Test
    void everyFactoryProvidesMatchingSlider() {
        var variants = List.of(
                new Variant(new ProductTypeEvolutionDemo.LightUiFactory(), "LIGHT"),
                new Variant(new ProductTypeEvolutionDemo.DarkUiFactory(), "DARK"));

        for (Variant variant : variants) {
            var factory = variant.factory();
            String prefix = variant.prefix();

            assertTrue(factory.createButton().render().startsWith(prefix));
            assertTrue(factory.createCheckbox().render().startsWith(prefix));
            assertEquals(prefix + " slider=35", factory.createSlider(35).render());
            assertThrows(IllegalArgumentException.class,
                    () -> factory.createSlider(101));
        }
    }

    record Variant(ProductTypeEvolutionDemo.UiFactory factory, String prefix) {}
}
```

This illustrative test requires JUnit Jupiter configured in the project. It checks **both the contract and the same-family relationship** in the string-based model. In a real UI framework, check theme tokens, accessibility, interaction states, and real widget integration instead of relying on string prefixes.

For a public library, you can provide an **implementer contract test suite**: tests that automatically run against each factory registered by a plugin. You also need a deployment check confirming no legacy plugin lacking the capability is wired into clients requiring `Slider`.

## 10. Measuring change scope and identifying maintenance risks

Let `F` be the number of product families and `P` be the number of product types **before** extension. If each family has a distinct concrete product per type and all products are mandatory:

| Requirement | Typical resulting work | Approximate scale |
| --- | --- | --- |
| Add **one new family** | Add `P` concrete products and one new concrete factory; update family-selection config | Depends on `P` |
| Add **one new product type** | Add one product interface, one method to the abstract factory, update `F` concrete factories, and create products per family | Depends on `F` |
| Add `K` new product types | Each factory typically needs `K` new methods and `K` concrete products if unshared | May require up to `F × K` concrete products |

This is a **code-change effort estimate**, not a runtime complexity formula. In practice, class reuse, wrappers, or configuration may alter file counts; the more important cost is the number of implementers to coordinate, environments to test, and feasibility of synchronized updates.

For example, with **5 families** and adding **2 product types**, a separate-class design might require adding **10 concrete products**, updating **5 concrete factories** with **2 methods**, and updating the contract. If 3 of the 5 factories are developed by third parties, the cost of API negotiation, versioning, and compatibility verification can outweigh writing the 10 classes.

A sign to reconsider the design is an interface continually accumulating methods where many factories repeatedly throw `UnsupportedOperationException`. That indicates the set of product types may **not genuinely share a mandatory family**, or the factory boundary is bundling too many responsibilities.

## 11. Common mistakes when adding a product type

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Add `Slider` but update only `LightUiFactory` | `DarkUiFactory` fails compilation on rebuild; old deployments may fail at runtime when the new method is called | Inventory all implementers and run shared build/contract tests |
| Use `default createSlider() -> null` | Clients receive `null`, failing later at usage sites | Define capabilities explicitly; never return `null` to dodge obligations |
| `DarkUiFactory` returns `LightSlider` | Factory violates the same-family invariant despite matching the interface | Test products created within the same factory and review packages |
| Edit a public interface without notifying plugin owners | Partners cannot rebuild or have not supplied new implementations | Changelog, versioning policy, and compatibility test suite |
| Client calls `new Slider` directly by theme | Family-selection rules are duplicated; risks mixing with products from another factory | Let the same-family factory create `Slider` |
| Update only production factories, forget test fakes | Tests fail to compile or mocks return meaningless values | Audit contract fixtures/fakes/stubs |
| Blindly cast `UiFactory` to `UiFactoryV2` | `ClassCastException` when encountering legacy plugins | Select/inject the right contract and verify capability at wiring time |
| Upgrade clients before new implementations exist at runtime | May throw `AbstractMethodError` or unsupported-capability errors | Coordinate versions and verify all deployed factories |
| Bundle a product type available to only one provider into the shared interface | Other providers must supply meaningless placeholders | Consider versioned APIs or capability splitting as needed |

## 12. Self-check exercise and pre-merge checklist

**Scenario:** A reporting library has `ReportFactory` creating `DocumentWriter` and `ChartRenderer` for three formats: `HTML`, `PDF`, and `DOCX`. The product team wants to add `TableRenderer` so every report renders tables in the selected format. One of the three concrete factories is a partner-implemented plugin.

Determine before editing code:

1. **Which contract changes?** `TableRenderer` and `ReportFactory.createTableRenderer(...)` must be added if the new product is mandatory across all formats.
2. **Who must implement it?** All three concrete factories, including the partner plugin, along with related fakes/tests.
3. **Must old clients change?** Not necessarily if they only use `DocumentWriter` and `ChartRenderer`; clients wanting to create tables must call the new method.
4. **What if the partner plugin cannot upgrade in time?** Do not enable the mandatory `TableRenderer` feature with the legacy plugin; consider a `ReportFactoryV2` contract or a coordinated release plan.
5. **What invariant must be tested?** `HTML` creates HTML writer, chart, and table; likewise for PDF and DOCX; no case creates a table from another format.

Before finishing the change, verify:

- [ ] Clearly distinguished **adding a product type** from **adding a product family**.
- [ ] Determined whether `Slider`/the new type is mandatory or optional for each family.
- [ ] Product interface and factory signature accurately describe behavior, parameters, and input errors.
- [ ] Updated all concrete factories required to support the new API.
- [ ] Each concrete factory creates a new product compatible with same-family products.
- [ ] Checked fakes/mocks/test fixtures, documentation, and SDK examples.
- [ ] Assessed source compatibility, binary compatibility, and runtime risks with older JARs.
- [ ] If external implementers exist, prepared a versioning, communication, and integration testing plan.
- [ ] Clients needing the new product type receive a factory with the appropriate capability.
- [ ] Composition root does not mix factories from different families to assemble a product suite.
- [ ] Contract tests run for every family and the new method is verified across all deployment environments.

**Takeaway:** Abstract Factory favors **adding product families** without altering client contracts. When **adding a product type**, the factory contract usually must expand, creating work for every implementer. The change can break **builds from source**, cause **runtime** errors with older implementations, or mix cross-family products if updated out of sync. Analyzing the impact across all implementers, choosing an appropriate API evolution strategy, and testing family-wide compatibility is how you manage this trade-off in a controlled way.
