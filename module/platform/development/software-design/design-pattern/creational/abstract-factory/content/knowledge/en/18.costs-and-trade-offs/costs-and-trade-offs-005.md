# Considering Product Interface Stability Before Publishing an API

In **Abstract Factory**, clients depend on **abstract products** (product interfaces such as `Button` and `Checkbox`) and the **abstract factory** (the interface that creates those products). This design makes it possible to swap each **product family** with minimal changes to business code. However, once interfaces are exposed outside a module or published to other development teams, they become **a contract relied upon by multiple parties**. A seemingly small change can force all concrete products, concrete factories, and affected clients to update.

This lesson in the **Costs and Trade-offs** chapter focuses on decisions to make **before publishing an API**: which parts of a product interface to stabilize, how to forecast change costs, and how to add functionality without breaking active product families.

## 1. Distinguishing an internal API from a public contract

The fact that a Java interface exists in source code does not make it a **public API** in the sense of an externally supported contract. You must identify **who is allowed to use or implement it**.

| Usage scope | Who depends on the contract? | Consequence when changed |
| --- | --- | --- |
| **Internal to one module** | The owning team controls both clients and implementations | Can refactor synchronously and deploy in a single release |
| **Shared API across multiple modules/teams** | Clients may release on different cadences | Must care about source, binary, and behavioral compatibility |
| **SPI or plugin API** | Third parties write their own concrete products/factories | Interface changes can force numerous providers to update |
| **Public library** | Users outside the development team's control | Needs versioning policies, upgrade guides, and deprecation cycles |

An **API** (*Application Programming Interface*) is usually the contract called by the **consumer**. An **SPI** (*Service Provider Interface*) is the contract that **implementation providers** must implement. In Abstract Factory, an interface can play both roles simultaneously: clients call `createButton()`, while plugin authors write `WindowsFactory implements GUIFactory`.

Therefore, before marking an abstract product or factory `public`, answer:

1. Are external clients allowed to **call** this interface?
2. Are external plugins allowed to **implement** (`implements`) this interface?
3. Can all implementations be updated simultaneously when releasing a new version?
4. What guarantees are published: return types, non-nullability, lifecycle, state, errors, and family compatibility?

Declaring an interface with the `public` keyword **does not by itself determine the full support policy**; yet once published and depended upon, arbitrary changes become expensive.

## 2. Two change axes of Abstract Factory

Consider a UI suite with two product types:

| Family / Product type | Button | Checkbox |
| --- | --- | --- |
| Light | LightButton | LightCheckbox |
| Dark | DarkButton | DarkCheckbox |

The initial public contract can be very small:

~~~java
public interface Button {
    String render();
}

public interface Checkbox {
    String render();
}

public interface GUIFactory {
    Button createButton();
    Checkbox createCheckbox();
}
~~~

These are **three separate Java files** when written as `public` top-level types in a real project. The two product types `Button` and `Checkbox` act as **columns**, while the two families `Light` and `Dark` act as **rows**.

### Adding a new family

If you only add the `HighContrast` family and still need the exact same `Button` and `Checkbox`, you typically write:

- `HighContrastButton implements Button`.
- `HighContrastCheckbox implements Checkbox`.
- `HighContrastFactory implements GUIFactory`.

Public interfaces can **remain unchanged**. This is the extension direction that Abstract Factory handles relatively smoothly, provided the new family satisfies the same contracts and all compatibility rules.

### Adding a new type or new behavior

If you want **all Buttons** to have a new `setIcon(...)` method, or want **every GUIFactory** to create a new `Tooltip` type, the problem is completely different:

- Adding an abstract method to `Button` affects **every class implementing Button**.
- Adding `Tooltip createTooltip()` to `GUIFactory` affects **every concrete factory**.
- Clients may have to decide how to handle the new capability for families that do not yet support it.

Suppose there are `F` families and each family has one implementation class for `Button`. When adding a **mandatory method** to `Button`, at least `F` implementation classes are likely to require changes. If the number of concrete implementations exceeds the number of families or many external plugins implement the product, the blast radius is even wider.

This is why **product interface stability** determines most of the extension and maintenance cost of Abstract Factory.

## 3. What actually belongs in a product interface contract?

A contract is not just a list of method signatures. Before publishing, **behavioral semantics** must also be defined.

| Contract component | Questions to clarify |
| --- | --- |
| **Names, parameters, return types** | Can all families fulfill this contract over the long term? |
| **Preconditions** | May clients pass `null`, empty strings, or out-of-range values? |
| **Postconditions** | Does `render()` guarantee a non-null string or can it fail? |
| **State and lifecycle** | Can the object be reused; when must resources be released? |
| **Thread safety** | Can it be called from multiple threads or only from the UI thread? |
| **Errors** | How are unsupported operations, bad configs, and runtime errors reported? |
| **Compatibility** | Which products must share the same family or protocol version? |
| **Extensibility** | Which features can be added as independent capabilities? |

For example, `Button.render()` returns a `String`. Changing the **meaning** of the returned string from "displayable description" to "JSON configuration string" can break clients **even though the Java signature is unchanged**. Similarly, an implementation suddenly throwing an exception in a previously valid case is a semantic change.

When designing an abstract product, include in the interface **the minimal behavior that all families can meaningfully provide**, rather than copying the full API of one concrete platform.

## 4. Three compatibility layers to evaluate

Do not merely ask "does the program compile?". A change to a public interface can strike at three different layers:

1. **Source compatibility:** does old client and implementation source code recompile against the new API without modification?
2. **Binary compatibility:** do `.class` files compiled against the old API continue linking and running with the new library?
3. **Behavioral compatibility:** do valid client assumptions about results, state, errors, and method meaning still hold?

A change may **pass one layer yet fail at another**. In particular, Java does not guarantee that "a change causes no binary linking error" means "every call runs safely."

### 4.1. Some common changes

| Change to public API | Notable impact |
| --- | --- |
| **Add abstract method to Button** | Old implementing classes must add the method when recompiling. Precompiled classes may still link, yet calling the new method on an unupdated class can throw `AbstractMethodError`. |
| **Add abstract method to GUIFactory** | All concrete factories implementing the contract must update on recompilation; older factories risk failing when clients call the new method. |
| **Add `default` method to interface** | Implementations do not necessarily have to rewrite the method, yet conflicts with other default methods/interfaces can arise; default behavior must be genuinely valid for all families. |
| **Rename/remove method, change parameter/return types** | Can break source compilation or cause old binary clients to hit linkage errors like `NoSuchMethodError`; severity depends on the change kind and how Java compiles it. |
| **Add overload** | Usually additive, yet can make calls with `null`, lambdas, or convertible types ambiguous upon recompilation. |
| **Add checked exception to contract** | Recompiled client source may have to catch or declare the exception; checked exceptions do not by themselves alter the JVM method descriptor. |
| **Change semantics, nullability, or thread-safety** | Can break clients at runtime even though the method signature looks identical to before. |

The table above describes **real risks**, not a rule that "every change of kind X always breaks every binary." For a widely published Java API, compatibility must be verified against the **specific signature and version context**, rather than inferred solely from the name of the edit operation.

### 4.2. Why is adding an abstract method high-risk?

Suppose library v1 publishes:

~~~java
public interface Button {
    String render();
}
~~~

An external plugin may have compiled the class:

~~~java
public final class LegacyButton implements Button {
    @Override
    public String render() {
        return "Legacy button";
    }
}
~~~

If library v2 changes the interface to:

~~~java
public interface Button {
    String render();
    String iconName(); // New abstract method.
}
~~~

When recompiling `LegacyButton` against v2, the class lacks `iconName()` and fails to satisfy the contract. In already-compiled legacy deployments, the JVM may only report `AbstractMethodError` **when the new method is actually invoked** on that object. This is very troublesome for independently updated plugins because the failure might not appear at startup.

If icons only serve one subset of Buttons, forcing **every** Button to expose `iconName()` is a sign of an overly broad interface. Before publishing the API, anticipate which capabilities are truly **mandatory for all families**.

## 5. Three questions before putting a method into a product interface

When someone proposes adding `iconName()`, `setNativeHandle()`, or `enableAnimation()`, ask three questions:

**Question 1 — Is it a core requirement of every family?** If one family uses a console, another uses desktop, and another uses devices without icons, icon behavior may have no shared meaning.

**Question 2 — Can consistent semantics be defined?** `render()` can be fairly general, whereas `getWindowsHandle()` is not. Returning `null` or throwing `UnsupportedOperationException` in most families does not produce a good abstraction.

**Question 3 — Can the behavior's versioning and lifecycle be anticipated?** A public API often outlives any single implementation. If a behavior is likely to evolve continuously, it can be placed in a separate **capability interface** rather than forcing every product to know about it.

The balance point is: an interface **small enough to stay stable**, yet **meaningful enough for clients to rely on**. Fewer methods are not automatically better; an interface missing genuinely invariant behaviors forces clients to cast or know too many details.

## 6. Extending via capability interfaces without editing the old contract

Suppose v1 only requires basic Button and Checkbox. After release, the application adds icon buttons for certain themes. A **new interface** can be published:

~~~java
interface IconButton extends Button {
    String iconName();
}
~~~

With this approach:

- `Button` **does not change**; older implementations still satisfy the initial contract.
- Implementations wishing to support icons can implement `IconButton`.
- Features needing icons depend on `IconButton`, while basic screens continue depending only on `Button`.

Similarly, there is no need to add `createIconButton()` to `GUIFactory` if only some families possess that capability. You can declare an **extended factory**:

~~~java
interface IconGUIFactory extends GUIFactory {
    IconButton createIconButton(String iconName);
}
~~~

**IconGUIFactory** is an additive contract. Legacy concrete factories implementing only `GUIFactory` remain valid; families offering icons additionally implement the extended contract.

### 6.1. Class diagram

~~~mermaid
classDiagram
    direction TB
    class Button {
        <<interface>>
        +render() String
    }
    class Checkbox {
        <<interface>>
        +render() String
    }
    class GUIFactory {
        <<interface>>
        +createButton() Button
        +createCheckbox() Checkbox
    }
    class IconButton {
        <<interface>>
        +iconName() String
    }
    class IconGUIFactory {
        <<interface>>
        +createIconButton(iconName) IconButton
    }
    class LightFactory
    class DarkFactory
    class SettingsPanel
    Button <|-- IconButton
    GUIFactory <|-- IconGUIFactory
    GUIFactory <|.. LightFactory
    IconGUIFactory <|.. DarkFactory
    SettingsPanel ..> GUIFactory : receives
    GUIFactory ..> Button : creates
    GUIFactory ..> Checkbox : creates
    IconGUIFactory ..> IconButton : creates
~~~

In the Mermaid diagram, hollow-triangle arrows from child interface to parent interface represent **contract inheritance**; dashed arrows from concrete factories to interfaces represent **realization**. The code below implements this structure.

### 6.2. Complete Java example

Standalone runnable example in **Main.java**, using Java 8 or newer. The **Light** family supports only the basic API; the **Dark** family supports the basic API plus the capability to create IconButton. SettingsPanel code **does not change** even though the factory passed in differs.

~~~java
import java.util.Objects;

public class Main {
    // Product contract v1: kept stable across all families.
    interface Button {
        String render();
    }

    interface Checkbox {
        String render();
    }

    interface GUIFactory {
        Button createButton();
        Checkbox createCheckbox();
    }

    // Extended contract dedicated to the icon capability.
    interface IconButton extends Button {
        String iconName();
    }

    interface IconGUIFactory extends GUIFactory {
        IconButton createIconButton(String iconName);
    }

    // Light family: implements v1 products.
    static final class LightButton implements Button {
        @Override
        public String render() {
            return "[Light] Button";
        }
    }

    static final class LightCheckbox implements Checkbox {
        @Override
        public String render() {
            return "[Light] Checkbox";
        }
    }

    static final class LightFactory implements GUIFactory {
        @Override
        public Button createButton() {
            return new LightButton();
        }

        @Override
        public Checkbox createCheckbox() {
            return new LightCheckbox();
        }
    }

    // Dark family: implements v1 products and icon capability.
    static final class DarkButton implements Button {
        @Override
        public String render() {
            return "[Dark] Button";
        }
    }

    static final class DarkCheckbox implements Checkbox {
        @Override
        public String render() {
            return "[Dark] Checkbox";
        }
    }

    static final class DarkIconButton implements IconButton {
        private final String icon;

        DarkIconButton(String icon) {
            this.icon = Objects.requireNonNull(icon, "icon");
        }

        @Override
        public String iconName() {
            return icon;
        }

        @Override
        public String render() {
            return "[Dark] IconButton (" + icon + ")";
        }
    }

    static final class DarkFactory implements IconGUIFactory {
        @Override
        public Button createButton() {
            return new DarkButton();
        }

        @Override
        public Checkbox createCheckbox() {
            return new DarkCheckbox();
        }

        @Override
        public IconButton createIconButton(String iconName) {
            return new DarkIconButton(iconName);
        }
    }

    // Legacy client: needs only the basic contract.
    static final class SettingsPanel {
        private final Button button;
        private final Checkbox checkbox;

        SettingsPanel(GUIFactory factory) {
            Objects.requireNonNull(factory, "factory");
            button = Objects.requireNonNull(
                    factory.createButton(), "button");
            checkbox = Objects.requireNonNull(
                    factory.createCheckbox(), "checkbox");
        }

        String render() {
            return button.render() + System.lineSeparator()
                    + checkbox.render();
        }
    }

    public static void main(String[] args) {
        if (args.length > 2) {
            throw new IllegalArgumentException(
                    "Usage: java Main [light|dark] [icon]");
        }

        String theme = args.length == 0 ? "light" : args[0];
        GUIFactory factory;
        if ("light".equalsIgnoreCase(theme)) {
            factory = new LightFactory();
        } else if ("dark".equalsIgnoreCase(theme)) {
            factory = new DarkFactory();
        } else {
            throw new IllegalArgumentException(
                    "Invalid theme: " + theme);
        }

        boolean needIcon = args.length == 2;
        if (needIcon && !"icon".equalsIgnoreCase(args[1])) {
            throw new IllegalArgumentException(
                    "Invalid option: " + args[1]);
        }

        // Use the original public contract.
        System.out.println(new SettingsPanel(factory).render());

        if (needIcon) {
            // Check a requested extended capability.
            if (!(factory instanceof IconGUIFactory)) {
                throw new UnsupportedOperationException(
                        "Family " + theme + " does not support IconButton");
            }

            IconGUIFactory iconFactory = (IconGUIFactory) factory;
            IconButton iconButton = iconFactory.createIconButton("save");
            System.out.println(iconButton.render()
                    + ", icon=" + iconButton.iconName());
        }
    }
}
~~~

Compile and run:

~~~text
javac -encoding UTF-8 Main.java

java Main light
[Light] Button
[Light] Checkbox

java Main dark
[Dark] Button
[Dark] Checkbox

java Main dark icon
[Dark] Button
[Dark] Checkbox
[Dark] IconButton (save), icon=save
~~~

Running `java Main light icon` prints the two basic components and then throws `UnsupportedOperationException` with a message stating that the Light family does not support IconButton. This is a **policy for rejecting unsupported requests**, not evidence that the old API is broken.

### 6.3. Reading the result from an API compatibility perspective

1. **Old clients stay unchanged.** SettingsPanel knows only Button, Checkbox, and GUIFactory.
2. **Old factories need no edits.** LightFactory is not forced to implement `createIconButton()`.
3. **New features have their own contract.** Places that strictly require icons can demand `IconGUIFactory` directly in their constructor, rather than scattering `instanceof` checks across multiple clients.
4. **Configuration selection must handle capabilities.** If users are allowed to pick Light and then request icons, the composition root must fail early or have a valid fallback policy.

The branching inside `main()` is purely illustrative. In large applications, **capability checking** should be placed at the selection/configuration step and the exact factory type passed to each client, avoiding scattered `instanceof` checks throughout business code.

## 7. Using `default` methods: when is it appropriate?

Java 8 allows adding **`default` methods** to interfaces. For a behavior with a **valid default value for all implementations**, this can be a way to extend a contract without forcing every old class to be rewritten.

~~~java
interface Button {
    String render();

    // Only appropriate if the default description is semantically valid for every Button.
    default String description() {
        return render();
    }
}
~~~

However, `default` methods are not a "compatibility rescue button" for every situation:

- If the new method defaults to **doing nothing**, yet clients expect mandatory behavior, the API can **hide the fact that a family lacks support**.
- Two different interfaces can provide the same default method, causing an **inheritance conflict** that forces implementing classes to resolve it on recompilation or causes compatibility issues when mixing library versions.
- A new default method can alter method resolution or interact with classes that already have a method with the same name.
- The default behavior may not suit concrete products written years earlier.

The following example looks convenient, yet is dangerous if icons are a genuine requirement:

~~~java
// Semantic anti-pattern; do not place alongside the main example's Button interface.
interface ButtonWithQuestionableDefault {
    String render();

    default String renderWithIcon(String iconName) {
        return render(); // Silently ignores the requested icon.
    }
}
~~~

The takeaway when considering `default` methods is: **is there a sound default value?** If not, consider a **capability interface**, an extended factory, or a new API version.

## 8. When change is unavoidable: planning versioning and migration

Not every requirement can be added via a side interface. If every Button must from now on have an **accessibility name** under a new contract, the development team must plan so implementations genuinely fulfill the rule. A meaningless default value should not be treated as equivalent to a full implementation.

An upgrade process may include:

1. **Define the new contract:** clarify semantics, pre/postconditions, nullability, and compatibility tests.
2. **Survey contract consumers:** list teams/plugins implementing `Button` (`implements Button`) and clients calling it.
3. **Prepare a migration path:** provide temporary extension interfaces, adapters, or a versioned API if needed.
4. **Communicate change scope:** release notes must specify which code needs edits, replacement points, and new behaviors.
5. **Test mixed versions:** run old clients/implementations against the new library in all combinations committed for support.
6. **Remove the old contract per published policy:** only after an appropriate roadmap and deprecation milestone.

### 8.1. Versioned interfaces can decouple upgrade timing

If a new contract genuinely differs in semantics:

~~~java
interface ButtonV1 {
    String render();
}

interface ButtonV2 extends ButtonV1 {
    String accessibleName();
}
~~~

ButtonV2 expresses an **additional capability**; a class implementing only ButtonV1 does not automatically become a ButtonV2. Clients needing the new feature depend on ButtonV2, and the system must provide corresponding implementations. If the differences are too large for sensible inheritance, two separate APIs and an **adapter** may be more suitable.

Adding a V2 suffix is merely a **versioning notation example**, not a rule that every project must keep V1/V2 forever. Decisions should reflect release policies, consumer count, and the cost of parallel maintenance.

### 8.2. Semantic versioning does not replace testing

For libraries following **Semantic Versioning**, breaking API changes must normally be published in a **major version** according to project policy. However, bumping the version number does not automatically make clients and plugins compatible. Document clearly:

- Which APIs changed (abstract products, abstract factory, factory registry, SPI).
- Which legacy code remains supported and for how long.
- What the replacements are, recompilation instructions, and behaviors that must be updated.
- Which **classpath/module path** setups and plugin versions must be tested.

A system with multiple factory providers often needs a **version support matrix** to avoid running an older plugin with an incompatible host.

## 9. Checking an API before publishing

"Freezing" an interface does not mean it can never change. In practice, it means **only publishing guarantees that can be sustained**, while placing unstable parts behind clear extension boundaries.

### 9.1. Decision checklist

- [ ] Identified both **clients** and **implementers** of each interface, including external plugins if any.
- [ ] Each abstract product method represents **core behavior meaningful to every family**.
- [ ] Parameter and return types do not leak details of a specific platform that other families struggle to support.
- [ ] The contract documents nullability, exceptions, lifecycle, thread-safety, and result semantics.
- [ ] Abstract Factory only requires creating **core product types** suited to all supported families.
- [ ] Volatile features have been considered as capability interfaces or extended factories.
- [ ] Simulated **adding a new family** and **adding a new capability** to inspect edit scope.
- [ ] Have a versioning/deprecation policy, upgrade documentation, and runtime error-detection strategy.
- [ ] Have contract tests for all concrete factories and implementations controlled by the development team.
- [ ] If plugins are supported, reviewed the **host version × plugin version** matrix at deployment time.

### 9.2. Measuring change cost on a real example

List the affected parties for two scenarios:

| Scenario | Parts likely needing edits | Sign of a stable API |
| --- | --- | --- |
| Add `HighContrast` family | New concrete products/factory, registration or discovery mechanism, config, and tests | Existing clients and abstract products stay unchanged |
| Add IconButton feature for some families | New capability interface, supporting implementations, capability checks | Does not force other families into fake icon implementations |
| Mandate a new method on every Button | All relevant implementations, docs, clients, tests, upgrade process | Clear business justification and migration plan |
| Add core product type `Tooltip` | Abstract factory and all concrete factories, plus Tooltip contract | Cost accepted because every family can genuinely fulfill it |

**Evaluation rule:** if a proposal frequently forces edits to **all** implementations across independent teams, the interface boundary may be too broad or may not reflect the stable core of the business domain.

## 10. Common mistakes

### Mistake 1 — Exposing the entire API of one concrete product

For example, putting every specialized method of WindowsButton into the Button interface and requiring MacButton to implement it. The shared contract turns into a collection of features ill-suited to some families. Keep only **genuinely shared behavior**, placing specialized parts behind capabilities or adapters.

### Mistake 2 — Adding a method to GUIFactory for every new request

Every new product type is a method that **every concrete factory** must fulfill. If it is a feature existing in only one family, consider an extended factory or an independent product group.

### Mistake 3 — Confusing no compile errors with no runtime errors

Old code compiled before a library upgrade may still load, yet fail with `AbstractMethodError` when invoking a new method on an old implementation. Test **old binary + new API** combinations as well if the project commits to supporting them.

### Mistake 4 — Using `default` methods as a cure-all for incompatibility

If a default silently skips mandatory behavior, code still runs yet may violate business requirements. Default values must have **valid semantics**, not merely avoid editing older classes.

### Mistake 5 — Forgetting behavioral contracts while keeping signatures

Keeping `String render()` intact does not prove API stability if outputs, errors, or invocation conditions change. Documentation and behavioral tests are needed, not just signature comparisons.

### Mistake 6 — Promoting experimental interfaces into the public API too soon

Before knowing whether all families can support a contract, publishing it makes later revisions costly for both clients and plugins. Test within internal scope or under an experimental/extension API with an explicit change policy before committing to broad support.

## 11. Practice exercises

**Exercise A — Reviewing an API change:** there is a proposal to add `void setIcon(String icon)` to Button. List at least three kinds of implementations that have no concept of icons; propose keeping Button stable via capabilities or adapters; explain when a new interface is needed instead of a default method.

**Exercise B — Analyzing the three compatibility layers:** v1 publishes `String render()`; v2 changes it to `CharSequence render()`. Identify affected groups (client source, implementation source, old binaries) and design a test plan rather than assuming "a wider return type is definitely compatible."

**Exercise C — Adding a new product type:** the legacy UI has Button and Checkbox, and now requires Tooltip across all families. List the API files, concrete products, concrete factories, and tests to add. If one family cannot meaningfully create a Tooltip, explain why returning null just to avoid changing the design is bad practice.

**Exercise D — Plugin design:** an application lets partners write `PartnerButton implements Button`. Build a test matrix for upgrading Button from v1 to v2: rebuilding partner code, running old partner classes, invoking the new method, and testing legacy behavior.

**Exercise E — Pre-release review:** re-read the Button, Checkbox, GUIFactory, and IconGUIFactory interfaces in the example. Write a short contract specification covering: non-nullability, `render()` semantics, how unsupported icons are reported, product family scope, and parts **not yet** guaranteed stable.

## 12. Key takeaways

- In Abstract Factory, **product interfaces** are contracts on which both clients and concrete products depend; once published, changes can impact multiple teams and versions.
- **Adding a product family** is usually easier than **changing product types or adding mandatory methods** to shared interfaces.
- API compatibility must consider **source**, **binary**, and **behavior**; these three are not identical.
- **`default` methods** are only suitable when a valid default behavior exists and potential conflicts have been checked.
- **Capability interfaces**, extended factories, adapters, and versioned APIs are options for growing functionality while controlling impact on legacy contracts.

**Before publishing an API**, clarify what is truly invariant across all families, who will implement the contract, and how the system upgrades when requirements change. A stable product interface lets Abstract Factory deliver its replaceability and dependency-isolation benefits; a prematurely published interface can shift change costs from one module to the entire ecosystem using it.
