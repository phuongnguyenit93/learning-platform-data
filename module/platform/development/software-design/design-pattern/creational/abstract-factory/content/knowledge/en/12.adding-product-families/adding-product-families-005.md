# Reusing Contract Tests and Extending Compatibility Tests for a New Family

> **Chapter:** Adding Product Families  
> **Module:** `SOFTWARE_DESIGN_DESIGN_PATTERN_CREATIONAL_ABSTRACT_FACTORY` — Learning about the abstract factory in design patterns.

## 1. Learning Objectives

**Abstract Factory** enables clients to create and use multiple related product types through shared interfaces. When adding a **new product family**—for example, adding a **High Contrast** theme alongside **Light** and **Dark**—we want to preserve the client and factory contract, yet we must prove that the new factory produces a product suite that is **fully functional, contract-compliant, and mutually compatible**.

This lesson focuses on two testing layers:

1. **Shared contract tests**: the same set of scenarios run against **every concrete factory**, verifying requirements that all families must obey.
2. **Family compatibility tests**: verifying that products created from a new factory follow **the rules of the same family** and work together properly.

After studying this lesson, you can:

- Distinguish a **shared per-product-type contract** from **compatibility constraints among products in the same family**.
- Design a reusable contract test suite when adding a concrete factory.
- Include the new factory in the test list without duplicating the same test into multiple copies.
- Detect when a new factory returns a product from an old family even though it still matches the interface type.
- Add tests specific to new traits without turning shared contract tests into a chain of per-family `if/else` branches.
- Define completion criteria, CI checks, and a test scaling plan as the number of families grows.

## 2. Context: Adding the High Contrast Family to the UI

The application has two existing product families, `Light` and `Dark`, each containing:

- `Button`: handles click actions.
- `Checkbox`: toggles state.
- `Dialog`: opens a dialog box.

New requirement: support `HighContrast`. A screen configured with this family must use a **button, checkbox, and dialog following the same High Contrast UI rules**.

The matrix after the change:

| Product type | Light | Dark | High Contrast (new) |
| --- | --- | --- | --- |
| `Button` | `LightButton` | `DarkButton` | `HighContrastButton` |
| `Checkbox` | `LightCheckbox` | `DarkCheckbox` | `HighContrastCheckbox` |
| `Dialog` | `LightDialog` | `DarkDialog` | `HighContrastDialog` |
| Concrete factory | `LightUIFactory` | `DarkUIFactory` | `HighContrastUIFactory` |

**Class names in the matrix describe roles/variants**; not every project needs a separate class per cell. If one implementation can be safely reconfigured via UI tokens while satisfying the contract, multiple cells may share code. What must not change is that **the product suite created by a single factory must belong to a compatible family**.

### Design Invariant

For a screen using one selected `UIFactory`:

> Every `Button`, `Checkbox`, and `Dialog` created by that factory must fulfill the shared contract and consistently reflect the selected UI family.

There are two distinct failure modes:

- **Contract violation:** `Checkbox.toggle()` does not flip state as promised; `Dialog.open()` does not mark itself opened; a creation method returns `null`.
- **Compatibility violation:** `HighContrastUIFactory.createDialog()` accidentally creates a `DarkDialog` or assigns a color set incompatible with the rest of the High Contrast components.

A contract test suite that only checks `open()` may still **PASS** when the factory returns `DarkDialog`. That is why dedicated **compatibility tests** are required.

## 3. Two Test Layers Answering Two Questions

| Category | Question to answer | Example outcome to verify |
| --- | --- | --- |
| **Product contract** | Does each product type follow the shared API and behavior? | Button can be clicked, checkbox toggles state, dialog opens |
| **Factory contract** | Does each factory create all product types per the abstraction? | `createButton()`, `createCheckbox()`, `createDialog()` all return valid objects |
| **Family compatibility** | Do products from a factory share the same family/config and work together? | No `DarkDialog` slips into the High Contrast suite |
| **Family-specific requirement** | Does the new family satisfy its declared special rules? | High Contrast applies the right palette and contrast criteria |
| **Integration/regression** | Do the factory selection point and consuming client work with the new family? | High Contrast can be selected; `SettingsScreen` logic needs no edits |

**Contract tests** verify behavior described by the abstractions. They must run against **both new and existing families** without knowing concrete product names.

**Compatibility tests** verify correctness of the product combination within a family. They may read metadata from rendered products, check UI tokens, use semantic assertions, or run against real UIs. Do not rely solely on `instanceof` if implementations can share classes or concrete classes might change during refactoring.

**Family-specific tests** verify the extra requirements of High Contrast. For example, real UI software must measure contrast using actual rendered color values or proper accessibility tools. A flag like `highContrast=true` works for a simulation exercise, yet **does not prove** that the real UI meets contrast standards.

## 4. Separating the Shared Contract from Per-Family Data

Instead of creating three nearly identical test suites:

```text
LightButtonTest
DarkButtonTest
HighContrastButtonTest
```

We build one shared **contract suite** and a list of **factory cases**:

```text
runCommonContract(LightUIFactory)
runCommonContract(DarkUIFactory)
runCommonContract(HighContrastUIFactory)

runFamilyCompatibility(LightUIFactory, LIGHT)
runFamilyCompatibility(DarkUIFactory, DARK)
runFamilyCompatibility(HighContrastUIFactory, HIGH_CONTRAST)
```

Reusable tests must describe behavior that clients genuinely rely on, for example:

- The factory returns proper interfaces and never returns `null`.
- A button starts unclicked; after `click()`, its state reflects the click.
- A checkbox starts unchecked; `toggle()` flips the state and can flip it back.
- A dialog starts closed; after `open()`, it is in the open state.
- Two separately created objects have independent state, **if the contract specifies each creation returns a component with separate state**.

Some immutable products may share instances. Thus, **do not mechanically enforce** "every factory call must allocate a new object" for every Abstract Factory. Test instance independence only when it is part of the product contract.

### Ensuring All Supported Factories Are Actually Tested

When adding High Contrast, we must not update production code while forgetting to register it in tests. Maintain a single source of truth listing supported families, and verify that test case data **covers that list**.

For instance, if the system has a registry keyed by `themeId`, adding `high-contrast` to the registry should come with a check that the registry and the test factory-case list represent **the same set of themes**. If tests run only over a hardcoded list, a forgotten factory will never cause the test suite to fail.

## 5. Java 17 Code Sample: One Test Suite for Three Families

So the example can run **without JUnit or external libraries**, it uses custom assertion helpers. In a real project, this structure maps cleanly to JUnit 5 parameterized tests, with each `FactoryCase` acting as a test case.

The sample uses `StyleToken` containing a family ID and palette ID to observe compatibility. That is simple metadata for learning purposes; real products can inspect renderer outputs or style systems. `BasicButton`, `BasicCheckbox`, and `BasicDialog` share implementation code, while **the factory determines the variant** via `StyleToken`.

Save the code as `FamilyContractDemo.java`:

```java
import java.util.List;
import java.util.Objects;

public class FamilyContractDemo {
    enum Theme {
        LIGHT, DARK, HIGH_CONTRAST
    }

    record StyleToken(Theme theme, String paletteId, boolean highContrast) {
        StyleToken {
            Objects.requireNonNull(theme, "theme");
            if (paletteId == null || paletteId.isBlank()) {
                throw new IllegalArgumentException("paletteId is blank");
            }
        }
    }

    interface StyledComponent {
        StyleToken style();
    }

    interface Button extends StyledComponent {
        void click();
        boolean clicked();
    }

    interface Checkbox extends StyledComponent {
        void toggle();
        boolean checked();
    }

    interface Dialog extends StyledComponent {
        void open();
        boolean opened();
    }

    interface UIFactory {
        Button createButton();
        Checkbox createCheckbox();
        Dialog createDialog();
    }

    static final class BasicButton implements Button {
        private final StyleToken style;
        private boolean clicked;

        BasicButton(StyleToken style) {
            this.style = Objects.requireNonNull(style);
        }

        @Override
        public StyleToken style() {
            return style;
        }

        @Override
        public void click() {
            clicked = true;
        }

        @Override
        public boolean clicked() {
            return clicked;
        }
    }

    static final class BasicCheckbox implements Checkbox {
        private final StyleToken style;
        private boolean checked;

        BasicCheckbox(StyleToken style) {
            this.style = Objects.requireNonNull(style);
        }

        @Override
        public StyleToken style() {
            return style;
        }

        @Override
        public void toggle() {
            checked = !checked;
        }

        @Override
        public boolean checked() {
            return checked;
        }
    }

    static final class BasicDialog implements Dialog {
        private final StyleToken style;
        private boolean opened;

        BasicDialog(StyleToken style) {
            this.style = Objects.requireNonNull(style);
        }

        @Override
        public StyleToken style() {
            return style;
        }

        @Override
        public void open() {
            opened = true;
        }

        @Override
        public boolean opened() {
            return opened;
        }
    }

    // Each concrete factory selects a consistent StyleToken.
    static final class LightUIFactory implements UIFactory {
        private final StyleToken token =
                new StyleToken(Theme.LIGHT, "light-v1", false);

        @Override
        public Button createButton() {
            return new BasicButton(token);
        }

        @Override
        public Checkbox createCheckbox() {
            return new BasicCheckbox(token);
        }

        @Override
        public Dialog createDialog() {
            return new BasicDialog(token);
        }
    }

    static final class DarkUIFactory implements UIFactory {
        private final StyleToken token =
                new StyleToken(Theme.DARK, "dark-v1", false);

        @Override
        public Button createButton() {
            return new BasicButton(token);
        }

        @Override
        public Checkbox createCheckbox() {
            return new BasicCheckbox(token);
        }

        @Override
        public Dialog createDialog() {
            return new BasicDialog(token);
        }
    }

    // New family: no changes needed to UIFactory or clients.
    static final class HighContrastUIFactory implements UIFactory {
        private final StyleToken token =
                new StyleToken(Theme.HIGH_CONTRAST, "high-contrast-v1", true);

        @Override
        public Button createButton() {
            return new BasicButton(token);
        }

        @Override
        public Checkbox createCheckbox() {
            return new BasicCheckbox(token);
        }

        @Override
        public Dialog createDialog() {
            return new BasicDialog(token);
        }
    }

    record FactoryCase(
            String name,
            Theme expectedTheme,
            String expectedPalette,
            UIFactory factory
    ) {}

    // Used in demo code; JUnit typically uses assertTrue/assertEquals.
    static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    // Shared contract: completely unaware of Light/Dark/HighContrast.
    static void runSharedContract(UIFactory factory) {
        Button button = factory.createButton();
        Checkbox checkbox = factory.createCheckbox();
        Dialog dialog = factory.createDialog();

        check(button != null, "Button must not be null");
        check(checkbox != null, "Checkbox must not be null");
        check(dialog != null, "Dialog must not be null");

        check(!button.clicked(), "Button starts unclicked");
        button.click();
        check(button.clicked(), "Button must record click");

        check(!checkbox.checked(), "Checkbox starts unchecked");
        checkbox.toggle();
        check(checkbox.checked(), "Checkbox must turn on after toggle");
        checkbox.toggle();
        check(!checkbox.checked(), "Checkbox must turn off after second toggle");

        check(!dialog.opened(), "Dialog must start closed");
        dialog.open();
        check(dialog.opened(), "Dialog must open after open()");

        // This example specifies independent state per component.
        Button anotherButton = factory.createButton();
        check(!anotherButton.clicked(),
                "New button must not share state with clicked button");
    }

    // Verify compatibility of products within a family.
    static void runFamilyCompatibility(FactoryCase testCase) {
        UIFactory factory = testCase.factory();
        StyleToken b = factory.createButton().style();
        StyleToken c = factory.createCheckbox().style();
        StyleToken d = factory.createDialog().style();

        check(b.theme() == testCase.expectedTheme(), "Wrong Button theme");
        check(c.theme() == testCase.expectedTheme(), "Wrong Checkbox theme");
        check(d.theme() == testCase.expectedTheme(), "Wrong Dialog theme");

        check(b.paletteId().equals(testCase.expectedPalette()),
                "Wrong Button palette");
        check(c.paletteId().equals(testCase.expectedPalette()),
                "Wrong Checkbox palette");
        check(d.paletteId().equals(testCase.expectedPalette()),
                "Wrong Dialog palette");

        boolean expectedHighContrast =
                testCase.expectedTheme() == Theme.HIGH_CONTRAST;
        check(b.highContrast() == expectedHighContrast,
                "Wrong Button contrast mode");
        check(c.highContrast() == expectedHighContrast,
                "Wrong Checkbox contrast mode");
        check(d.highContrast() == expectedHighContrast,
                "Wrong Dialog contrast mode");
    }

    public static void main(String[] args) {
        List<FactoryCase> cases = List.of(
                new FactoryCase(
                        "Light", Theme.LIGHT, "light-v1", new LightUIFactory()),
                new FactoryCase(
                        "Dark", Theme.DARK, "dark-v1", new DarkUIFactory()),
                new FactoryCase(
                        "High Contrast", Theme.HIGH_CONTRAST,
                        "high-contrast-v1", new HighContrastUIFactory())
        );

        for (FactoryCase testCase : cases) {
            // Every factory must pass the EXACT SAME contract.
            runSharedContract(testCase.factory());
            // Then check consistency against the family configuration.
            runFamilyCompatibility(testCase);
            System.out.println("PASS: " + testCase.name());
        }
    }
}
```

Compile and run:

```bash
javac FamilyContractDemo.java
java FamilyContractDemo
```

Expected output:

```text
PASS: Light
PASS: Dark
PASS: High Contrast
```

**Observation:** `runSharedContract` does not change when adding the High Contrast family. A new `FactoryCase` is added to the list; the shared tests run on the new factory alongside the two existing factories.

If in `HighContrastUIFactory.createDialog()` we accidentally pass the `Theme.DARK` token, `open()` and `opened()` can still run fine. Then:

- `runSharedContract` may **PASS**.
- `runFamilyCompatibility` must **FAIL** because the dialog does not belong to the High Contrast family.

That is why both layers of testing are needed.

## 6. What Should Contract Tests Verify?

Product contracts should be described in terms of **observable behavior** through the interfaces, not how implementations are written.

| Contract | Minimum verification | What NOT to test in the shared contract |
| --- | --- | --- |
| `UIFactory` | Creates valid `Button`, `Checkbox`, `Dialog` | Which constructor the factory calls or private helper calls |
| `Button` | Calling `click()` achieves the contracted effect | Concrete class name or private fields |
| `Checkbox` | `toggle()` flips state as expected | Whether `toggle()` uses a boolean or a state machine |
| `Dialog` | `open()` produces the open state | Platform-specific UI implementation details |
| Object lifecycle | Independent state, reuse, or immutability **per defined contract** | Arbitrarily forcing every factory to call `new` each time |

The way to define the contract is to ask: "If `LightUIFactory` is replaced with `HighContrastUIFactory`, what does the client have the right to expect will remain true?"

Do not turn Light's specific details into requirements for Dark/High Contrast. For example, `background=#fff` is specific to a particular palette, **not a shared contract** of every `Button`.

If a family's products have special behavior (for example, High Contrast dialogs require a prominent focus outline), tests specific to that family confirm that trait. Meanwhile, dialog opening and focus behavior governed by shared commitments belong in the contract tests if every family is required to provide them.

### Extending to Edge Cases and Error Paths

Do not test only "calling the method throws no exception." Where the business contract specifies, add:

- Repeated operations (e.g., toggling twice returns to the initial state).
- Invalid inputs (e.g., empty labels or missing payloads) handled under the same rules.
- Idempotency or repeatability rules if promised by the interface.
- Lifecycle, state independence, and thread-safety **only when** they are part of the real contract.
- Preserving client invariants after swapping the factory.

Not every contract test has to check all of these simultaneously; rely on the agreed contract.

## 7. Compatibility Tests Check More Than Just "Same Theme Name"

In the illustrative code, we use `StyleToken` to check a shared family marker. This is enough to explain how **mixed family tokens** are caught, yet insufficient for a real UI.

A compatibility test plan should span multiple levels:

| Level | Example condition | How to test |
| --- | --- | --- |
| **Family identity** | Same theme/palette supplied to the component suite | Metadata or configuration output |
| **Resource consistency** | Button, checkbox, and dialog use the prescribed font set, spacing, icon set, palette | Inspect style tokens / render configuration of each product |
| **Cross-product interaction** | Opening a dialog from a button does not corrupt state or lose focus navigation | Integration test on a screen using multiple products |
| **High Contrast specifics** | Text/background colors and focus indicators are clear per chosen criteria | Measure actual rendered colors, run accessibility tests, screenshots where helpful |
| **Family switching** | After switching Light → High Contrast, components rebuild/update within proper scope | End-to-end or integration test matching the UI lifecycle mechanism |

Some compatibility rules mean **identical values** (such as the same palette ID). Other rules mean **proper coordination** among different values (for example, dialog background differs from button background while staying in a coherent color set). Therefore, in real applications, do not write a rigid assertion that every component's foreground/background must be identical.

When using CSS or a component library, tests can inspect the theme provider and computed styles from the renderer. When using a desktop GUI, inspect behavior and display properties of real widgets. The goal is testing **declared compatibility constraints**, not class names.

## 8. Testing Workflow When a New Family Appears

```mermaid
flowchart TD
    A["Add HighContrastUIFactory"] --> B["List all product types to create"]
    B --> C["Register new factory in supported list"]
    C --> D["Run shared contract suite on every factory"]
    D --> E{"Any contract failure?"}
    E -- Yes --> F["Fix behavior/contract implementation"]
    F --> D
    E -- No --> G["Run compatibility suite for each family"]
    G --> H{"Wrong-family product or mismatched token?"}
    H -- Yes --> I["Fix factory or product config"]
    I --> G
    H -- No --> J["Run High Contrast specific tests"]
    J --> K["Integration: select family and use client"]
    K --> L["Done when all requirements are verified"]
```

From the diagram we can build an implementation checklist:

1. **Keep the contract unchanged:** the new family implements the existing `UIFactory` and creates all product types without forcing edits to client code using `UIFactory`.
2. **Register completely:** the new factory is recognized at the composition root/registry and included in the test case set.
3. **Reuse tests:** the shared contract suite runs on **all** factories, not just the new one.
4. **Add compatibility checks:** verify at least one combination containing every product type of the new family within the same usage scope.
5. **Verify family-specific requirements:** for High Contrast, verify properties included in acceptance criteria; real applications should test accessibility on actual output.
6. **Test the family selection path:** selecting High Contrast causes the client to create/use the right products without concrete-type branching.
7. **Run regressions:** Light/Dark families continue working under the existing contract.

Adding a family may require only **one new column** in the product matrix, yet the number of practical combination scenarios increases. Prioritize high-risk boundaries and concrete compatibility rules rather than trying to test every unrelated combination.

## 9. Structuring Tests So Every New Family Is Checked Automatically

A maintainable structure when using a testing framework is:

```text
UiFactoryContractSuite
  - createsAllProductTypes
  - buttonBehavior
  - checkboxBehavior
  - dialogBehavior

UiFamilyCompatibilitySuite
  - productsUseExpectedFamily
  - productsUseCompatiblePalette
  - productsWorkTogether

HighContrastSpecificSuite
  - meetsDeclaredContrastRequirements
  - focusIndicatorVisible

AppIntegrationSuite
  - selectingThemeCreatesCorrectFamily
```

In JUnit 5, factories can be supplied via `@MethodSource`, `@ParameterizedTest`, or test contract interfaces. **Sketch** example:

```java
// Illustrates the JUnit 5 approach; the junit-jupiter dependency is required.
// UIFactory, FactoryCase, and check helpers are defined in the project's
// production code or test fixtures.

@ParameterizedTest(name = "{0}")
@MethodSource("factoryCases")
void allFamiliesSatisfyContract(FactoryCase testCase) {
    runSharedContract(testCase.factory());
}

@ParameterizedTest(name = "{0}")
@MethodSource("factoryCases")
void allFamiliesAreCompatible(FactoryCase testCase) {
    runFamilyCompatibility(testCase);
}
```

Tests **must not depend** on element order in the factory list to identify a family; each case needs an explicit name, expected family, and factory instance. If the project pulls factories from dependency injection or a registry, tests can generate cases directly from the registry to avoid omissions. Be careful, however: a test that only iterates over the current registry **will not catch** a family that ought to be supported but was never registered. Therefore, include an independent assertion matching against the **required families list**.

### Explicitly Declaring Expected Behavior

When a new family has intentional differences—for instance, High Contrast dialogs disable animations—decide whether that is:

- An **allowed implementation difference** because it does not break the contract.
- An **optional capability** that must be modeled in the abstraction if clients need to make decisions based on it.
- Or a **contract violation** if every dialog is required to animate.

If both Light and Dark have a feature that High Contrast lacks, do not automatically weaken the shared contract just to make the new test PASS. Review the requirements and substitutability of the new family.

## 10. Failure Example Showing Why Both Test Suites Are Needed

Suppose a developer copies `DarkUIFactory` to create `HighContrastUIFactory` and forgets to change one line:

```java
final class HighContrastUIFactory implements UIFactory {
    @Override
    public Button createButton() {
        return new HighContrastButton();
    }

    @Override
    public Checkbox createCheckbox() {
        return new HighContrastCheckbox();
    }

    @Override
    public Dialog createDialog() {
        return new DarkDialog(); // Wrong family; still a valid Dialog.
    }
}
```

In this example, all three products can satisfy **shared behavior**: the button clicks, the checkbox toggles, and the dialog opens.

| Test | Possible outcome | Reason |
| --- | --- | --- |
| Compile `HighContrastUIFactory` | PASS | `DarkDialog` still implements `Dialog` |
| Shared contract test | PASS | `DarkDialog.open()` can satisfy shared behavior |
| Compatibility test | **FAIL** | Dialog does not belong to the High Contrast family |
| Integrated UI test | May FAIL | Dialog's style/focus/contrast differs from the rest of the components |

The fix is creating or providing `HighContrastDialog` (or a dialog configured appropriately for High Contrast) from `HighContrastUIFactory`. Then re-run **both contract and compatibility tests**.

**Key question:** "The new factory returns the right interfaces" is only a **necessary** condition. To guarantee a product family, we must also prove **the right variant and compatibility across product types**.

## 11. Common Pitfalls When Writing the Test Suite

### Pitfall 1 — Duplicating Tests into One File per Family

With 5 families and 12 shared behavior scenarios, copying tests creates many places to maintain. A contract change is easily added for Light and forgotten for Dark/High Contrast.

**Fix:** Use a shared suite, passing factories as test data. Write separate tests only for behaviors or constraints that **genuinely differ**.

### Pitfall 2 — Checking Concrete Class Names Inside the Shared Contract

```java
// Unsuitable for a shared contract across all families:
check(factory.createButton() instanceof LightButton, "must be LightButton");
```

This prevents reusing the test for Dark/High Contrast. Check shared behavior through interfaces; check variants in the **compatibility suite** using each family's expected metadata.

### Pitfall 3 — Adding a New Case Without Checking Registration

Tests run on `Light`, `Dark`, and `HighContrast`, yet the application's theme selector does not recognize `high-contrast`. Unit tests stay green while users still cannot choose the new family.

**Fix:** Add an integration test through the real startup path, and verify that **all required families** are served by the registry.

### Pitfall 4 — Equating Metadata with Accessibility

`StyleToken.highContrast()==true` does not prove text/background contrast or focus visibility is sufficient. An implementation could set the flag properly yet render poorly.

**Fix:** Use flags/metadata to check configuration boundaries, then use **computed styles, real contrast checks, keyboard behavior, and focus checks** to verify UI properties. Do not treat self-reported contrast numbers as final proof.

### Pitfall 5 — Testing Each Product Only in Isolation

Button, Checkbox, and Dialog all work individually; yet the dialog picks the Dark palette inside a High Contrast screen. Isolated behavioral unit tests miss this.

**Fix:** Create the product suite from the **same factory**, verify shared constraints, and test realistic coordinated flows.

### Pitfall 6 — Testing Every Cross-Family Combination Even When Unsupported

If the contract requires all products on a screen to belong to the same family, testing `LightButton` + `DarkDialog` as a valid combination contradicts the requirement. Test **cross-family integration** only when a real use case intentionally allows mixing families.

### Pitfall 7 — Making Contract Tests Overly Specific

For example, requiring every checkbox to use the same blue background as Light causes Dark and High Contrast to "violate" a detail that was never part of the contract. Shared contracts must describe **common outputs and behaviors**, while styling details belong in per-family expected properties.

## 12. Coverage Strategy as the Number of Families Grows

Suppose there are `F` concrete factories and `P` product types. If each type has `K` shared behavior scenarios, running the shared contract across all families has roughly **`F × P × K`** test executions. We **reuse the test code**, while execution count scales with the number of families; this is desirable to prevent coverage gaps.

Compatibility tests should evaluate at least **one complete set of `P` products per family**, then add meaningful interactions. There is no need to automatically permute cross-family combinations if those combinations are forbidden by design.

When adding `HighContrast`, at a minimum you should have:

| Scope | Light | Dark | High Contrast |
| --- | --- | --- | --- |
| Shared factory contract | Re-run | Re-run | **New run** |
| Shared product behavior | Re-run | Re-run | **New run** |
| Whole-family compatibility | Re-run | Re-run | **New run** |
| Family-specific features | Keep Light rules | Keep Dark rules | **Add High Contrast rules** |
| Factory selection in app | Regression run | Regression run | **Verify new path** |

If a real product has multiple configuration axes (platform, language, theme, version), structure tests around **axes with real mutual constraints**. Do not automatically multiply every combination if multiple axes are independent and tested separately.

## 13. Practice Exercise: Adding the Solarized Family

Keep `UIFactory` with its three methods `createButton()`, `createCheckbox()`, and `createDialog()`. Products have the same behaviors as the Java example, but add a fourth family: **Solarized**.

Tasks:

1. Add a Solarized column to the `Button`/`Checkbox`/`Dialog` matrix. Define the three corresponding variants, using separate classes or intentional configuration.
2. Create `SolarizedUIFactory` implementing `UIFactory`, without editing `SettingsScreen`.
3. Add a `FactoryCase("Solarized", ...)` to the test data. Do not write a duplicated `runSharedContractSolarized`.
4. Verify all three products carry `Theme.SOLARIZED` and the declared palette.
5. Simulate a bug where `SolarizedUIFactory.createCheckbox()` returns a Dark checkbox. State which suite must fail and why.
6. Add a check proving the Solarized theme can be selected via the composition root/registry, in addition to instantiating the factory directly in tests.
7. Name one Solarized-specific requirement that can be verified in a separate test but **should not be imposed on Light/Dark/High Contrast**.

**Answer hint:** After adding `SOLARIZED` to the theme enum/registry, updating expected cases, and implementing the new factory, **shared contract tests must remain untouched**. The compatibility suite needs to know the expected family/palette for Solarized. If the checkbox comes from the Dark family, the `toggle()` behavior test may still PASS, while the compatibility test must FAIL.

### Try Adding a Product Type Instead of a Family

After the exercise above, suppose a requirement asks to add `Slider` for **all** families. Explain why adding one `FactoryCase` is no longer enough here. The `UIFactory` contract must gain `createSlider()`, every concrete factory must implement it, and the shared contract suite must add `Slider` test cases. This is the crucial difference between **adding a column (family)** and **adding a row (type)** in the Abstract Factory matrix.

## 14. Self-Assessment Rubric

| Criterion | Max points | Passing indicator |
| --- | ---: | --- |
| Preserving shared contract when adding a family | 20 | `UIFactory` and clients need no concrete-product conditionals |
| Reusing contract tests | 25 | Same test suite runs for Light/Dark/High Contrast and the new family |
| Verifying compatibility | 25 | Catches a factory returning interface-valid products from the wrong family/palette |
| Verifying specific requirements and integration | 20 | Both new-family requirements and factory-selection path are verified |
| Coverage and maintainability | 10 | Supported family list exists, no omitted factories, no unnecessary test duplication |
| **Total** | **100** | |

## 15. Acceptance Checklist for a New Product Family

- [ ] The new concrete factory implements all methods of the abstract factory.
- [ ] Each product satisfies the **shared behavioral contract** of its product type.
- [ ] The new factory participates in the **shared contract suite** just like all existing factories.
- [ ] The tested factory list covers all families the application claims to support.
- [ ] Products from the same factory are compatible in family and interdependent resources.
- [ ] The compatibility suite catches returning a product from a different family.
- [ ] New-family-specific requirements have appropriate tests or verification evidence.
- [ ] Composition root/registry can select the new factory and clients keep using abstractions.
- [ ] Regression tests for existing families still pass.
- [ ] Limitations of simulated tests are distinguished from real behavior/render verification.

**Key takeaway:** Adding a product family is not just adding a concrete factory and matching variants. You must **re-run shared contract tests across all families**, **extend compatibility tests for the new family**, and **verify the factory-selection path in the application**. A solid contract guarantees each product type is substitutable via abstractions; compatibility checks ensure created products genuinely belong to the same family.
