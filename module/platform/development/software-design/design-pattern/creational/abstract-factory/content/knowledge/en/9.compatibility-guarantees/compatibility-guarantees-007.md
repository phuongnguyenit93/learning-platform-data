# Analyzing the Limits of Abstract Factory When Clients Can Still Obtain Products from Other Sources

**Abstract Factory** is a creational design pattern that lets a client request **a family of compatible products** through a shared contract. For example, `LightUiFactory` creates `LightButton` and `LightDialog`, while `DarkUiFactory` creates `DarkButton` and `DarkDialog`. If the client always creates both products through **the same selected factory**, keeping them within the same family becomes easy to manage.

However, **Abstract Factory does not automatically forbid a client from obtaining a product from another source**. The client can still call `new DarkDialog()` directly, receive a dialog from a dependency injection (DI) container, pull a stale widget from a cache, or invoke a different factory. When that happens, even a well-designed factory interface cannot stop a `LightButton` and a `DarkDialog` from appearing together.

This lesson belongs to the **Compatibility Guarantees** chapter of module **SOFTWARE_DESIGN_DESIGN_PATTERN_CREATIONAL_ABSTRACT_FACTORY** — learning about Abstract Factory in design patterns. Its goal is to pinpoint **what the pattern guarantees, what it does not guarantee**, why product interfaces alone are insufficient, and how to strengthen protection through dependency boundaries, API design, runtime checks, and testing.

## 1. Conditional guarantee: all products must go through the same factory

Suppose the UI requires two product types: `Button` and `Dialog`. Each type has two theme variants:

| Product Family | `Button` | `Dialog` |
| --- | --- | --- |
| `LIGHT` | `LightButton` | `LightDialog` |
| `DARK` | `DarkButton` | `DarkDialog` |

A `LightUiFactory` that properly implements its contract returns LIGHT products from **both methods**:

```java
UiFactory factory = new LightUiFactory();
Button button = factory.createButton();
Dialog dialog = factory.createDialog();
// Both belong to the LIGHT family if LightUiFactory is implemented correctly.
```

This is a short illustrative snippet; a complete Java program appears in Section 4. The clause **"if the factory is implemented correctly"** is essential. The `UiFactory` interface specifies `Button` and `Dialog` return types, but Java itself does not know that `LIGHT` or `DARK` is a business compatibility requirement.

Distinguish three layers:

| Layer | What Can It Protect? | What Does It Not Protect Automatically? |
| --- | --- | --- |
| **Java type system** | `createButton()` must return a value compatible with `Button` | Does not know `LightButton` must pair with `LightDialog` |
| **Abstract Factory convention** | One concrete factory is responsible for creating a single product family | Does not forbid clients from bypassing the factory or a concrete factory from being buggy |
| **Architectural boundaries + extra checks** | Can restrict creation paths, detect invalid combinations, and verify behavior | Does not automatically prove all SDK-, protocol-, or deployment-level compatibility |

Thus, the statement **"Abstract Factory guarantees all products are always compatible"** holds only in a conditional design sense: *products are created through the same concrete factory, the concrete factory upholds the same-family invariant, and the client does not mix in products from other sources*.

## 2. Paths through which a product leaks outside the factory boundary

```mermaid
flowchart TD
    Root["Composition root\nselects LightUiFactory"]
    Factory["LightUiFactory"]
    Screen["ProfileScreen"]
    Button["LightButton"]
    LightDialog["LightDialog"]
    External["External source:\nnew / DI / cache / another factory"]
    DarkDialog["DarkDialog"]

    Root --> Factory
    Root --> Screen
    Factory -->|createButton| Button
    Factory -->|createDialog| LightDialog
    Button --> Screen
    LightDialog -->|correct path| Screen
    External --> DarkDialog
    DarkDialog -->|leak path, risks family mixing| Screen
```

The diagram shows **runtime product origins**. A client can hold `Dialog`-typed references to both `LightDialog` and `DarkDialog`, making bugs hard to spot from method signatures alone.

Common out-of-factory sources include:

| Other Source | Example | Risk |
| --- | --- | --- |
| **Direct instantiation** | `new DarkDialog()` in the client | Bypasses the factory chosen for the LIGHT screen |
| **A second factory** | `buttonFactory` uses LIGHT, `dialogFactory` uses DARK | Two independent family decisions can diverge |
| **DI container injecting individual products** | Injecting LIGHT `UiFactory` but a DARK `Dialog` bean | Same interface does not prove the bean belongs to the right family |
| **Cache or long-lived objects** | Keeping `LightDialog` after switching to DARK | New and old products appear side by side |
| **Service locator / static accessor** | `GlobalWidgets.getDialog()` | Product creation source is hidden, making family hard to determine |
| **Object passed from another module/plugin** | Plugin returns a `Dialog` with a different theme | No guarantee regarding the object's provenance |
| **Data restored from old state** | Deserializing widget config under an old theme | Current config and restored state are out of sync |

Not every combination of products from different families is wrong. **Right or wrong depends on the application's invariants**. If a screen requires all widgets to share a theme, a LIGHT/DARK pair is undesirable. If products are designed to be theme-independent and cross-compatible, mixing may be completely valid. Requirements must be established before enforcing rules.

## 3. Counterexample: Abstract Factory is injected, yet the client still mixes families

Look at this snippet:

```java
final class ProfileScreen {
    private final UiFactory factory;
    private final Dialog dialogFromAnotherSource;

    ProfileScreen(UiFactory factory, Dialog dialogFromAnotherSource) {
        this.factory = factory;
        this.dialogFromAnotherSource = dialogFromAnotherSource;
    }

    void render() {
        Button button = factory.createButton();
        show(button, dialogFromAnotherSource);
    }
}
```

This snippet illustrates a design flaw, assuming `show(...)`, `UiFactory`, `Button`, and `Dialog` are already defined. `ProfileScreen` **does depend on an abstract factory**, yet still accepts a `Dialog` from outside. If the composition root injects `LightUiFactory` and `DarkDialog`, there is no type error: both dependencies are valid according to their own interfaces.

The key point is that **constructor injection does not automatically enforce a same-family invariant**. It merely makes dependencies explicit. Whoever wires them must ensure consistency across dependencies or constrain the API so there is no path bringing a `Dialog` from an uncontrolled source into the client.

Two approaches are commonly considered:

- **The client receives only `UiFactory`** and requests both `Button` and `Dialog` from that factory within one task.
- **The client receives a pre-assembled product bundle** under a tighter contract—such as a `UiKit` containing `Button` and `Dialog` of the same theme—and the `UiKit` creation point is responsible for checking the invariant.

The second option works well when widget bundles need to be pre-built or the client should not decide creation timing. However, a `UiKit` with a public constructor taking two arbitrary objects can still be constructed from mismatched families unless there is validation or restricted creation access.

## 4. Standalone Java 17 example: observing a source-leak bug

The `ExternalProductLeakDemo.java` example below demonstrates three things: a factory creating the right family, a client intentionally pulling `Dialog` from an external source, and a runtime check catching the invalid combination. Strings are used so learners can see the bug without needing a UI framework.

```java
import java.util.Objects;
import java.util.function.Supplier;

public final class ExternalProductLeakDemo {
    enum Theme { LIGHT, DARK }

    interface Button {
        Theme theme();
        String render();
    }

    interface Dialog {
        Theme theme();
        String render();
    }

    interface UiFactory {
        Button createButton();
        Dialog createDialog();
    }

    record LightButton() implements Button {
        @Override
        public Theme theme() { return Theme.LIGHT; }
        @Override
        public String render() { return "LIGHT button"; }
    }

    record LightDialog() implements Dialog {
        @Override
        public Theme theme() { return Theme.LIGHT; }
        @Override
        public String render() { return "LIGHT dialog"; }
    }

    record DarkButton() implements Button {
        @Override
        public Theme theme() { return Theme.DARK; }
        @Override
        public String render() { return "DARK button"; }
    }

    record DarkDialog() implements Dialog {
        @Override
        public Theme theme() { return Theme.DARK; }
        @Override
        public String render() { return "DARK dialog"; }
    }

    static final class LightUiFactory implements UiFactory {
        @Override
        public Button createButton() { return new LightButton(); }
        @Override
        public Dialog createDialog() { return new LightDialog(); }
    }

    static final class DarkUiFactory implements UiFactory {
        @Override
        public Button createButton() { return new DarkButton(); }
        @Override
        public Dialog createDialog() { return new DarkDialog(); }
    }

    // Allows passing two type-valid products that may belong to different families.
    static String renderUnchecked(Button button, Dialog dialog) {
        return button.render() + " | " + dialog.render();
    }

    // Stronger constraint: checks the bundle's theme at the boundary.
    record UiKit(Button button, Dialog dialog) {
        UiKit {
            Objects.requireNonNull(button, "button");
            Objects.requireNonNull(dialog, "dialog");
            if (button.theme() != dialog.theme()) {
                throw new IllegalArgumentException("Cannot mix two themes");
            }
        }

        String render() {
            return button.render() + " | " + dialog.render();
        }
    }

    static final class Screen {
        private final UiFactory factory;
        private final Supplier<Dialog> externalDialog;

        Screen(UiFactory factory, Supplier<Dialog> externalDialog) {
            this.factory = Objects.requireNonNull(factory);
            this.externalDialog = Objects.requireNonNull(externalDialog);
        }

        // Bug: gets Button from factory but Dialog from an external source.
        String renderUnsafe() {
            Button button = factory.createButton();
            Dialog dialog = externalDialog.get();
            return renderUnchecked(button, dialog);
        }

        // Correct: both products come from the same selected factory.
        String renderSafe() {
            Button button = factory.createButton();
            Dialog dialog = factory.createDialog();
            return new UiKit(button, dialog).render();
        }

        // Catches the error if forced to accept an external source.
        String renderCheckedExternal() {
            return new UiKit(factory.createButton(), externalDialog.get()).render();
        }
    }

    public static void main(String[] args) {
        UiFactory chosen = new LightUiFactory();
        Screen screen = new Screen(chosen, DarkDialog::new);

        System.out.println("unsafe: " + screen.renderUnsafe());
        System.out.println("safe: " + screen.renderSafe());

        try {
            screen.renderCheckedExternal();
        } catch (IllegalArgumentException ex) {
            System.out.println("checked: " + ex.getMessage());
        }
    }
}
```

Compile and run with JDK 17 or later:

```bash
javac -encoding UTF-8 ExternalProductLeakDemo.java
java ExternalProductLeakDemo
```

Expected output:

```text
unsafe: LIGHT button | DARK dialog
safe: LIGHT button | LIGHT dialog
checked: Cannot mix two themes
```

**Analysis:** `LightUiFactory` is still written properly and always creates `LightButton`/`LightDialog`. The bug in `renderUnsafe()` happens because the client **did not use the factory to create the dialog**. `renderSafe()` fixes the issue at the source by keeping a single product-bundle creation path. `renderCheckedExternal()` adds a guard when objects must be accepted from outside, though it **can only inspect data visible to `UiKit`**.

The `theme()` field is **metadata added intentionally in the example**, not a required method of Abstract Factory. In a real system, compatibility might depend on protocol versions, database dialects, tenants, encryption keys, or runtime contexts that a theme enum cannot fully capture.

## 5. Why can interfaces not prove products share a family?

The two interfaces `Button` and `Dialog` describe **object kinds** and the methods clients may call. They do not describe a relationship **between two instances**. Java verifies that a value conforms to type `Button`, not that a `Button` and a `Dialog` were created by the same factory.

Even when the client calls methods strictly through `UiFactory`, a concrete factory can still be implemented incorrectly:

```java
// Violates invariant yet remains valid for the Dialog return type.
final class BrokenLightFactory implements UiFactory {
    @Override
    public Button createButton() { return new LightButton(); }

    @Override
    public Dialog createDialog() { return new DarkDialog(); }
}
```

This snippet assumes the interfaces and product classes share visibility. The compiler accepts it because `DarkDialog implements Dialog`. Thus, two failure modes must be separated:

1. **Factory creates the wrong product:** fix the implementation and add contract tests applied to every concrete factory.
2. **Client obtains a product outside the factory:** fix dependency paths, APIs, or composition policies; testing each factory in isolation **will not catch** this mixing path.

A test suite that only checks `new LightUiFactory().createButton()` and `createDialog()` will miss the case where `Screen` still pulls a dialog from an external cache or container. What must be tested is **the actual usage flow**.

## 6. Four layers of defense, from convention to verification

### 6.1. Architectural constraint: clients must not instantiate concrete products

Put product interfaces and the abstract factory in a contract package; put concrete products and factories in implementation packages. Have clients depend only on contracts, accept a `UiFactory` via constructor, and use it to create every product for a task.

```text
ui.api: Button, Dialog, UiFactory
ui.theme.light: LightButton, LightDialog, LightUiFactory
ui.theme.dark: DarkButton, DarkDialog, DarkUiFactory
app: Screen
bootstrap: Main / UiFactorySelector
```

Concrete products can use `package-private` visibility to keep clients from calling constructors directly, or split modules so `app` does not depend on implementations. However, **packages do not automatically forbid importing public classes** if the module/classpath allows it; specific dependencies and access boundaries must be enforced.

Example testable architecture rule: `app` must not depend on `..ui.theme..`; only `bootstrap` may select concrete factories. This rule reduces accidental direct creation, though it does not prevent an external dependency from returning a wrong-family product behind the same interface.

### 6.2. API constraint: bundle the entire product set into one contract

If the client always needs `Button` and `Dialog` together, the factory can produce a `UiKit` instead of letting the client pair two products itself:

```java
interface UiKitFactory {
    UiKit createKit();
}
```

This is an illustrative design direction, assuming `UiKit` is defined with compatibility constraints. A factory that builds a pre-packaged product bundle **reduces places where mismatches can occur**. It fits especially well for product groups that always share a lifecycle. Conversely, if `Button` and `Dialog` have independent lifecycles and creation needs, forcing every caller to build the whole set can be wasteful or make the API cumbersome.

Stronger protections can include restricted constructor visibility, centralized factory methods, immutable `record` types, or context-carrying types. **Simply wrapping products in a record does not guarantee compatibility**, however, if callers can freely pass any two products and the record does not enforce constraints.

### 6.3. Runtime constraint: verify invariants at trust boundaries

When an application must accept objects from plugins, legacy libraries, caches, or another service, external product paths may be unavoidable. In those cases, check invariants at the product-assembly boundary:

- The theme or platform of products must match.
- The SQL dialect of `Connection` and `SqlQueryBuilder` must be compatible.
- `MessageEncoder` and `MessageDecoder` must agree on a supported protocol version.
- Storage and event publisher must target the same tenant/namespace for the workflow.

Checking `button.theme() == dialog.theme()` in the example suits a demo, yet **cannot replace real compatibility checks** for an SDK or data platform. Metadata can be wrong, missing, or incomplete for edge cases. For critical APIs, test combined behavior and handle failures when constraints are not met.

### 6.4. Stronger type constraints: use when worth the cost

In some systems, generics or marker types can represent the family directly in signatures, conceptually like this:

```java
interface Button<F> { String render(); }
interface Dialog<F> { String render(); }

static <F> void renderTogether(Button<F> button, Dialog<F> dialog) {
    System.out.println(button.render() + " | " + dialog.render());
}
```

If factories return `Button<LightTheme>` and `Dialog<LightTheme>`, a call mixing `Button<LightTheme>` with `Dialog<DarkTheme>` is hard to accept statically **when APIs preserve those constraints**. This is only an API sketch, not a full model for every Java class; raw types, unsafe casts, or loose generic designs can still break the guarantee. Generics increase complexity and do not fit every UI framework or plugin API.

## 7. Beware of dependency injection: one bean type does not prove one family

Suppose the composition root has:

```java
// Illustrative dependency-wiring snippet.
UiFactory factory = new LightUiFactory();
Dialog dialog = new DarkDialog();
ProfileScreen screen = new ProfileScreen(factory, dialog);
```

No DI mechanism automatically understands the rule “`Dialog` must belong to the same theme as `UiFactory`.” A container can inject the right type with the wrong **qualifier, scope, or configuration condition**. With Spring or Guice, clearly define where the factory is chosen, scope levels, bean names/qualifiers, and bundle-creation rules.

The cleanest solution is usually to **inject a selected abstract factory**, letting the client call it to create all related products. If individual products must be injected separately for performance or lifecycle reasons, the composition root should build them from **the same configuration context** and enforce constraints where needed. Never rely on matching bean names as proof of compatibility.

## 8. The time problem: the same factory at two points in time can still fail

Products can come from **the right factory, yet from two different configuration sessions**:

1. The user opens a screen while the theme is LIGHT. `LightDialog` is cached.
2. The application switches to DARK and supplies `DarkUiFactory` to a new task.
3. The new task creates `DarkButton` but retrieves the cached `LightDialog`.
4. The screen mixes families even though both products were originally created by valid factories.

Therefore, beyond asking **"which factory created the product?"**, ask **"which session/context does that product belong to?"**. Remedies include:

- Include version/theme/tenant in cache keys; invalidate or recreate the entire product group when context changes.
- At the start of a workflow, capture **a factory snapshot** and use it throughout the task; do not re-query `currentFactory()` before each step.
- If a factory changes behavior based on mutable state, prefer stable, immutable per-family concrete factories instead of mutating internals continuously.
- For resources like connection pools or SDK clients, do not close resources belonging to the old factory before in-flight tasks finish using them.

Abstract Factory solves how to create a family; **session-switching policies and product lifecycles** must be designed alongside it.

## 9. Testing at the right level: test both product sources and final combinations

Testing each concrete factory alone is insufficient if the client has an additional path for obtaining products. Combine:

| Check Type | What Does It Catch? | Example |
| --- | --- | --- |
| **Per-factory contract test** | Factory creates the right product types for its family | `LightUiFactory` returns `LightButton` and `LightDialog` |
| **Client test** | Does the client mix in a product from another source? | `Screen.renderSafe()` does not call `externalDialog` |
| **Negative test** | Are invalid combinations rejected at assembly boundaries? | `UiKit(LightButton, DarkDialog)` is rejected |
| **Architecture test** | Does the client import concrete products/factories? | `app` does not import `ui.theme.*` |
| **Integration test** | Do products interact properly in a real workflow? | Encoder/decoder share protocol; storage/publisher share tenant |
| **Lifecycle test** | Is state mixed after a theme/tenant change? | Stale cache entries do not leak into a new session's task |

JUnit 5 test example for `ExternalProductLeakDemo.java` from Section 4. Place the test in the demo file's default package; real projects should configure the JUnit Jupiter dependency and packages according to project conventions.

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class ExternalProductLeakDemoTest {
    @Test
    void oneFactoryBuildsMatchingFamily() {
        var screen = new ExternalProductLeakDemo.Screen(
                new ExternalProductLeakDemo.LightUiFactory(),
                ExternalProductLeakDemo.DarkDialog::new);

        assertEquals("LIGHT button | LIGHT dialog", screen.renderSafe());
    }

    @Test
    void outsideDialogCanLeakIntoClient() {
        var screen = new ExternalProductLeakDemo.Screen(
                new ExternalProductLeakDemo.LightUiFactory(),
                ExternalProductLeakDemo.DarkDialog::new);

        assertEquals("LIGHT button | DARK dialog", screen.renderUnsafe());
    }

    @Test
    void validatingBundleRejectsMixedFamilies() {
        assertThrows(IllegalArgumentException.class,
                () -> new ExternalProductLeakDemo.UiKit(
                        new ExternalProductLeakDemo.LightButton(),
                        new ExternalProductLeakDemo.DarkDialog()));
    }
}
```

Here the second test **intentionally reproduces the counterexample** to demonstrate the product-leak path. It is not a test you must keep unchanged after refactoring to remove `renderUnsafe()`. Once the family-mixing path is closed, replace it with tests verifying the client no longer depends on external sources, and verify invariants at real assembly boundaries.

## 10. Distinguishing family-mixing risks from other forms of compatibility

**Family compatibility** generally refers to products sharing a common configuration choice. Yet **same-family** products can still be behaviorally incompatible if an implementation has bugs or the environment is wrong. For example:

| Situation | Is Same Family Enough? | What Else Must Be Checked? |
| --- | --- | --- |
| `LightButton` + `LightDialog` in the same theme | Usually enough for basic theme requirements | Layout, accessibility, UI state |
| Query builder and connection both labeled PostgreSQL | Not necessarily | Engine version, actual SQL dialect, permissions |
| Encoder and decoder both declare protocol v2 | Not necessarily | Schema, encryption config, data round-trip capability |
| Storage and publisher both use provider AWS | Not necessarily | Region, account, tenant, topic, permissions, and transaction semantics |

Abstract Factory **centralizes family selection** and can reduce inconsistent creation paths; it **does not replace integration tests, configuration checks, lifecycle management, or protocol constraints**. Stating this limit clearly prevents confusing “using the right design pattern” with “the system is proven correct.”

## 11. When do we need strict guards, and when can the design stay simple?

Not every application needs complex generics, runtime guards on every widget, or a separate module per theme. Protection should match the consequences of mixing products:

| Context | Typically Suitable Measures |
| --- | --- |
| UI demo, single client, fixed theme | One injected `UiFactory` and same-family tests may suffice |
| Multiple clients creating themed widgets | Centralize factory selection, restrict concrete product imports, contract tests |
| UI that can switch themes at runtime | Per-task/render snapshots, recreating or invalidating old widgets |
| Third-party plugins returning products | Bundle with invariant checks at plugin boundary, contract tests |
| Multi-tenant / multi-cloud with risk of misrouting data | Per-request tenant/provider binding, scope checks, integration tests, and monitoring |
| Internal API requiring very strict family control | Consider marker/generic types or module visibility if benefits outweigh cost |

One rule of thumb is: **how many paths bring products into the same workflow, and how severe is the impact if one path picks wrongly?** If every product is created by a single factory with no separate caches/plugins/DI beans, a simple design works well. If there are multiple hard-to-control sources, add constraints where those paths meet.

## 12. Case study: mixing two providers during a data import

An application uses `CloudFactory` to create `BlobStore` and `EventPublisher`. Under tenant A's config, the composition root injects `AwsCloudFactory` into `ImportWorkflow`. However, a performance-optimization team creates a shared `EventPublisher` bean preconfigured for GCP. The workflow uses `factory.createBlobStore()` to store the file and then uses that shared `EventPublisher` bean to emit the event.

Analyze the case:

1. **Is a Java contract violated?** Not necessarily. `BlobStore` and `EventPublisher` are both type-correct; Java does not know they must share a provider/tenant.
2. **Is `AwsCloudFactory` wrong?** Not necessarily. The factory may create both AWS products properly, yet the workflow **bypassed** one of its methods.
3. **What is the business risk?** Data is stored in AWS while the event is published through GCP; consumers expecting events inside AWS infrastructure may never see notifications, or data may be routed into the wrong context.
4. **Where to fix it?** Bring storage/publisher selection back to **one per-tenant/per-task factory**, or design a provider/tenant-bound bundle built at the composition root.
5. **What to test?** Test the `ImportWorkflow` flow with matched pairs; test DI wiring, shared cache/singleton cases, and real-provider integration checks.

This scenario shows that **the mere presence of Abstract Factory in the architecture is not enough**. To achieve the compatibility invariant, **the objects actually used must stay within controlled creation and assembly boundaries**.

## 13. Checklist for reviewing compatibility-guarantee limits

- [ ] Identified the **product types** and **product families** that must be compatible within the same task.
- [ ] Each concrete factory has contract tests verifying its methods return products from the right family.
- [ ] Clients coordinating multiple products receive **one unified factory** or a pre-validated bundle.
- [ ] Audited out-of-factory product sources: `new`, other factories, DI, service locators, caches, plugins, and restored data.
- [ ] Package/module rules or architecture tests limit client dependencies on concrete products where needed.
- [ ] If external product sources are unavoidable, runtime/contract constraints detect invalid combinations.
- [ ] Scopes are enforced per request, tenant, session, or task; products from different config sessions are never mixed.
- [ ] When switching variants at runtime, old products are recreated, invalidated, or handled under a clear policy.
- [ ] Verified that DI wiring and caches/singletons cannot inject wrong-family products into workflows.
- [ ] Integration tests confirm **actual behavioral compatibility**, not merely class names or theme/provider labels.
- [ ] Generics or guards are not made more complex than the risk being controlled warrants.

**Takeaway:** Abstract Factory makes **one concrete factory responsible for creating a consistent family of products**; it does not automatically control every product source a client could tap into. Whenever clients still instantiate directly, receive independent beans, read caches, or call other factories, the risk of family mixing remains. To raise assurance, **enclose product creation within the usage context**, maintain proper scopes, close off out-of-contract paths, check invariants at necessary boundaries, and test **the final assembled combination**.
