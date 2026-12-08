# Avoiding Over-Specified Concrete Class Assertions and Adding Regression Tests When Introducing New Families

## 1. A Common Testing Problem with Abstract Factory

In the **Abstract Factory** creational design pattern, the client uses products through interfaces, while each **ConcreteFactory** determines the concrete class for each product role in a family. Consequently, tests should verify the **behavior and collaboration capability** the client relies on, not just the class names instantiated.

Suppose an application has three UI families: **Classic**, **Touch**, and **Kiosk**. Each family provides two roles:

| Role | Classic | Touch | Kiosk |
| --- | --- | --- | --- |
| `Button` | Classic-styled button | Button for touchscreens | Button on kiosk hardware |
| `Checkbox` | Classic checkbox | Touch checkbox | Kiosk checkbox |
| Concrete factory | `ClassicFactory` | `TouchFactory` | `KioskFactory` |

A client such as `SettingsScreen` simply calls `factory.createButton()` and `factory.createCheckbox()`. The client expects the roles to behave properly and belong to the same family, **without needing to know the exact concrete class** behind each product.

So if a test writes:

```java
Button button = new ClassicFactory().createButton();
assertEquals("ClassicButton", button.getClass().getSimpleName());
```

what is the issue? This test forces the class name `ClassicButton` to become part of the expectation, even though the client **does not use class names**. If a developer later renames it to `DesktopButton`, wraps it in a decorator or proxy, or swaps in an equivalent implementation, the test fails even though the behavior the client needs remains intact.

That is **testing coupled too tightly to implementation details** (*over-specification*). It catches code edits yet produces false alarms during refactoring, while still potentially missing behavioral bugs or mixed-family products.

> **Principle:** Write assertions against the **stable contract observable by the client**. Assert concrete class names/types only if class identity is genuinely an API or integration requirement.

## 2. Distinguishing What Must Hold True from How It Is Currently Implemented

### 2.1. Volatile Implementation Details

The following checks are typically overly strict for a client that only uses `Button`:

```java
assertEquals(ClassicButton.class, button.getClass());
assertEquals("ClassicButton", button.getClass().getSimpleName());
assertTrue(button.toString().contains("ClassicButton"));
```

These lines check class name, exact runtime class, or debug representation. If the public contract merely requires `Button.click()` to produce `Action.SAVE`, they **do not measure what matters most**.

Instead, a contract-based test can look like:

```java
Button button = factory.createButton();
assertNotNull(button);
assertEquals(Action.SAVE, button.click());
```

`assertEquals` and `assertNotNull` in these two snippets are illustrative **JUnit** syntax, not calls from the standalone Java program in section 5. The core shift is moving from checking *which class was created* to checking *what the product does*.

### 2.2. Contracts Should Be Verified at Multiple Layers

| Contract Layer | Testing Question | Useful Assertion Example |
| --- | --- | --- |
| **Product roles** | Does the factory supply both `Button` and `Checkbox`? | Non-`null` return values, each product usable via its interface |
| **Product behavior** | Does the product honor the semantics of its operations? | `click()` produces `SAVE`; `toggle()` flips state accurately |
| **Family consistency** | Do the roles belong to the selected variant? | Every product from `KioskFactory` satisfies the Kiosk contract |
| **Product collaboration** | Do the products work together properly? | Client uses button and checkbox without branching on concrete classes |
| **Lifecycle and state** | Is state accidentally shared? | Two checkboxes are independent when the contract requires fresh instances per screen |
| **Errors and boundaries** | What happens on bad input or if creating one product fails? | Fails per contract without publishing a half-built product suite |

Not all families need identical visual appearance. For example, **Kiosk button dimensions may differ from Classic buttons**. The shared test suite should verify the semantics of `SAVE`, whereas dimensions or touch ergonomics are **Kiosk-specific requirements** and belong in dedicated tests.

### 2.3. When Is Asserting Concrete Classes Reasonable?

There is no absolute rule banning `instanceof` or `getClass()` in tests. They are useful when:

- An integration API **mandates** receiving a specific subclass/concrete class, e.g., an external library inspecting runtime classes.
- A factory has a **published concrete-class mapping contract** where changing the class would be a breaking change.
- Testing an **adapter, serializer, or reflection mechanism** with explicit requirements on produced types.
- Needing localized internal unit tests for a specific constructor or class, distinct from shared client behavioral tests.

In such cases, **confine class-type assertions to appropriate mapping/integration tests**, rather than letting them spread across every client test. Nor does `instanceof` on its own verify any behavior the product must perform.

## 3. A Shared Contract Test Suite for All Families

A powerful way to test Abstract Factory is to define a **contract test suite** and apply the same rules to **every concrete factory**.

Suppose `Button` can `click()` to return `Action.SAVE`, and `Checkbox` can `toggle()` its selected state. The behaviors that must remain stable:

1. `createButton()` and `createCheckbox()` return non-`null` objects.
2. Both products carry the **expected family** matching the factory selected for each test case.
3. `Button.click()` performs `SAVE` across all families.
4. `Checkbox.toggle()` transitions `false → true → false`.
5. If the contract says each checkbox has independent state, toggling one checkbox never mutates another.
6. The client can use both products without knowing concrete class names.

Every rule must derive from the **actual effective product contract**. Do not habitually assert `a != b` for every product type: an immutable codec may legitimately be shared. For checkboxes with per-screen state in this example, requiring fresh instances makes sense.

### Do Not Let a Factory "Grade" Itself

If a test writes:

```java
assertEquals(factory.familyId(), factory.createButton().familyId());
```

both values could originate from the same faulty implementation. For example, if `KioskFactory` is miswritten to return `ClassicButton` and also report `familyId() = CLASSIC`, the comparison still passes.

For per-family tests, pass in the **independently declared expected value**, such as `verifyFamily(KIOSK, new KioskFactory())`. Then a Classic product sneaking into Kiosk will be caught.

Even so, `familyId()` is still just **metadata**; it can be misdeclared. Behavioral, integration, and protocol/data tests remain necessary to confirm real compatibility.

## 4. Two-Layer Testing: Shared vs. Variant-Specific

```mermaid
flowchart TD
    A["List of families to support"] --> B["Iterate the same contract test suite"]
    B --> C["ClassicFactory"]
    B --> D["TouchFactory"]
    B --> E["New KioskFactory"]
    C --> F["Button / Checkbox / Client contract"]
    D --> F
    E --> F
    C --> G["Dedicated test: Classic UI"]
    D --> H["Dedicated test: Touch interaction"]
    E --> I["Dedicated test: Kiosk UI"]
    F --> J["Regression: shared behaviors stay unbroken"]
    G --> J
    H --> J
    I --> J
```

**Layer 1 — Shared contract tests:** run across every supported factory. These tests must never depend on `ClassicButton`, `TouchCheckbox`, or any other concrete product name.

**Layer 2 — Variant-specific tests:** verify genuinely required differences: Touch hit-target dimensions, Kiosk contrast ratios, Classic keyboard sequences, or vendor-specific protocol formatting. At this layer, specific values can be asserted because they form **that variant's own contract**.

Crucially, do not turn shared contract tests into a copy of Classic's dedicated tests. If a test assumes every button has CSS class `classic-button` or Classic's pixel size, adding Kiosk will fail not because Kiosk is broken, but because **expectations were placed at the wrong layer**.

## 5. Complete Java Example: One Test Suite Iterating Three Families

The following example runs with the JDK alone, without JUnit. `check(...)` throws `AssertionError` on contract violations; unlike Java's `assert` keyword, it **does not depend on the `-ea` flag**.

The three concrete factories are Classic, Touch, and Kiosk. Each family implements both roles, yet the test suite contains **zero concrete class name comparisons**.

```java
// Save as FamilyContractTestDemo.java
import java.util.Objects;

public class FamilyContractTestDemo {
    enum Family { CLASSIC, TOUCH, KIOSK }
    enum Action { SAVE }

    interface Button {
        Family family();
        Action click();
    }

    interface Checkbox {
        Family family();
        boolean isSelected();
        void toggle();
    }

    interface WidgetFactory {
        Button createButton();
        Checkbox createCheckbox();
    }

    // Shared implementation for checkbox state-toggling behavior.
    static abstract class StatefulCheckbox implements Checkbox {
        private boolean selected;

        @Override
        public boolean isSelected() {
            return selected;
        }

        @Override
        public void toggle() {
            selected = !selected;
        }
    }

    static final class ClassicButton implements Button {
        public Family family() { return Family.CLASSIC; }
        public Action click() { return Action.SAVE; }
    }

    static final class ClassicCheckbox extends StatefulCheckbox {
        public Family family() { return Family.CLASSIC; }
    }

    static final class TouchButton implements Button {
        public Family family() { return Family.TOUCH; }
        public Action click() { return Action.SAVE; }
    }

    static final class TouchCheckbox extends StatefulCheckbox {
        public Family family() { return Family.TOUCH; }
    }

    // Family added later: Kiosk.
    static final class KioskButton implements Button {
        public Family family() { return Family.KIOSK; }
        public Action click() { return Action.SAVE; }
    }

    static final class KioskCheckbox extends StatefulCheckbox {
        public Family family() { return Family.KIOSK; }
    }

    static final class ClassicFactory implements WidgetFactory {
        public Button createButton() { return new ClassicButton(); }
        public Checkbox createCheckbox() { return new ClassicCheckbox(); }
    }

    static final class TouchFactory implements WidgetFactory {
        public Button createButton() { return new TouchButton(); }
        public Checkbox createCheckbox() { return new TouchCheckbox(); }
    }

    static final class KioskFactory implements WidgetFactory {
        public Button createButton() { return new KioskButton(); }
        public Checkbox createCheckbox() { return new KioskCheckbox(); }
    }

    // Client uses only interfaces, unaware of concrete class names.
    static final class SettingsScreen {
        private final Button saveButton;
        private final Checkbox notifications;

        SettingsScreen(WidgetFactory factory) {
            Objects.requireNonNull(factory, "factory");
            saveButton = Objects.requireNonNull(
                    factory.createButton(), "saveButton");
            notifications = Objects.requireNonNull(
                    factory.createCheckbox(), "notifications");
        }

        Action toggleAndSave() {
            notifications.toggle();
            return saveButton.click();
        }

        boolean notificationsEnabled() {
            return notifications.isSelected();
        }
    }

    // Composition root or registry: maps family name to factory.
    static WidgetFactory selectFactory(Family family) {
        switch (family) {
            case CLASSIC: return new ClassicFactory();
            case TOUCH: return new TouchFactory();
            case KIOSK: return new KioskFactory();
            default:
                throw new IllegalArgumentException(
                        "Unsupported family: " + family);
        }
    }

    static void check(boolean ok, String explanation) {
        if (!ok) {
            throw new AssertionError(explanation);
        }
    }

    // Same test suite applied to EVERY concrete factory.
    static void verifyContract(Family expected, WidgetFactory factory) {
        Button button = Objects.requireNonNull(
                factory.createButton(), "Button must exist");
        Checkbox first = Objects.requireNonNull(
                factory.createCheckbox(), "Checkbox must exist");

        // Expected value comes from the test case, not read from the factory.
        check(button.family() == expected,
                "Wrong button family for " + expected);
        check(first.family() == expected,
                "Wrong checkbox family for " + expected);

        // Behavioral contract, no runtime class-name checks.
        check(button.click() == Action.SAVE,
                "Button action must be SAVE");
        check(!first.isSelected(), "Checkbox initially unchecked");
        first.toggle();
        check(first.isSelected(), "Checkbox must become checked");
        first.toggle();
        check(!first.isSelected(), "Checkbox must become unchecked");

        // Here the contract requires per-screen checkboxes,
        // so two creations must have independent state.
        Checkbox second = factory.createCheckbox();
        check(second != null, "Second checkbox must exist");
        check(second.family() == expected,
                "Wrong second checkbox family");
        check(second != first, "Checkbox instances must be separate");
        first.toggle();
        check(!second.isSelected(),
                "Checkbox state leaked between instances");

        SettingsScreen screen = new SettingsScreen(factory);
        check(screen.toggleAndSave() == Action.SAVE,
                "Screen failed to save");
        check(screen.notificationsEnabled(),
                "Screen failed to toggle notifications");
    }

    // Intentionally faulty to prove tests catch mixed families.
    static final class BrokenKioskFactory implements WidgetFactory {
        public Button createButton() { return new KioskButton(); }

        public Checkbox createCheckbox() {
            return new ClassicCheckbox(); // Wrong family despite matching interface!
        }
    }

    public static void main(String[] args) {
        int count = 0;
        for (Family family : Family.values()) {
            verifyContract(family, selectFactory(family));
            System.out.println("PASS: " + family);
            count++;
        }
        System.out.println("Checked " + count + " families");

        boolean detected = false;
        try {
            verifyContract(Family.KIOSK, new BrokenKioskFactory());
        } catch (AssertionError failure) {
            detected = true;
            System.out.println("Detected mismatch: "
                    + failure.getMessage());
        }
        check(detected, "Broken factory escaped regression test");
    }
}
```

Compile and run:

```bash
javac FamilyContractTestDemo.java
java FamilyContractTestDemo
```

Expected output:

```text
PASS: CLASSIC
PASS: TOUCH
PASS: KIOSK
Checked 3 families
Detected mismatch: Wrong checkbox family for KIOSK
```

### Reading the Example Through a Regression Lens

- `verifyContract(expected, factory)` is **one shared test suite**. When adding `KioskFactory`, there is no need to copy and rename assertions specifically for Kiosk.
- `expected` is supplied separately from the test case. If `KioskFactory` mistakenly returns `ClassicCheckbox`, the test catches it rather than trusting a factory-reported value.
- Client `SettingsScreen` is tested via **observable actions and state**; the suite never needs to access `KioskButton` or `ClassicCheckbox`.
- Checking `second != first` is valid only because **this example's contract requires per-checkbox state isolation**. It is not a universal rule of Abstract Factory.
- `Family.values()` ensures that adding a new enum constant prompts the test loop to demand support in `selectFactory(...)`. However, if a new factory exists **without being registered in the enum/registry**, the loop will not discover it automatically.

The program demonstrates catching one common bug; it **does not prove every compatibility aspect**. Real systems need additional interaction, data, error, lifecycle, and family-specific tests.

## 6. Process for Adding a New Family Without Losing Regression Coverage

Suppose the system starts with Classic and Touch and now needs Kiosk. Split the workflow into **extending implementations** and **verifying no contract breakage**:

1. **Lock down shared invariants:** document that every `Button` emits `Action.SAVE`, every `Checkbox` toggles state as specified, and products match the chosen family.
2. **Create new concrete products:** implement `KioskButton` and `KioskCheckbox` against the existing interfaces.
3. **Create `KioskFactory`:** provide every mandatory role; avoid returning Classic products just to "fill gaps" if they are incompatible.
4. **Register the new family in the composition root/registry:** update the supported family list and matching factory; never let a concrete factory exist unexercised by tests.
5. **Re-run contract tests against *all* families:** Classic, Touch, and Kiosk. Adding a new family must not alter shared behavioral expectations.
6. **Write Kiosk-specific tests:** check characteristics genuinely required of Kiosk, such as touch-target size, contrast, or navigation behavior.
7. **Run client and integration tests:** clients configured with `KioskFactory` must work without scattered `if (kiosk)` branches.
8. **Run regression/CI:** include unit, contract, integration, and necessary visual checks across the system; inspect both old and new families.

### Regression Matrix When Adding Kiosk

| Test Group | Classic | Touch | Kiosk | Expectation |
| --- | :---: | :---: | :---: | --- |
| Factory supplies all mandatory roles | ✓ | ✓ | ✓ | Never returns `null` or skips methods |
| Shared `Button`/`Checkbox` behavior | ✓ | ✓ | ✓ | Preserves contract |
| Products belong to the right family | ✓ | ✓ | ✓ | No variant mixing |
| Client uses only abstract interfaces | ✓ | ✓ | ✓ | Same client scenario works |
| State/lifecycle per contract | ✓ | ✓ | ✓ | No unintended state sharing, proper cleanup |
| Dedicated display/interaction requirements | Per Classic | Per Touch | Per Kiosk | Does not force identical appearance across families |

**Do not run only the new Kiosk tests.** If adding a product role or updating an interface affects all factories, regression runs on Classic and Touch catch accidental breakages to prior contracts.

## 7. Preventing the Regression Suite from Missing a Family

A good contract test suite **is only as valuable as the factories actually fed into it**. Common risks:

- `KioskFactory` was created, yet forgotten in `FactoryRegistry` or the parameterized test data source.
- The test list pulls from a **registry missing an entry**, leaving tests green while one factory never executes.
- The suite calls only `new ClassicFactory()` even though the application already supports multiple families.
- Using `default: return new ClassicFactory()` when an enum gains a new family, masking registration omissions.

Countermeasures to consider:

1. Use an **explicitly curated list of supported families** (enum or controlled configuration) as input to contract tests.
2. Require every new family addition to include **factory registration and dedicated tests** in code review.
3. If the system uses plugin discovery, compare the published family list against actually loaded factories rather than testing an implicit hardcoded subset.
4. Let tests **fail loudly** when a family lacks a mapping, rather than silently falling back to a default factory.
5. Report the count and identities of executed families in CI so coverage gaps are easy to spot.

If the supported family list comes from the exact configuration source under test, keep an **independent cross-check** (e.g., published feature list or deployment config) to avoid a "missing from both app and tests yet still green" situation.

## 8. Do Not Write Tests Against Representations Free to Change

### 8.1. Class Names, Package Names, and Internal Call Order

Unless required by the contract, do not assert:

```java
assertEquals("com.example.ui.ClassicButton",
             button.getClass().getName());
verify(factory).createButton(); // Must every client call it strictly once?
```

Factory call counts **can** be part of a contract when resource allocation must be controlled. However, if you only care that the screen executes `SAVE` properly, forcing exactly one call breaks tests when the system validly adopts lazy initialization, caching, or prefetching.

### 8.2. Display Content and Snapshots

If a family is permitted to render differently, do not use Classic's snapshot as the baseline for Touch/Kiosk. You can verify:

- **Shared part:** action labels are present, checked state is reflected accurately, navigation works.
- **Dedicated part:** touch-target dimensions, contrast colors, accessibility standards for the chosen family.

Snapshot or visual regression tests are useful when visual appearance **truly is a controlled requirement**. When using them, maintain separate baselines per family/environment and a mechanism to review intentional changes. Never treat valid visual differences as shared contract failures.

### 8.3. Bugs Can Still Occur Even When Every Class Name Matches

For example, `KioskCheckbox` has the right class name yet `toggle()` always leaves `selected=false`. A `getClass().getSimpleName()` test stays green; a behavioral test fails. Conversely, an `AccessibleCheckboxDecorator` adapter that upholds the contract can be rejected by class-name assertions even though the client works seamlessly.

Therefore, ask whenever adding an assertion: **"Is this an observable client requirement, or just how the code happens to be written today?"**

## 9. Choosing the Right Testing Layer to Reduce Duplication

| Layer | Purpose | What to Avoid |
| --- | --- | --- |
| **Concrete product unit test** | Rules, boundaries, and specific behaviors of `Button`, `Checkbox` | Treating class names as proof of behavior |
| **AbstractFactory contract test** | Every factory provides all roles, right family, and shared contract | Writing separate assertion sets per family for identical rules |
| **Client unit test** | `SettingsScreen` uses proper abstractions and behavior | Forcing client to instantiate real `ClassicButton` or know implementations |
| **Integration test** | Same-family products collaborate properly with real protocols/resources | Using only mocks without needed integration tests |
| **New-family regression test** | New family satisfies contract; old families stay unbroken when extending | Running only new-family tests and skipping Classic/Touch |
| **Visual/UI test** | Meaningful presentation and interaction properties | Applying one family's pixels/snapshots to all families |

In client unit tests, you can pass a `FakeFactory` returning fake products implementing the interfaces, testing the client independently of UI toolkits or constructors. Yet fakes **do not replace** contract tests on real concrete factories; both layers serve distinct goals.

For systems with multiple data or protocol versions, checking `family()` catches only part of potential bugs. Add tests for real data exchange and business rules, including version mismatches and incompatibilities.

## 10. Checklist Before Accepting a New Family

1. Which behaviors form the **shared contract** across all families? Do assertions accurately reflect those behaviors?
2. Are any assertions relying on **`getClass()`, `getSimpleName()`, package names, `toString()`, or internal implementation order** unobservable by the client?
3. Do **requirements unique to the new family** have dedicated tests rather than being stuffed into the shared contract suite?
4. Are all currently supported concrete factories **included in the test list**? Is there a way to catch unregistered factories?
5. When adding a family, does the suite re-run **all existing families** for regression?
6. Do tests properly check **roles, behavior, compatibility, and lifecycle** per contract?
7. Is the **expected family** value determined independently of the factory under test?
8. Are fakes used for client tests while **real factories are still used in contract/integration tests**?
9. Are there negative tests for family mixing, configuration errors, or faulty behaviors that class-name checks alone would miss?
10. When valid refactorings occur (renaming classes, adding decorators, caching immutable products), do tests remain valid?

## Key Takeaways

Abstract Factory tests should protect **product contracts and family-wide collaboration**, rather than locking clients to concrete class names. Write **one shared contract test suite**, run it for every supported factory, and isolate tests for intentional per-variant differences. When introducing a new family, register it in the test suite, verify the new family's behavior, **and run regression checks on existing families**. Class names can change; the behaviors promised to the client are what the test suite must keep stable.
