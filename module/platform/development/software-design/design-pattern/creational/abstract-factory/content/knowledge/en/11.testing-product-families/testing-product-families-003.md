# Using a Shared Contract Test Suite to Verify Every Family Implements the Product Interfaces Correctly

## 1. The Problem: Product Families Share the Same Behavioral Promises

**Abstract Factory** is a creational design pattern that lets a client work with **a family of related products** through common interfaces rather than depending on concrete classes. For example, an application supports Light and Dark themes:

- `LightUiFactory` provides `LightButton` and `LightCheckbox`.
- `DarkUiFactory` provides `DarkButton` and `DarkCheckbox`.
- `SettingsPanel` knows only `UiFactory`, `Button`, and `Checkbox`.

Families may differ in colors, resources, and rendering approaches. However, because they all implement `Button`, every button must obey the same rules: a click while enabled invokes the callback; while disabled, it does not invoke the callback. Likewise, `Checkbox` must store and return the selected state accurately.

A common mistake is writing separate tests for Light and Dark and duplicating the same assertions. When a new family is added, developers might forget a test case; when the contract changes, each test suite has to be updated manually.

A **contract test** solves this by defining **a single behavioral test suite for the interface** and running that entire suite against **each concrete factory**. The subjects under test are real products returned by the factory, while only the test data varies by family.

Learning goals after this lesson:

1. Distinguish the product interface contract from concrete product specifics.
2. Write shared contract test suites for each product type and execute them across all families.
3. Establish independent test data and expected outcomes so tests catch factories returning the wrong products.
4. Verify factory-level invariants and collaboration behaviors that unit contract tests alone do not prove.
5. Expand the number of families or product types without duplicating tests en masse.

## 2. Product Interfaces Must Also Describe Behavior

An interface only declares method names and parameter types. A **behavioral contract** also specifies initial state, valid preconditions, postconditions, and edge cases.

For the learning example, the shared conventions are:

| Interface | Operation | Contract Every Family Must Uphold |
| --- | --- | --- |
| `Button` | `isEnabled()` | A newly created button starts enabled |
| `Button` | `onClick(handler)` | Registering a new handler **replaces** the old handler |
| `Button` | `click()` when enabled | Invokes the current handler **exactly once**, synchronously |
| `Button` | `click()` when disabled | Does not invoke the handler |
| `Button` | `setEnabled(true/false)` | Value read via `isEnabled()` reflects the operation just performed |
| `Checkbox` | `isChecked()` | A newly created checkbox starts unchecked |
| `Checkbox` | `setChecked(value)` | `isChecked()` returns `value`, even after repeated assignments |
| Both | `theme()` | Returns the right Light or Dark family according to the chosen factory |
| `UiFactory` | `createButton()`, `createCheckbox()` | Never returns `null`; each call creates an independent product instance |

Choices such as "synchronous click", "new handler replaces old handler", or "every creation returns a new instance" are **illustrative rules for this system**, not mandatory laws for every Abstract Factory. If a real API permits singletons or asynchronous callbacks, write the contract and tests to match that API.

A shared contract should not force every family to share the same colors, CSS classes, animations, or rendering mechanism. Those are details that can differ while the client continues working properly.

## 3. Architecture Under Test

~~~mermaid
flowchart TB
    Client["SettingsPanel (client)"] --> AF["UiFactory"]
    AF --> LF["LightUiFactory"]
    AF --> DF["DarkUiFactory"]
    LF --> LB["LightButton : Button"]
    LF --> LC["LightCheckbox : Checkbox"]
    DF --> DB["DarkButton : Button"]
    DF --> DC["DarkCheckbox : Checkbox"]
    BT["Button contract tests"] -.-> LB
    BT -.-> DB
    CT["Checkbox contract tests"] -.-> LC
    CT -.-> DC
~~~

There are two levels of responsibility:

- **Product contract:** `LightButton` and `DarkButton` must both satisfy every rule of `Button`; likewise for `Checkbox`.
- **Family invariant:** `LightUiFactory` must return **both Button and Checkbox belonging to Light**; `DarkUiFactory` must return both belonging to Dark.

Every product being individually valid **does not prove** that the factory assembles the right family. If `LightUiFactory.createCheckbox()` returns `DarkCheckbox`, the `Checkbox` contract can still pass completely. Therefore, additional assertions on the expected family are required.

## 4. Creating a Java Example Small Enough to Observe Behavior

The example uses **Java 17+** and JUnit Jupiter 5. The following interfaces keep the same meaning for both families; `theme()` is the family-identifying property added in the example to test the factory.

~~~java
enum Theme {
    LIGHT, DARK
}

interface Product {
    Theme theme();
}

interface Button extends Product {
    boolean isEnabled();
    void setEnabled(boolean enabled);
    void onClick(Runnable handler);
    void click();
}

interface Checkbox extends Product {
    boolean isChecked();
    void setChecked(boolean checked);
}

interface UiFactory {
    Button createButton();
    Checkbox createCheckbox();
}
~~~

In a real project, products might expose style tokens, renderer configs, or other metadata instead of `theme()`. If you do not want to expose family info on the production interface, you can check it through public config/renderers or a dedicated test adapter; do not modify an interface solely to mirror class names.

Here is a minimal implementation set to run the example. Shared state lives in base classes; each family still has its own concrete product classes and concrete factory.

~~~java
import java.util.Objects;

abstract class BaseButton implements Button {
    private final Theme theme;
    private boolean enabled = true;
    private Runnable handler = () -> {};

    protected BaseButton(Theme theme) {
        this.theme = theme;
    }

    @Override
    public Theme theme() {
        return theme;
    }

    @Override
    public boolean isEnabled() {
        return enabled;
    }

    @Override
    public void setEnabled(boolean enabled) {
        this.enabled = enabled;
    }

    @Override
    public void onClick(Runnable handler) {
        this.handler = Objects.requireNonNull(handler);
    }

    @Override
    public void click() {
        if (enabled) {
            handler.run();
        }
    }
}

abstract class BaseCheckbox implements Checkbox {
    private final Theme theme;
    private boolean checked;

    protected BaseCheckbox(Theme theme) {
        this.theme = theme;
    }

    @Override
    public Theme theme() {
        return theme;
    }

    @Override
    public boolean isChecked() {
        return checked;
    }

    @Override
    public void setChecked(boolean checked) {
        this.checked = checked;
    }
}

final class LightButton extends BaseButton {
    LightButton() {
        super(Theme.LIGHT);
    }
}

final class DarkButton extends BaseButton {
    DarkButton() {
        super(Theme.DARK);
    }
}

final class LightCheckbox extends BaseCheckbox {
    LightCheckbox() {
        super(Theme.LIGHT);
    }
}

final class DarkCheckbox extends BaseCheckbox {
    DarkCheckbox() {
        super(Theme.DARK);
    }
}

final class LightUiFactory implements UiFactory {
    @Override
    public Button createButton() {
        return new LightButton();
    }

    @Override
    public Checkbox createCheckbox() {
        return new LightCheckbox();
    }
}

final class DarkUiFactory implements UiFactory {
    @Override
    public Button createButton() {
        return new DarkButton();
    }

    @Override
    public Checkbox createCheckbox() {
        return new DarkCheckbox();
    }
}
~~~

Sharing logic via base classes simply keeps the example concise. In a real system, products can have completely different code; **contract tests do not depend on base classes**, calling only public methods on the interfaces. That is why the tests work across independent families.

## 5. Designing Fixtures by Family, Not by Concrete Class

Instead of writing separate `LightButtonTest` and `DarkButtonTest` classes with identical assertions, declare a **list of factories** to pass into a parameterized suite.

~~~java
import java.util.function.Supplier;
import java.util.stream.Stream;

record FactoryCase(
    String name,
    Theme expectedTheme,
    Supplier<UiFactory> createFactory
) {
    @Override
    public String toString() {
        return name;
    }
}

static Stream<FactoryCase> families() {
    return Stream.of(
        new FactoryCase("Light", Theme.LIGHT, LightUiFactory::new),
        new FactoryCase("Dark", Theme.DARK, DarkUiFactory::new)
    );
}
~~~

Place `FactoryCase` and `families()` inside the test class in the next section. `Supplier<UiFactory>` creates a **fresh factory for each run**, preventing state from earlier tests from affecting later ones. `expectedTheme` is explicitly written from the specification, **not derived from `product.theme()` or a self-reported value from the factory under test**.

Whenever a `HighContrast` family is added, simply add a `FactoryCase("HighContrast", Theme.HIGH_CONTRAST, HighContrastUiFactory::new)` and update the `Theme` enum in the example. The contract test suite will automatically run against the new family.

If factories require databases, networks, or shared resources, the fixture needs to set up and tear them down according to the JUnit lifecycle. Ensure each run is independent or isolated via transactions/test containers; do not reuse a stateful product across test cases.

## 6. Shared Contract Test Suite in JUnit 5

Use the **JUnit Jupiter API + Params** dependency (typically included in `junit-jupiter`). In the example, the code from section 5 is placed into `UiFactoryContractTest` below; imports and test methods reside in the same class.

### 6.1. Button Contract: State, Click, and Disabled

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.MethodSource;

class UiFactoryContractTest {

    // Insert FactoryCase and families() from section 5 here.

    @ParameterizedTest(name = "{0} / Button contract")
    @MethodSource("families")
    void every_button_obeys_interface_contract(FactoryCase c) {
        Button button = c.createFactory().get().createButton();

        assertNotNull(button);
        assertEquals(c.expectedTheme(), button.theme());
        assertTrue(button.isEnabled(), "New button must be enabled");

        AtomicInteger firstHandlerCalls = new AtomicInteger();
        button.onClick(firstHandlerCalls::incrementAndGet);

        button.click();
        assertEquals(1, firstHandlerCalls.get(),
            "An enabled click must invoke handler exactly once");

        button.setEnabled(false);
        assertFalse(button.isEnabled());
        button.click();
        assertEquals(1, firstHandlerCalls.get(),
            "Disabled click must not invoke handler");

        button.setEnabled(true);
        assertTrue(button.isEnabled());
        button.click();
        assertEquals(2, firstHandlerCalls.get(),
            "Re-enabling must restore click capability");

        AtomicInteger secondHandlerCalls = new AtomicInteger();
        button.onClick(secondHandlerCalls::incrementAndGet);
        button.click();

        assertEquals(2, firstHandlerCalls.get(),
            "Registering a new handler replaces the old handler");
        assertEquals(1, secondHandlerCalls.get());
    }

    @ParameterizedTest(name = "{0} / Checkbox contract")
    @MethodSource("families")
    void every_checkbox_obeys_interface_contract(FactoryCase c) {
        Checkbox checkbox = c.createFactory().get().createCheckbox();

        assertNotNull(checkbox);
        assertEquals(c.expectedTheme(), checkbox.theme());
        assertFalse(checkbox.isChecked(), "New checkbox must be unchecked");

        checkbox.setChecked(true);
        assertTrue(checkbox.isChecked());

        checkbox.setChecked(true);
        assertTrue(checkbox.isChecked(),
            "Repeatedly setting the same value must not flip state");

        checkbox.setChecked(false);
        assertFalse(checkbox.isChecked());
    }

    @ParameterizedTest(name = "{0} / Factory contract")
    @MethodSource("families")
    void factory_creates_correct_independent_products(FactoryCase c) {
        UiFactory factory = c.createFactory().get();

        Button firstButton = factory.createButton();
        Button secondButton = factory.createButton();
        Checkbox firstCheckbox = factory.createCheckbox();
        Checkbox secondCheckbox = factory.createCheckbox();

        assertAll(
            () -> assertNotNull(firstButton),
            () -> assertNotNull(secondButton),
            () -> assertNotNull(firstCheckbox),
            () -> assertNotNull(secondCheckbox)
        );

        assertNotSame(firstButton, secondButton);
        assertNotSame(firstCheckbox, secondCheckbox);

        assertEquals(c.expectedTheme(), firstButton.theme());
        assertEquals(c.expectedTheme(), secondButton.theme());
        assertEquals(c.expectedTheme(), firstCheckbox.theme());
        assertEquals(c.expectedTheme(), secondCheckbox.theme());

        firstCheckbox.setChecked(true);
        assertFalse(secondCheckbox.isChecked(),
            "Two separately created Checkboxes do not share state");
    }
}
~~~

When configured properly, JUnit executes **3 parameterized methods × 2 families = 6 runs**. Each run has independent assertions; if one family fails, the display name clearly indicates which family and which contract were violated.

Note: `AtomicInteger` in the example serves as an easily observable callback counter, which **does not mean** the `Button` interface requires thread-safety. The contract specifies that the callback runs synchronously within `click()`.

### 6.2. Why Separate Button, Checkbox, and Factory Contracts?

- `every_button_obeys_interface_contract` measures the individual behavior of the **Button abstract product** across all families.
- `every_checkbox_obeys_interface_contract` measures the individual behavior of the **Checkbox abstract product** across all families.
- `factory_creates_correct_independent_products` measures the **abstract factory** promise: all types present, right family, each creation independent.

The test methods use the interface API. If a `DarkButton` from another library with a new implementation is added, the tests still apply. If the factory returns the wrong type, the failure surfaces immediately upon receiving/using the product via its interface type or at the family invariant.

**Do not check only `instanceof Button`.** A `DarkButton` may satisfy the interface by type yet invoke the handler twice on `click()` or ignore its disabled state. Type checking alone misses these behavioral violations.

## 7. Testing Collaboration Not Covered by Product Contracts

A family is only truly useful when its products collaborate inside a client. Add a `SettingsPanel` that uses the two interfaces without knowing anything about Light or Dark:

~~~java
final class SettingsPanel {
    private final Button toggleButton;
    private final Checkbox notifications;

    SettingsPanel(UiFactory factory) {
        toggleButton = factory.createButton();
        notifications = factory.createCheckbox();

        toggleButton.onClick(() ->
            notifications.setChecked(!notifications.isChecked())
        );
    }

    void toggleNotifications() {
        toggleButton.click();
    }

    boolean notificationsEnabled() {
        return notifications.isChecked();
    }

    Theme buttonTheme() {
        return toggleButton.theme();
    }

    Theme checkboxTheme() {
        return notifications.theme();
    }
}
~~~

And run an integration test for **every** factory in `families()`:

~~~java
@ParameterizedTest(name = "{0} / Product collaboration")
@MethodSource("families")
void products_in_family_collaborate(FactoryCase c) {
    SettingsPanel panel = new SettingsPanel(c.createFactory().get());

    assertEquals(c.expectedTheme(), panel.buttonTheme());
    assertEquals(c.expectedTheme(), panel.checkboxTheme());

    assertFalse(panel.notificationsEnabled());

    panel.toggleNotifications();
    assertTrue(panel.notificationsEnabled());

    panel.toggleNotifications();
    assertFalse(panel.notificationsEnabled());
}
~~~

Place this test method inside `UiFactoryContractTest`. After adding it, the total number of parameterized runs in the example increases to **4 × 2 = 8**.

Collaboration tests catch bugs at product boundaries: the Button's handler must be able to act on the Checkbox, state must stay consistent across the entire screen, and themes must not be mixed. However, this kind of test does not replace real UI testing or screenshot regression testing when the specification mandates exact colors and rendering.

## 8. Contract Traceability Matrix for Each Family

A contract test suite does not automatically guarantee **all concrete factories have been registered**. The `families()` source must be kept in sync with the list of supported families in the application, for example via a checked registry or review gates.

| Code | Contract / Invariant | Light | Dark | Test |
| --- | --- | :---: | :---: | --- |
| CT-B01 | New button is enabled | ✓ | ✓ | `every_button_obeys_interface_contract` |
| CT-B02 | Enabled click invokes handler exactly once | ✓ | ✓ | `every_button_obeys_interface_contract` |
| CT-B03 | Disabled click does not run handler | ✓ | ✓ | `every_button_obeys_interface_contract` |
| CT-B04 | Replacing handler and re-enabling still works | ✓ | ✓ | `every_button_obeys_interface_contract` |
| CT-C01 | New checkbox is unchecked | ✓ | ✓ | `every_checkbox_obeys_interface_contract` |
| CT-C02 | Set/get checked is stable, even on repeated assignments | ✓ | ✓ | `every_checkbox_obeys_interface_contract` |
| CT-F01 | Factory returns the right theme for both types | ✓ | ✓ | `factory_creates_correct_independent_products` |
| CT-F02 | Each creation yields an independent instance | ✓ | ✓ | `factory_creates_correct_independent_products` |
| CT-I01 | Button collaborates with Checkbox inside client | ✓ | ✓ | `products_in_family_collaborate` |

The ✓ marks here indicate **cases that must be executed**, not passing test results. Store actual PASS/FAIL outcomes from JUnit XML or CI alongside the matrix when test evidence is needed.

Tracking by **contract × family cells** reveals coverage gaps better than simply counting test methods: a single parameterized method can verify multiple cells and run multiple times.

## 9. How to Know the Contract Suite Actually Catches Bugs

Intentionally create broken implementation variants in a test environment, then predict which assertions should fail.

| Bug Injected into Product/Factory | Assertion Expected to Catch It |
| --- | --- |
| `DarkButton.click()` calls handler twice | CT-B02: `assertEquals(1, firstHandlerCalls.get())` |
| `LightButton.click()` still runs when disabled | CT-B03: counter increments unexpectedly |
| `DarkButton.onClick()` appends to old handler | CT-B04: old handler counter increments after replacement |
| `LightCheckbox.setChecked(true)` flips state on each call | CT-C02: repeated `true` assignment fails |
| `LightUiFactory.createCheckbox()` returns `DarkCheckbox` | CT-F01 or theme assertion on Checkbox |
| `DarkUiFactory.createButton()` returns the same shared instance | CT-F02: `assertNotSame(...)` |
| Client creates Checkbox from a different factory | CT-I01: inconsistent theme within the screen |

Some bugs may go uncaught if the contract does not mention them. For example, should `Button.onClick(null)` throw an exception or unregister the handler? That is a **contract decision**; if the application requires `NullPointerException`, add a specific test using `assertThrows`. Do not impose unspecified behavior across all families.

Mutation testing can be used to measure how well the test suite detects behavioral faults. However, a high mutation score does not prove that every business rule has been captured in the contract.

## 10. Extending the Contract Test Suite Properly

### 10.1. Adding a New Product Family

When adding `HighContrastUiFactory`:

1. Implement `Button` and `Checkbox` fully according to the shared contract.
2. Add `HIGH_CONTRAST` to the expected theme set (if the model has this enum).
3. Add a `FactoryCase` entry to `families()`; provide the expected theme from the specification.
4. Run the full suite. All existing contract tests automatically execute for the new family.
5. Add tests for requirements **specific** to High Contrast, such as contrast ratios if specified; do not push variant-specific criteria into the shared Button contract.

### 10.2. Adding a New Product Type

When adding `Dialog` to `UiFactory`:

- Define `Dialog`'s contract, such as `open()` making `isOpen()` return `true` and `close()` resetting it to `false` if specified by the API.
- Write **one new contract test method** `every_dialog_obeys_interface_contract` using the same `families()` source.
- Extend the factory invariant to verify every family creates a `Dialog` of the right family.
- Extend client tests if collaboration flows use Dialog.

Do not duplicate `LightDialogTest` and `DarkDialogTest` if their assertions differ only in which factory is instantiated.

### 10.3. When Certain Families Have Extra Capabilities

Cloud products might support async operations while Local products do not. If `AsyncButton` is an **optional** capability rather than part of the common `Button`, do not force every `Button` to support it. Separate an additional contract for the interface offering that capability and register **only the factories that support it**. If the operation is mandatory for `Button`, all families must implement it, or the interface design should be corrected.

### 10.4. Limits of Hand-Maintained Data Sources

A hand-written `families()` source can miss a newly added family. To avoid false greens from **omitted implementations**, you can:

- Pull the factory list from the application's official registry when that registry is the source of truth.
- Write an assertion comparing the set of families registered for testing against the supported set from an independent config/registry.
- Add a review checklist item: every new concrete factory must appear in the contract test suite.
- Print family names in CI reports so omitted families stand out easily.

Do not arbitrarily scan the classpath and assume every class ending in `Factory` is a valid production factory; discovery should match how the application registers implementations.

## 11. Distinguishing Contract Tests from Other Test Layers

| Test Type | What Bugs Does It Catch? | Which Factory/Products Are Used? |
| --- | --- | --- |
| **Product contract test** | Concrete product violates shared interface behavior | Real products from each family |
| **Factory invariant test** | Factory misses a type, picks the wrong family, or returns contract-violating instances | Real concrete factories |
| **Client integration test** | Products combine improperly in a usage flow | Real client + real factory or equivalent fixture |
| **Visual/UI test** | Colors, alignment, accessibility/interaction on real UI | UI framework/rendering |
| **Resource lifecycle test** | Handle leaks, out-of-order closing, stale state across uses | Real factory/products and real/fake close-counting resources |
| **Unit test with mock products** | Client calls the right methods on mocked dependencies | Scenario-configured mocks/stubs |

**Mock products cannot completely replace product contract tests.** A mock always returns values configured by the test, so it cannot verify whether concrete `DarkCheckbox` actually saves state or whether `DarkButton` ignores clicks when disabled.

Conversely, product contract tests **do not need** to mount full screens, open network connections, or run visual snapshots on every execution. Keep the suite fast and stable, and place costlier checks in the appropriate integration layer.

## 12. Common Mistakes When Writing Shared Test Suites

**Mistake 1 – Deriving expected from actual.**

~~~java
// Wrong: validating a product against the very value it reports.
assertEquals(button.theme(), button.theme());

// Right: compare against an independent expectation tied to the case.
assertEquals(c.expectedTheme(), button.theme());
~~~

Even `assertEquals(factory.theme(), button.theme())` can miss bugs if both the factory and product report the wrong theme. That only checks a relative invariant; verifying the right target family requires an independent oracle.

**Mistake 2 – Only checking that the constructor does not throw.**

~~~java
// Insufficient to assert interface compliance.
assertNotNull(factory.createButton());
~~~

A non-null Button can still ignore `setEnabled(false)` or fire multiple callbacks. Contract tests must exercise observable postconditions.

**Mistake 3 – Using concrete classes directly in shared tests.**

~~~java
// Tightly couples the test to a single family:
LightButton button = new LightButton();

// Right approach for a multi-family suite:
Button button = c.createFactory().get().createButton();
~~~

If you need a dedicated test for `LightButton`'s rendering details, put it in a separate, clearly targeted test.

**Mistake 4 – Sharing stateful objects across test runs.**

If `families()` holds a stateful singleton factory, or tests share Button and Checkbox instances, results depend on execution order. Use suppliers to create independent fixtures, reset resources, and avoid mutating global state.

**Mistake 5 – Forcing families with distinct traits to behave identically outside the interface.**

Shared contracts should test behavior the client is entitled to expect. Testing Light- or Dark-specific effects must be separated so as not to undermine the substitutability of abstract products.

**Mistake 6 – Missing a new family while all existing tests pass.**

Parameterization eliminates logic duplication, yet you still must monitor the list of tested implementations. The official family set is a vital part of coverage.

## 13. Practice Exercise

A cross-platform application has three product families: `DesktopFactory`, `MobileFactory`, and `WebFactory`. Each family creates `Button` and `TextInput`. Hypothetical contracts:

- `Button.setEnabled(false)` prevents `click()` from invoking the callback.
- `TextInput.setText(value)` must make `getText()` return `value`, including empty strings.
- The factory returns an independent instance on every product creation.
- The client `LoginForm` uses Button to submit TextInput's content.

Tasks:

1. Write `FactoryCase` for all three families and a shared `@ParameterizedTest` suite for Button.
2. Write a contract test suite for TextInput with at least three values: empty string, Unicode, and a long string.
3. Add a check that the factory returns the right family for both products, using an independent expected oracle.
4. Write an integration test verifying `LoginForm` reads the right TextInput value when Button is enabled and does not submit when Button is disabled.
5. Intentionally make `MobileButton` ignore `setEnabled(false)` and identify which assertion must fail.

**Answer guide:** With three factories and three test groups (Button, TextInput, factory invariant), there are **9 parameterized runs**; adding the integration test for the three families yields **12 runs**. Every test method uses common interfaces and differs only in the input factory data. TextInput tests do not need to distinguish Desktop/Mobile/Web rendering styles unless required by the specification.

## 14. Project Adoption Checklist

- [ ] Each product interface has clearly described initial state, operations, postconditions, and edge cases.
- [ ] A dedicated contract test suite exists for each interface the client actually depends on.
- [ ] Every concrete family is registered in the test data source with independent expectations.
- [ ] Fixtures create real products independently across runs.
- [ ] Contract tests verify **behavior**, not just data types or `null`.
- [ ] Factory tests verify right family, completeness of types, and instance creation rules per contract.
- [ ] At least one integration test covers a critical client collaboration scenario.
- [ ] Cases outside the shared contract are tested in appropriate dedicated suites.
- [ ] When adding a family or product type, update the data source and coverage matrix.
- [ ] Test reports clearly display **family × contract**, making it easy to pinpoint broken implementations.

## 15. Key Takeaways

Abstract Factory lets clients use **stable product interfaces** while swapping entire implementation families. A **shared contract test suite** verifies that promise with a single set of behavioral assertions run across all concrete factories via parameterized data. Combining **product contracts**, **factory invariants**, and **client integration** catches both misbehaving products and factories assembling the wrong family, while reducing testing effort whenever a new product family is introduced.
