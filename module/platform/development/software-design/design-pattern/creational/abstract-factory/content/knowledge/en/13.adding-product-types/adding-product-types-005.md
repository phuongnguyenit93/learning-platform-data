# Considering Capability-Based Factory Splitting When Some Families Do Not Support a New Product

In **Abstract Factory**, a shared interface declares methods for creating **related product types**; each concrete factory creates a **compatible product family**. This design is very convenient when adding *a new variant* with all existing product types. However, when adding *a new product type*, the situation is quite different: if you add a method to the Abstract Factory, all existing concrete factories must confront the new contract.

The problem becomes especially clear when the new product only makes sense for **some families**. For example, an application running on Windows, macOS, and browsers all need buttons and checkboxes; yet only desktop builds use an **operating system native menu bar**. If you force the Web factory to create a native menu bar, you end up inventing "unsupported" behavior, weakening the contract and increasing maintenance burden.

This lesson belongs to the **Adding Product Types** chapter of the `SOFTWARE_DESIGN_DESIGN_PATTERN_CREATIONAL_ABSTRACT_FACTORY` module, in the **Learning about Abstract Factory in Design Patterns** track. The goal is to provide a systematic way of thinking: **when to keep a shared factory, when to split interfaces by capability, and how to still preserve product-family consistency**.

After this lesson, you will be able to:

- Distinguish **adding a family**, **adding a product type**, and **adding a capability present in only some families**.
- Recognize why returning `null` or throwing `UnsupportedOperationException` in a shared factory is often a symptom of a poorly bounded contract.
- Compare two splitting approaches: **independent capability factories** and **specialized factory interfaces extending a shared interface**.
- Write Java so client code requests only the capabilities it actually uses.
- Identify the risk of mixing products from two variants when splitting factories and how to prevent it.
- Plan changes to interfaces, composition root, and unit tests when upgrading a live system.

## 1. Clarifying the three dimensions of change

Consider the initial design:

~~~java
interface GUIFactory {
    Button createButton();
    Checkbox createCheckbox();
}
~~~

The application has three concrete factories: `WindowsGUIFactory`, `MacGUIFactory`, and `WebGUIFactory`.

| Change | Example | Typical impact |
| --- | --- | --- |
| **Add a product family** | Add Linux with `LinuxButton` and `LinuxCheckbox` | Add implementations and a concrete factory; `GUIFactory` signature can stay unchanged |
| **Add a shared product type** | Every platform needs `TextField` | Add `createTextField()` and implement in every concrete factory |
| **Add a capability for a subset** | Windows/macOS need `NativeMenuBar`, Web has no equivalent product | Re-examine factory boundaries; do not necessarily extend `GUIFactory` |

Do not conflate **product family** with **product type**. In the example, Windows/macOS/Web are *families*; `Button`, `Checkbox`, and `NativeMenuBar` are *types*. A system evolves unevenly when families no longer support the exact same set of product types.

### The capability matrix is the starting point

| Product-creation capability | Windows | macOS | Web |
| --- | :---: | :---: | :---: |
| `Button` | Yes | Yes | Yes |
| `Checkbox` | Yes | Yes | Yes |
| `NativeMenuBar` | Yes | Yes | Not applicable |

**"Not applicable"** differs from **"not yet implemented"**:

- *Not yet implemented*: the platform must provide the product under the contract, but the team has not written the code yet; treat it as unfinished work.
- *Not applicable*: the platform has no equivalent product concept and clients on that platform do not need it; do not force an implementation to fake functionality just to satisfy a signature.

Before editing an interface, the team must agree on whether a "not applicable" cell is truly a missing capability, or whether the product can be redefined at a higher abstraction level that **every family can meaningfully support**.

## 2. What happens if you just add the method to `GUIFactory`?

Try extending the shared contract:

~~~java
interface GUIFactory {
    Button createButton();
    Checkbox createCheckbox();
    NativeMenuBar createNativeMenuBar();
}
~~~

Windows and macOS can create real products, but `WebGUIFactory` has to pick one of the following:

~~~java
// Option 1: return null
@Override
public NativeMenuBar createNativeMenuBar() {
    return null;
}

// Option 2: throw an exception when called
@Override
public NativeMenuBar createNativeMenuBar() {
    throw new UnsupportedOperationException("No native menu bar on Web");
}

// Option 3: return a dummy product that does nothing
@Override
public NativeMenuBar createNativeMenuBar() {
    return new NoOpNativeMenuBar();
}
~~~

The snippets above are **three separate illustrative alternatives**, not three methods placed side by side in the same class. `NoOpNativeMenuBar` is a hypothetical class.

| Handling approach | Risk |
| --- | --- |
| Return `null` | Callers expecting a product must check for `null` everywhere; prone to `NullPointerException` |
| Throw `UnsupportedOperationException` | Interface advertises a method that one concrete factory does not support; errors shift from compile time to runtime |
| Return a no-op object | May report success even though the feature does not work, hiding bugs in the user experience |
| Try to create a similar Web product | Risks substituting the wrong semantics: an in-page HTML menu is not necessarily equivalent to an OS *native* menu bar |

**Not every no-op is wrong.** If a product contract **intentionally** defines an operation as optional and doing nothing is a valid outcome, a Null Object can be helpful. Yet for the requirement "initialize an operating system native menu bar," a dummy object usually fails to meet what clients expect.

Adding an abstract method to an interface also triggers changes beyond runtime code: existing factories, adapters, test fakes, API documentation, and independently compiled plugins may need upgrading. In Java, legacy implementing classes lacking the new method can cause compatibility issues when the method is called at runtime; evaluate according to actual packaging/release practices.

**Core question**: "Does every `GUIFactory` implementation commit to creating a meaningful `NativeMenuBar`?" If the answer is *no*, consider splitting contracts by capability.

## 3. Option A — Split out an independent capability factory

Keep the shared product portion unchanged:

~~~java
interface GUIFactory {
    Button createButton();
    Checkbox createCheckbox();
}

interface NativeMenuBarFactory {
    NativeMenuBar createNativeMenuBar();
}
~~~

Families capable of creating a native menu can implement **both interfaces**:

~~~java
final class WindowsGUIFactory implements GUIFactory, NativeMenuBarFactory {
    @Override
    public Button createButton() {
        return new WindowsButton();
    }

    @Override
    public Checkbox createCheckbox() {
        return new WindowsCheckbox();
    }

    @Override
    public NativeMenuBar createNativeMenuBar() {
        return new WindowsNativeMenuBar();
    }
}
~~~

Meanwhile, Web only needs the contract that fits it:

~~~java
final class WebGUIFactory implements GUIFactory {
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

Product types such as `WindowsButton`, `WebCheckbox`, `NativeMenuBar`, etc. will be fully defined in the self-contained example below. This snippet first illustrates **how to organize the interfaces**.

Common screen code depends on `GUIFactory`. Components dedicated to the native menu depend on `NativeMenuBarFactory`:

~~~java
final class NativeMenuController {
    private final NativeMenuBarFactory menuFactory;

    NativeMenuController(NativeMenuBarFactory menuFactory) {
        this.menuFactory = menuFactory;
    }

    void openMenu() {
        NativeMenuBar menu = menuFactory.createNativeMenuBar();
        menu.show();
    }
}
~~~

**Benefits:** families without native menu bar support do not have to implement dummy methods. Shared client code sees only methods that all families satisfy; specialized code declares the capabilities it needs right in its constructor.

**Important trade-off:** if the composition root passes `new WindowsGUIFactory()` to the screen and `new MacGUIFactory()` to `NativeMenuController`, a Windows screen could be paired with a macOS menu. Two separate interfaces **do not automatically guarantee** that dependencies come from the same family. The team must enforce pairing rules at initialization, in DI configuration, or via an explicit "bundle" object.

## 4. Option B — Create an interface for a subset of families sharing a capability

If the entire **desktop** group needs buttons, checkboxes, and a native menu bar, you can express the broader contract using an **extended interface**:

~~~java
interface GUIFactory {
    Button createButton();
    Checkbox createCheckbox();
}

interface DesktopGUIFactory extends GUIFactory {
    NativeMenuBar createNativeMenuBar();
}
~~~

Then:

~~~java
final class WindowsGUIFactory implements DesktopGUIFactory {
    @Override
    public Button createButton() {
        return new WindowsButton();
    }

    @Override
    public Checkbox createCheckbox() {
        return new WindowsCheckbox();
    }

    @Override
    public NativeMenuBar createNativeMenuBar() {
        return new WindowsNativeMenuBar();
    }
}
~~~

`MacGUIFactory` also implements `DesktopGUIFactory`, while `WebGUIFactory` **only implements `GUIFactory`**.

Thanks to `DesktopGUIFactory`, desktop screens can create all three product types through **a single factory**:

~~~java
final class DesktopScreen {
    private final DesktopGUIFactory factory;

    DesktopScreen(DesktopGUIFactory factory) {
        this.factory = factory;
    }

    void show() {
        factory.createButton().render();
        factory.createCheckbox().render();
        factory.createNativeMenuBar().show();
    }
}
~~~

With this design, `new DesktopScreen(new WebGUIFactory())` **does not compile**: `WebGUIFactory` does not implement `DesktopGUIFactory`. This is the benefit of expressing mandatory capabilities through **the type system**, rather than letting clients call a method and wait for `UnsupportedOperationException`.

On the other hand, this binds the **desktop capability set** to one abstraction. It works when that is a meaningful and stable grouping, and works poorly if in practice some desktop platforms lack native menus or the application only needs a menu without the other components.

### When to choose A vs. when to choose B?

| Criterion | Independent capability factory | Specialized inherited interface |
| --- | --- | --- |
| Independence of the new capability | High; can be used standalone | Tied to the specialized group's contract |
| Client needing only the native menu bar | Receives `NativeMenuBarFactory` | May have to accept `DesktopGUIFactory`, broader than needed |
| Client needing button, checkbox, and menu of the same family simultaneously | Composition root must pair consistently | One `DesktopGUIFactory` supplies the whole suite |
| A non-desktop family that still has a native menu bar | Easy to implement the capability | Naming/classifying as `DesktopGUIFactory` may be inaccurate |
| Management overhead | Adds an interface and dependency wiring | Adds an interface hierarchy and requires defining which families belong to the group |

The two approaches are not mutually exclusive: you can create `NativeMenuBarFactory` separately and then declare `DesktopGUIFactory extends GUIFactory, NativeMenuBarFactory`. That way **clients needing only menus** take the smaller interface, while **clients needing the complete desktop suite** take a stronger combined contract.

## 5. Combined approach: splitting capabilities while preserving family consistency

A fairly flexible design:

~~~java
interface GUIFactory {
    Button createButton();
    Checkbox createCheckbox();
}

interface NativeMenuBarFactory {
    NativeMenuBar createNativeMenuBar();
}

interface DesktopGUIFactory extends GUIFactory, NativeMenuBarFactory {
    // Inherits all three methods; no need to redeclare.
}
~~~

This is **a combined contract**, not a third version adding extra product types. Each interface has a clear role:

- `GUIFactory`: the baseline part used across all platforms.
- `NativeMenuBarFactory`: a platform-dependent capability that can be used standalone.
- `DesktopGUIFactory`: a promise that one factory can create **an entire desktop product family** consisting of all three types.

~~~mermaid
classDiagram
    class GUIFactory {
        <<interface>>
        +createButton() Button
        +createCheckbox() Checkbox
    }
    class NativeMenuBarFactory {
        <<interface>>
        +createNativeMenuBar() NativeMenuBar
    }
    class DesktopGUIFactory {
        <<interface>>
    }
    class WindowsGUIFactory
    class MacGUIFactory
    class WebGUIFactory
    GUIFactory <|-- DesktopGUIFactory
    NativeMenuBarFactory <|-- DesktopGUIFactory
    DesktopGUIFactory <|.. WindowsGUIFactory
    DesktopGUIFactory <|.. MacGUIFactory
    GUIFactory <|.. WebGUIFactory
~~~

When all three products from one variant are needed, the client receives only **one** `DesktopGUIFactory`. This reduces the risk of mixing a Windows button with a Mac native menu by miswiring two independent factories. Still, the type contract **cannot prevent a buggy implementation** (e.g., `WindowsGUIFactory.createNativeMenuBar()` returning a Mac object); unit tests must verify compatibility rules.

## 6. Complete Java example, runnable on Java 8+

To observe this yourself, place the entire snippet below into `Demo.java` and run with JDK 8 or later. The example simulates GUI products with strings; no external UI library is needed. Only `Demo` is declared `public`, so the other classes can reside in the same file. The code snippets in Sections 2–5 are **illustrative alternatives** and should not be merged into this file because their interface names collide.

~~~java
import java.util.Objects;

enum Platform {
    WINDOWS, MAC, WEB
}

interface Button {
    Platform platform();
    String render();
}

interface Checkbox {
    Platform platform();
    String render();
}

interface NativeMenuBar {
    Platform platform();
    String show();
}

interface GUIFactory {
    Button createButton();
    Checkbox createCheckbox();
}

interface NativeMenuBarFactory {
    NativeMenuBar createNativeMenuBar();
}

interface DesktopGUIFactory extends GUIFactory, NativeMenuBarFactory {
}

final class WindowsButton implements Button {
    @Override
    public Platform platform() {
        return Platform.WINDOWS;
    }

    @Override
    public String render() {
        return "Windows Button";
    }
}

final class WindowsCheckbox implements Checkbox {
    @Override
    public Platform platform() {
        return Platform.WINDOWS;
    }

    @Override
    public String render() {
        return "Windows Checkbox";
    }
}

final class WindowsNativeMenuBar implements NativeMenuBar {
    @Override
    public Platform platform() {
        return Platform.WINDOWS;
    }

    @Override
    public String show() {
        return "Windows native menu bar";
    }
}

final class MacButton implements Button {
    @Override
    public Platform platform() {
        return Platform.MAC;
    }

    @Override
    public String render() {
        return "macOS Button";
    }
}

final class MacCheckbox implements Checkbox {
    @Override
    public Platform platform() {
        return Platform.MAC;
    }

    @Override
    public String render() {
        return "macOS Checkbox";
    }
}

final class MacNativeMenuBar implements NativeMenuBar {
    @Override
    public Platform platform() {
        return Platform.MAC;
    }

    @Override
    public String show() {
        return "macOS native menu bar";
    }
}

final class WebButton implements Button {
    @Override
    public Platform platform() {
        return Platform.WEB;
    }

    @Override
    public String render() {
        return "Web Button";
    }
}

final class WebCheckbox implements Checkbox {
    @Override
    public Platform platform() {
        return Platform.WEB;
    }

    @Override
    public String render() {
        return "Web Checkbox";
    }
}

final class WindowsGUIFactory implements DesktopGUIFactory {
    @Override
    public Button createButton() {
        return new WindowsButton();
    }

    @Override
    public Checkbox createCheckbox() {
        return new WindowsCheckbox();
    }

    @Override
    public NativeMenuBar createNativeMenuBar() {
        return new WindowsNativeMenuBar();
    }
}

final class MacGUIFactory implements DesktopGUIFactory {
    @Override
    public Button createButton() {
        return new MacButton();
    }

    @Override
    public Checkbox createCheckbox() {
        return new MacCheckbox();
    }

    @Override
    public NativeMenuBar createNativeMenuBar() {
        return new MacNativeMenuBar();
    }
}

final class WebGUIFactory implements GUIFactory {
    @Override
    public Button createButton() {
        return new WebButton();
    }

    @Override
    public Checkbox createCheckbox() {
        return new WebCheckbox();
    }
}

// Shared client uses exactly the two common product types.
final class CommonScreen {
    private final GUIFactory factory;

    CommonScreen(GUIFactory factory) {
        this.factory = Objects.requireNonNull(factory, "factory");
    }

    void show() {
        Button button = Objects.requireNonNull(
                factory.createButton(), "button");
        Checkbox checkbox = Objects.requireNonNull(
                factory.createCheckbox(), "checkbox");
        System.out.println(button.render());
        System.out.println(checkbox.render());
    }
}

// Desktop client requires all three products from the same family.
final class DesktopScreen {
    private final DesktopGUIFactory factory;

    DesktopScreen(DesktopGUIFactory factory) {
        this.factory = Objects.requireNonNull(factory, "factory");
    }

    void show() {
        new CommonScreen(factory).show();
        NativeMenuBar menu = Objects.requireNonNull(
                factory.createNativeMenuBar(), "nativeMenuBar");
        System.out.println(menu.show());
    }
}

public final class Demo {
    public static void main(String[] args) {
        new DesktopScreen(new WindowsGUIFactory()).show();
        new DesktopScreen(new MacGUIFactory()).show();
        new CommonScreen(new WebGUIFactory()).show();
    }
}
~~~

**Expected output:**

~~~text
Windows Button
Windows Checkbox
Windows native menu bar
macOS Button
macOS Checkbox
macOS native menu bar
Web Button
Web Checkbox
~~~

Note:

1. `CommonScreen` knows only `GUIFactory` and does not need to interact with native menus.
2. `DesktopScreen` takes `DesktopGUIFactory`, so its parameter type expresses the requirement "all three product types are supported together."
3. `WebGUIFactory` does not have a `createNativeMenuBar()` method and is not forced to write a dummy implementation.
4. `Platform platform()` on products is an illustrative API for unit tests to observe product family origin. Real systems may verify via behavior or another contract.
5. `render()` and `show()` return simulated strings; they do not draw a real UI.

### Where to place the factory selection point?

The example `Demo.main()` directly instantiates three cases for illustration. In a real application, the composition root can read OS configuration, profile, or request context and select the factory. Only the desktop branch constructs `DesktopScreen`; the Web branch constructs `CommonScreen`. Capability detection and dependency provisioning belong **at the initialization boundary**; do not scatter `if (platform == ...)` inside individual buttons or screens.

If variants change at runtime, you must determine the lifecycle and where to swap factories: choosing once at startup cannot reflect per-request changes.

## 7. Revisiting substitution and interface segregation principles

Two design principles explain why this solution is helpful:

**Interface Segregation Principle (ISP).** Clients should depend only on the methods they actually need. A Web screen that does not use a native menu bar has no reason to depend on a `GUIFactory` that forces that method upon it.

**Liskov Substitution Principle (LSP).** If a factory is presented as an implementation of a contract allowing clients to create a native menu bar, clients have reason to expect that call to work as specified. A `WebGUIFactory` that always throws an exception for a method advertised as a normal capability can violate substitutability expectations. If from the start **the public contract documents the method as optional** and specifies clear handling rules, the assessment differs; do not label something an LSP violation while ignoring the contract's terms.

Segregated interfaces help **express capability boundaries at compile time**, yet they do not replace all runtime checks: for instance, a factory could still create a wrong-variant product or return `null`, and the Java type system will not catch that automatically.

## 8. Avoiding two extremes when extending factories

### Extreme A: stuffing every capability into a single interface

~~~java
interface EverythingGUIFactory {
    Button createButton();
    Checkbox createCheckbox();
    NativeMenuBar createNativeMenuBar();
    // Plus many methods supported by only a few platforms...
}
~~~

The usual result is factories bloated with dummy methods, numerous feature-check branches, and oversized test doubles. Every time a family-specific product type is added, all implementations must be updated.

### Extreme B: splitting every product into its own factory regardless of family relationships

~~~java
interface ButtonFactory {
    Button createButton();
}

interface CheckboxFactory {
    Checkbox createCheckbox();
}

interface NativeMenuBarFactory {
    NativeMenuBar createNativeMenuBar();
}
~~~

If every screen needs buttons and checkboxes **that must share the same platform**, over-splitting forces the assembly layer to preserve that relationship manually. A shared `GUIFactory` for a product set that genuinely always travels together remains useful.

Therefore, the goal is not *as few* or *as many* factories as possible, but rather that **each contract expresses a meaningful capability set for the clients that use it**.

## 9. Decision workflow when a new product is requested

When someone proposes adding `createNewProduct()` to an Abstract Factory, proceed as follows:

1. **Define the new product by behavioral requirements.** What must it do? Does it mean the same thing across all families, or is it a platform-specific feature?
2. **Build a product × family matrix.** For each family, mark "can create," "planned to create," "not applicable," or "undetermined." Do not guess from class names or platforms.
3. **Identify what clients need.** Which clients use the new product type? Do those clients also need the shared products and require them to belong to the same family?
4. **Verify whether optionality is real.** If the product can be absent, is the client allowed to operate without it? Is "absent" a valid case or a configuration error?
5. **Compare extending the shared interface vs. splitting capabilities.** Count how many concrete factories, adapters, test doubles, DI configs, and initialization sites must change.
6. **Evaluate how same-family pairing is preserved.** If splitting into two independent factories, decide how to enforce Windows-with-Windows and Mac-with-Mac. If a combined contract is needed, consider an inherited specialized interface.
7. **Specify the migration path.** Does the system have external plugins/clients needing version staging? Can the old interface be kept while clients migrate gradually?
8. **Write tests against the new contract.** Shared factories must still satisfy shared products; factories supporting the new capability need dedicated tests and suite-consistency tests.

A decision flowchart:

~~~mermaid
flowchart TD
    A["Need to add a product type"] --> B{"Do all families provide this product under the same contract?"}
    B -->|Yes| C["Consider adding method to shared Abstract Factory"]
    B -->|No| D{"Is this a meaningful capability for a specific subset of families?"}
    D -->|Yes| E["Split capability into a separate interface"]
    E --> F{"Do clients need both the new capability and shared products from the same family?"}
    F -->|Yes| G["Consider a combined interface extending both"]
    F -->|No| H["Inject the small capability interface"]
    D -->|Unclear| I["Clarify requirements and product equivalence"]
    C --> J["Evaluate how many factories/tests/APIs must update"]
    G --> J
    H --> J
~~~

No branch automatically leads to a single structure. A small app with two variants typically has different configuration overhead than a plugin ecosystem with dozens of independently released providers.

## 10. Comparing change cost with a hypothetical scenario

Suppose there are **five** GUI families, yet only **two** support a native menu bar. Three directions are worth weighing:

| Direction | Main work | Characteristic cost/risk |
| --- | --- | --- |
| Add `createNativeMenuBar()` to `GUIFactory` | Update the interface and all 5 concrete factories | 3 non-applicable factories still must handle the method; clients must understand the exception |
| Split out `NativeMenuBarFactory` separately | Add interface, update 2 supporting families and client wiring | Must preserve same-family factory pairing if a client takes two separate dependencies |
| Split capability and add combined `DesktopGUIFactory` | Add two small interfaces, update 2 supporting families, pass right type to desktop clients | Adds an abstraction layer and requires clear conventions for what "desktop" means |

**The number of involved factories is a starting indicator, not total cost.** You can approximate:

\[
C_{\text{change}} \approx C_{\text{API}}
  + \sum C_{\text{affected factory}}
  + C_{\text{tests}}
  + C_{\text{integration}}
  + C_{\text{release}}
\]

The cost `C_{\text{API}}` covers contract design/migration; the sum `C_{\text{affected factory}}` covers writing, updating mocks, and verifying implementations; `C_{\text{integration}}` covers wiring, DI, and same-family pairing; `C_{\text{release}}` covers version/module coordination if applicable.

**Hypothetical illustrative figures**, not measured benchmarks:

| Work item | Shared extension | Capability split + combined interface |
| --- | ---: | ---: |
| Contract design | 1 hour | 3 hours |
| Update supporting factories (2 families) | 4 hours | 4 hours |
| Update non-supporting factories (3 families) | 3 hours | 0 hours |
| Tests and test doubles | 3 hours | 2 hours |
| Adjust initialization sites | 1 hour | 2 hours |
| **Hypothetical total** | **12 hours** | **11 hours** |

A one-hour difference is not enough to generalize across all projects. If families continue diverging, the cost of modifying the shared interface may repeat in future iterations. Conversely, if most families are about to support the new product, splitting may merely complicate the architecture. Record your assumptions and update them as real change data emerges.

## 11. Alternatives to consider

### 11.1. Every family has an equivalent capability at a higher abstraction level

Sometimes the name `NativeMenuBar` is overly tied to desktop. If the actual requirement is "provide a primary navigation anchor," both Web and desktop can provide a `NavigationComponent` in different forms. Then **every family** can meaningfully implement a shared product type.

However, do not rename things just to force very different behaviors into one interface. You must demonstrate that clients can use `NavigationComponent` without writing lots of `instanceof` checks or platform branches.

### 11.2. Only one client needs the capability, not the entire product suite

If a dedicated service for creating native menus only needs `NativeMenuBar`, injecting an independent `NativeMenuBarFactory` may suffice. Do not force that service to know about `Button` and `Checkbox` via `DesktopGUIFactory`.

### 11.3. Capability discoverable at runtime

With dynamically installed plugins, capabilities are sometimes unknown at compile time. You can have a registry or lookup mechanism for `NativeMenuBarFactory` returning `Optional<NativeMenuBarFactory>` at the orchestration boundary. This adds responsibility for handling "not found" without forcing every `GUIFactory` to fake menu support. If a client cannot operate without a menu, reject the configuration early rather than silently ignoring it.

### 11.4. Some platforms have a genuine fallback

For example, the app requires "displaying a navigation menu," not strictly a native one. If a Web menu fallback behaves in a way that satisfies the same product contract, creating a valid Web product may be better than splitting capabilities. The deciding factor is the **functional contract**, not the operating system name.

### 11.5. Abstract Factory is not mandatory for a single capability

If there is only **one independent product type**, a provider, DI binding, or simple factory may be clearer. Abstract Factory shines brightest when the design needs to **create a group of related product types** and switch between families consistently.

## 12. Migration plan from an overgrown shared factory

Suppose the codebase already added `createNativeMenuBar()` to `GUIFactory` and Web is throwing `UnsupportedOperationException`. A controlled refactoring path:

1. **Confirm actual usage:** find all callers of `createNativeMenuBar()`; note which depend on the shared interface and which run only on desktop.
2. **Define capability contracts:** add `NativeMenuBarFactory` and, if useful, `DesktopGUIFactory`. Document non-`null` results and support semantics.
3. **Have desktop factories implement the new contract:** Windows/macOS return matching products; keep existing shared callers intact during transition.
4. **Migrate clients by capability:** common screens accept only `GUIFactory`, desktop screens accept `DesktopGUIFactory`, and standalone menu clients accept `NativeMenuBarFactory`.
5. **Update the composition root and DI:** provide the same concrete desktop factory to clients needing a consistent product suite; never pair mismatched Windows/Mac instances.
6. **Write contract tests:** every `GUIFactory` still creates `Button` and `Checkbox`; every `DesktopGUIFactory` additionally creates a same-family `NativeMenuBar`.
7. **Remove the misplaced method from the shared interface** once no callers depend on it and module/version compatibility requirements have been evaluated. For public APIs, an adapter or breaking-change release window may be necessary.

The key point is **changing both the contract and how clients obtain dependencies**. Simply creating `NativeMenuBarFactory` while leaving screens calling `GUIFactory.createNativeMenuBar()` does not solve the root issue.

## 13. Testing after splitting factories by capability

There should be two test layers: **shared product contract** and **desktop capability**.

The JUnit Jupiter tests below are based on the classes in `Demo.java` from Section 6. In a real project, place the test in the same package as package-private types or extract the needed types into appropriate `public` files.

~~~java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class FactoryCapabilityTest {

    private void assertCoreFamily(GUIFactory factory, Platform platform) {
        Button button = factory.createButton();
        Checkbox checkbox = factory.createCheckbox();

        assertNotNull(button);
        assertNotNull(checkbox);
        assertEquals(platform, button.platform());
        assertEquals(platform, checkbox.platform());
    }

    private void assertDesktopFamily(
            DesktopGUIFactory factory, Platform platform) {
        assertCoreFamily(factory, platform);

        NativeMenuBar menu = factory.createNativeMenuBar();
        assertNotNull(menu);
        assertEquals(platform, menu.platform());
        assertFalse(menu.show().isEmpty());
    }

    @Test
    void windowsProvidesCompleteDesktopFamily() {
        assertDesktopFamily(new WindowsGUIFactory(), Platform.WINDOWS);
    }

    @Test
    void macProvidesCompleteDesktopFamily() {
        assertDesktopFamily(new MacGUIFactory(), Platform.MAC);
    }

    @Test
    void webProvidesOnlyRequiredCoreProducts() {
        assertCoreFamily(new WebGUIFactory(), Platform.WEB);
    }
}
~~~

This test intentionally **does not call `createNativeMenuBar()` on `WebGUIFactory`**: that is not part of the contract Web promises. This separation spares tests from inventing dummy methods or expecting exceptions to test something that does not apply.

Also test **product properties**, not just labeled variants. For example, a real Windows menu must work with the Windows UI mechanism, and products must not share unsafe mutable state across screens. `platform()` in the example is merely an observation aid, insufficient to prove all real interactions work properly.

### Testing for mismatched-family pairing

With two independent split factories, unit tests on each factory **do not catch** a composition root picking Windows for buttons and Mac for menus. You need wiring integration tests, or use `DesktopGUIFactory` as a combined contract if clients always require a same-family product suite.

Conversely, `DesktopGUIFactory` does not stop a developer from **implementing a concrete factory incorrectly**. You must still verify that each concrete factory creates the right members of its family.

## 14. Analysis exercises

### Scenario A — Platform-specific feature

A shared `DocumentFactory` creates `Editor` and `Viewer` for Windows, Web, and Android. Only Android needs an OS-native `ShareSheet`.

**Task:** build a product × platform matrix and explain why `createShareSheet()` could belong to a separate `AndroidShareFactory`. Which client should receive the capability factory? If an Android screen needs both `Editor` and `ShareSheet` from the same configuration, should a combined interface be created?

### Scenario B — Missing capability due to unfinished work

A team wants to split out `createTextField()` because Web has not implemented it yet, even though product requirements state **every platform must have a text field**.

**Task:** distinguish **missing implementation** from **lack of capability**. In this case, keeping `createTextField()` in `GUIFactory` can incentivize completing the proper contract for every family.

### Scenario C — Choosing interfaces for clients

Given three clients: `SimpleScreen` needs only `Button` and `Checkbox`; `TrayMenuService` needs only a native menu; `DesktopShell` must create all three product types for the same platform.

**Task:** choose the constructor parameter for each client from `GUIFactory`, `NativeMenuBarFactory`, and `DesktopGUIFactory`. Explain which case risks mixing two families if given two independent factories.

### Scenario D — Spotting a contract-definition bug

A Web concrete factory implements `createNativeMenuBar()` by returning `null`; the client calls `factory.createNativeMenuBar().show()`.

**Task:** identify the runtime error that can occur, the cost of forcing callers to check for `null`, and how to change the interface so Web clients are never promised a native menu bar.

### Scenario E — Risk of over-splitting

All five platforms of an application need `Button`, `Checkbox`, and `TextField`, and products must match the same theme. One team proposes three independent factories because "smaller interfaces are always better."

**Task:** explain why a shared `GUIFactory` may still be more appropriate when it represents a unified product family; point out the cost of preserving compatibility when splitting them up.

## 15. Checklist before choosing an option

- [ ] Clearly determined whether the new product is a **shared product type** or a **capability supported by only a subset of families**.
- [ ] Distinguished **not applicable** from **not yet implemented** in the product-family matrix.
- [ ] Not forcing factories lacking a capability to return `null`, no-op, or throw exceptions just to satisfy an overly broad interface.
- [ ] Described the functional contract accurately; did not rename a product to hide substantive differences.
- [ ] Shared clients depend on the `GUIFactory` part actually present across all families.
- [ ] Specialized clients receive the small factory matching the capability they use.
- [ ] If a client needs both shared and specialized products **from the same family**, ensured consistent wiring or a combined `DesktopGUIFactory` interface.
- [ ] Estimated the number of affected concrete factories, adapters, mocks/test doubles, clients, and deployment configs.
- [ ] Determined how to handle API compatibility when modifying an interface used across multiple modules.
- [ ] Included tests for **the shared contract**, **capability contracts**, and **product consistency within each concrete factory**.
- [ ] Weighed the cost of new abstractions against current and future evolution needs.

**Takeaway:** When adding a product type to Abstract Factory, **first ask whether every family truly needs and can create that product under the same contract**. If only a subset of families has that capability, splitting factories by capability keeps interfaces accurate and avoids dragging unrelated implementations into changes. When multiple products must always belong to the same variant, a specialized factory interface **combining the required capabilities** preserves the core intent of Abstract Factory.
