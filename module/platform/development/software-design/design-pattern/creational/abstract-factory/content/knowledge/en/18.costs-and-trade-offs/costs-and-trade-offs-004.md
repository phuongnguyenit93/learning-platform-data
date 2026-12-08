# Evaluating Maintenance Costs When Product Families Evolve Unevenly

**Abstract Factory** helps client code create and use **a compatible product family** through shared interfaces. The clearest benefit appears when different variants all require a relatively stable set of product types: to add a new family, you create a new `ConcreteFactory` and its corresponding implementations.

However, in real-world projects, **product families do not necessarily evolve at the same pace or with the same requirements**. A Windows UI may need a system tray icon, whereas a Web UI has no such concept. One payment provider supports partial refunds, while another supports only full refunds. If you continually expand the same `AbstractFactory` to accommodate every capability specific to individual families, maintenance costs can outweigh the initial benefits.

This lesson belongs to the **Costs and Trade-offs** chapter of the `SOFTWARE_DESIGN_DESIGN_PATTERN_CREATIONAL_ABSTRACT_FACTORY` module, in the **Learning Abstract Factory in Design Patterns** track. The focus is on **evaluating maintenance costs when product families evolve unevenly**, ranging from source code changes, testing, and release coordination to approaches for splitting contracts. The goal is to make decisions based on actual change characteristics rather than defaulting to expanding a single shared interface.

After this lesson, you will be able to:

- Distinguish **adding a product family** from **adding a product type** and **adding a capability supported by only some families**.
- Recognize the costs incurred when a localized change forces all `ConcreteFactory` implementations to update.
- Estimate code-modification scope, test counts, and coordination overhead when families evolve at different paces.
- Propose ways to keep shared contracts stable, separate optional capabilities, or organize factories by capability groups.
- Explain the trade-offs of each option using Java examples, not merely design slogans.

## 1. Two evolution axes of Abstract Factory

Consider a UI system with three variants: **Windows**, **Web**, and **embedded devices**. Initially, all three require two shared product types:

~~~java
interface GUIFactory {
    Button createButton();
    Checkbox createCheckbox();
}
~~~

Each factory creates products suited to its corresponding environment:

| Product family | `Button` | `Checkbox` |
| --- | --- | --- |
| Windows | `WindowsButton` | `WindowsCheckbox` |
| Web | `WebButton` | `WebCheckbox` |
| Embedded | `EmbeddedButton` | `EmbeddedCheckbox` |

At this stage, `GUIFactory` is a **relatively uniform** contract: every family provides the two product types that client code actually needs.

After several development cycles, requirements start to diverge:

| Product type / capability | Windows | Web | Embedded |
| --- | --- | --- | --- |
| Button | Yes | Yes | Yes |
| Checkbox | Yes | Yes | Yes |
| OS system tray icon | Yes | No equivalent concept | No equivalent concept |
| Browser notification integration | No | Yes | No |
| Hardware button feedback | No | No | Yes |

This matrix highlights the distinction between:

1. **Shared product types**: every family has `Button` and `Checkbox`; a shared `GUIFactory` makes sense.
2. **Family-specific capabilities**: tray icons, browser notifications, or hardware feedback are not necessarily products that **every** factory must create.

Note: the term **"product family"** refers to *variants* such as Windows/Web/Embedded; the term **"product type"** refers to *abstract roles* such as `Button` or `Checkbox`. Confusing these two axes easily leads to wrong conclusions about the extensibility of Abstract Factory.

### Why is it called uneven evolution?

Unevenness can emerge in several ways:

- **Feature differences:** only some families gain new products or capabilities.
- **Release-cadence differences:** Windows already supports a new API, while Embedded must maintain an older protocol for months.
- **Usage-frequency differences:** the Web application changes UI frequently, whereas Embedded is updated rarely.
- **Environmental constraints:** a capability makes sense on one platform but does not exist on another.
- **Compatibility requirements:** one family may change its constructors or platform SDK while other families remain unchanged.

Not every difference requires modifying Abstract Factory. If Windows only changes how `WindowsButton` is drawn while still adhering to `Button`, `GUIFactory` can remain completely stable. Major costs arise when **differences are pushed up into the shared contract**.

## 2. Propagation cost when adding a method to the shared interface

Suppose the Windows team needs to add a system tray icon. A hasty approach is to add:

~~~java
interface GUIFactory {
    Button createButton();
    Checkbox createCheckbox();

    TrayIcon createTrayIcon(); // Only Windows actually needs this
}
~~~

Immediately a question arises: how will `WebFactory` and `EmbeddedFactory` implement `createTrayIcon()`?

~~~java
final class WebFactory implements GUIFactory {
    @Override
    public Button createButton() {
        return new WebButton();
    }

    @Override
    public Checkbox createCheckbox() {
        return new WebCheckbox();
    }

    @Override
    public TrayIcon createTrayIcon() {
        throw new UnsupportedOperationException(
                "System tray is unavailable on Web");
    }
}
~~~

*The snippet above is an anti-pattern example:* `TrayIcon` and the Web products are assumed to be declared; it illustrates adding a method that **does not belong to a genuinely shared contract**. The class still compiles, yet calling `createTrayIcon()` can fail at runtime. If a Java client only sees the `GUIFactory` type, it cannot tell whether every factory supports this method.

Two common workarounds also carry problems:

- Returning `null`: every caller must remember to check, inviting `NullPointerException` and weakening the return contract.
- Returning a `NoOpTrayIcon`: can silently mask an actually unsupported feature, leading users to believe the icon was displayed. Null Object is only reasonable if "doing nothing" is **defined as a valid business outcome**.

If an abstract method is added to a Java interface, implementing classes must be updated to **recompile from source**. For separately compiled modules, version mismatches may surface at runtime when calling the new method on an older implementation; API changes therefore also bring compatibility and release management overhead.

**The real cost** does not lie in three lines of new declaration, but in the classes, tests, documentation, dependencies, and maintainers pulled into a change that is irrelevant to their needs.

## 3. Identifying maintenance cost categories

When evaluating a change to `AbstractFactory`, you should not just count new lines of code. There are at least six cost categories to consider:

| Cost category | Evaluation question | Observable signs |
| --- | --- | --- |
| **Source changes** | How many factories/clients/interfaces must be edited? | A Windows feature forces changes in Web and Embedded |
| **API compatibility** | Does it change signatures implemented by older plugins or modules? | Broken builds, older adapters failing to implement the new method |
| **Regression testing** | Which families must run extra tests or update mocks? | Test doubles for every family must add an unused method |
| **Special-case branches** | How many "unsupported" branches exist? | `null`, `UnsupportedOperationException`, `instanceof`, feature flags |
| **Release coordination** | How many teams/providers must update simultaneously? | One team delays a release because another has not updated its factory |
| **Cognitive difficulty** | Must someone editing one family understand unrelated families? | Bloated interfaces, many methods used by only one platform |

A large factory is not necessarily wrong: if every variant must supply all products and has strict compatibility rules, a shared contract still provides significant value. **The issue is the actual degree of uniformity**, not the absolute method count.

### How do change costs propagate?

~~~mermaid
flowchart TD
    A["Windows needs TrayIcon"] --> B{"Add to shared GUIFactory?"}
    B -->|Yes| C["Change shared interface"]
    C --> D["Edit WebFactory / EmbeddedFactory"]
    C --> E["Edit test doubles / adapters"]
    D --> F["Add null, no-op, or throw?"]
    E --> G["Coordinated testing and release"]
    B -->|No, split capability| H["Define separate TrayIconFactory"]
    H --> I["Windows provides capability"]
    I --> J["Update tray usage sites"]
~~~

The diagram only illustrates **possible outcomes**; it does not claim splitting capabilities is always cheaper. It also has costs: additional abstractions, additional configuration, and defining where optional capabilities are consumed.

## 4. Estimating change costs instead of debating by gut feel

You can use an inventory table based on a **concrete change**. Suppose the system has three factories—Windows, Web, and Embedded—and only Windows requires the TrayIcon product.

| Activity | Extending shared `GUIFactory` | Splitting separate `TrayIconFactory` |
| --- | --- | --- |
| New interface or modifying existing one | Modify `GUIFactory` | Add a small capability interface |
| Factories needing to implement the new method | All 3 factories | Factories related to Windows |
| Test doubles/adapters for the shared interface | May have to update all | Usually leaves `GUIFactory` test doubles untouched |
| Client using tray functionality | Must check whether supported | Accepts `TrayIconFactory` only in desktop flow |
| Risk of changing shared API | Higher | Lower for `GUIFactory` |
| Cost of extra abstraction | Low initially | Adds one interface and dependency wiring path |

A **simple estimation model**, meant for reasoning rather than as a rigid formula:

\[
C_{\text{change}}
\approx C_{\text{interface}} + \sum_{i=1}^{N} C_{\text{factory},i}
+ C_{\text{tests}} + C_{\text{integration}} + C_{\text{coordination}}
\]

Where:

- \(N\) is the number of factories **actually affected**, not automatically the total number of families in the system.
- \(C_{\text{factory},i}\) includes updating the implementation, checking behavior, and handling compatibility for the \(i\)-th factory.
- \(C_{\text{tests}}\) includes contract tests, per-variant tests, and updating test doubles.
- \(C_{\text{integration}}\) includes dependency wiring, configuration, compatibility checks, and deployment.
- \(C_{\text{coordination}}\) includes aligning changes across teams and release schedules.

**Purely hypothetical numbers** to illustrate how effort is summed:

| Work item | Extending shared interface | Splitting separate capability |
| --- | ---: | ---: |
| Design, contract updates | 1 hour | 2 hours |
| Windows implementation | 3 hours | 3 hours |
| Updating Web and Embedded | 2 hours | 0 hours |
| Adjusting tests/doubles | 3 hours | 1 hour |
| Wiring client and integration checks | 2 hours | 3 hours |
| Release coordination | 2 hours | 1 hour |
| **Illustrative total estimate** | **13 hours** | **10 hours** |

These numbers are **purely illustrative**, not empirical data. In a small application, the cost of adding an interface might make splitting capabilities more expensive. However, if there are **many families** and changes happen in only a few of them, the cost of editing unrelated implementations can accumulate steadily over time.

To evaluate accurately in a real project, replace the numbers above with data from recent changes: files edited, failing tests, build-fix time, review time, dependent teams, and regression bugs. Do not infer "fewer lines of code" means "lower maintenance cost" without accounting for the contract's lifecycle.

## 5. Keep the shared core small; split capabilities supported by only some families

For the GUI example, an often suitable solution is keeping `GUIFactory` for products that **every family actually provides**, and splitting the specific part into another abstraction.

~~~java
interface GUIFactory {
    Button createButton();
    Checkbox createCheckbox();
}

interface TrayIconFactory {
    TrayIcon createTrayIcon();
}
~~~

`WindowsFactory` can implement both interfaces:

~~~java
final class WindowsFactory implements GUIFactory, TrayIconFactory {
    @Override
    public Button createButton() {
        return new WindowsButton();
    }

    @Override
    public Checkbox createCheckbox() {
        return new WindowsCheckbox();
    }

    @Override
    public TrayIcon createTrayIcon() {
        return new WindowsTrayIcon();
    }
}
~~~

Meanwhile, `WebFactory` implements only `GUIFactory`:

~~~java
final class WebFactory implements GUIFactory {
    @Override
    public Button createButton() {
        return new WebButton();
    }

    @Override
    public Checkbox createCheckbox() {
        return new WebCheckbox();
    }
}
~~~

Result:

- The common flow uses `GUIFactory`, unaffected by Windows's tray needs.
- The desktop-specific flow takes `TrayIconFactory`, requiring that capability right in its constructor signature.
- Web does not have to supply a dummy `createTrayIcon()` or throw an exception.
- When another desktop family supports tray icons, it can implement `TrayIconFactory` without modifying `GUIFactory`.

This applies the **Interface Segregation Principle**: clients depend only on the methods they need. However, **splitting contracts is not free**: it requires additional types, wiring, and deciding where capabilities may be requested. Having dozens of single-method interfaces without an independent splitting need can make the architecture harder to understand.

## 6. Self-contained Java example: shared core and Windows-only part

The example below simulates `Button`, `Checkbox`, and `TrayIcon` with strings to focus on **dependency boundaries**. All code can be placed in a single `Demo.java` file and compiled with Java 8 or newer. Only the `Demo` class is `public`; the remaining types are package-private.

~~~java
interface Button {
    String draw();
}

interface Checkbox {
    String draw();
}

interface TrayIcon {
    String description();
}

// Shared contract for all GUI families in the application.
interface GUIFactory {
    Button createButton();
    Checkbox createCheckbox();
}

// Separate contract when a platform has a system tray.
interface TrayIconFactory {
    TrayIcon createTrayIcon();
}

final class WindowsButton implements Button {
    @Override
    public String draw() {
        return "Windows button";
    }
}

final class WindowsCheckbox implements Checkbox {
    @Override
    public String draw() {
        return "Windows checkbox";
    }
}

final class WindowsTrayIcon implements TrayIcon {
    @Override
    public String description() {
        return "Windows tray icon";
    }
}

final class WebButton implements Button {
    @Override
    public String draw() {
        return "Web button";
    }
}

final class WebCheckbox implements Checkbox {
    @Override
    public String draw() {
        return "Web checkbox";
    }
}

final class WindowsFactory implements GUIFactory, TrayIconFactory {
    @Override
    public Button createButton() {
        return new WindowsButton();
    }

    @Override
    public Checkbox createCheckbox() {
        return new WindowsCheckbox();
    }

    @Override
    public TrayIcon createTrayIcon() {
        return new WindowsTrayIcon();
    }
}

final class WebFactory implements GUIFactory {
    @Override
    public Button createButton() {
        return new WebButton();
    }

    @Override
    public Checkbox createCheckbox() {
        return new WebCheckbox();
    }
}

// Common client knows only the products supported by all families.
final class Screen {
    private final GUIFactory factory;

    Screen(GUIFactory factory) {
        this.factory = factory;
    }

    void show() {
        System.out.println(factory.createButton().draw());
        System.out.println(factory.createCheckbox().draw());
    }
}

// Specialized client operates only when tray capability is available.
final class DesktopTrayService {
    private final TrayIconFactory trayFactory;

    DesktopTrayService(TrayIconFactory trayFactory) {
        this.trayFactory = trayFactory;
    }

    void start() {
        System.out.println(trayFactory.createTrayIcon().description());
    }
}

enum Platform {
    WINDOWS, WEB
}

public final class Demo {
    private static void showScreen(GUIFactory factory) {
        new Screen(factory).show();
    }

    public static void main(String[] args) {
        Platform platform = Platform.WINDOWS;

        switch (platform) {
            case WINDOWS:
                WindowsFactory windows = new WindowsFactory();
                showScreen(windows);
                new DesktopTrayService(windows).start();
                break;
            case WEB:
                showScreen(new WebFactory());
                break;
            default:
                throw new IllegalArgumentException("Unknown platform");
        }
    }
}
~~~

With `Platform.WINDOWS`, simulated output:

~~~text
Windows button
Windows checkbox
Windows tray icon
~~~

With `Platform.WEB`, output:

~~~text
Web button
Web checkbox
~~~

The shared `Screen` code needs no `if (platform == WINDOWS)`, does not depend on `TrayIconFactory`, and does not handle nonexistent products. Platform selection lives in `Demo.main()`, the **composition root**; only the Windows flow creates `DesktopTrayService`.

In return, `Demo.main()` has platform-specific wiring code. That is an **intentional cost at the initialization boundary**, avoiding special-case conditionals inside every screen. If the number of platforms grows large, you can split the composition root or use DI/configuration; there is no rush to create a giant monolithic coordinator class.

## 7. What if the interface cannot be split immediately?

In projects with long-lived published APIs, contract changes must account for versioning and existing clients. Several transition approaches exist:

### 7.1. Adapter for legacy versions

If a `LegacyGUIFactory` is widely used across modules, you can keep the old interface and create an adapter to the new contract. Update only the clients that are ready, without forcing every plugin to update at once. The cost is an extra intermediate class and testing the mapping between the two contracts.

### 7.2. Selective interface extension

If **every desktop factory** must genuinely have a tray icon while Web does not, you can declare:

~~~java
interface GUIFactory {
    Button createButton();
    Checkbox createCheckbox();
}

interface DesktopGUIFactory extends GUIFactory {
    TrayIcon createTrayIcon();
}
~~~

Desktop clients accept `DesktopGUIFactory`; general clients accept `GUIFactory`. This interface-inheritance approach fits when the **"desktop" taxonomy is stable** and every member fully implements the extended contract. If some desktops do not support tray icons, use a separate capability like `TrayIconFactory` from the previous section instead of forcing every desktop to fake support.

### 7.3. Optional capabilities or feature lookup

Some plugin systems require runtime capability discovery. They may provide mechanisms like `supportsFeature(...)` or a separate capability registry. This helps when plugins are installed and upgraded independently, yet introduces version-negotiation rules, missing-capability handling, and compatibility testing. Avoid turning every business call into a chain of `if (supports...)` when selection can be placed at the orchestration boundary.

### 7.4. Default values and `default` methods

Java allows interfaces to have `default` methods, which can reduce mandatory compile-time changes in some cases. However:

~~~java
interface GUIFactory {
    Button createButton();
    Checkbox createCheckbox();

    default TrayIcon createTrayIcon() {
        throw new UnsupportedOperationException("No tray support");
    }
}
~~~

This merely **provides a default implementation**; it **does not turn tray support into a shared capability** and still leaves runtime error risk. Use defaults when the default behavior is genuinely valid and useful for all non-overriding implementations, not to mask design differences.

## 8. Uneven changes: not every case requires splitting factories

| Evolution | Cost with current Abstract Factory | Consideration |
| --- | --- | --- |
| Windows changes how `Button` renders, but the `Button` interface stays unchanged | Mostly editing the Windows implementation and related tests | **Keep shared GUIFactory** |
| Adding a new family, e.g. macOS, which also has `Button` and `Checkbox` | Add products and `MacFactory` | **Abstract Factory fits** |
| Only Windows needs `TrayIcon` | Adding to shared factory creates dummy methods | **Split capability or specialized factory** |
| Web adds an animation API to `WebButton` not needed by common clients | Does not necessarily affect `GUIFactory` | Keep separate API or small abstraction at the usage site |
| All families need to add `TextField` | Must update every concrete factory and contract test | **Extending GUIFactory may be reasonable** |
| An old plugin has not upgraded to the new protocol | Must consider compatibility and deployment | Adapter, versioned contract, or capability negotiation |
| Two families share fewer and fewer product types | Shared contract loses meaning; many exception-handling branches | Consider **re-partitioning family boundaries** |

The decision point is the **stability of the shared set of product types**. A new family can be easy to add to Abstract Factory; a new product used by only one family is an entirely different kind of change.

## 9. How should testing change when capabilities are split?

A contract test suite for the shared core should run against **all factories implementing `GUIFactory`**:

~~~java
// Illustrative snippet using JUnit Jupiter 5;
// assumes types from the Demo.java example are accessible from the test.
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class FactoryContractTest {
    private void assertCoreProducts(GUIFactory factory) {
        assertNotNull(factory.createButton());
        assertNotNull(factory.createCheckbox());
    }

    @Test
    void windowsHasCoreProducts() {
        assertCoreProducts(new WindowsFactory());
    }

    @Test
    void webHasCoreProducts() {
        assertCoreProducts(new WebFactory());
    }

    @Test
    void windowsHasTrayCapability() {
        TrayIconFactory trayFactory = new WindowsFactory();
        assertNotNull(trayFactory.createTrayIcon());
    }
}
~~~

In a real codebase, contract tests should also verify **behavior** (buttons and checkboxes render according to their family's criteria), resources, and compatibility rules. The `assertNotNull` assertions above merely illustrate how to **partition test scope**:

- **Shared** tests apply to every `GUIFactory`.
- **Tray** tests apply only to implementations of `TrayIconFactory`.
- When a new Web-only capability arrives, add tests for that capability without forcing Windows/Embedded to fake-implement it.

If there are many concrete factories, you can use JUnit parameterized tests or contract test inheritance to avoid duplication. Regardless of organization, every factory added to the system must still be **registered and run against the shared contract tests**; you cannot rely solely on a class implementing an interface to infer that its products belong to the right family.

## 10. Process for evaluating maintenance cost on a real change

When receiving a request to add a feature for one variant, you can follow this process:

1. **Draw the capability matrix:** list product types/capabilities per family; mark each as mandatory, optional, or not applicable.
2. **Mark the scope of the new feature:** how many families actually need the change; is this a new product or just an internal change to an existing implementation?
3. **Trace public contracts:** list the interfaces, concrete factories, adapters, plugins, dependency injection bindings, and clients affected by each option.
4. **Count exception branches:** locate places that would have to return `null`, throw exceptions, provide default overrides, or check platforms solely to satisfy the shared interface.
5. **Estimate testing/release effort:** shared tests, specialized tests, mocks, compatibility with independently deployed modules, and the teams owning those modules.
6. **Compare at least two options:** extending the shared interface vs. splitting capabilities; if there is only one product type, consider a simple factory or DI.
7. **State assumptions and risks explicitly:** for example, "tray will exist only on desktop", "Web is expected to add non-tray notifications", "the Embedded module is released only quarterly".
8. **Choose the option with a reasonable overall change cost:** balance immediate effort with future extensibility; do not optimize for the fewest classes.

Track a few metrics **across multiple changes** rather than relying on a single measurement:

| Metric | How to collect | Meaning |
| --- | --- | --- |
| Concrete factories modified per feature | Compare diffs of similar change requests | Change propagation breadth |
| Ratio of factory methods unsupported by a family | Count methods returning `null`/throwing/no-op | Sign that the interface is losing uniformity |
| Test doubles modified alongside the interface | Diff in test directories or build stats | Cost of maintaining the shared contract |
| Platform/provider branches in clients | Code review, contextual search | Degree of variant-selection leakage |
| Mandatory coordinated deployments | Release/module dependency records | Cross-team synchronization risk |
| Regressions caused by wrong product family | Test failures/issue tracking | Quality of preserving compatibility rules |

These metrics are **decision-support tools**, not universal thresholds for all projects. A project with three providers and centralized releases differs greatly from an ecosystem of dozens of independently upgraded plugins.

## 11. Trade-offs to state explicitly when choosing an architecture

**Keeping one large Abstract Factory** has the advantage that clients see a single unified creation point and teams read the same contract. It works well when all families fully support all products and have strong compatibility requirements. Costs rise when many methods belong to only a few families.

**Splitting multiple capability-based factories** avoids forcing unrelated families to update. In return, the number of interfaces and configuration points increases; the team must manage relationships among capabilities, how dependencies are supplied, and where they are wired.

**Using a simple factory or DI** can save effort if the application does not truly have multiple product types that must go together. When objects are only loosely related, bundling them into an Abstract Factory creates artificial coupling.

**Accepting a centralized variant-selection layer** is usually still reasonable. Avoid the ideal of "zero `if` statements anywhere": the goal is keeping business code from knowing every variant, while the configuration boundary is allowed to decide which concrete factory to use.

When product families diverge too far, sometimes **the family partitioning itself must change**. For example, "Desktop" is not a homogeneous family if some desktops lack a system tray; at that point, tray capability can become an independent dependency.

## 12. Analysis exercises

### Exercise A — A feature existing in only one family

`GUIFactory` currently has `createButton()` and `createCheckbox()` for Windows/Web. The Web team needs to add `createBrowserNotification()`, yet Windows has no concept of this.

Identify:

1. If added to `GUIFactory`, which classes must change even though they do not use the new product?
2. How would returning `null` in `WindowsFactory` affect the contract?
3. What benefits does a separate `BrowserNotificationFactory` provide, and where does the new configuration cost reside?

### Exercise B — A new feature needed by all families

Windows, Web, and Embedded must all support a shared `TextField` type. Analyze why adding `createTextField()` to `GUIFactory` may be right in this case, even though all three concrete factories must be modified. List the tests to add to verify products from every family.

### Exercise C — Estimation model

A system has six concrete factories. A change is needed in only two families. Suppose each factory modified takes an average of 1.5 hours, and the two options have fixed costs (design + integration) of 2 hours for the shared interface and 7 hours for the separate capability, respectively. **Counting only these items**:

- Option editing all six factories: `2 + 6 × 1.5 = 11 hours`.
- Option editing the two affected factories: `7 + 2 × 1.5 = 10 hours`.

Under these assumptions, the second option is 1 hour lower. Add testing, release, and compatibility-risk costs to see whether the choice changes. The exercise has no "universal answer" outside using real project data.

### Exercise D — Signs of over-splitting

A team creates seven different factory interfaces, each with one method, even though all families fully support all products and they are always created/deployed together. Explain the new costs introduced by splitting and when to consider consolidating back into a single contract creating consistent product families.

## 13. Decision checklist for architects and maintainers

- [ ] Distinguished **product family** from **product type** when discussing extensibility.
- [ ] Built a matrix of shared and specialized capabilities per family.
- [ ] Determined whether the new requirement truly involves all families or only a subset.
- [ ] Avoided adding a method to the shared interface if most implementations can only return `null`, throw, or provide a meaningless no-op.
- [ ] Accounted for source-editing, API-compatibility, testing, mocking, release, and team-coordination costs.
- [ ] Compared keeping the shared interface against splitting capabilities / extended interfaces / suitable adapters.
- [ ] Common clients depend only on products that every family commits to providing.
- [ ] Specialized clients receive dependencies describing the exact capabilities they need.
- [ ] Each factory has shared contract tests; specialized capabilities have dedicated tests.
- [ ] Documented assumptions regarding release cadence, compatibility, and future needs.

**Core point:** Abstract Factory saves maintenance costs when **the contract for shared product types is sufficiently stable** and the application needs to switch between compatible families. When families evolve unevenly, evaluate **the cost of changes propagating to unrelated implementations**. Keep the shared core genuinely shared, split specialized capabilities when justified, and measure the impact scope of each option before expanding the design.
