# Analyzing Complexity from Added Indirection and the Cost of Tracing Initialization Flows

**Abstract Factory** is a creational design pattern that helps an application create **related product families** without requiring clients to depend on concrete implementation classes. In return, an operation as seemingly simple as `new Button()` may have to pass through an interface, a factory, variant-selection configuration, and a wiring point. That is a **real cost**, especially when reading code, tracing bugs, and onboarding new team members to the project.

In the **Costs and Trade-offs** chapter of the Abstract Factory learning module, we will specifically analyze **what indirection adds**, **how initialization flows become harder to follow**, when that cost is justified, and how to keep it under control while preserving the pattern's benefits. A design should not be judged solely by line counts or interface counts; that cost must be weighed against the actual volatility of the product families.

## 1. What components did a single `new` turn into?

Suppose an application has two themes, `light` and `dark`; each theme provides compatible `Button` and `Checkbox` components. Without Abstract Factory, the client might write directly:

```java
// Short example of code coupled to concrete implementations.
Button button = new DarkButton("Save");
Checkbox checkbox = new DarkCheckbox("Remember");
```

When another UI family is added or the theme needs to be chosen from configuration, clients may start accumulating `if`/`switch` conditions in multiple places. Abstract Factory shifts the responsibility of choosing and creating products into a factory:

```java
// The client knows only UiFactory, Button, and Checkbox.
Button button = uiFactory.createButton("Save");
Checkbox checkbox = uiFactory.createCheckbox("Remember");
```

These two snippets only illustrate the difference in usage; full interface declarations and implementation classes are presented later. The second snippet is shorter inside the client, yet **the total source code of the system may be longer** because `UiFactory`, the concrete factories, and factory selection must exist.

| Aspect | Direct instantiation | Using Abstract Factory |
| --- | --- | --- |
| Reading a client method | Immediately obvious which class is created | Sees only interfaces and factory calls |
| Swapping an entire product family | May require editing multiple `new` or `switch` sites | Usually swaps the injected factory at the wiring point |
| Number of abstract contracts | Can be fewer | Requires product interfaces and an abstract factory |
| Number of coordination classes | Few when configuration is simple | Has concrete factories and often a variant selector |
| Risk of mixing families | Client can instantiate inconsistent variants | Factory centralizes responsibility for creating one family |
| Difficulty finding concrete class during debugging | Look directly at `new` | Must trace factory selection and creation methods |
| Testing the client independently of details | Harder if the client calls `new` directly | Easy to pass a fake factory or stub products |

More classes do not automatically mean a bad design. **Indirection has value when it hides a decision that is likely to change**: choosing a theme, service provider, protocol version, or product family. If that decision barely exists, indirection easily becomes a burden.

## 2. Distinguishing three kinds of indirection cost

### 2.1. Structural cost

This is the number of contracts and classes that must be created, named, organized into packages, reviewed, and maintained. With `P` **product types** and `F` **product families**, a typical Abstract Factory setup has:

| Component | Estimated count | With `P = 2`, `F = 2` |
| --- | --- | --- |
| Product interface | `P` | 2: `Button`, `Checkbox` |
| Abstract factory interface | `1` | 1: `UiFactory` |
| Concrete factory | `F` | 2: `LightUiFactory`, `DarkUiFactory` |
| Concrete product | Up to or typically `F × P` if each pair needs its own class | 4 concrete products |
| Selection/wiring point | One or a few components depending on the app | `UiFactorySelector`, `Main`, or DI config |

Thus, a 2 families × 2 product types example already typically has **9 types** belonging solely to the product/factory mechanism (`2 + 1 + 2 + 4`), excluding the client and wiring point. This number is **not a mandate of the pattern**: some products can share a class, concrete products can be created via lambdas or adapters, and the selector can reside directly in the composition root. What matters is counting the concepts one actually has to understand, not merely the number of files.

### 2.2. Cognitive cost

Someone reading a `render()` method only sees `uiFactory.createButton()`. To understand why the screen creates a `DarkButton`, they have to answer in sequence: where does `uiFactory` come from, which factory was selected, which configuration governs that choice, and what class does the factory return? A dependency injection (DI) system may place wiring logic in a separate configuration file, causing investigation to span multiple packages.

This cost shows up in **the time required to answer a simple question**: "Where is this concrete object created?" or "Why is the staging environment using provider A?" This is often more palpable than the runtime cost of method calls.

### 2.3. Execution and operational cost

A call through an interface adds a dispatch step, and the factory may need to allocate new objects. However, **you cannot conclude that Abstract Factory is noticeably slow from the class count alone**. The JVM's JIT compiler can inline many calls; in systems involving I/O or network access, connection setup, authentication, and request latency usually outweigh interface-call overhead. Measure the **actual execution path** before optimizing.

More notable operational risks usually lie in **lifecycle management**: a factory recreating a network client on every call, objects cached with the wrong scope, or configuration changing while an old factory remains in use. Those are implementation decisions to verify separately, not inevitable consequences of Abstract Factory.

## 3. Reading comprehension cost spans an entire path

To trace a `DarkButton` back from the client, one usually needs to inspect both the **variant-selection flow** and the **product-creation flow**:

```mermaid
flowchart TD
    Config["Configuration theme=dark"]
    Bootstrap["Main / composition root"]
    Selector["UiFactorySelector"]
    Concrete["DarkUiFactory"]
    Client["DashboardRenderer\nreceives UiFactory"]
    Product["DarkButton and DarkCheckbox"]

    Config --> Bootstrap
    Bootstrap --> Selector
    Selector --> Concrete
    Bootstrap -->|injected via UiFactory| Client
    Client -->|calls createButton / createCheckbox| Concrete
    Concrete -->|new| Product
    Product -->|returned via interface| Client
```

This diagram describes the **runtime data and object-creation flow**; it does not mean `DashboardRenderer` imports `DarkUiFactory`. The goal of Abstract Factory is to keep **the client's compile-time dependencies pointed toward interfaces**, while centralizing the decision of which classes to use at the wiring point.

A newcomer typically has to open at least four places to understand the flow: **client**, **factory interface**, **wiring/selector point**, and **concrete factory**; to inspect behavior, they must also read the **concrete product**. When class names are vague, multiple nested factories exist, or selection is hidden behind a dynamic registry, this path becomes even longer.

## 4. Runnable Java 17 example: tracing every step accurately

The following example uses a single file `FactoryTraceDemo.java` for easy execution, while preserving all Abstract Factory roles. In a real project, each role is typically placed in its own package/file. Printing logs only illustrates the initialization flow; it is not a production logging mechanism.

```java
import java.util.Locale;
import java.util.Objects;

public class FactoryTraceDemo {
    enum Theme {
        LIGHT, DARK;

        static Theme parse(String raw) {
            if (raw == null || raw.isBlank()) {
                throw new IllegalArgumentException("Theme must not be blank");
            }
            return switch (raw.trim().toLowerCase(Locale.ROOT)) {
                case "light" -> LIGHT;
                case "dark" -> DARK;
                default -> throw new IllegalArgumentException("Unsupported theme: " + raw);
            };
        }
    }

    interface Button {
        String render();
    }

    interface Checkbox {
        String render();
    }

    interface UiFactory {
        Button createButton();
        Checkbox createCheckbox();
    }

    static final class LightButton implements Button {
        @Override
        public String render() { return "[light] Button: Save"; }
    }

    static final class LightCheckbox implements Checkbox {
        @Override
        public String render() { return "[light] Checkbox: Remember"; }
    }

    static final class DarkButton implements Button {
        @Override
        public String render() { return "[dark] Button: Save"; }
    }

    static final class DarkCheckbox implements Checkbox {
        @Override
        public String render() { return "[dark] Checkbox: Remember"; }
    }

    static final class LightUiFactory implements UiFactory {
        @Override
        public Button createButton() {
            System.out.println("factory: create LightButton");
            return new LightButton();
        }

        @Override
        public Checkbox createCheckbox() {
            System.out.println("factory: create LightCheckbox");
            return new LightCheckbox();
        }
    }

    static final class DarkUiFactory implements UiFactory {
        @Override
        public Button createButton() {
            System.out.println("factory: create DarkButton");
            return new DarkButton();
        }

        @Override
        public Checkbox createCheckbox() {
            System.out.println("factory: create DarkCheckbox");
            return new DarkCheckbox();
        }
    }

    static UiFactory selectFactory(Theme theme) {
        return switch (Objects.requireNonNull(theme)) {
            case LIGHT -> new LightUiFactory();
            case DARK -> new DarkUiFactory();
        };
    }

    static final class DashboardRenderer {
        private final UiFactory factory;

        DashboardRenderer(UiFactory factory) {
            this.factory = Objects.requireNonNull(factory);
        }

        void render() {
            Button button = factory.createButton();
            Checkbox checkbox = factory.createCheckbox();
            System.out.println("client: " + button.render());
            System.out.println("client: " + checkbox.render());
        }
    }

    public static void main(String[] args) {
        if (args.length > 1) {
            throw new IllegalArgumentException("Accepts at most one theme");
        }

        // Default to dark for easy running; production needs its own policy.
        Theme theme = Theme.parse(args.length == 0 ? "dark" : args[0]);
        System.out.println("bootstrap: theme=" + theme);

        UiFactory factory = selectFactory(theme);
        System.out.println("bootstrap: factory=" + factory.getClass().getSimpleName());

        new DashboardRenderer(factory).render();
    }
}
```

Run with JDK 17 or newer:

```bash
javac -encoding UTF-8 FactoryTraceDemo.java
java FactoryTraceDemo dark
```

Expected output:

```text
bootstrap: theme=DARK
bootstrap: factory=DarkUiFactory
factory: create DarkButton
factory: create DarkCheckbox
client: [dark] Button: Save
client: [dark] Checkbox: Remember
```

Point to observe: `DashboardRenderer` makes zero references to `DarkUiFactory`, `DarkButton`, or the configuration value `dark`. To understand the output, the reader follows **configuration → `selectFactory()` → `DarkUiFactory` → `createButton()`/`createCheckbox()` → client**. This is both the tracing cost and the way the pattern centralizes the decision to create an entire product family in one place.

If you run `java FactoryTraceDemo light`, the bootstrap section selects `LightUiFactory`; the client does not change. If you pass `blue`, `Theme.parse()` fails fast instead of silently picking a default factory.

## 5. Adding a new family is easier; adding a new product type costs more

This is a very characteristic design trade-off of Abstract Factory. Suppose there are `F` families and `P` product types:

| Requirement change | Typical work required | Primary cost |
| --- | --- | --- |
| Add family `highContrast` | Add one concrete factory, implement the product types for the new family, update config/selector and tests | Approximately `P` new concrete products and one new factory, if each type needs its own class |
| Add product type `Slider` | Add `Slider` interface; add `createSlider()` to abstract factory and **every** concrete factory; implement slider for each family | Approximately `F` new products, while also modifying `F` concrete factories |
| Change internals of `DarkButton` | Usually modify the dark theme's concrete product | Client is minimally affected if the contract is stable |
| Change signature of `createButton()` | Must modify the contract and affected factories/call sites | Changes propagate according to the number of implementations and clients |

These figures are a **structural change estimation model**, not runtime complexity `O(F × P)`. Actual cost also depends on implementation reuse, integration testing, release processes, and backward-compatibility requirements.

Why the pattern favors adding a new family: the client only needs one factory interface, and each family takes care of creating the entire suite of products. Why the pattern is costly when adding a new product type: **the factory contract expands**, forcing all concrete factories to catch up. For a library used by third parties, changing an abstract method can break compilation for external implementations.

Therefore, before choosing Abstract Factory, ask: **does the system more often add new families or add new product types?** If product types change continuously and families are unstable, consider splitting factories by responsibility groups or choosing a less constraining design.

## 6. Debugging cost when concrete objects are selected indirectly

A bug where a product renders with the wrong theme can originate from at least four different places:

1. **Wrong configuration read:** the actual runtime environment is `dark`, but the reader receives `light`, or CLI/environment variable precedence differs from expectations.
2. **Wrong mapping:** the selector receives `DARK` but instantiates `LightUiFactory` due to a branch mistake.
3. **Wrong concrete factory:** `DarkUiFactory.createCheckbox()` returns `LightCheckbox`, even though the `Checkbox` return type is valid.
4. **Wrong lifecycle:** the right factory was selected, but an old component or cache still uses products from a previous factory.

When debugging, instead of searching for all occurrences of `new DarkButton` and guessing, trace the following checkpoints:

| Breakpoint / info to inspect | Question answered |
| --- | --- |
| Configuration reader | Which source did the effective config value come from, and was it normalized? |
| Composition root / `selectFactory()` | Which concrete factory was chosen, and under what condition? |
| Client constructor | Which factory instance did the client actually receive, and what is its lifecycle? |
| `createButton()` / `createCheckbox()` | Which concrete product does the factory return? Is there any family mixing? |
| Product usage site | Does the error happen right at creation or after invoking product behavior? |

In production applications, structured logs at the composition root can record the **effective variant key** (e.g., `theme=dark`), **implementation name**, and **task/request ID** where appropriate. There is no need to log every factory call under high traffic; avoid logging API keys, tokens, or sensitive data merely to trace an instantiation decision.

With Spring or a DI container, the selection may reside in `@Bean` configuration, conditional annotations, qualifiers, or a separate registration module. In that case, check **which profile/configuration was activated**, **which bean was injected**, and whether the container holds multiple beans of the same type. DI automates wiring, but it does not eliminate the cost of understanding the dependency graph.

## 7. Forms of indirection that make designs harder to understand than necessary

| Problematic organizational pattern | Resulting cost | How to fix |
| --- | --- | --- |
| `UiFactoryProvider → UiFactoryRegistry → UiFactoryResolver → UiFactory` for two fixed themes | Must step through many layers to determine a simple branch | Use a small `switch` in the composition root when sufficiently clear |
| Each service has its own selector/`switch(theme)` | Duplicates configuration logic and risks creating two different families | Select one factory at the wiring point matching the appropriate scope |
| Factory returns `Object`, forcing the client to cast | Loses explicit type contract, increases runtime error risk | Return `Button`, `Checkbox`, or the corresponding interface |
| Client calls `GlobalServiceLocator.getFactory()` | Dependencies are hidden; hard to find the factory source and hard to test | Use constructor injection or explicit parameters |
| Every kind of object is stuffed into a `MegaFactory` | Interface bloats; changing one product forces unrelated families to change | Group only products that need to change together |
| Concrete factory selects theme, creates products, and runs business logic | Decisions are crammed into one hard-to-analyze class | Separate wiring, object creation, and business logic by responsibility |
| Factory creates a new expensive connection on every `create*()` call | Introduces hidden resource costs invisible at the client | Define lifecycle and reuse clients/connections based on actual needs |

A `FactoryProvider` or `Registry` is **not inherently wrong**: it is useful when the system has plugins, dynamic registration, or many independent variants distributed across modules. There must be a **concrete reason** for each layer of indirection, rather than adding layers merely to make the design look more generic.

## 8. How to keep the benefits while reducing reading comprehension cost

### 8.1. Make the composition root explicit

Designate one place to read configuration, select the concrete factory, and pass the instance to clients. For small apps, `Main` and a `switch` may suffice; for large systems, this may be a `bootstrap` module or dependency injection configuration. What matters is that readers know **where to start tracing**.

### 8.2. Name the real boundaries

Names such as `UiFactory`, `LightUiFactory`, `DarkUiFactory`, `Button`, and `Checkbox` convey both the **family** and the **product type**. Avoid overly generic names like `FactoryManagerImpl` or `UniversalCreator` when they add no domain meaning. Organizing packages into `ui.api`, `ui.theme.light`, `ui.theme.dark`, and `bootstrap` can help readers immediately visualize dependency direction.

### 8.3. Keep interfaces small and stable

An abstract factory should only declare products that need to be created as a compatible suite. If `AuditLogger` is completely independent of themes, putting it into `UiFactory` only increases the number of methods to implement and the cost of understanding the system.

### 8.4. Write short, helpful architectural notes

A brief note near the composition root can be enough:

```text
APP_THEME config
    -> Theme.parse
    -> UiFactorySelector
    -> LightUiFactory / DarkUiFactory
    -> DashboardRenderer(UiFactory)
```

This note is more useful than a huge class diagram when the common goal is to trace **which variant is selected at startup**. When needed, add a `variant → factory → products` matrix to verify the same-family invariant.

### 8.5. Test at decision boundaries

Valuable tests typically cover: valid configuration maps to the right concrete factory; invalid configuration is rejected; each concrete factory creates a complete set of compatible products; the client works with a fake factory. Testing this way targets **the points most likely to break when indirection is added**, rather than writing tests that merely assert `new` returns a non-null object.

## 9. When is the cost of Abstract Factory worth paying?

There is no fixed threshold such as "above three classes you must use Abstract Factory." The decision depends on the **invariants to protect** and the frequency of variant changes.

| Situation | Cost/benefit assessment |
| --- | --- |
| One product type, one single implementation, no requirement to swap families | `new`, DI, or a simple factory is usually more readable; Abstract Factory may be redundant |
| Two related product types, two themes, swapped together by config | Abstract Factory can make sense if suite consistency must be guaranteed and `switch` avoided across multiple clients |
| Multiple providers, each with its own storage, queue, and notifier | Benefits of centralized selection and compatibility testing typically increase |
| Products change independently, every combination is valid | Grouping into a family creates unnecessary constraints; revisit boundaries |
| Product types are continuously added for all providers | Every new product type forces updates to many concrete factories; consider smaller groups |
| A public library with many third-party implementations | Must carefully weigh factory interface evolution and version compatibility |

A practical evaluation should be grounded in an expected change. For instance: "If a third theme is added tomorrow, which files must change?" and "If `Tooltip` is added, how many factories must be updated?" You can run a small change experiment on a working branch to observe the impact, rather than assuming a multi-layered design is optimal just because it uses a pattern.

### A simple cost consideration

Suppose three clients all use `Button` and `Checkbox`. With direct instantiation code, adding a new theme may force updating theme-selection logic in all three places. With Abstract Factory, you typically add one concrete factory and modify one wiring site, while the three clients remain unchanged. **The savings grow as the number of clients and families increases**, especially when clients need to create the same suite of products. Conversely, if in reality there is only one client and the theme never changes, the extra classes are unlikely to yield commensurate value.

## 10. Practical scenario: reading a failing initialization flow

A reporting application has a `ReportFactory` that creates `DocumentWriter` and `ChartRenderer` for two formats, `web` and `print`. After the user selects `print`, charts still render with interactive web colors. The development team sees that the client only uses `ReportFactory` and assumes family mixing is impossible.

Do not immediately conclude that the pattern is broken. Trace step by step:

1. Was the `format` value normalized to `PRINT` at the system boundary?
2. Did the selector actually supply `PrintReportFactory` to the current job?
3. Which implementation does `PrintReportFactory.createChartRenderer()` return? Was it accidentally copied from `WebReportFactory`?
4. Did the client cache `ChartRenderer` from a previous render and reuse it after the format changed?
5. Are there tests verifying that **both products are created by the same factory** for each format?

This problem shows that Abstract Factory **concentrates decisions into fewer places**, yet maintainers still need to know where those places are. A good design should make the tracing steps above quick and clear to answer.

## 11. Cost evaluation checklist before applying

- [ ] At least two product types need to change **within the same family** based on a shared decision.
- [ ] The compatibility invariant that Abstract Factory helps protect has been identified.
- [ ] The cost of adding a **new family** has been distinguished from the cost of adding a **new product type**.
- [ ] There is a clear composition root or factory-selection site from which to start reading the initialization flow.
- [ ] Clients receive the factory only through the required contract; they are not forced to know concrete classes.
- [ ] Interface, concrete factory, and package names immediately convey each class's role.
- [ ] No intermediate `Manager`/`Resolver`/`Provider` is added without a genuine need.
- [ ] There are checks for config-to-factory mapping and checks that each factory creates the right product family.
- [ ] Lifecycles and resource initialization costs (especially network connections, SDKs, caches) are explicitly defined.
- [ ] A newcomer can trace config → factory → product → client using a short diagram or note.

**Takeaway:** Abstract Factory trades **the immediate clarity of an inline `new` call** for **the ability to swap an entire product family behind a stable contract**. Its price includes extra interfaces/concrete factories, a longer debugging path, and extra work whenever the contract gains a new product type. This cost is worth paying when the application genuinely has multiple product families that must stay consistent and needs to isolate selection decisions; otherwise, direct instantiation or a simple factory is usually easier to understand.
