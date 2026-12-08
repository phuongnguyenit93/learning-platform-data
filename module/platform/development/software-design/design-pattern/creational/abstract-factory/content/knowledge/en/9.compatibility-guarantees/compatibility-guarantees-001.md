# Maintaining a Consistent Factory for Collaborating Products

In **Abstract Factory**, a factory does not merely create multiple objects. It represents **a family of products designed to work together**. When a feature requires multiple collaborating products, the client should obtain all of those products from **the same factory selected for that feature**.

This is the practical meaning of *compatibility guarantees*: objects provided by a concrete factory follow the conventions of a single family, such as appearance, display theme, protocol, configuration, or integration version. If a client mixes products from different families on its own, each object might still be valid according to its interface, yet the way they collaborate can be wrong.

## 1. Why keep products in the same family?

Suppose an application supports two UI themes: **Light** and **Dark**. Each theme needs a `Button` and a `Dialog`. The Dialog can accept a Button as a confirmation action, so both must use the same set of visual rules.

| Product Family | Button | Dialog | Shared Conventions |
| --- | --- | --- | --- |
| Light | `LightButton` | `LightDialog` | Colors, contrast, and interaction states of the light theme |
| Dark | `DarkButton` | `DarkDialog` | Colors, contrast, and interaction states of the dark theme |

Both a `LightButton` and a `DarkDialog` may implement their respective interfaces. However, if a dark Dialog displays a light Button, the application may suffer from inconsistent colors, hard-to-read interaction states, or errors when the two components assume different configurations.

The problem has two layers:

- **Type compatibility:** `LightButton` and `DarkButton` both implement `Button`; `LightDialog` and `DarkDialog` both implement `Dialog`. The compiler allows the client to work through these interfaces.
- **Collaboration compatibility:** Button and Dialog need to belong to **the same family** to uphold the invariants required by the system. A shared interface by itself cannot prove that invariant.

Abstract Factory addresses the second layer at the **creation boundary**: a concrete factory supplies variants that were designed as a cohesive set.

## 2. The rule: select one factory, then create the entire product set from it

```mermaid
flowchart TD
    A[Initialize screen] --> B{Select theme}
    B -->|Light| C[LightUiFactory]
    B -->|Dark| D[DarkUiFactory]
    C --> E[LightButton]
    C --> F[LightDialog]
    D --> G[DarkButton]
    D --> H[DarkDialog]
    E --> I[Screen uses Light set]
    F --> I
    G --> J[Screen uses Dark set]
    H --> J
```

Three roles to distinguish:

1. **Abstract products** (`Button`, `Dialog`) define the capabilities the client is allowed to use.
2. **Abstract factory** (`UiFactory`) defines how to request all required product types.
3. **Concrete factories** (`LightUiFactory`, `DarkUiFactory`) decide the concrete classes and uphold the shared conventions of each family.

The client simply receives a `UiFactory`, creates `Button` and `Dialog` through that reference, and lets them collaborate. Choosing `LightUiFactory` or `DarkUiFactory` should happen at the configuration or object-wiring point rather than being scattered across every client operation.

## 3. Complete Java example

The following example uses a `Screen` that receives a `UiFactory` through its constructor. `Screen` does not know the concrete Button or Dialog class names; it only requests the two products from the supplied factory. The `show` method checks the Button's theme as a **runtime guard** to catch accidental family mixing.

```java
public class Demo {
    enum Theme { LIGHT, DARK }

    // Abstract products: the contracts used by the screen.
    interface Button {
        Theme theme();
        void render();
    }

    interface Dialog {
        Theme theme();
        void show(Button action);
    }

    // Abstract factory: always supplies all collaborating products.
    interface UiFactory {
        Button createButton();
        Dialog createDialog();
    }

    static final class LightButton implements Button {
        public Theme theme() { return Theme.LIGHT; }
        public void render() {
            System.out.println("Render Light button");
        }
    }

    static final class DarkButton implements Button {
        public Theme theme() { return Theme.DARK; }
        public void render() {
            System.out.println("Render Dark button");
        }
    }

    static final class LightDialog implements Dialog {
        public Theme theme() { return Theme.LIGHT; }
        public void show(Button action) {
            requireCompatible(theme(), action);
            System.out.println("Open Light dialog with action:");
            action.render();
        }
    }

    static final class DarkDialog implements Dialog {
        public Theme theme() { return Theme.DARK; }
        public void show(Button action) {
            requireCompatible(theme(), action);
            System.out.println("Open Dark dialog with action:");
            action.render();
        }
    }

    // Concrete factories: each factory supplies a consistent family.
    static final class LightUiFactory implements UiFactory {
        public Button createButton() { return new LightButton(); }
        public Dialog createDialog() { return new LightDialog(); }
    }

    static final class DarkUiFactory implements UiFactory {
        public Button createButton() { return new DarkButton(); }
        public Dialog createDialog() { return new DarkDialog(); }
    }

    static final class Screen {
        private final UiFactory factory;

        Screen(UiFactory factory) {
            this.factory = factory;
        }

        void render() {
            Button confirmButton = factory.createButton();
            Dialog confirmDialog = factory.createDialog();
            confirmDialog.show(confirmButton);
        }
    }

    static void requireCompatible(Theme expected, Button action) {
        if (action == null || action.theme() != expected) {
            throw new IllegalArgumentException(
                "Button is incompatible with Dialog " + expected
            );
        }
    }

    public static void main(String[] args) {
        UiFactory factory = args.length > 0
                && "dark".equalsIgnoreCase(args[0])
            ? new DarkUiFactory()
            : new LightUiFactory();

        new Screen(factory).render();
    }
}
```

Save as `Demo.java` and run with a Java version supporting `javac`:

```bash
javac -encoding UTF-8 Demo.java
java Demo dark
```

Illustrative output:

```text
Open Dark dialog with action:
Render Dark button
```

Running `java Demo` without arguments uses the Light family. Notice that `Screen.render()` contains no `if` conditions to pick individual product variants: it always works with a single factory.

## 4. What happens if products are obtained from two factories?

The snippet below illustrates how to **break** the rule. This is illustrative code placed within the scope of the `Demo` class, not recommended usage:

```java
Button button = new LightUiFactory().createButton();
Dialog dialog = new DarkUiFactory().createDialog();
dialog.show(button); // IllegalArgumentException: different families
```

The compiler still accepts passing `button` to `dialog.show(...)` because the parameter type is `Button`. The `requireCompatible` check only detects the difference between `LIGHT` and `DARK` at runtime.

**Important limitation:** In its standard implementation, Abstract Factory **does not automatically forbid mixing families at the type-system level**. It provides the structure for clients to create compatible products when they follow the factory contract. If the application allows products from different factories to be passed around freely, proper API design, invariant checks, and tests are still required.

In systems with stronger requirements, you can bundle the entire product set into a single object, restrict direct product creation, or use generics to represent the family directly in the type system. How much assurance is necessary depends on the severity of an incorrect combination.

## 5. Keeping the factory consistent with the scope of use

The entire application does not necessarily have only one factory. What must stay consistent is **the group of products that actually collaborate within the same scope**: a screen, a processing request, a transaction session, or a business task.

| Scenario | Suitable Organization | Risk if Done Wrong |
| --- | --- | --- |
| A screen needs a Button and Dialog of the same theme | Inject one `UiFactory` into the screen; create both from that factory | A light button appears inside a dark dialog |
| Each user selects a different theme | Each screen or session has its corresponding factory | A global factory gets mutated mid-flight, mixing products across two sessions |
| Payment integration needs to create charges and refunds with the same provider | Select one factory per provider for the business flow | Creating a charge via provider A but refunding with adapter B |
| Factory uses a shared configuration or resource | Bind the configuration/resource to the factory's lifetime scope | Products of the same family class still point to incompatible configurations or sessions |

In particular, **the same factory class** does not always mean **the same operating context**. For example, two products both created by `PaymentFactory` but under two different merchant accounts or two different *sandbox/production* environments can still be incompatible. When context is part of the contract, the factory must be configured and shared within the right scope; do not compare product class names alone.

An easy-to-control organization is to select the concrete factory at the *composition root* (where components are initialized and wired), pass it into the orchestrating object, and create the required products through that exact reference. Avoid re-selecting the factory independently in each handler function or mutating a shared factory variable while multiple threads are running.

## 6. Verifying the compatibility contract

Selecting a single factory is a necessary condition in usage. For it to truly become a **guarantee**, each concrete factory must also be implemented and verified so that every product it creates belongs to the same family and can collaborate properly.

You can verify this with a contract check applied to **all** concrete factories:

```java
// Can be placed in Demo.main to verify both families.
UiFactory[] factories = {
    new LightUiFactory(),
    new DarkUiFactory()
};

for (UiFactory factory : factories) {
    Button button = factory.createButton();
    Dialog dialog = factory.createDialog();

    if (button.theme() != dialog.theme()) {
        throw new AssertionError("Factory created two products from different families");
    }
    dialog.show(button); // Also verify actual collaboration behavior.
}
```

As the system grows, add test cases corresponding to the actual contract:

- **Per factory:** whether created products match the family's configuration, version, protocol, and shared properties.
- **Inter-product collaboration:** whether an operation spanning two or more products succeeds, and whether state and data are interpreted consistently.
- **Mismatched-family cases:** if the client could produce a mismatched combination, whether the system explicitly rejects it or detects it with sufficiently early checks.
- **Family substitution:** whether switching from factory A to factory B preserves client logic and the observable contract.

To avoid overconfidence, simply comparing `theme()` as in the example is not enough to prove full compatibility. A real system must also verify deeper rules such as data formatting, error behavior, security, shared resources, and object lifecycles.

## 7. Common design mistakes

**Selecting each product via independent branches.** For example, `if (dark) createDarkButton()` in one place but `if (themeFromCache) createDarkDialog()` in another. When the two configuration sources fall out of sync, the same screen can receive two different families. Centralize the family-selection decision at a single point and pass `UiFactory` down to where it is used.

**Creating a new factory in the middle of a running flow.** A task starts with provider A's factory, but a helper creates factory B on its own to handle the next step. Pass the factory or a pre-created product bundle along the scope of that flow.

**Treating a shared interface as sufficient proof of compatibility.** Two components satisfying an interface can still differ in semantics, version, or configuration. Clearly define the family invariants and test interactions between products.

**Adding a new family while omitting a product.** If the client needs `Button` and `Dialog`, a new concrete factory must supply both according to the contract. Do not arbitrarily return a Light product from `DarkUiFactory` to fill a gap without confirming compatibility.

**Overusing a global factory with mutable state.** When multiple requests or users use different configurations, a globally mutable factory easily causes cross-session bugs. Manage the factory within the appropriate scope and consider thread safety under concurrency.

## 8. When is this rule especially useful?

Abstract Factory proves its value when there are **multiple interchangeable product families**, each family contains **multiple product types that must collaborate**, and the client needs to switch between families without knowing concrete implementation classes. Typical examples include UI component sets per OS/theme, adapter sets per service provider, or data-access component groups for a specific database management system.

Conversely, if you only create a single independent product type with no family-coordination requirement, a simple factory or Factory Method may suffice. Abstract Factory increases the number of interfaces and implementation classes; its biggest payoff lies in **managing an entire set of products with compatibility relationships**.

**Key takeaway:** the client receives **one factory for the collaboration scope**, obtains **all products that must work together** from that factory, and relies on a contract verified per concrete factory. The Abstract Factory structure keeps family boundaries clear; guaranteeing compatibility in practice also depends on designing invariants and testing the behavior of each family.
