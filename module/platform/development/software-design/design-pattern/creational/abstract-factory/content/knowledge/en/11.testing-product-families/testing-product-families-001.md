# Building a Test Matrix by Product Family, Product Type, and Collaboration Scenario

## 1. Why Does Abstract Factory Need a Test Matrix?

In **Abstract Factory**, the client requests a factory to create **an entire family of products that can work together**. For example, Light and Dark themes both provide `Button`, `Checkbox`, and `Dialog`. Each product might work correctly on its own, yet the application is still wrong if a Light screen accidentally uses a `DarkCheckbox`.

Therefore, tests must not only answer "can the factory create objects?", but must also answer:

1. **Right family:** Products from the Light factory belong to Light; products from the Dark factory belong to Dark.
2. **Right type:** Calls to create `Button`, `Checkbox`, and `Dialog` return products that conform to the contract and exhibit expected behavior.
3. **Proper collaboration:** Products appearing together in a usage flow must be compatible, must not mix families, and must produce the right outcome.
4. **Safe family switching:** When the application switches factories, dependent components are recreated consistently.

**Learning objective:** Independently identify the three axes of the matrix, design traceable test cases, implement parameterized tests, and catch bugs that testing individual products alone misses.

## 2. Identify Subjects and Invariants Before Building the Matrix

Suppose a display-preferences application has two UI families. `SettingsView` uses a **Save** button, an **Enable notifications** checkbox, and a **Saved** dialog. The client receives a `UiFactory` through its constructor and does not instantiate individual concrete products directly.

~~~mermaid
flowchart TD
    A["SettingsView (client)"] --> F["UiFactory"]
    F --> L["LightUiFactory"]
    F --> D["DarkUiFactory"]
    L --> LB["LightButton"]
    L --> LC["LightCheckbox"]
    L --> LD["LightDialog"]
    D --> DB["DarkButton"]
    D --> DC["DarkCheckbox"]
    D --> DD["DarkDialog"]
~~~

| Role | Concept in the Example | Responsibility to Test |
| --- | --- | --- |
| Abstract Factory | `UiFactory` | Exposes operations to create each product type |
| Concrete Factory | `LightUiFactory`, `DarkUiFactory` | Returns a complete set of products belonging to its family |
| Abstract Product | `Button`, `Checkbox`, `Dialog` | Maintains the behavioral contract used by the client |
| Concrete Product | `LightButton`, `DarkButton`, … | Implements the behavior and attributes specific to each family |
| Client | `SettingsView` | Depends only on interfaces and coordinates products from the same factory |

An **invariant** is a condition that must always hold within the scope under test. For this example, the minimal set of invariants is:

- **I1 – Family uniformity:** For an expected family `F`, every product created by the corresponding factory reports family `F`.
- **I2 – Type completeness:** Each factory provides all three types; no product is `null`, implements the wrong interface, or fails to satisfy the contract.
- **I3 – Uniformity in collaboration:** All products used by `SettingsView` in a single build belong to one family.
- **I4 – Correct behavior:** Checking notifications and clicking Save causes the checkbox to be checked and the confirmation dialog to open.
- **I5 – No stale products after switching families:** When switching Light → Dark or Dark → Light, the client rebuilds the entire product set and retains no components from the previous theme.

In a real system, the family-identifying attribute could be a theme token, driver type, vendor identifier, or protocol configuration. Production code does not necessarily need a `family()` method; this is simply a way to make the example's criteria explicit.

## 3. Choose the Three Test Axes

### Axis A – Product Family

- **Light:** `LightUiFactory`, expected result `Theme.LIGHT`.
- **Dark:** `DarkUiFactory`, expected result `Theme.DARK`.

The expected value must come from the test case's **independent specification**. Do not write `assertEquals(factory.family(), product.family())` as the sole verification: if both the factory and the product misreport themselves as Dark, that comparison can still pass.

### Axis B – Product Type

- **Button:** Registers and triggers a click action.
- **Checkbox:** Changes and reads the checked state.
- **Dialog:** Opens and reads the visibility state.

Each type has a distinct core behavior. Test cases that all rely on a "not `null`" criterion will not be enough to catch behavioral bugs.

### Axis C – Collaboration Scenario

| Code | Scenario | Observed Subjects and Outcome |
| --- | --- | --- |
| **S0** | Standalone creation and contract check | Factory creates the right type and right family; the product's individual behavior works |
| **S1** | Build the screen with all three types | `SettingsView` holds Button, Checkbox, and Dialog from the same family |
| **S2** | "Enable notifications → Save → Saved" flow | Checkbox is enabled, click triggers the right handler, Dialog opens; the entire flow uses the same family |
| **S3** | Switch family while the application is running | Screen is rebuilt with all products of the target family, retaining no old products |

**S0, S1, and S2** can be observed per product type; **S3** is a screen-level flow. Do not force S3 into three identical tests just to fill a Cartesian product.

## 4. Build a Test Matrix with Acceptance Criteria

### 4.1. Coverage Matrix

The **✓** symbol means a corresponding assertion is required; **—** means the check happens at the screen level rather than per product type.

| Product Family | Product Type | S0: Contract | S1: Same Family in Screen | S2: Save Flow | S3: Family Switch |
| --- | --- | :---: | :---: | :---: | :---: |
| Light | Button | ✓ | ✓ | ✓ | — |
| Light | Checkbox | ✓ | ✓ | ✓ | — |
| Light | Dialog | ✓ | ✓ | ✓ | — |
| Dark | Button | ✓ | ✓ | ✓ | — |
| Dark | Checkbox | ✓ | ✓ | ✓ | — |
| Dark | Dialog | ✓ | ✓ | ✓ | — |
| **Light → Dark** | **Entire screen** | — | — | — | ✓ |
| **Dark → Light** | **Entire screen** | — | — | — | ✓ |

The matrix has **18 checkpoints at the intersection of the three axes** (`2 families × 3 types × 3 scenarios S0–S2`) and **2 family-switch points**. These are **20 logical coverage points**, not necessarily 20 separate test methods: a single S2 integration case can verify all three products simultaneously.

### 4.2. Executable Test Case Descriptions

| Sample ID | Input Condition | Action | Expected Result |
| --- | --- | --- | --- |
| `AF-L-B-S0` | Light Factory | Create Button, attach handler, then click | Button belongs to Light, handler runs exactly once |
| `AF-L-C-S0` | Light Factory | Create Checkbox, set `true` then `false` | Belongs to Light, state reflects each assignment accurately |
| `AF-L-D-S0` | Light Factory | Create Dialog then open | Belongs to Light, open state equals `true` |
| `AF-D-B-S0` | Dark Factory | Same as `AF-L-B-S0` | Belongs to Dark and handler runs exactly once |
| `AF-D-C-S0` | Dark Factory | Same as `AF-L-C-S0` | Belongs to Dark and state is accurate |
| `AF-D-D-S0` | Dark Factory | Same as `AF-L-D-S0` | Belongs to Dark and Dialog opens |
| `AF-L-ALL-S1/S2` | Build `SettingsView` with Light | Check family, enable notifications, and Save | All three products are Light; checkbox is checked; dialog opens |
| `AF-D-ALL-S1/S2` | Build `SettingsView` with Dark | Same as row above | All three products are Dark; Save flow succeeds |
| `AF-L-D-S3` | Screen currently on Light | Select Dark | All new products are Dark and share no references with old products |
| `AF-D-L-S3` | Screen currently on Dark | Select Light | All new products are Light and share no references with old products |

A test with a clear name, concrete inputs, and specific expected results helps pinpoint bugs faster than a test suite named only `testFactory1`, `testFactory2`.

## 5. Java Example: Sufficient Contract for Writing Tests

The code below describes the API of the hypothetical application. The two implementations `LightUiFactory` and `DarkUiFactory` along with their concrete products are provided by the application; when applying this in a project, replace these names with the real implementations.

~~~java
enum Theme {
    LIGHT, DARK
}

interface UiProduct {
    Theme family();
}

interface Button extends UiProduct {
    void onClick(Runnable handler);
    void click();
}

interface Checkbox extends UiProduct {
    void setChecked(boolean checked);
    boolean isChecked();
}

interface Dialog extends UiProduct {
    void open();
    boolean isOpen();
}

interface UiFactory {
    Button createButton();
    Checkbox createCheckbox();
    Dialog createDialog();
}
~~~

The client uses **a single factory** per screen build. The simplified code below exposes the observable states; a real application may use a UI toolkit and different callbacks.

~~~java
import java.util.List;

final class SettingsView {
    private final Button saveButton;
    private final Checkbox notifications;
    private final Dialog confirmation;

    SettingsView(UiFactory factory) {
        saveButton = factory.createButton();
        notifications = factory.createCheckbox();
        confirmation = factory.createDialog();
        saveButton.onClick(confirmation::open);
    }

    void enableNotificationsAndSave() {
        notifications.setChecked(true);
        saveButton.click();
    }

    boolean notificationsEnabled() {
        return notifications.isChecked();
    }

    boolean confirmationVisible() {
        return confirmation.isOpen();
    }

    List<UiProduct> products() {
        return List.of(saveButton, notifications, confirmation);
    }
}

final class SettingsHost {
    private SettingsView current;

    SettingsHost(UiFactory initialFactory) {
        useFactory(initialFactory);
    }

    void useFactory(UiFactory factory) {
        current = new SettingsView(factory);
    }

    SettingsView current() {
        return current;
    }
}
~~~

**Design point critical to testability:** `SettingsHost.useFactory()` rebuilds `SettingsView` with the new factory. If the application only replaces the Button on a theme switch while keeping the old Checkbox and Dialog, invariant I5 will be violated even though each individual product works properly.

## 6. Executing Tests with JUnit 5

The examples use **Java 17+** (with `record` and `switch` expressions), **JUnit Jupiter 5**, and `junit-jupiter-params`. To run them in a project, you must provide concrete factories and concrete products matching the described contract.

### 6.1. Generating Family × Type Combinations via Data

`@ParameterizedTest` keeps the same verification logic while executing across each family and product type. The `expected` value is hardcoded in the fixture to serve as an oracle independent of the factory.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Supplier;
import java.util.stream.Stream;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;

class AbstractFactoryMatrixTest {
    record FamilyCase(String name, Theme expected, Supplier<UiFactory> make) {
        @Override
        public String toString() {
            return name;
        }
    }

    enum ProductType {
        BUTTON, CHECKBOX, DIALOG
    }

    static Stream<FamilyCase> families() {
        return Stream.of(
            new FamilyCase("Light", Theme.LIGHT, LightUiFactory::new),
            new FamilyCase("Dark", Theme.DARK, DarkUiFactory::new)
        );
    }

    static Stream<Arguments> productCases() {
        return families().flatMap(f ->
            Stream.of(ProductType.values())
                  .map(type -> Arguments.of(f, type))
        );
    }

    static UiProduct create(UiFactory factory, ProductType type) {
        return switch (type) {
            case BUTTON -> factory.createButton();
            case CHECKBOX -> factory.createCheckbox();
            case DIALOG -> factory.createDialog();
        };
    }

    @ParameterizedTest(name = "{0} / {1} / S0")
    @MethodSource("productCases")
    void product_has_expected_family_and_behavior(
            FamilyCase family, ProductType type) {

        UiProduct product = create(family.make().get(), type);

        assertNotNull(product);
        assertEquals(family.expected(), product.family());

        switch (type) {
            case BUTTON -> {
                Button button = (Button) product;
                AtomicInteger clicks = new AtomicInteger();
                button.onClick(clicks::incrementAndGet);
                button.click();
                assertEquals(1, clicks.get());
            }
            case CHECKBOX -> {
                Checkbox checkbox = (Checkbox) product;
                checkbox.setChecked(true);
                assertTrue(checkbox.isChecked());
                checkbox.setChecked(false);
                assertFalse(checkbox.isChecked());
            }
            case DIALOG -> {
                Dialog dialog = (Dialog) product;
                dialog.open();
                assertTrue(dialog.isOpen());
            }
        }
    }

    @ParameterizedTest(name = "{0} / S1 + S2")
    @MethodSource("families")
    void products_collaborate_in_one_family(FamilyCase family) {
        SettingsView view = new SettingsView(family.make().get());

        // S1: all client products belong to the selected family.
        assertEquals(3, view.products().size());
        for (UiProduct product : view.products()) {
            assertNotNull(product);
            assertEquals(family.expected(), product.family());
        }

        // S2: verify the outcome of the collaboration flow, not just instantiation.
        view.enableNotificationsAndSave();
        assertTrue(view.notificationsEnabled());
        assertTrue(view.confirmationVisible());
    }
}
~~~

Running this parameterized suite produces **6 S0 runs** and **2 S1 + S2 integration runs**. The assertions within each integration run cover all three product types, so the number of runs can be smaller than the number of checked cells in the matrix.

If the application uses asynchronous events, replace synchronous observation with callbacks, a fake clock, or waiting mechanisms provided by the UI framework; do not rely on arbitrary `Thread.sleep()`.

### 6.2. Testing Family Switching at the Client Level

When switching themes, compare both the **expected family** and the **identities of the new objects**. This example extends the same test class above:

~~~java
record SwitchCase(
    String name,
    Supplier<UiFactory> from,
    Supplier<UiFactory> to,
    Theme expectedTarget
) {
    @Override
    public String toString() {
        return name;
    }
}

static Stream<SwitchCase> switches() {
    return Stream.of(
        new SwitchCase(
            "Light -> Dark",
            LightUiFactory::new,
            DarkUiFactory::new,
            Theme.DARK
        ),
        new SwitchCase(
            "Dark -> Light",
            DarkUiFactory::new,
            LightUiFactory::new,
            Theme.LIGHT
        )
    );
}

@ParameterizedTest(name = "{0} / S3")
@MethodSource("switches")
void switching_recreates_the_complete_family(SwitchCase c) {
    SettingsHost host = new SettingsHost(c.from().get());
    SettingsView oldView = host.current();
    var oldProducts = oldView.products();

    host.useFactory(c.to().get());

    SettingsView newView = host.current();
    var newProducts = newView.products();
    assertNotSame(oldView, newView);
    assertEquals(oldProducts.size(), newProducts.size());

    for (int i = 0; i < newProducts.size(); i++) {
        assertNotSame(oldProducts.get(i), newProducts.get(i));
        assertEquals(c.expectedTarget(), newProducts.get(i).family());
    }

    newView.enableNotificationsAndSave();
    assertTrue(newView.notificationsEnabled());
    assertTrue(newView.confirmationVisible());
}
~~~

To compile, place `SwitchCase`, `switches()`, and the test method inside **the same class** `AbstractFactoryMatrixTest` from the previous example. The snippet above is shown separately to emphasize factory-switching lifecycle testing.

## 7. Negative Cases and Intentional Faults to Catch

Testing only the "happy path" is not enough. Use the following intentional fault variants to check the sensitivity of the test suite:

| Fault Injected into Implementation | Case That Must Fail | Why |
| --- | --- | --- |
| `LightUiFactory.createCheckbox()` returns `DarkCheckbox` | `AF-L-C-S0`, Light S1/S2 | Wrong family right at the factory; client will mix themes |
| `DarkUiFactory.createDialog()` returns `null` | `AF-D-D-S0`, Dark S1/S2 | Missing product type; screen cannot collaborate completely |
| `Button.click()` handler is not invoked | Button S0, S2 cases | Product is created, but the Save flow is broken |
| `Dialog.open()` does not update open state | Dialog S0, S2 cases | Action flow completes, yet the user sees no confirmation |
| `SettingsHost` retains the old family's `Checkbox` | S3 in the corresponding switch direction | Post-switch object identity/family is inconsistent |
| Test derives expected family from `factory.family()` instead of an independent oracle | May **fail to catch the bug** | Factory and product both misreporting the same family still keep the test green |

**True negative cases** on the client side can inject a factory that intentionally mixes Light/Dark and verify that invariant checks reject that screen. With the current architecture, `SettingsView` does not block a bad factory on its own; existing tests catch it via assertions. If the system requires rejecting invalid configurations at runtime, add validation in the client or configuration layer and then write `assertThrows(...)` tests for that validation. Do not write `assertThrows` when production code has no exception-throwing contract.

Boundary cases can be added according to the specification: registering multiple handlers, clicking Save repeatedly, opening Dialog twice, or a factory not supporting a new product type. Only define pass/fail when the expected behavior has been specified.

## 8. Optimizing Test Count as the System Scales

Suppose a real product has **4 families**, **6 product types**, and **5 scenarios**. Directly multiplying all axes yields `4 × 6 × 5 = 120` combinations, even though several scenarios apply only to the overall client. You should layer tests by meaning:

1. **Product-level contract tests:** Run every supported family × type pair; always prioritize full coverage because this is the core structure of Abstract Factory.
2. **Flow-level integration tests:** Run each key collaboration scenario for every family; a single test can observe multiple product types at once.
3. **Lifecycle tests:** Verify factory switching, re-initialization, configuration errors, or state restoration as required; this tests source family → target family combinations.
4. **Risk-based tests:** Add extra cases where bugs are likely, such as products sharing resources, sharing transactions, or holding long-lived state.

**Do not mechanically use pairwise testing** to skip testing an important family × type pair. Pairwise testing is useful when many independent dimensions have large value domains, but it does not replace the invariant "every product type belongs to the right family."

When adding a `Slider` product, add `Slider` to the `ProductType` fixture, per-family contract tests, and client flows that use it. When adding a `HighContrast` family, add the factory to the `families()` data source and the relevant family-switch dimensions. This is the advantage of a data-driven matrix over duplicating test methods en masse.

## 9. Process for Applying to a Real Project

1. **List** all concrete factories, product interfaces, and clients that create or coordinate multiple products.
2. **Document an independent specification** for each family/type: type, token, protocol, effects, compatibility requirements, and terminal behavior.
3. **Draw the matrix** of family × type × scenario; clearly mark verifiable cells and non-applicable cells. Assign IDs, priorities, and expected outcomes.
4. **Create fixtures** for each factory. Each run needs fresh instances so tests do not leak state across one another.
5. **Execute contract tests** first; if a factory returns the wrong type or family, stop and investigate at the product-creation layer.
6. **Execute integration and lifecycle tests** against the real client. Check observable outcomes, references/state upon factory switching, and intentional failure scenarios.
7. **Reconcile results against the matrix**, updating pass/fail/blocked cells and linking to the corresponding tests. Do not treat non-applicable cells as passing.

Results can be tracked in a compact format:

| Test ID | Family | Type | Scenario | Result | Evidence |
| --- | --- | --- | --- | --- | --- |
| `AF-L-C-S0` | Light | Checkbox | S0 | PASS/FAIL | Theme + checked state assertions |
| `AF-D-ALL-S2` | Dark | All three | S2 | PASS/FAIL | Notifications enabled; dialog opened |
| `AF-L-D-S3` | Light → Dark | All three | S3 | PASS/FAIL | All references new; same Dark family |

The `PASS/FAIL` column above is a **template for recording execution results**, not results already executed in this lesson.

## 10. Common Mistakes

- **Testing only that concrete factories can be instantiated:** Fails to catch wrong-family components or clients retaining stale products.
- **Mocking only product interfaces:** Client tests can pass even when a concrete factory wires the wrong implementation. At least one test layer using real factories and products is needed.
- **Using the same source for expected and actual:** Leads to self-fulfilling tests that confirm whatever the buggy code declares.
- **Relying on class names or snapshots to verify all behavior:** Class names, CSS snapshots, or UI screenshots do not replace verifying business flows and compatibility.
- **Counting test functions instead of coverage:** One parameterized test can execute many combinations; one integration test can verify multiple matrix cells.
- **Assigning every scenario to every product:** Family switching is an overall client behavior and should be tested at the appropriate level.

## 11. Practice Exercise

A report-export application has two factories: `PdfReportFactory` and `HtmlReportFactory`. Each family creates `Header`, `Table`, and `Footer`. The client `ReportComposer` builds the report and provides an export operation.

Build a matrix for:

- Two families (PDF/HTML), three types (Header/Table/Footer).
- S0: product has the right format; S1: report layout uses a single family; S2: report export succeeds; S3: switch format and rebuild the report.
- An intentionally faulty factory, such as `PdfReportFactory` returning `HtmlFooter`.

**Answer hint:** There are 6 family × type pairs requiring contract tests; 2 compose/export flows; and at least 2 format-switch directions if the application allows bidirectional switching. Assertions must not just check for a non-empty string output: they must validate well-formed PDF/HTML structure, ensure components are not mixed, and verify the exported result can be opened by an appropriate reader. For PDF tests, a parser can validate structure; for HTML, inspect the DOM. Heavy format-validation checks should be kept separate from small factory tests.

## 12. Key Takeaways

An Abstract Factory test matrix should start from the **family uniformity invariant**, then expand along **product types** and **real collaboration scenarios**. Individual product tests protect the factory's contract; integration tests protect how the client coordinates products; family-switch tests protect the entire lifecycle. A good test suite proves that products of the **same family** truly work together across critical usage flows.
