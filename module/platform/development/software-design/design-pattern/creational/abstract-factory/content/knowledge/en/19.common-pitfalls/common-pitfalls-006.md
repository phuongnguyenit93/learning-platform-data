# Returning `null` or Throwing `UnsupportedOperationException` to Mask an Ill-Fitting Contract

In the **Abstract Factory** design pattern, the factory interface promises to provide a group of **related product types**; each concrete factory creates products belonging to a compatible family. A common pitfall occurs when designers extend the shared factory with a product that **some families do not support at all**, and then write the non-fitting implementations by **returning `null`** or **throwing `UnsupportedOperationException`**.

At that point the code can still compile, yet the interface's promise becomes ambiguous: the method looks as though it always produces a product, whereas some factories produce only “nothing” or fail when invoked. The error shifts from the architectural definition site to the usage site, forcing clients to add conditional checks and inviting runtime failures.

This lesson belongs to the **Common Pitfalls** section of module `SOFTWARE_DESIGN_DESIGN_PATTERN_CREATIONAL_ABSTRACT_FACTORY`, in the **Learning About Abstract Factory in Design Patterns** track. The focus is on recognizing **a factory contract mismatched with the actual capabilities of product families**, understanding why workarounds using `null` or exceptions usually make matters worse, and knowing how to fix abstraction boundaries in Java.

After this lesson, you should be able to:

- Read an Abstract Factory interface and identify which methods **overpromise beyond the capabilities** of some concrete factories.
- Distinguish **missing implementation**, **lack of capability**, **missing data at call time**, and **legitimate runtime error**.
- Explain the impact of `null`, `UnsupportedOperationException`, and *no-op* objects on client code.
- Weigh two remediation paths: **splitting factories by capability** or **redefining the common product type**.
- Write a Java example where clients request only capabilities guaranteed by types.
- Test each factory's contract and detect products created from the wrong family.

## 1. What Does an Abstract Factory Contract Actually Promise?

Consider a cross-platform UI application with three product families: **Windows**, **macOS**, and **Web**. All three have buttons and checkboxes:

~~~java
interface GUIFactory {
    Button createButton();
    Checkbox createCheckbox();
}
~~~

`Button` and `Checkbox` are two **product types**; `WindowsButton`/`WindowsCheckbox`, `MacButton`/`MacCheckbox`, and `WebButton`/`WebCheckbox` are the **product families**. Clients receiving `GUIFactory` can use both methods without knowing the specific family.

At the type level, Java guarantees the method has a return type compatible with `Button` or `Checkbox`. Java **does not automatically guarantee** that the result is non-`null`, belongs to the right family, or behaves validly. Those guarantees must be made explicit in the API contract and tests.

A well-designed contract typically expresses the following expectations:

1. **Completeness:** every concrete factory implements all product types declared by the interface.
2. **Consistency:** products supplied by the same factory belong to a compatible family.
3. **Substitutability:** clients programmed against the interface can use any concrete factory under the conditions published in the contract.
4. **Result conventions:** whether `null` may be returned, which exceptions can occur, product lifetime, and when creation happens.

Trouble begins when the first requirement breaks down in reality, yet the interface continues pretending every family supports every product.

## 2. Failure Scenario: Adding a Product That Not Every Family Has

Suppose the desktop application wants to add a **native system tray icon**. Windows and macOS have this concept, whereas a regular web-page application has no equivalent native system tray icon.

Product matrix:

| Product Type | Windows | macOS | Web |
| --- | :---: | :---: | :---: |
| `Button` | Yes | Yes | Yes |
| `Checkbox` | Yes | Yes | Yes |
| `NativeTrayIcon` | Yes | Yes | Not applicable |

A careless change:

~~~java
interface GUIFactory {
    Button createButton();
    Checkbox createCheckbox();
    NativeTrayIcon createTrayIcon(); // Every factory is forced to have this method
}
~~~

Right away, `WebGUIFactory` no longer has a **meaningful** implementation for `createTrayIcon()`. Returning `null` or throwing an exception fails to address the root cause: **`GUIFactory` is describing a capability that does not belong to every family**.

### Is This “Not Applicable” or “Not Yet Implemented”?

These two cases lead to very different remedies:

- **Not yet implemented:** the new product is a shared requirement across all families, but one team has not finished it yet. Do not use `null` to legitimize unfinished code; finish the implementation or manage rollout/release schedule.
- **Not applicable:** a family genuinely does not have and does not need the corresponding behavior. Adjust interface boundaries or how the abstraction is modeled.

For example, `TextField` is a control type that Windows, macOS, and Web must all have according to product requirements; you cannot claim “Web hasn't built it yet” as an excuse to split it into an optional capability. Conversely, a **native system tray** is not equivalent to an in-page notification area on the Web.

## 3. First Anti-Pattern: Returning `null`

A misbounded implementation might be written as:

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

    @Override
    public NativeTrayIcon createTrayIcon() {
        return null; // Web has no native system tray
    }
}
~~~

Suppose client code trusts the shared interface:

~~~java
void initializeTray(GUIFactory factory) {
    NativeTrayIcon tray = factory.createTrayIcon();
    tray.show(); // NullPointerException if factory is WebGUIFactory
}
~~~

If every client is forced to add a check:

~~~java
NativeTrayIcon tray = factory.createTrayIcon();
if (tray != null) {
    tray.show();
}
~~~

we have turned a promise that “the factory creates an icon” into an implicit protocol: “it might return nothing; the client guesses how to handle it.” Typical consequences include:

1. **Loss of compile-time clarity:** the `GUIFactory` type does not reveal which factories actually can create a tray icon.
2. **Failures pushed onto clients:** any client missing the check hits a `NullPointerException`.
3. **Behavior can be silently skipped:** a client checks for `null` and skips tray setup, even when it may be mandatory for the desktop UI.
4. **Conditionals leak across the codebase:** many clients must learn the rule “Web has no tray.”
5. **Hard to write shared contract tests:** a test like `assertNotNull(factory.createTrayIcon())` cannot apply to all concrete factories.

Important note: **returning `null` is not always wrong in Java**. If the contract explicitly specifies that a result may be absent, an API can use `Optional<NativeTrayIcon>`, a status-bearing result type, or a documented `null` convention. However, when **support differs permanently by stable family**, `Optional` only represents runtime absence; it **does not fix** a factory interface promising the wrong capability.

## 4. Second Anti-Pattern: Always Throwing `UnsupportedOperationException`

Another workaround:

~~~java
@Override
public NativeTrayIcon createTrayIcon() {
    throw new UnsupportedOperationException(
            "Native tray is not available in Web");
}
~~~

Unlike `null`, execution does not continue with a nonexistent object; calling the method fails immediately. That can be easier to diagnose than a `NullPointerException` occurring far from object creation, yet **it does not make the contract right** if clients are still entitled to expect every `GUIFactory` to create a tray.

When a client needs a tray to do its job, injecting `WebGUIFactory` into that client should have been rejected during dependency wiring. With an overly broad shared interface, the application discovers the mismatch **only when `createTrayIcon()` is actually called**.

~~~mermaid
flowchart TD
    A["Client receives GUIFactory"] --> B["Calls createTrayIcon()"]
    B --> C{"Does concrete factory have capability?"}
    C -->|Yes| D["Returns NativeTrayIcon"]
    C -->|No| E["Returns null / throws"]
    E --> F["Runtime failure or client must handle exception"]
~~~

However, **`UnsupportedOperationException` is not always a sign of a design violation**. In Java, some interfaces or APIs **explicitly designate certain operations as optional**. For instance, many unmodifiable collections allow reads while throwing `UnsupportedOperationException` on add/remove calls. When the contract clearly states the support conditions, throwing the exception can be appropriate.

Here, the specific issue is that **an Abstract Factory is being used as a contract for a complete product family**, yet some concrete factories **can permanently never supply a product the interface advertises**. If every caller has to know each family's capability subset, revisit the factory types or capability structure.

## 5. Third Anti-Pattern: Returning a No-Op Object to Hide Missing Capability

Suppose a team wants to eliminate `null` and exceptions and creates:

~~~java
final class NoOpTrayIcon implements NativeTrayIcon {
    @Override
    public void show() {
        // Does nothing.
    }
}
~~~

Meanwhile:

~~~java
NativeTrayIcon tray = factory.createTrayIcon();
tray.show(); // No error, yet nothing is displayed either
~~~

If the client needs a tray icon so users can reach the application, **“doing nothing”** is a functional failure even though a test checking only “does not throw” still passes.

**Null Object is a useful pattern when “no action” is valid behavior under the contract.** For example, `NoOpMetricsRecorder` can make sense if metrics collection is optional and must not disrupt primary business logic. Yet `NoOpTrayIcon` cannot replace a `NativeTrayIcon` obligated to appear in the system tray if the user requires that feature.

When reviewing a no-op product, ask: “If the method returns successfully without producing any observable effect, does the client still fulfill its promise to the user?” If not, the no-op is merely **hiding the bug in a harder-to-spot place**.

## 6. Distinguishing Commonly Confused States

| Situation | Example | Recommended approach |
| --- | --- | --- |
| **Family does not support capability** | Web does not create a native tray | Split capabilities; specialized clients accept the right interface |
| **Incomplete implementation** | Windows must support tray, not written yet | Finish the feature or mark unfinished; do not pretend it is complete |
| **Missing data on a single lookup** | Order lookup finds nothing | Use an appropriate result type, `Optional` if meaningful |
| **Invalid input** | Factory requires theme but gets `null` | Define validation contract; throw `IllegalArgumentException` or deliberate `NullPointerException` |
| **Runtime resource error** | Tray is supported, OS API fails temporarily | Domain error or appropriate exception; handle/log/retry per policy |
| **Operation explicitly marked optional** | Unmodifiable collection | `UnsupportedOperationException` may fit the published contract |
| **No action is a valid outcome** | Metrics collection disabled via config | A no-op product can make sense |

The common trap to avoid is using a single `null`/`UnsupportedOperationException` symptom for **all of these cases**. Missing data, missing capability, configuration errors, and runtime errors are distinct problems; if the design conflates them, client code cannot handle them accurately.

## 7. The Fix: Split Contracts by Capability

For the GUI example, keep `GUIFactory` describing **the common denominator**:

~~~java
interface GUIFactory {
    Button createButton();
    Checkbox createCheckbox();
}
~~~

Extract tray creation out of the common part:

~~~java
interface TrayIconFactory {
    NativeTrayIcon createTrayIcon();
}
~~~

Clients needing only `Button` and `Checkbox` take `GUIFactory`. Clients **needing only the tray** take `TrayIconFactory`. For desktop clients that must create all three products **from the same family**, you can introduce a combined interface:

~~~java
interface DesktopGUIFactory extends GUIFactory, TrayIconFactory {
    // Inherits all three methods.
}
~~~

Windows/macOS implement `DesktopGUIFactory`, while Web implements only `GUIFactory`. Then:

~~~java
final class DesktopShell {
    private final DesktopGUIFactory factory;

    DesktopShell(DesktopGUIFactory factory) {
        this.factory = factory;
    }

    void openTray() {
        factory.createTrayIcon().show();
    }
}
~~~

`new DesktopShell(new WebGUIFactory())` will **fail to compile**, because `WebGUIFactory` is not a `DesktopGUIFactory`. Missing capability is expressed **directly in the parameter type**, instead of waiting until a method throws an exception.

### Why Not Pass Two Completely Independent Factories?

If a client takes `GUIFactory` and `TrayIconFactory` as two parameters:

~~~java
DesktopShell(GUIFactory guiFactory, TrayIconFactory trayFactory) {
    // ...
}
~~~

the composition root might accidentally pair **Windows GUI with macOS tray**. That is a **product-family consistency** mistake. When a client needs the whole set and every product must belong to the same variant, `DesktopGUIFactory` can unite both capabilities under **one concrete factory**. If capabilities are genuinely independent and allowed to mix, injecting two separate factories can also make sense.

~~~mermaid
classDiagram
    class GUIFactory {
        <<interface>>
        +createButton() Button
        +createCheckbox() Checkbox
    }
    class TrayIconFactory {
        <<interface>>
        +createTrayIcon() NativeTrayIcon
    }
    class DesktopGUIFactory {
        <<interface>>
    }
    class WindowsFactory
    class MacFactory
    class WebFactory
    GUIFactory <|-- DesktopGUIFactory
    TrayIconFactory <|-- DesktopGUIFactory
    DesktopGUIFactory <|.. WindowsFactory
    DesktopGUIFactory <|.. MacFactory
    GUIFactory <|.. WebFactory
~~~

This is an application of the **Interface Segregation Principle**: each client depends only on the methods it has reason to use. Web factories avoid fake tray methods, while desktop clients have a complete contract.

## 8. Self-Contained Java Example: Accurate Contracts Instead of Returning `null`

The following code belongs in a single file `Demo.java` (Java 8+), using string-returning methods to simulate UI. Only `Demo` is `public`; the remaining types are package-private. Earlier snippets in previous sections are **illustrative variants**, not merged into this file.

~~~java
import java.util.Objects;

enum Platform {
    WINDOWS, MACOS, WEB
}

interface Button {
    Platform platform();
    String draw();
}

interface Checkbox {
    Platform platform();
    String draw();
}

interface NativeTrayIcon {
    Platform platform();
    void show();
}

interface GUIFactory {
    Button createButton();
    Checkbox createCheckbox();
}

interface TrayIconFactory {
    NativeTrayIcon createTrayIcon();
}

interface DesktopGUIFactory extends GUIFactory, TrayIconFactory {
}

final class WindowsButton implements Button {
    @Override
    public Platform platform() {
        return Platform.WINDOWS;
    }

    @Override
    public String draw() {
        return "Windows button";
    }
}

final class WindowsCheckbox implements Checkbox {
    @Override
    public Platform platform() {
        return Platform.WINDOWS;
    }

    @Override
    public String draw() {
        return "Windows checkbox";
    }
}

final class WindowsTrayIcon implements NativeTrayIcon {
    @Override
    public Platform platform() {
        return Platform.WINDOWS;
    }

    @Override
    public void show() {
        System.out.println("Windows native tray icon");
    }
}

final class MacButton implements Button {
    @Override
    public Platform platform() {
        return Platform.MACOS;
    }

    @Override
    public String draw() {
        return "macOS button";
    }
}

final class MacCheckbox implements Checkbox {
    @Override
    public Platform platform() {
        return Platform.MACOS;
    }

    @Override
    public String draw() {
        return "macOS checkbox";
    }
}

final class MacTrayIcon implements NativeTrayIcon {
    @Override
    public Platform platform() {
        return Platform.MACOS;
    }

    @Override
    public void show() {
        System.out.println("macOS native tray icon");
    }
}

final class WebButton implements Button {
    @Override
    public Platform platform() {
        return Platform.WEB;
    }

    @Override
    public String draw() {
        return "Web button";
    }
}

final class WebCheckbox implements Checkbox {
    @Override
    public Platform platform() {
        return Platform.WEB;
    }

    @Override
    public String draw() {
        return "Web checkbox";
    }
}

final class WindowsFactory implements DesktopGUIFactory {
    @Override
    public Button createButton() {
        return new WindowsButton();
    }

    @Override
    public Checkbox createCheckbox() {
        return new WindowsCheckbox();
    }

    @Override
    public NativeTrayIcon createTrayIcon() {
        return new WindowsTrayIcon();
    }
}

final class MacFactory implements DesktopGUIFactory {
    @Override
    public Button createButton() {
        return new MacButton();
    }

    @Override
    public Checkbox createCheckbox() {
        return new MacCheckbox();
    }

    @Override
    public NativeTrayIcon createTrayIcon() {
        return new MacTrayIcon();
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
        System.out.println(button.draw());
        System.out.println(checkbox.draw());
    }
}

final class DesktopScreen {
    private final DesktopGUIFactory factory;

    DesktopScreen(DesktopGUIFactory factory) {
        this.factory = Objects.requireNonNull(factory, "factory");
    }

    void show() {
        new CommonScreen(factory).show();
        NativeTrayIcon tray = Objects.requireNonNull(
                factory.createTrayIcon(), "tray");
        tray.show();
    }
}

public final class Demo {
    public static void main(String[] args) {
        new DesktopScreen(new WindowsFactory()).show();
        new DesktopScreen(new MacFactory()).show();
        new CommonScreen(new WebFactory()).show();
    }
}
~~~

**Expected simulated output:**

~~~text
Windows button
Windows checkbox
Windows native tray icon
macOS button
macOS checkbox
macOS native tray icon
Web button
Web checkbox
~~~

In the example:

- `CommonScreen` always accepts `GUIFactory`, because it needs only the two shared products.
- `DesktopScreen` accepts `DesktopGUIFactory`, because it needs all three product types and must pair them in the same variant.
- `WebFactory` has no `createTrayIcon()`, so it never has to return `null` or throw `UnsupportedOperationException`.
- The composition root (here `Demo.main()`) provides the right factory for each client type.
- `Objects.requireNonNull` catches violations early if an implementation breaks the convention of returning valid products; it is **not** a substitute for designing the contract properly.

`NativeTrayIcon` in the example simulates events with `System.out.println`; it does not call real system tray APIs. In a real desktop project, you can use Java AWT `SystemTray`/`TrayIcon` or the appropriate framework API while checking OS and runtime environment support.

## 9. When Should You Keep a Common Product Instead of Splitting Capabilities?

Sometimes the new product **can actually be abstracted around a shared need**. If the goal is “provide primary navigation” and both desktop and Web have ways to provide this capability, a `NavigationComponent` interface can make more sense than `NativeTrayIcon`.

Then every concrete factory can implement `createNavigation()` to return an object satisfying the contract:

~~~java
interface NavigationComponent {
    void open();
}

interface NavigationFactory {
    NavigationComponent createNavigation();
}
~~~

This is **an alternative design** for a different requirement, not a method to append to `GUIFactory` in `Demo.java`.

Be careful: do not rename `NativeTrayIcon` to `NavigationComponent` just to “fill out all families” if clients still require desktop-only behaviors. An abstraction is only good when **every implementation delivers the same behavior the client needs**, without forcing clients to check `instanceof` or branch by platform everywhere.

## 10. `Optional`, Result, and Exceptions: Choose by Business Meaning

Some APIs genuinely have optional results:

~~~java
Optional<NativeTrayIcon> findExistingTrayIcon();
~~~

The name `findExistingTrayIcon()` expresses **looking up** an existing object that might not be found. `Optional.empty()` fits when absence is a normal case **described in the contract**.

Yet if the client's requirement is “create a native tray icon and ensure it appears,” changing `NativeTrayIcon createTrayIcon()` to `Optional<NativeTrayIcon> createTrayIcon()` does not solve the core problem: the client still has to ask at runtime whether Web supports it, even though that capability is a static property of the family.

Likewise, when a factory can support a tray in principle yet the current OS disallows creation (e.g., headless mode), you can use a result type with an error reason or an appropriate API exception. That is a **runtime execution condition**, unlike a Web factory **lacking the capability by design**.

A pragmatic rule:

| Real meaning | Usually clearer expression |
| --- | --- |
| Client always needs product and family can create it | Factory method returns product; genuine failures described in contract |
| One client kind needs a capability many families lack | Dedicated capability interface; composition root supplies the right dependency |
| An object may not exist during lookup | `Optional<T>` or status-bearing result type |
| Operation is optional per published contract | Documented exception or capability-query method may be used |
| Doing nothing is a valid outcome | Null Object/no-op can fit |
| Creation fails due to environment or config | Exception/error matching the cause; log and handle at appropriate boundary |

No construct replaces **defining the interface's promise properly**. Replacing `null` with `Optional`, or replacing an exception with a no-op object, sometimes merely changes the surface appearance of the same design flaw.

## 11. Unit Tests Must Verify the Contract, Not “Legitimize” the Anti-Pattern

A test like this is a red flag:

~~~java
@Test
void webDoesNotSupportTray() {
    GUIFactory factory = new WebGUIFactory();
    assertThrows(UnsupportedOperationException.class,
            factory::createTrayIcon);
}
~~~

If the interface means **every factory must create the product**, that test is validating a mismatched implementation rather than testing the proper contract. Better tests after splitting interfaces are:

- Every `GUIFactory` creates valid `Button` and `Checkbox`.
- Every `DesktopGUIFactory` additionally creates a valid `NativeTrayIcon`.
- Created products belong to **the right family** and work together.
- A desktop client cannot receive a Web factory through the `DesktopGUIFactory` type.

JUnit Jupiter (JUnit 5) example using the types from `Demo.java`:

~~~java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class FactoryContractTest {
    private void assertCommonFamily(
            GUIFactory factory, Platform expected) {
        Button button = factory.createButton();
        Checkbox checkbox = factory.createCheckbox();

        assertNotNull(button);
        assertNotNull(checkbox);
        assertAll("common family",
                () -> assertEquals(expected, button.platform()),
                () -> assertEquals(expected, checkbox.platform()),
                () -> assertEquals(button.platform(), checkbox.platform()));
    }

    private void assertDesktopFamily(
            DesktopGUIFactory factory, Platform expected) {
        assertCommonFamily(factory, expected);

        NativeTrayIcon tray = factory.createTrayIcon();
        assertNotNull(tray);
        assertEquals(expected, tray.platform());
        assertDoesNotThrow(tray::show);
    }

    @Test
    void windowsFactoryCreatesCompleteDesktopFamily() {
        assertDesktopFamily(new WindowsFactory(), Platform.WINDOWS);
    }

    @Test
    void macFactoryCreatesCompleteDesktopFamily() {
        assertDesktopFamily(new MacFactory(), Platform.MACOS);
    }

    @Test
    void webFactoryCreatesCommonFamily() {
        assertCommonFamily(new WebFactory(), Platform.WEB);
    }
}
~~~

`FactoryContractTest` illustrates minimal checks. `assertDoesNotThrow(tray::show)` proves only that the simulated call throws no exception; **it does not by itself prove the icon renders properly on a real OS**. Real GUIs require integration tests tailored to the framework, desktop environment, and `SystemTray` support conditions.

Another mistake is checking only that two products **match each other** while forgetting the expected variant. For example, if both `Button` and `Checkbox` from `WindowsFactory` were mistakenly created as Web products, `button.platform() == checkbox.platform()` would still pass. Thus the example checks **each product against `expected`** before checking consistency.

## 12. Boundaries Between LSP, ISP, and Clear Contracts

**Interface Segregation Principle (ISP)** encourages each client to depend only on the set of methods it needs. If a Web client only needs buttons and checkboxes, forcing it to know a tray method is unreasonable. Splitting `GUIFactory` and `TrayIconFactory` expresses two distinct capability groups.

**Liskov Substitution Principle (LSP)** concerns being able to substitute an object with any implementation of the interface/base type **while still honoring published preconditions and postconditions**. If clients are entitled to assume `GUIFactory.createTrayIcon()` produces a valid tray, `WebGUIFactory` always returning `null` or throwing `UnsupportedOperationException` can break that substitutability.

Yet one should not conclude that “throwing `UnsupportedOperationException` always violates LSP” in every API. If **the public contract explicitly specifies from the outset that an operation is optional and defines how unsupported cases behave**, implementations following that specification can still satisfy the contract. This lesson's issue is using exceptions to **hide a poorly bounded interface**, imposing unnecessary check costs on clients.

**Dependency Inversion Principle (DIP)** appears when desktop clients depend on `DesktopGUIFactory` as an abstraction; the composition root supplies `WindowsFactory` or `MacFactory`. Business code does not need to `new` concrete factories itself and catch errors in every method.

These three principles reinforce one another, yet **a multi-interface structure is not automatically better**. When every family supports all products and clients always use them together, a single unified Abstract Factory can be simpler and more accurate.

## 13. Refactoring Process When the System Already Has `null` or Exceptions

In an existing Java codebase where `createTrayIcon()` was added to `GUIFactory` and Web returns `null`, proceed systematically:

1. **Locate exact implementations and call sites:** inspect the interface, concrete factories, test doubles, adapters, and places calling `createTrayIcon()`. Focus on where **capability-selection rules** are duplicated or pushed onto clients.
2. **Clarify product requirements:** mark each family as “required,” “not applicable,” “not yet implemented,” or “runtime-dependent.” Do not label missing implementations as “not applicable” just to avoid work.
3. **Identify the true common contract:** keep `createButton()` and `createCheckbox()` in `GUIFactory` if all families have them; move `createTrayIcon()` to `TrayIconFactory`.
4. **Decide whether same-family grouping is needed:** if clients need both GUI and tray from the same variant, consider `DesktopGUIFactory extends GUIFactory, TrayIconFactory`; if capabilities are independent, inject small separate interfaces.
5. **Update supporting concrete factories:** Windows/macOS implement the appropriate interface and return valid products; Web implements only the common part.
6. **Update clients:** desktop flows declare constructors accepting `DesktopGUIFactory`; Web flows do not call tray methods and no longer check `null` for inapplicable products.
7. **Update composition root/DI:** supply the right factory type at assembly points. Do not pair factories from two different variants in the same client when compatible products are required.
8. **Align tests with the true contract:** remove tests merely asserting that Web factories throw/`null`, replacing them with common-part, capability, and coordination tests.
9. **Assess API compatibility:** if `GUIFactory` is a public API for plugins or libraries, removing a method can be a breaking change; consider adapters or a new API version according to release planning.
10. **Remove obsolete paths after migration completes:** delete `null`/throwing branches and workaround checks only once no valid callers rely on them.

### Signs to Look For During Review

| Sign in Java | Question to ask |
| --- | --- |
| `return null;` inside a `create...()` method | Is an absent result part of the contract, or just an unsupported family? |
| `throw new UnsupportedOperationException(...)` in a concrete factory | Why must this factory implement a method it cannot perform? |
| `return new NoOp...();` | Is doing nothing genuinely valid product behavior? |
| `if (factory instanceof WindowsFactory)` in client | Is variant selection leaking or is a capability interface missing? |
| Repeated `if (factory.createX() != null)` | Should optionality be expressed via a distinct type or by picking the right factory earlier? |
| `@Test` asserting a concrete factory throws for a required feature | Is the test protecting the contract or protecting a workaround? |
| `default createX() { throw ...; }` in a shared interface | Is this default valid for every factory or just dodging compile errors? |

Avoid mechanical find-and-replace fixes: the same `return null` can carry different meanings depending on API conventions. Read the context and verify which clients actually depend on that value.

## 14. Trade-Offs of Splitting Capabilities

| Option | Strengths | Costs / Limits |
| --- | --- | --- |
| One large `GUIFactory` interface | Single entry point, easy to understand when every family shares the same product set | If some families lack capabilities, leads to throws/null/no-op and awkward tests |
| Separate `GUIFactory` + `TrayIconFactory` | Clients depend only on needed capabilities | Composition root manages extra dependencies; risk of mismatching families if a client takes two factories |
| `DesktopGUIFactory` extending both capabilities | Desktop clients receive one factory with all three products | Extra interface layer; worthwhile only if the desktop group is genuinely cohesive |
| Switching to a shared `NavigationComponent` | Can fit if requirements truly match across all families | Easy to over-abstract, hiding important differences |
| `Optional`/Result for creation methods | Expresses absence or valid failure when part of the contract | Clients still handle it at runtime; does not fix capability classification by family |

Do not choose a solution purely to minimize class count. Smaller interfaces can make the API accurate and curb ripple effects; yet too many single-method interfaces can also make dependency graphs hard to trace. Keep products that genuinely belong together under a shared contract, and extract capabilities used only by certain clients or families.

## 15. Practice Exercises

### Exercise A — Analyze a Factory Returning `null`

`DocumentFactory` creates `Editor` and `Viewer` for Windows, Web, and Android. The Android team wants to add `ShareSheet`, an OS-tied product. `WebDocumentFactory.createShareSheet()` returns `null`.

**Task:** list three impacts on clients, determine whether `ShareSheet` is truly a common product, and propose suitable capability interfaces. If an Android client simultaneously needs `Editor` and `ShareSheet` in the same context, how do you ensure compatibility?

### Exercise B — Distinguish Compliant vs. Broken Exception Contracts

Evaluate two cases:

1. `WebFactory.createNativeTrayIcon()` always throws `UnsupportedOperationException` even though the shared interface does not mark the method optional.
2. A read-only collection throws `UnsupportedOperationException` when `add()` is called, as stated in its published optional-operations contract.

**Task:** explain why both cases cannot be judged solely by the exception name. Which rule differs in the API's promise?

### Exercise C — Choose Abstractions for Clients

A system has `Dashboard` using only `Button`/`Checkbox`, `TrayService` using only `NativeTrayIcon`, and `DesktopShell` always needing all three products for the same platform.

**Task:** assign each client one of `GUIFactory`, `TrayIconFactory`, or `DesktopGUIFactory`, and explain how `DesktopShell` benefits from the combined interface.

### Exercise D — Avoid “False Green” Tests

A test checks only:

~~~java
assertDoesNotThrow(() -> factory.createTrayIcon().show());
~~~

`WebFactory` returns a `NoOpTrayIcon` and the test passes.

**Task:** what has the test proven and what has it failed to prove? If the requirement is that an icon must appear in the system tray, what layer of tests should be added and what factory type should be supplied to the client?

### Exercise E — When Not to Split

A team wants to remove `createTextField()` from `GUIFactory` merely because the Windows implementation is not finished yet, even though Windows, macOS, and Web must all have text fields.

**Task:** distinguish “lacks capability” from “not yet implemented.” Explain why keeping the shared contract and completing `WindowsTextField` may be more appropriate.

## 16. Detection and Remediation Checklist

- [ ] Identify factory methods containing `return null`, `UnsupportedOperationException`, or no-op products.
- [ ] Read the contract to verify whether absent results are permitted and exceptions are published.
- [ ] Accurately classify “not applicable,” “not yet implemented,” “missing data,” and “runtime error.”
- [ ] Maintain a matrix of product types that each family **actually supports**.
- [ ] Shared interfaces commit only to capabilities meaningful for every concrete factory implementing them.
- [ ] Specialized clients accept the right capability interface when needing specific products.
- [ ] When multiple product types **of the same family** are needed, ensure a consistent factory-wiring mechanism.
- [ ] Do not use `Optional`, no-op, or default throws merely to cover up a misdefined contract.
- [ ] Test every concrete factory against the contract it implements; tests must not “legitimize” missing-capability bugs.
- [ ] Evaluate API changes, adapters, DI, plugin compatibility, and client migration paths.
- [ ] Account for cases where exceptions or `null` are genuinely valid per the published contract.

**Takeaway:** If a concrete factory **can permanently never create a product type advertised by the Abstract Factory**, returning `null` or throwing `UnsupportedOperationException` merely turns a design mismatch into a runtime bug. Fix **the interface's promise**: keep the common product set, extract capabilities for the families that truly support them, and require clients to accept the right factory type. When an operation is genuinely optional, publish and test that convention explicitly instead of leaving clients to guess.
