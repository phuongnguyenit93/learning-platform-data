# Writing Behavioral Tests Before Changing Object Creation Structure

During **refactoring** to **Abstract Factory**, major changes usually lie in how objects are instantiated and wired together: `new` statements move from the client into the factory; the client starts depending on interfaces; concrete products are grouped by family. Yet those structural changes **must not accidentally alter behavior that users rely on**.

This lesson belongs to the **Learning Abstract Factory in Design Patterns** module, focusing on the technique of **writing tests describing existing behavior before changing object creation structure**. This is commonly called *characterization testing*: observe what the system currently does, record important outcomes with tests, and use them as a safety net during refactoring.

## 1. Why Are Tests Needed Before Introducing Abstract Factory?

Suppose a settings screen creates `WinButton` and `WinCheckbox` directly:

```java
final class SettingsScreen {
    private final WinButton saveButton = new WinButton();
    private final WinCheckbox notifications = new WinCheckbox();
}
```

We want to add macOS support using `UiFactory`, `WindowsUiFactory`, and `MacUiFactory`. The issue is that structural changes can introduce bugs that the compiler does not detect:

- Assigning the callback to a different button than the one actually displayed or activated.
- Recreating the checkbox on every action, causing the user's selected state to be lost.
- Turning a click event into two invocations of the Save action.
- Accidentally changing the initial state of the checkbox from `false` to `true`.
- Mixing products from two families if configuration or a factory method is wrong.

The compiler may accept all the above situations as long as data types remain valid. **Behavioral tests** catch bugs at the outcome level, independent of whether objects are created via `new`, Factory Method, or Abstract Factory.

The goal of refactoring is:

\[
\text{Observed behavior before refactoring}
=
\text{Observed behavior after refactoring}
\]

This equality applies under **the same input conditions and the same product configuration**. Adding the macOS family is a new capability; existing Windows behavior must remain stable.

## 2. Distinguishing Behavioral Specification from Structural Testing

A good test should describe *what happens when the user interacts* rather than *how the code creates objects*.

| What to check? | Keep during refactoring? | Explanation |
| --- | --- | --- |
| Clicking Save once executes the Save action once | Yes | This is observable behavior. |
| Checkbox is initially unchecked; toggling twice returns to initial state | Yes | This is the state rule the screen commits to. |
| Toggling the checkbox does not auto-save | Yes, if that is the currently required behavior | Detects unintended changes in the interaction flow. |
| The screen must call `new WinButton()` | No | This is a structural detail we are intentionally changing. |
| The factory must be called in the exact order `createButton()`, then `createCheckbox()` | Usually no | Only check order if order has genuine business meaning. |
| The concrete class name is `WinButton` | No | Renaming or changing implementation does not necessarily change behavior. |

**Important distinction:** characterization tests may capture **existing behavior that is not necessarily right**. If a bug is discovered, verify expectations before turning it into a long-term contract. For known bugs, add a test describing the desired behavior and fix it separately, avoiding mixing business changes into the same refactoring step.

## 3. Test-First, Refactor-After Workflow

```mermaid
flowchart TD
    A["Survey client and existing behavior"] --> B["Choose inputs, state, and observable outcomes"]
    B --> C["Write characterization tests"]
    C --> D{"Run against current code"}
    D -->|"Red / flaky"| E["Check expectations, data, and non-determinism"]
    E --> C
    D -->|"Green, stable"| F["Keep tests unchanged; refactor in small steps"]
    F --> G{"Re-run tests"}
    G -->|"Red"| H["Identify behavioral deviation and fix"]
    H --> F
    G -->|"Green"| I["Finalize factory structure and verify all product families"]
```

Practical sequence:

1. **Pick a valuable flow:** for example, enable notifications, click Save, view the result; record the initial state and post-action conditions.
2. **Find stable observation points:** public methods, business events, persisted records, or returned state. Avoid depending on `new`, concrete types, or debug log strings.
3. **Create repeatable input data:** isolate clocks, randomness, and external connections if they cause results to vary across runs.
4. **Write tests and run on the old structure:** confirm the tests actually pass against current behavior; a test that has never run is not a safety net.
5. **Change structure step by step:** extract product interfaces, declare the factory interface, create concrete factories, switch the client to accept the factory via constructor.
6. **Re-run the same test suite after each step:** if a test turns red, investigate the changed behavior instead of editing expectations to fit the new code.
7. **After preserving old behavior, add tests for new configurations:** for example, verify the same contract with Windows and macOS, and verify each concrete factory creates same-family products.

## 4. Example: Client Creating Widgets Directly Before Refactoring

Consider a simulated settings screen in plain Java. The user can toggle notifications on/off and click Save; the screen counts how many times Save is triggered. The Save count is used here as the **observable outcome** in a simple example; a real system might observe data persistence calls or emitted events.

File `SettingsScreen.java` **before refactoring**:

```java
import java.util.Objects;

final class WinButton {
    private Runnable onClick = () -> {};

    void setOnClick(Runnable action) {
        onClick = Objects.requireNonNull(action);
    }

    void click() {
        onClick.run();
    }
}

final class WinCheckbox {
    private boolean checked;

    void toggle() {
        checked = !checked;
    }

    boolean isChecked() {
        return checked;
    }
}

public final class SettingsScreen {
    private final WinButton saveButton = new WinButton();
    private final WinCheckbox notifications = new WinCheckbox();
    private int saveCount;

    public SettingsScreen() {
        saveButton.setOnClick(() -> saveCount++);
    }

    public void toggleNotifications() {
        notifications.toggle();
    }

    public boolean notificationsEnabled() {
        return notifications.isChecked();
    }

    public void clickSave() {
        saveButton.click();
    }

    public int saveCount() {
        return saveCount;
    }
}
```

Here `SettingsScreen` depends on `WinButton` and `WinCheckbox`; there is no Abstract Factory yet. However, we **do not modify** this code immediately: first we must specify what it currently does.

### 4.1. Writing Given–When–Then Scenarios

| Given — precondition | When — action | Then — outcome |
| --- | --- | --- |
| Screen just opened | No interaction yet | Notifications off; Save count equals 0 |
| Fresh screen | Enable notifications | State is enabled; not saved yet |
| Notifications enabled | Toggle state again | Returns to off |
| Fresh screen | Click Save once | Save count equals 1 |
| Fresh screen | Click Save one more time | Save count equals 2, not invoked twice |
| Two separate screens exist | Interact with first screen only | Second screen is unchanged |

These criteria do not mention a factory yet; that is intentional.

### 4.2. Writing JUnit 5 Tests Before Changing Code

File `SettingsScreenTest.java`:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class SettingsScreenTest {
    @Test
    void newScreenStartsWithNotificationsOffAndNoSaves() {
        SettingsScreen screen = new SettingsScreen();

        assertFalse(screen.notificationsEnabled());
        assertEquals(0, screen.saveCount());
    }

    @Test
    void togglingNotificationsDoesNotSaveAutomatically() {
        SettingsScreen screen = new SettingsScreen();

        screen.toggleNotifications();

        assertTrue(screen.notificationsEnabled());
        assertEquals(0, screen.saveCount());
    }

    @Test
    void togglingTwiceRestoresTheOriginalState() {
        SettingsScreen screen = new SettingsScreen();

        screen.toggleNotifications();
        screen.toggleNotifications();

        assertFalse(screen.notificationsEnabled());
    }

    @Test
    void eachSaveClickTriggersExactlyOneSave() {
        SettingsScreen screen = new SettingsScreen();

        screen.clickSave();
        assertEquals(1, screen.saveCount());

        screen.clickSave();
        assertEquals(2, screen.saveCount());
    }

    @Test
    void separateScreensDoNotShareMutableState() {
        SettingsScreen first = new SettingsScreen();
        SettingsScreen second = new SettingsScreen();

        first.toggleNotifications();
        first.clickSave();

        assertTrue(first.notificationsEnabled());
        assertEquals(1, first.saveCount());
        assertFalse(second.notificationsEnabled());
        assertEquals(0, second.saveCount());
    }
}
```

Run these tests using the project's JUnit Jupiter test runner (IDE, Maven, or Gradle configured with JUnit 5). At this step, all five tests must **PASS on the old version**. Only then begin changing the structure.

The tests can detect regressions because:

- If a new constructor enables the checkbox by default, the initialization test turns red.
- If the Save callback gets registered twice, the click count test turns red.
- If the screen creates a new checkbox on each access, the toggle state test turns red.
- If the factory returns a stateful singleton shared across multiple screens, the isolation test turns red.

## 5. Refactoring to Abstract Factory Once Tests Are Green

The goal of the change is to move **widget creation details** into a concrete factory while preserving the screen's API and behavior called by the tests.

After replacing the contents of `SettingsScreen.java`, the new version can be:

```java
import java.util.Objects;

// Product interfaces: behavioral contracts
interface Button {
    void setOnClick(Runnable action);
    void click();
}

interface Checkbox {
    void toggle();
    boolean isChecked();
}

// Abstract Factory: creates the entire product family
interface UiFactory {
    Button createButton();
    Checkbox createCheckbox();
}

// Concrete products belonging to the Windows family
final class WinButton implements Button {
    private Runnable onClick = () -> {};

    @Override
    public void setOnClick(Runnable action) {
        onClick = Objects.requireNonNull(action);
    }

    @Override
    public void click() {
        onClick.run();
    }
}

final class WinCheckbox implements Checkbox {
    private boolean checked;

    @Override
    public void toggle() {
        checked = !checked;
    }

    @Override
    public boolean isChecked() {
        return checked;
    }
}

// Concrete Factory consistently creating Windows products
final class WindowsUiFactory implements UiFactory {
    @Override
    public Button createButton() {
        return new WinButton();
    }

    @Override
    public Checkbox createCheckbox() {
        return new WinCheckbox();
    }
}

public final class SettingsScreen {
    private final Button saveButton;
    private final Checkbox notifications;
    private int saveCount;

    // Keep old constructor so existing callers and tests continue working
    public SettingsScreen() {
        this(new WindowsUiFactory());
    }

    // Factory injection point for other configurations and tests
    public SettingsScreen(UiFactory factory) {
        Objects.requireNonNull(factory);
        saveButton = Objects.requireNonNull(factory.createButton());
        notifications = Objects.requireNonNull(factory.createCheckbox());
        saveButton.setOnClick(() -> saveCount++);
    }

    public void toggleNotifications() {
        notifications.toggle();
    }

    public boolean notificationsEnabled() {
        return notifications.isChecked();
    }

    public void clickSave() {
        saveButton.click();
    }

    public int saveCount() {
        return saveCount;
    }
}
```

**Key point:** The five tests in Section 4.2 **do not have to change**. `new SettingsScreen()` still creates the Windows widget set; initial state, toggling, the Save callback, and per-screen isolation still produce the same results.

`new WinButton()` and `new WinCheckbox()` still exist in the program, but have been moved into `WindowsUiFactory`, where knowing concrete classes is appropriate. `SettingsScreen` itself only stores `Button` and `Checkbox`.

### 5.1. Do Not Edit Tests to Hide a Regression

Suppose during refactoring we accidentally write:

```java
public SettingsScreen(UiFactory factory) {
    saveButton = factory.createButton();
    notifications = factory.createCheckbox();
    saveButton.setOnClick(() -> saveCount++);
    saveButton.setOnClick(() -> {
        saveCount++;
        saveCount++;
    });
}
```

When clicking Save once, `saveCount` increments twice. The test `eachSaveClickTriggersExactlyOneSave` will turn red. The fix is to restore the callback behavior, **not** to change `assertEquals(1, ...)` to `assertEquals(2, ...)` just to make the test green. This example also reminds us that setting a callback via `setOnClick` has replacement semantics over the previous callback: the contract must be clear across variants.

## 6. Adding Tests When a New Product Family Appears

The initial characterization tests primarily protect Windows, because that was the configuration existing before refactoring. Only after the refactoring is stable do we add products and a factory for macOS.

For example, place the following classes in `MacUiFactory.java`:

```java
import java.util.Objects;

final class MacButton implements Button {
    private Runnable onClick = () -> {};

    @Override
    public void setOnClick(Runnable action) {
        onClick = Objects.requireNonNull(action);
    }

    @Override
    public void click() {
        onClick.run();
    }
}

final class MacCheckbox implements Checkbox {
    private boolean checked;

    @Override
    public void toggle() {
        checked = !checked;
    }

    @Override
    public boolean isChecked() {
        return checked;
    }
}

public final class MacUiFactory implements UiFactory {
    @Override
    public Button createButton() {
        return new MacButton();
    }

    @Override
    public Checkbox createCheckbox() {
        return new MacCheckbox();
    }
}
```

Here, testing **the same contract across every family** becomes useful. Using JUnit 5 Parameterized Tests (requires `junit-jupiter-params` in the test configuration):

```java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;

import java.util.stream.Stream;

import static org.junit.jupiter.api.Assertions.*;

class FactoryBehaviorTest {
    static Stream<Arguments> families() {
        return Stream.of(
            Arguments.of("Windows", new WindowsUiFactory()),
            Arguments.of("macOS", new MacUiFactory())
        );
    }

    @ParameterizedTest(name = "{0}: save action runs once")
    @MethodSource("families")
    void sameSaveBehavior(String family, UiFactory factory) {
        SettingsScreen screen = new SettingsScreen(factory);

        screen.toggleNotifications();
        screen.clickSave();

        assertTrue(screen.notificationsEnabled());
        assertEquals(1, screen.saveCount());
    }

    @ParameterizedTest(name = "{0}: two screens are independent")
    @MethodSource("families")
    void screensDoNotShareState(String family, UiFactory factory) {
        SettingsScreen first = new SettingsScreen(factory);
        SettingsScreen second = new SettingsScreen(factory);

        first.toggleNotifications();
        first.clickSave();

        assertFalse(second.notificationsEnabled());
        assertEquals(0, second.saveCount());
    }
}
```

The `family` name in the parameterized test is only used for test case reporting; it does not participate in product logic. In a real UI, the two families may differ in colors and animations, yet the **toggle**, **click**, and isolated-state contracts must remain consistent.

Checking that a factory creates the right family (e.g., `MacUiFactory` does not mistakenly create `WinButton`) can be additionally verified at the wiring or integration test layer if that is a real risk. There is no need to force every characterization test to compare class names or use `instanceof`.

## 7. Choosing Test Boundaries to Avoid Implementation Coupling

| Test level | What to observe | What not to lock onto |
| --- | --- | --- |
| Characterization test for client | Outcomes of operations the client provides; state transitions; genuinely meaningful events | Which class contains `new`; factory call order if uncommitted |
| Contract test for product interface | Behavior every concrete product must uphold, such as toggling twice returning to initial state | Class names, field layout, specific UI library |
| Integration test for one product family | Configuration selects the right family, creates matching widgets, wires callbacks properly | Every individual private method of concrete products |
| Smoke test or end-to-end | An important user flow running from start to finish | Uncommitted DOM/CSS details, temporary logs |

**Not every change in output is a regression:** for example, different visual effects between Windows and macOS are part of the reason for having multiple families. Business tests should protect the semantics users need; separate UI tests can verify platform-appropriate appearance.

### 7.1. When the System Involves I/O, Time, or Randomness

In real projects, the Save button typically writes to a database, emits events, or calls an API. Instead of using real data that makes tests slow and flaky:

- Use a test database with state rollback, a fake repository, or events captured in the test, depending on the test layer.
- Inject a `Clock` when behavior depends on time; fix the timestamp in tests.
- Fix the seed or inject an ID generator when code uses random numbers.
- Assert **meaningful outcomes** (a record was saved, an event was emitted), rather than forcing internal call sequences before and after refactoring to match step by step.

If current code does not allow injecting these dependencies, you may need to create a **small, safe seam** to stabilize tests before starting a large refactoring. Each seam must also have narrow scope and be verified not to change behavior.

### 7.2. When Using Snapshots or Golden Masters

For legacy systems with many input cases, saving a representative set of outputs (*golden master*) is sometimes helpful to detect differences after refactoring. However, do not snapshot entire payloads containing timestamps, random IDs, unstable ordering, or uncommitted UI details. Normalize non-deterministic parts and review expected changes just like any business requirement.

A snapshot helps detect **differences**; it does not by itself prove the old output was **correct**.

## 8. Common Mistakes When Writing Tests to Guard Refactoring

### 8.1. Only Writing Tests After Changing All Factories

If you have not run tests on the old version, you have no reliable baseline. A test that passes on the new version may be asserting newly introduced buggy behavior.

**How to handle:** write and run a small set of tests covering valuable flows first; establish the baseline result. Only then start moving object creation statements.

### 8.2. Mocking Every `new` Call and Checking Internal Details

Tests like "`SettingsScreen` must create exactly one `WinButton`" will break the very moment you move creation into a factory, even though the user sees no difference.

**How to handle:** prefer asserting state or outcomes. Only verify creation counts when that is a genuine object lifecycle requirement (for example, each transaction session must have independent state).

### 8.3. Only Having One Happy Path

A single test clicking Save successfully does not protect double-clicks, toggling twice, fresh screens, or error handling when I/O fails.

**How to handle:** cover boundary states, action sequences, and meaningful errors as well. Coverage should be driven by **behavioral risk**, not just line count.

### 8.4. Changing Behavior and Refactoring in One Big Step

When changing factories while simultaneously changing Save rules or checkbox defaults, it is very hard to tell why a test fails.

**How to handle:** keep one goal per step: preserve behavior while changing structure; changing business requirements should be done with new expectation tests in a separate step.

### 8.5. Updating Assertions to Match New Output Without Evaluation

This disables the safety net. Only change expected results when there is a clear business decision that behavior needs to change, while also updating documentation and related tests.

### 8.6. Tests Depending on Execution Order or Shared Resources

If two tests share a single checkbox singleton or a database carrying state from a prior test, outcomes can change depending on execution order.

**How to handle:** each test builds its own input state, isolates data, and cleans up resources per test lifecycle. The `separateScreensDoNotShareMutableState` test above is an example protecting the isolation clients expect.

## 9. Evaluating When Refactoring Is Complete

After switching to Abstract Factory, check these conditions:

1. **Baseline tests stay green:** important existing behaviors are preserved on the Windows configuration.
2. **Client uses abstractions:** `SettingsScreen` receives `UiFactory`, stores `Button` and `Checkbox`, and does not need to cast to concrete products.
3. **Concrete factories take responsibility for instantiation:** `WindowsUiFactory` creates both Windows widgets; `MacUiFactory` creates both macOS widgets.
4. **Families comply with the contract:** Save click flow, state toggling, and isolation hold for every factory.
5. **Configuration selects the family at the right boundary:** for example, application bootstrap decides the factory based on environment; screen logic does not scatter `if (os == ...)`.
6. **Regressions are caught at the user level:** wrong callbacks or state changes turn tests red without knowing the new creation structure.

When migrating an entire legacy system, apply this screen by screen or object group by object group. You can keep a compatible default constructor as in the example to reduce risk for unmigrated callers, then consider removing it once all call sites use dependency injection.

## 10. Practice Exercise

**Problem:** An `ExportScreen` currently calls `new CsvFormatter()` and `new LocalFileWriter()` directly. The task is to add support for the `JsonFormatter` and `CloudFileWriter` family using Abstract Factory.

**Before refactoring**, write tests protecting confirmed behaviors:

- When Export is selected, content is exported once.
- The exported output contains the correct business information of the sample record.
- If the write operation fails, the screen returns or displays an error per the existing contract, without reporting false success.
- Two independent exports do not accidentally reuse stateful data from the previous export.

**Afterward**, extract `Formatter` and `Writer` interfaces, build `ExportFactory` with `createFormatter()` and `createWriter()`, and move concrete factories for each family into configuration. Re-run baseline tests for CSV/local; write additional contract or integration tests for JSON/cloud if this family has distinct requirements. Clearly separate which business rules must stay shared and which formatting details are allowed to differ.

Explain to yourself: Why does a test checking "`ExportScreen` calls `new CsvFormatter()`" need to be replaced, whereas the test "when the user clicks Export, only one export output is produced" must be kept?

**Takeaway:** When refactoring to Abstract Factory, **describe and verify current behavior first**, then change how objects are instantiated and wired. Tests protect what users and clients actually observe; Abstract Factory organizes product-family selection behind contracts. The same suite of characterization tests passing before and after is practical evidence that the refactoring kept tested behavior stable even though implementation structure changed.
