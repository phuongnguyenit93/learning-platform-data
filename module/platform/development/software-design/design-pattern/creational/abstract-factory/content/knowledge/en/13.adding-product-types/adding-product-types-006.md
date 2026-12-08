# Comparing the Cost of Adding a Product Type vs. Adding a Product Family

> **Chapter:** Adding Product Types  
> **Course:** `SOFTWARE_DESIGN_DESIGN_PATTERN_CREATIONAL_ABSTRACT_FACTORY` — Learning about Abstract Factory in Design Patterns.  
> **Goal:** Distinguish the two extension dimensions of Abstract Factory, estimate modification scope, understand API compatibility impact, and choose a factory organization suited to the likely direction of change.

## 1. Both are extensions, yet they change along two different dimensions

In a cross-platform desktop application, the settings screen needs UI components usable in a **consistent style**. The initial example has two product types:

- **Button:** Save configuration button.
- **Checkbox:** Enable notifications option.

The application has two UI families:

- **Windows:** `WindowsButton` and `WindowsCheckbox`.
- **macOS:** `MacButton` and `MacCheckbox`.

Initial matrix diagram:

| Product family \ Product type | Button | Checkbox |
| --- | --- | --- |
| Windows | `WindowsButton` | `WindowsCheckbox` |
| macOS | `MacButton` | `MacCheckbox` |

Abstract Factory can represent this matrix with an object-creation contract:

~~~java
interface UiFactory {
    Button createButton();
    Checkbox createCheckbox();
}
~~~

Here `Button` and `Checkbox` are **product interfaces**; `WindowsFactory` and `MacFactory` are **concrete factories**. Each concrete factory provides products belonging to its own family.

Now the team receives two independent requests:

1. **Request A — Add a product family:** implement the UI for **Linux**, still needing only Button and Checkbox.
2. **Request B — Add a product type:** need to add a volume **Slider** on **both Windows and macOS**.

Both requests increase the number of classes, yet they **touch different extension points**. This is why their maintenance costs usually differ.

## 2. Adding a family adds a row; adding a type adds a column

### Request A: add the Linux family

| Family \ Type | Button | Checkbox |
| --- | --- | --- |
| Windows | `WindowsButton` | `WindowsCheckbox` |
| macOS | `MacButton` | `MacCheckbox` |
| **Linux (new)** | **`LinuxButton`** | **`LinuxCheckbox`** |

Main changes:

- Create `LinuxButton implements Button`.
- Create `LinuxCheckbox implements Checkbox`.
- Create `LinuxFactory implements UiFactory`, returning those two concrete products.
- Register or configure the Linux option in the **composition root**.
- Test that `LinuxFactory` creates the right family and Linux products satisfy the contract.

**No signature changes are needed** for `UiFactory.createButton()` or `UiFactory.createCheckbox()`. The two working Windows/macOS concrete factories do not necessarily need edits either.

### Request B: add the Slider type

| Family \ Type | Button | Checkbox | New Slider |
| --- | --- | --- | --- |
| Windows | `WindowsButton` | `WindowsCheckbox` | **`WindowsSlider`** |
| macOS | `MacButton` | `MacCheckbox` | **`MacSlider`** |

Main changes:

- Create **new product interface** `Slider`.
- Create `WindowsSlider implements Slider` and `MacSlider implements Slider`.
- Add `Slider createSlider()` to **`UiFactory`**.
- **Update both `WindowsFactory` and `MacFactory`** to implement the new method.
- Update clients needing Slider; add contract and same-family tests.

With a factory interface design using abstract methods, **every concrete factory** must provide the new product type, even if an existing screen does not call `createSlider()` yet.

### Quick comparison

| Question | Adding Linux family | Adding Slider type |
| --- | --- | --- |
| Which dimension is extending? | Matrix row | Matrix column |
| Need a new product interface? | Usually no | Yes |
| Need new concrete products? | One per **existing type** | One per **existing family** |
| Need a new concrete factory? | Yes | Usually no |
| Must modify `UiFactory`? | Usually no | Yes, add creation method |
| Must modify **every** old concrete factory? | Usually no | Yes if the new method is mandatory |
| Variant selection point needs updating? | Possibly | Not necessarily |
| Major risk | Misregistration, factory mixing families, new platform integration | Breaking factory contract, omitting implementations, plugin compatibility |
| Can old clients remain unchanged? | Usually yes | Usually yes for calls, though the factory in use must be upgraded |

The word **"usually"** is very important: actual cost depends on architecture, registration mechanisms, third-party software, and product complexity, not merely on the design pattern's name.

## 3. Counting objects to understand change scope

Let:

- `F` = number of supported **product families**.
- `P` = number of **product types** in each family.

When all families supply all product types completely, the number of **ConcreteProduct classes** is:

\[
C = F \times P
\]

Assume each type has one product interface, and each family has one concrete factory implementing the same factory interface.

### When adding one product family

The system goes from `F` to `F + 1` families; the number of ConcreteProducts increases by:

\[
\Delta C_{\text{add family}} = (F+1)P-FP = P
\]

Structurally at minimum, you usually need:

- `P` new concrete products.
- `1` new concrete factory.
- Registration for the new variant and corresponding tests.

### When adding one product type

The system goes from `P` to `P + 1` types; the number of ConcreteProducts increases by:

\[
\Delta C_{\text{add type}} = F(P+1)-FP = F
\]

Structurally at minimum, you usually need:

- `1` new product interface.
- `F` new concrete products.
- `1` new creation method on the abstract factory.
- `F` existing concrete factories updated.
- New contract tests per family.

### Concrete numeric examples

| Families `F` | Types `P` | Initial ConcreteProducts | Add 1 family: new ConcreteProduct classes | Add 1 type: new ConcreteProduct classes |
| ---: | ---: | ---: | ---: | ---: |
| 2 | 2 | 4 | 2 | 2 |
| 3 | 5 | 15 | 5 | 3 |
| 8 | 3 | 24 | 3 | 8 |
| 10 | 12 | 120 | 12 | 10 |

**You cannot conclude "adding a type is always costlier than adding a family" merely from how Abstract Factory is described.** If there are many types yet very few families, adding a new family may require writing more ConcreteProducts. If there are very many families, adding a new type can make factory updates spread widely.

These numbers measure **mechanical change scope**. They do not capture the effort of integrating an OS widget, behavioral complexity, API documentation, inter-module dependencies, release processes, or data risks.

## 4. Which costs do not show up in class counts?

There are four cost categories that should be assessed separately.

| Cost category | Adding a family | Adding a type |
| --- | --- | --- |
| **Implementation code** | Write all products for the new platform and a new factory | Write one new product per family and extend existing factories |
| **Change propagation** | Mostly in the new family and selection/registration site | Touches the shared interface and every implementation of that interface |
| **Testing** | Fully test every product type of the new family | Test the new product type across all families and re-test factories |
| **Release / compatibility** | Can possibly just add a new plugin or module | Can force older plugins/libraries to implement the new API |

For example, a `LinuxButton` using a hard-to-integrate system library might take days longer than adding a very simple `Slider` across five existing families. Conversely, changing a `UiFactory` implemented by many external plugins may require complex version coordination even if `Slider` is easy to write.

**Therefore, use the `F × P` model to spot the change surface area, then evaluate technical difficulty and release dependencies for a realistic estimate.**

## 5. Why does adding a type impact the Abstract Factory contract?

Suppose before the change, an interface has two abstract methods:

~~~java
interface UiFactory {
    Button createButton();
    Checkbox createCheckbox();
}
~~~

Implemented factories:

~~~java
final class WindowsFactory implements UiFactory {
    public Button createButton() {
        return new WindowsButton();
    }

    public Checkbox createCheckbox() {
        return new WindowsCheckbox();
    }
}
~~~

If `Slider` is added:

~~~java
interface Slider {
    void setValue(int value);
    int getValue();
    String render();
}

interface UiFactory {
    Button createButton();
    Checkbox createCheckbox();
    Slider createSlider(); // New part of the contract
}
~~~

Then `WindowsFactory` above **is no longer a complete implementation** of the interface when recompiled. Similarly, `MacFactory` must also add:

~~~java
final class WindowsFactory implements UiFactory {
    public Button createButton() {
        return new WindowsButton();
    }

    public Checkbox createCheckbox() {
        return new WindowsCheckbox();
    }

    public Slider createSlider() {
        return new WindowsSlider();
    }
}
~~~

Without `createSlider()`, the compiler may report an error equivalent to:

~~~text
WindowsFactory is not abstract and does not override
abstract method createSlider() in UiFactory
~~~

This is **contract propagation cost** that adding a concrete factory for a **new family** normally does not cause.

### Distinguishing source compatibility and binary compatibility in Java

Adding an abstract method to a Java interface:

- **Is not source-compatible** with older concrete classes when recompiling if they have not yet implemented the new method.
- **Can be binary-compatible under Java linkage rules** for older already-compiled classes; therefore, do not claim with certainty that every old class immediately fails upon loading.
- **Can cause `AbstractMethodError` at runtime** if new code calls the new method on an old implementation that does not supply it.

For example, an application using separately packaged plugins might still load an old factory, yet when a new screen calls `factory.createSlider()`, that factory version does not satisfy the newly extended contract. Thus, you must have a release plan, API version checks, or capability support constraints.

### Why isn't `default createSlider()` necessarily the answer?

Sometimes API authors try adding:

~~~java
interface UiFactory {
    Button createButton();
    Checkbox createCheckbox();

    default Slider createSlider() {
        throw new UnsupportedOperationException("Slider not supported");
    }
}
~~~

Old factories do not have to implement it right away, but clients calling `createSlider()` can receive a runtime error. This **weakens the promise** that a `UiFactory` provides the full product family.

Using `default` is only appropriate if the contract accepts **optional features** and clients have a policy for handling unavailable products. If all families are required to support Slider, you should update implementations and test explicitly.

## 6. Adding a new family usually keeps the old contract stable

With the same `UiFactory` contract having Button and Checkbox, adding Linux only requires implementing a new factory:

~~~java
final class LinuxFactory implements UiFactory {
    @Override
    public Button createButton() {
        return new LinuxButton();
    }

    @Override
    public Checkbox createCheckbox() {
        return new LinuxCheckbox();
    }
}
~~~

`WindowsFactory` and `MacFactory` do not need to know `LinuxFactory` was created. Screens can also keep receiving `UiFactory` via constructor:

~~~java
final class SettingsScreen {
    private final Button saveButton;
    private final Checkbox notifications;

    SettingsScreen(UiFactory factory) {
        this.saveButton = factory.createButton();
        this.notifications = factory.createCheckbox();
    }
}
~~~

Once the client already uses the right interface, you can pass `new LinuxFactory()` without modifying `SettingsScreen`.

**However, selecting or publishing Linux still has costs:**

- If using a centralized `switch (platform)`, add the Linux branch.
- If using `EnumMap<Platform, Supplier<UiFactory>>`, update the enum if needed and add the Linux factory registration.
- If using `ServiceLoader<UiFactory>` and independent plugins, package the Linux provider with its descriptor/`provides`; the host may remain unchanged if it uses open identifiers and a compatible API.
- If Linux requires native libraries (*native dependency*), building, packaging, and testing the new platform can be complex.

Thus, the Abstract Factory pattern mainly reduces **change propagation to clients**, rather than eliminating the effort of implementing a new platform.

## 7. Tracking changes with a diagram

~~~mermaid
flowchart LR
    subgraph Existing["Before change: 2 families × 2 types"]
        EF["UiFactory"]
        EW["WindowsFactory"]
        EM["MacFactory"]
        EF --> EW
        EF --> EM
    end
    A["Add Linux family"] --> LF["LinuxFactory"]
    LF --> LP["LinuxButton + LinuxCheckbox"]
    B["Add Slider type"] --> SI["Slider interface"]
    B --> AF["UiFactory.createSlider()"]
    AF --> UW["WindowsFactory: edit"]
    AF --> UM["MacFactory: edit"]
    UW --> WS["WindowsSlider"]
    UM --> MS["MacSlider"]
~~~

On the **add family** branch, changes center on a new group of classes and the registration point. On the **add type** branch, a single method on the shared contract triggers edits across multiple existing classes.

### Matrix after fulfilling both requests

| Family \ Type | Button | Checkbox | Slider |
| --- | --- | --- | --- |
| Windows | `WindowsButton` | `WindowsCheckbox` | `WindowsSlider` |
| macOS | `MacButton` | `MacCheckbox` | `MacSlider` |
| Linux | `LinuxButton` | `LinuxCheckbox` | `LinuxSlider` |

At this point the system has `F = 3`, `P = 3`, meaning `9` concrete ConcreteProduct classes in the matrix. Each concrete factory must return all three products of its own family.

## 8. Self-contained Java example after extending along both dimensions

The following example illustrates the state **after** supporting both Linux and Slider. It lets you verify that clients use a shared interface and each factory creates all three products of the same family.

Save as `ExpansionCostDemo.java`:

~~~java
public class ExpansionCostDemo {
    interface Button {
        String render();
    }

    interface Checkbox {
        String render();
    }

    interface Slider {
        void setValue(int value);
        int getValue();
        String render();
    }

    interface UiFactory {
        Button createButton();
        Checkbox createCheckbox();
        Slider createSlider();
    }

    static final class WindowsButton implements Button {
        public String render() {
            return "Windows Button";
        }
    }

    static final class WindowsCheckbox implements Checkbox {
        public String render() {
            return "Windows Checkbox";
        }
    }

    static final class MacButton implements Button {
        public String render() {
            return "macOS Button";
        }
    }

    static final class MacCheckbox implements Checkbox {
        public String render() {
            return "macOS Checkbox";
        }
    }

    static final class LinuxButton implements Button {
        public String render() {
            return "Linux Button";
        }
    }

    static final class LinuxCheckbox implements Checkbox {
        public String render() {
            return "Linux Checkbox";
        }
    }

    // A shared base class can be used to reuse value rules.
    static abstract class BaseSlider implements Slider {
        private int value;

        @Override
        public final void setValue(int value) {
            if (value < 0 || value > 100) {
                throw new IllegalArgumentException(
                        "Slider value must be between 0 and 100");
            }
            this.value = value;
        }

        @Override
        public final int getValue() {
            return value;
        }

        protected final String text(String family) {
            return family + " Slider(" + value + ")";
        }
    }

    static final class WindowsSlider extends BaseSlider {
        @Override
        public String render() {
            return text("Windows");
        }
    }

    static final class MacSlider extends BaseSlider {
        @Override
        public String render() {
            return text("macOS");
        }
    }

    static final class LinuxSlider extends BaseSlider {
        @Override
        public String render() {
            return text("Linux");
        }
    }

    static final class WindowsFactory implements UiFactory {
        public Button createButton() {
            return new WindowsButton();
        }

        public Checkbox createCheckbox() {
            return new WindowsCheckbox();
        }

        public Slider createSlider() {
            return new WindowsSlider();
        }
    }

    static final class MacFactory implements UiFactory {
        public Button createButton() {
            return new MacButton();
        }

        public Checkbox createCheckbox() {
            return new MacCheckbox();
        }

        public Slider createSlider() {
            return new MacSlider();
        }
    }

    static final class LinuxFactory implements UiFactory {
        public Button createButton() {
            return new LinuxButton();
        }

        public Checkbox createCheckbox() {
            return new LinuxCheckbox();
        }

        public Slider createSlider() {
            return new LinuxSlider();
        }
    }

    static final class SettingsScreen {
        private final Button button;
        private final Checkbox checkbox;
        private final Slider volume;

        SettingsScreen(UiFactory factory) {
            button = factory.createButton();
            checkbox = factory.createCheckbox();
            volume = factory.createSlider();
            volume.setValue(60);
        }

        String render() {
            return button.render() + " | "
                    + checkbox.render() + " | "
                    + volume.render();
        }
    }

    // Only in the testing part do we need to know concrete classes.
    static void verifyFamily(
            UiFactory factory,
            Class<? extends Button> expectedButton,
            Class<? extends Checkbox> expectedCheckbox,
            Class<? extends Slider> expectedSlider) {
        if (!expectedButton.isInstance(factory.createButton())
                || !expectedCheckbox.isInstance(factory.createCheckbox())
                || !expectedSlider.isInstance(factory.createSlider())) {
            throw new AssertionError("Factory mixes product families");
        }

        Slider slider = factory.createSlider();
        slider.setValue(75);
        if (slider.getValue() != 75) {
            throw new AssertionError("Slider contract was violated");
        }

        boolean rejected = false;
        try {
            slider.setValue(101);
        } catch (IllegalArgumentException expected) {
            rejected = true;
        }
        if (!rejected) {
            throw new AssertionError("Slider accepted invalid value");
        }
    }

    public static void main(String[] args) {
        UiFactory windows = new WindowsFactory();
        UiFactory mac = new MacFactory();
        UiFactory linux = new LinuxFactory();

        verifyFamily(windows, WindowsButton.class,
                WindowsCheckbox.class, WindowsSlider.class);
        verifyFamily(mac, MacButton.class,
                MacCheckbox.class, MacSlider.class);
        verifyFamily(linux, LinuxButton.class,
                LinuxCheckbox.class, LinuxSlider.class);

        System.out.println(new SettingsScreen(windows).render());
        System.out.println(new SettingsScreen(mac).render());
        System.out.println(new SettingsScreen(linux).render());
        System.out.println("PASS: 3 families");
    }
}
~~~

Compile and run with the JDK:

~~~bash
javac -encoding UTF-8 ExpansionCostDemo.java
java ExpansionCostDemo
~~~

Expected output:

~~~text
Windows Button | Windows Checkbox | Windows Slider(60)
macOS Button | macOS Checkbox | macOS Slider(60)
Linux Button | Linux Checkbox | Linux Slider(60)
PASS: 3 families
~~~

The code places each ConcreteProduct in a nested class so it can compile as **a single Java file**. In a real project, classes are usually split into separate modules or packages to express API and implementation boundaries.

The three factories **share one contract** consisting of `createButton()`, `createCheckbox()`, and `createSlider()`. When switching the family passed into `SettingsScreen`, the screen code **does not need to change**. When adding the Slider type, on the other hand, **all three factories** in the final state must know how to create Slider.

## 9. Testing the cost of change: which checks must be added?

Class count alone is insufficient to assess readiness of a change. You must look at specific tests.

### For the add-Linux-family change

- Check `LinuxFactory.createButton()` returns `LinuxButton`.
- Check `LinuxFactory.createCheckbox()` returns `LinuxCheckbox`.
- If the system already has Slider, check `LinuxFactory.createSlider()` returns `LinuxSlider`.
- Test shared product-interface behaviors for the Linux ConcreteProducts.
- Test the Linux selection or registration step in the composition root.
- Run regression tests to ensure adding Linux did not alter Windows/macOS.

### For the add-Slider-type change

- Test `setValue(0)`, `setValue(100)`, and reading back with `getValue()` across **every family**.
- Test out-of-range values, such as `-1` and `101`.
- Verify `WindowsFactory`, `MacFactory`, and any other factories create right-family Sliders.
- Test new clients using Slider via `UiFactory`.
- Verify changing the abstract factory does not break provider builds in other modules/plugins.
- Regression-test Button and Checkbox, especially after updating interfaces and factory wiring.

### Distinguishing product tests from factory tests

| Test | Question answered |
| --- | --- |
| **Product contract test** | Does `Slider` across all families uphold the 0–100 value constraint? |
| **Factory family test** | Does `WindowsFactory` actually create `WindowsSlider`? |
| **Client integration test** | Does `SettingsScreen` receiving `UiFactory` render the full suite? |
| **API compatibility test** | Do legacy plugins stay compatible when `createSlider()` is added? |

A product can work properly yet be created by a **wrong-family factory**; a factory can create the right class whose implementation still has behavioral bugs. These tests therefore complement one another.

## 10. Estimating with an adjustable cost model

To avoid blanket statements like "always easy" or "always hard," you can model effort by **terms**. This is an **evaluation model**, not standard timing for every project.

Let:

- `c_p`: average effort to create and test **one new ConcreteProduct**.
- `c_f`: effort to create and test **one new ConcreteFactory**.
- `c_u`: effort to edit and test **one existing ConcreteFactory** when adding a method.
- `c_a`: effort to design, publish, and verify a **factory API** change.
- `c_r`: effort to configure/register a new variant, plus related integration tests.

When adding **one family**:

\[
E_{\text{family}} \approx P \cdot c_p + c_f + c_r
\]

When adding **one type**:

\[
E_{\text{type}} \approx F \cdot c_p + F \cdot c_u + c_a
\]

These are **simplified** formulas. Regression testing, documentation, OS integration, release processes, and plugin upgrades must be added if the project has those requirements. The `c_p` coefficient can also vary drastically across families or product types; when greater precision is needed, sum individual tasks instead of using an average.

### Illustrative example, not real-world metrics

Suppose a system has `F = 4` families, `P = 3` types; the team estimates:

- `c_p = 2` effort units.
- `c_f = 2`.
- `c_r = 1`.
- `c_u = 1`.
- `c_a = 3`.

Then:

\[
E_{\text{family}} \approx 3(2)+2+1 = 9
\]

\[
E_{\text{type}} \approx 4(2)+4(1)+3 = 15
\]

Under **these assumptions**, adding a type costs more than adding a family. However, if the new platform requires writing a complex GUI adapter layer, or `P` grows to 20 types, the conclusion can flip.

The value of the formulas is exposing **assumptions and cost items**, helping the team discuss based on project characteristics rather than preconceived notions that one extension style is always cheaper than the other.

## 11. Connection to the Open/Closed Principle

Abstract Factory is often evaluated against the **Open/Closed Principle (OCP)**: components should be open for extension while limiting modifications to stable code.

### Extending by family

When adding `LinuxFactory`, the `Button`, `Checkbox`, and `UiFactory` interfaces usually **remain unchanged**. Clients using only interfaces also remain unchanged. Hence, Abstract Factory generally exhibits **good extensibility along the product-family dimension**.

### Extending by type

When adding `Slider`, the `UiFactory` contract must expand; all older concrete factories must implement the new method. This shows that **a design pattern is not completely closed against every kind of change**.

An architecture cannot simultaneously optimize for every extension dimension without trade-offs. Choosing Abstract Factory should be based on **the frequent direction of change and the invariants that must hold**:

- Frequently adding **platforms/families** while widget types stay fairly stable → Abstract Factory fits very well.
- Frequently adding **widget types** while having many implementing families → weigh the cost of upgrading the shared interface.
- Both dimensions changing rapidly → evaluate product grouping, API versioning, and plugin boundaries from the start.

## 12. When should you split factories or change the design?

Do not split interfaces just to avoid editing a few lines of code. Fragmentation also increases dependency count and can lose the guarantee of creating **same-family** objects.

Options to consider:

| Approach | When suitable | Trade-off |
| --- | --- | --- |
| **One `UiFactory` with all methods** | Product types are genuinely a mandatory same-family suite | Adding a new type requires updating every concrete factory |
| **Extended interface** `UiFactoryWithSlider extends UiFactory` | Slider exists only in some families or plugins must upgrade in phases | Clients must know or have a way to check support for the extended interface |
| **Multiple small factories per widget group** | Product groups have independent change lifecycles | Requires coordination mechanisms to maintain style consistency when used together |
| **Theme/stylesheet** | Differences are only colors, fonts, or sizes with the same implementation | Does not handle behavioral or platform-API differences well |
| **Factory registry by product type** | Product types are very open and loaded as independent extensions | Can lose compile-time guarantees that every family has all types; needs runtime checks |

For example, `UiFactoryWithSlider` can be used during a transition period:

~~~java
interface UiFactoryWithSlider extends UiFactory {
    Slider createSlider();
}
~~~

Old plugins implementing only `UiFactory` can continue serving screens that do not need Slider. New screens need a factory implementing `UiFactoryWithSlider` or an explicit rejection/fallback policy.

This approach **is not free**: clients and the composition root must handle the possibility that a variant does not yet support Slider. If product requirements mandate Slider across all families, updating all factories to the shared contract may be simpler and easier to control.

## 13. Evaluation checklist before implementing a change

When the development team receives a new requirement, answer in order:

1. **Row or column change?** Adding a new family or adding a new product type?
2. **How many families `F` and types `P` currently exist?** Is the matrix populated for all pairs?
3. **How many ConcreteProducts must be created?** Around `P` for adding a family; around `F` for adding a type.
4. **Is the abstract factory interface modified?** If so, which modules implement that interface?
5. **Are there independently released providers/plugins?** What compatibility and API versioning plan is needed?
6. **Where is same-family consistency guaranteed?** Does each factory return its own ConcreteProducts?
7. **Does client code depend on concrete classes?** If so, what additional sites must be modified?
8. **Which test suites need additions?** Product contract, factory wiring, integration, regression?
9. **Can mandatory and optional features be distinguished?** Avoid using `UnsupportedOperationException` in place of an unclear contract.
10. **Do the cost coefficients fit the project?** Does a new platform have hard-to-integrate native tooling, or does a new product type impact many plugins?

Once these questions are answered, the team has a solid basis to pick an approach and estimate impact.

## 14. Practice exercises

### Exercise 1 — Counting changes

An application has **6 families**, each with **4 product types**; all factories implement a single shared interface.

- How many ConcreteProducts exist before the change?
- Adding a 7th family requires at least how many new ConcreteProducts?
- Adding a 5th product type requires how many new ConcreteProducts?
- Which change requires modifying **6 existing concrete factories**?

**Hint:** Initially `6 × 4 = 24` ConcreteProducts; adding a family needs `4` ConcreteProducts; adding a type needs `6` ConcreteProducts and updates to all `6` existing factories.

### Exercise 2 — API compatibility analysis

An application publishes `ui-api.jar` with `UiFactory` having only Button and Checkbox, while customers develop their own factory plugins. The vendor wants to add `Slider createSlider()`.

Distinguish:

- What happens when customers **recompile** an old concrete factory against the new API?
- What can happen if the new program calls `createSlider()` on **an already-compiled legacy plugin class**?
- Under what circumstances would you choose a synchronized upgrade, an extended interface, or `default`?

### Exercise 3 — Comparing change directions with data

Suppose `F = 3`, `P = 12`, `c_p = 1`, `c_f = 2`, `c_r = 1`, `c_u = 1`, and `c_a = 2`.

Compute `E_{\text{family}}` and `E_{\text{type}}` using the formulas in Section 10. Explain why the result can differ from the intuition "adding a type always costs more."

### Exercise 4 — Identifying design choices

One application has 20 themes differing only in colors and has two widget types. Another application has three operating systems, each using separate widget APIs with 15 component types. Should the same Abstract Factory strategy be used for both? Point out the conditions where theming suffices and the conditions requiring platform-specific ConcreteProducts.

### Exercise 5 — Testing after changes

Using the `ExpansionCostDemo` example, intentionally edit `MacFactory.createSlider()` to return `new WindowsSlider()`. Predict which test detects the violation. Then restore `MacSlider` and try setting the value to 101 to verify the shared rule.

## 15. Self-check questions and conclusion

1. Why does adding a product family usually not require changing `UiFactory`?
2. Why can adding a product type force every existing concrete factory to be modified?
3. What does the formula `F × P` measure, and what does it **not** measure?
4. Why can you not determine cost solely from the number of new classes?
5. What is the major risk of adding an abstract method to an interface implemented by external plugins?
6. How do you test both Slider behavior and product-family consistency?
7. When should you consider an extended interface or multiple smaller factories?

**Conclusion:** In Abstract Factory, **adding a product family** typically concentrates cost on **one concrete factory and the products of the new family**; **adding a product type** typically spreads cost to **the abstract factory contract and all existing concrete factories**. The number of ConcreteProducts to add is roughly `P` and `F` respectively for a full matrix. Final implementation cost also depends on behavioral difficulty, integration, testing, and API compatibility. Choosing a good design means knowing which dimension of change is worth optimizing for and ensuring all product families continue to fulfill the shared contract.
