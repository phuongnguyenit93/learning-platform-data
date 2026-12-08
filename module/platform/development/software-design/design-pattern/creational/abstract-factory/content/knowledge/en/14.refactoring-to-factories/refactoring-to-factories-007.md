# Comparing Behavior Before and After Refactoring with Regression Testing

## 1. Why Does Refactoring to Abstract Factory Still Require Regression Testing?

When refactoring code to apply **Abstract Factory**, the goal is usually to change **how objects are created and wired together**, while preserving behavior already accepted by users.

Suppose an application has a settings screen with a Save button and a notifications checkbox. The initial version only supports the Light theme: `SettingsPanel` creates `LightButton` and `LightCheckbox` itself. After refactoring, the client accepts `UiFactory` via its constructor so either the Light or Dark family can be chosen.

The architectural benefit is clear: the client no longer decides concrete products. However, moving where objects are instantiated can accidentally break behavior:

- The Save button's callback no longer reads the latest Checkbox state.
- After refactoring, the Checkbox initializes to a different default state than before.
- The client obtains a Button from Light but a Checkbox from Dark.
- Two Save actions emit an extra unexpected event.
- The screen renders differently because the client used the wrong factory or recreated products too early.
- A new bug appears only on the Dark branch while the Light branch still passes.

**Regression testing** compares the outcomes of existing operations against an **accepted behavioral contract**. For this lesson, we use two complementary approaches:

1. **Characterization test / golden baseline:** Explicitly specify expected outcomes of the pre-refactoring version to have an independent reference point.
2. **Differential test:** Run **the same scenario** on the legacy client and the new client, then compare the business-meaningful portions of the results.

This lesson belongs to the **Refactoring** chapter of the *Learning Abstract Factory in Design Patterns* module. After this lesson, you will know how to define equivalence criteria, build tests before changing structure, measure legitimate differences, and catch regressions during migration.

## 2. Define "Preserved Behavior" Before Comparing

Not every detail of the program before and after refactoring needs to be identical. Class names, number of objects created, or where `new` statements live can change right along with the refactoring goal.

What must be preserved is **observable behavior according to the contract**.

| Observation group | Settings screen scenario | What to preserve when choosing the same Light family |
| --- | --- | --- |
| Initial value | Checkbox unchecked | `notifications=false` |
| Mutation action | Enable notifications | `notifications=true` |
| User action | Click Save the first time | Records exactly one `true` value |
| Subsequent action | Disable notifications then click Save | Records next exactly one `false` value |
| Screen representation | Render Button and Checkbox | Light string matching current state |
| Specified error path | Invalid dependency | Explicit error, per approved new or old contract |

Behaviors that should not be compared mechanically:

| Implementation detail | Must stay identical? | Reason |
| --- | --- | --- |
| Local variable names, concrete class names | No | They are not outputs external clients depend on |
| Constructor call location | No | This is the very part being refactored |
| Object identity, memory addresses | Usually no | New objects may be allocated while behavior stays right |
| Timestamps, random IDs, correlation codes | Only if part of contract | Otherwise normalize before comparing |
| Order of business events | Yes, if contract specifies | Wrong order can break user-visible effects |
| Number of data saves | Yes | Clicking Save once and saving twice is a regression |
| Exception type/message | Depends on specification | Avoid coupling tests to unstable internal messages |

**Principle:** Compare a *behavioral projection* — the set of information clients/users genuinely observe or rely on — rather than comparing the entire implementation.

## 3. Lock Down a Standard Scenario Before Starting Refactoring

Instead of testing only a single render call, pick an action sequence covering initialization, state mutation, and interaction between products.

In the example, a test run consists of:

1. Render the screen in its default state.
2. Enable notifications and render again.
3. Click Save; confirm the `true` state is recorded.
4. Disable notifications and click Save a second time; confirm `false` is recorded.
5. Inspect the list of saved values and verify no extra events occurred.

Expected trace table for the Light family:

| Step | Action | Observed outcome |
| --- | --- | --- |
| 0 | Initialize and render | `LightButton \| LightCheckbox \| notifications=false` |
| 1 | `setNotificationsEnabled(true)` then render | `LightButton \| LightCheckbox \| notifications=true` |
| 2 | `save()` then render | Still `notifications=true`, one save event `true` |
| 3 | `setNotificationsEnabled(false)`, `save()` then render | `notifications=false`, save history is `[true, false]` |

This is **the reference outcome stated in the example's requirements**, not output captured from running the program in a live environment. In a project with active users, reference outcomes should be cross-checked against business specifications, existing regression tests, or prior-version behavior confirmed by the product owner.

## 4. Designing the Before/After Experiment

To prevent two test suites from diverging in data and action ordering, use a **shared test driver** for both the legacy client and the refactored client.

~~~mermaid
flowchart TB
    S["Same interaction scenario"] --> O["LegacySettingsPanel"]
    S --> N["SettingsPanel(UiFactory)"]
    O --> T1["Old ScenarioTrace"]
    N --> T2["New ScenarioTrace"]
    G["Approved golden baseline"] --> V{"Compare per contract"}
    T1 --> V
    T2 --> V
    V -->|"Match"| P["Light behavior preserved"]
    V -->|"Differ"| F["Investigate regression or accepted difference"]
~~~

We need to separate **three independent questions**:

- **Does legacy match the baseline?** If not, the baseline or legacy code already had an issue; do not conclude refactoring caused a bug yet.
- **Does the new client produce the same result as legacy for Light?** If not, there is a behavioral change requiring explanation.
- **Does the new client create and coordinate the Dark family properly?** This is an extension requirement needing its own expectation for Dark; Dark cannot be expected to render like Light.

Separating these avoids a pitfall: comparing two implementations only against each other can let tests pass when **both are wrong** relative to business requirements.

## 5. Java Model Used for Comparison

The example below uses Java 17+, self-contained in **a single file `SettingsRegressionDemo.java`**. It contains:

- Two abstract products `Button` and `Checkbox`.
- Concrete products belonging to the Light and Dark families.
- A `LegacySettingsPanel` instantiating concrete Light products itself.
- A `SettingsPanel` accepting `UiFactory` via constructor.
- A shared `runScenario()`, returning `ScenarioTrace` for comparison.

### 5.1. Interfaces and Concrete Products

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class SettingsRegressionDemo {

    enum Theme {
        LIGHT, DARK
    }

    interface UiProduct {
        Theme theme();
        String render();
    }

    interface Button extends UiProduct {
        void onClick(Runnable callback);
        void click();
    }

    interface Checkbox extends UiProduct {
        void setChecked(boolean checked);
        boolean isChecked();
    }

    interface UiFactory {
        Button createButton();
        Checkbox createCheckbox();
    }

    // Two concrete Button types, sharing the same contract.
    static final class LightButton implements Button {
        private Runnable callback = () -> {};

        @Override
        public Theme theme() { return Theme.LIGHT; }

        @Override
        public String render() { return "LightButton"; }

        @Override
        public void onClick(Runnable callback) {
            this.callback = Objects.requireNonNull(callback);
        }

        @Override
        public void click() { callback.run(); }
    }

    static final class DarkButton implements Button {
        private Runnable callback = () -> {};

        @Override
        public Theme theme() { return Theme.DARK; }

        @Override
        public String render() { return "DarkButton"; }

        @Override
        public void onClick(Runnable callback) {
            this.callback = Objects.requireNonNull(callback);
        }

        @Override
        public void click() { callback.run(); }
    }

    static final class LightCheckbox implements Checkbox {
        private boolean checked;

        @Override
        public Theme theme() { return Theme.LIGHT; }

        @Override
        public String render() { return "LightCheckbox"; }

        @Override
        public void setChecked(boolean checked) {
            this.checked = checked;
        }

        @Override
        public boolean isChecked() { return checked; }
    }

    static final class DarkCheckbox implements Checkbox {
        private boolean checked;

        @Override
        public Theme theme() { return Theme.DARK; }

        @Override
        public String render() { return "DarkCheckbox"; }

        @Override
        public void setChecked(boolean checked) {
            this.checked = checked;
        }

        @Override
        public boolean isChecked() { return checked; }
    }

    // Remaining parts are added to this class in the following sections.
}
~~~

The two families have distinct rendering yet share the same contract: buttons accept a callback and run it when clicked; checkboxes store boolean state accurately. The example chooses synchronous callbacks so traces are easy to compare. UI systems with asynchronous callbacks must have a mechanism to wait for event completion before asserting.

### 5.2. Defining a Scenario Runnable by Both Old and New Clients

Add the nested types below **inside `SettingsRegressionDemo`**:

~~~java
interface SettingsWorkflow {
    void setNotificationsEnabled(boolean enabled);
    void save();
    String render();
    List<Boolean> savedEvents();
}

record ScenarioTrace(
    String initially,
    String afterEnable,
    String afterFirstSave,
    String afterDisable,
    List<Boolean> savedValues
) {}

static ScenarioTrace runScenario(SettingsWorkflow panel) {
    String initial = panel.render();

    panel.setNotificationsEnabled(true);
    String enabled = panel.render();

    panel.save();
    String saved = panel.render();

    panel.setNotificationsEnabled(false);
    panel.save();
    String disabled = panel.render();

    // Capture an immutable copy so later tests cannot mutate it.
    return new ScenarioTrace(
        initial,
        enabled,
        saved,
        disabled,
        List.copyOf(panel.savedEvents())
    );
}
~~~

`ScenarioTrace` is the *behavioral projection* of the example. It retains only rendered state and saved events. Tests do not need to know how many local variables each client allocates, which class contains constructors, or which DI container is used.

An important property: `runScenario()` **does not check concrete types** and creates no products. The driver works against `SettingsWorkflow`, so it executes identical calls on both versions.

### 5.3. Pre-Refactoring Version: Concrete Class Dependency

~~~java
static final class LegacySettingsPanel implements SettingsWorkflow {
    private final LightButton button = new LightButton();
    private final LightCheckbox checkbox = new LightCheckbox();
    private final List<Boolean> saves = new ArrayList<>();

    LegacySettingsPanel() {
        button.onClick(() -> saves.add(checkbox.isChecked()));
    }

    @Override
    public void setNotificationsEnabled(boolean enabled) {
        checkbox.setChecked(enabled);
    }

    @Override
    public void save() {
        button.click();
    }

    @Override
    public String render() {
        return button.render()
            + " | " + checkbox.render()
            + " | notifications=" + checkbox.isChecked();
    }

    @Override
    public List<Boolean> savedEvents() {
        return List.copyOf(saves);
    }
}
~~~

This client depends directly on `LightButton` and `LightCheckbox`. Running the Light scenario produces the baseline. Crucially, we **do not modify behavior inside the products** during the initial refactoring phase; we want to measure the effect of moving creation responsibility outside the client.

### 5.4. Post-Refactoring Version: Accepting Abstract Factory via Constructor

~~~java
static final class LightUiFactory implements UiFactory {
    @Override
    public Button createButton() {
        return new LightButton();
    }

    @Override
    public Checkbox createCheckbox() {
        return new LightCheckbox();
    }
}

static final class DarkUiFactory implements UiFactory {
    @Override
    public Button createButton() {
        return new DarkButton();
    }

    @Override
    public Checkbox createCheckbox() {
        return new DarkCheckbox();
    }
}

static final class SettingsPanel implements SettingsWorkflow {
    private final Button button;
    private final Checkbox checkbox;
    private final List<Boolean> saves = new ArrayList<>();

    SettingsPanel(UiFactory factory) {
        Objects.requireNonNull(factory, "factory");

        button = Objects.requireNonNull(
            factory.createButton(), "createButton returned null"
        );
        checkbox = Objects.requireNonNull(
            factory.createCheckbox(), "createCheckbox returned null"
        );

        // Enforce invariant that both products belong to the same family.
        if (button.theme() != checkbox.theme()) {
            throw new IllegalArgumentException(
                "Factory returned products from different families"
            );
        }

        button.onClick(() -> saves.add(checkbox.isChecked()));
    }

    List<Theme> productThemes() {
        return List.of(button.theme(), checkbox.theme());
    }

    @Override
    public void setNotificationsEnabled(boolean enabled) {
        checkbox.setChecked(enabled);
    }

    @Override
    public void save() {
        button.click();
    }

    @Override
    public String render() {
        return button.render()
            + " | " + checkbox.render()
            + " | notifications=" + checkbox.isChecked();
    }

    @Override
    public List<Boolean> savedEvents() {
        return List.copyOf(saves);
    }
}
~~~

**Before/After responsibility comparison:**

| Responsibility | Before refactoring | After refactoring |
| --- | --- | --- |
| Select Light/Dark family | Hardcoded inside client | Composition root creates concrete factory |
| Instantiate products | Client calls `new LightButton()`, `new LightCheckbox()` directly | Client calls `factory.createButton()` and `factory.createCheckbox()` |
| Interfaces used | Concrete classes | `Button` and `Checkbox` |
| Register Save callback | Inside client | Still inside client, via product interfaces |
| Record Save history | `List<Boolean> saves` | Same semantics |
| Support Dark | Must rewrite client | Use `new SettingsPanel(new DarkUiFactory())` |

`SettingsPanel` adds a family consistency check as a safeguard against misconfiguration. This is a **new constraint for invalid inputs**; it does not alter standard Light family behavior used to measure regressions. Tests for a factory mixing families must be treated as separate tests for the new contract.

### 5.5. Placing the Sample Runner at the Composition Root

Add inside `SettingsRegressionDemo`:

~~~java
public static void main(String[] args) {
    ScenarioTrace legacy = runScenario(new LegacySettingsPanel());

    ScenarioTrace refactoredLight = runScenario(
        new SettingsPanel(new LightUiFactory())
    );

    ScenarioTrace refactoredDark = runScenario(
        new SettingsPanel(new DarkUiFactory())
    );

    System.out.println(
        "Light behavior preserved: " + legacy.equals(refactoredLight)
    );
    System.out.println(
        "Dark first render: " + refactoredDark.initially()
    );
}
~~~

After combining the snippets in Sections 5.1–5.5 into the same class, run:

~~~bash
javac SettingsRegressionDemo.java
java SettingsRegressionDemo
~~~

**Expected** output:

~~~text
Light behavior preserved: true
Dark first render: DarkButton | DarkCheckbox | notifications=false
~~~

The `true` result is what the example is designed to demonstrate; in a real project, you still must run tests, record outcomes, and address any discrepancies.

## 6. From Example to a JUnit 5 Regression Test Suite

Place the illustrative test file `SettingsRegressionDemoTest.java` in the same package as `SettingsRegressionDemo.java` and configure JUnit Jupiter 5 along with `junit-jupiter-params` for parameterized tests.

### 6.1. Golden Baseline: Locking Accepted Business Outcomes

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import java.util.stream.Stream;
import java.util.function.Supplier;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;

class SettingsRegressionDemoTest {

    private static SettingsRegressionDemo.ScenarioTrace lightBaseline() {
        String off =
            "LightButton | LightCheckbox | notifications=false";
        String on =
            "LightButton | LightCheckbox | notifications=true";

        return new SettingsRegressionDemo.ScenarioTrace(
            off, on, on, off, List.of(true, false)
        );
    }

    private static SettingsRegressionDemo.ScenarioTrace darkExpected() {
        String off =
            "DarkButton | DarkCheckbox | notifications=false";
        String on =
            "DarkButton | DarkCheckbox | notifications=true";

        return new SettingsRegressionDemo.ScenarioTrace(
            off, on, on, off, List.of(true, false)
        );
    }

    @Test
    void legacy_matches_approved_light_baseline() {
        var result = SettingsRegressionDemo.runScenario(
            new SettingsRegressionDemo.LegacySettingsPanel()
        );

        assertEquals(lightBaseline(), result);
    }

    @Test
    void refactored_light_matches_legacy_and_baseline() {
        var legacy = SettingsRegressionDemo.runScenario(
            new SettingsRegressionDemo.LegacySettingsPanel()
        );

        var after = SettingsRegressionDemo.runScenario(
            new SettingsRegressionDemo.SettingsPanel(
                new SettingsRegressionDemo.LightUiFactory()
            )
        );

        // Both object-creation mechanisms produce the same result.
        assertEquals(legacy, after);

        // Both must also match the independent oracle.
        assertEquals(lightBaseline(), after);
    }

    // Additional tests are added to this class below.
}
~~~

Because `ScenarioTrace` is a `record`, `assertEquals` compares components via `equals()`. For `List<Boolean>`, the comparison checks both **number of saves** and **value ordering**, catching callbacks firing twice or recording wrong state.

Do not take legacy's output right inside the test and treat it as the entire oracle. If legacy already saved wrongly or was modified alongside the refactoring, both versions could fail in the same way. `lightBaseline()` is a separate checkpoint that must be approved; later, update it only when a business change is confirmed.

### 6.2. A New Family Needs a New Expectation While Using the Same Client

Dark rendering `DarkButton` instead of `LightButton` is an **intentional** difference, not a regression. Tests should verify shared semantics alongside permitted variations.

Add to `SettingsRegressionDemoTest`:

~~~java
static Stream<Arguments> supportedFactories() {
    return Stream.of(
        Arguments.of(
            "Light",
            (Supplier<SettingsRegressionDemo.UiFactory>)
                SettingsRegressionDemo.LightUiFactory::new,
            SettingsRegressionDemo.Theme.LIGHT,
            lightBaseline()
        ),
        Arguments.of(
            "Dark",
            (Supplier<SettingsRegressionDemo.UiFactory>)
                SettingsRegressionDemo.DarkUiFactory::new,
            SettingsRegressionDemo.Theme.DARK,
            darkExpected()
        )
    );
}

@ParameterizedTest(name = "{0} family follows shared workflow")
@MethodSource("supportedFactories")
void shared_workflow_is_correct_for_each_family(
        String family,
        Supplier<SettingsRegressionDemo.UiFactory> factorySupplier,
        SettingsRegressionDemo.Theme expectedTheme,
        SettingsRegressionDemo.ScenarioTrace expected) {

    var panel = new SettingsRegressionDemo.SettingsPanel(
        factorySupplier.get()
    );

    assertEquals(
        List.of(expectedTheme, expectedTheme),
        panel.productThemes()
    );

    assertEquals(
        expected,
        SettingsRegressionDemo.runScenario(panel)
    );
}
~~~

Each family runs the same `runScenario`, yet has its own expected rendered output and shares the same event history `[true, false]`. Thus, the test verifies two things:

- **Shared contract:** Toggling notifications and clicking Save behave identically in semantics.
- **Family invariant:** Selected Button and Checkbox belong to the same expected family, without mixing Light/Dark.

### 6.3. Proving the Client Actually Uses the Injected Factory

The two Light comparison tests might miss a situation where `SettingsPanel` quietly reverts to creating `LightButton` and `LightCheckbox` itself since Light output still looks the same. Use a **recording factory** returning fake products with display names distinct from Light/Dark to verify the dependency boundary.

Add to the same test class:

~~~java
static final class RecordingFactory
        implements SettingsRegressionDemo.UiFactory {

    int createButtonCalls;
    int createCheckboxCalls;

    @Override
    public SettingsRegressionDemo.Button createButton() {
        createButtonCalls++;
        return new SettingsRegressionDemo.Button() {
            private Runnable callback = () -> {};

            @Override
            public SettingsRegressionDemo.Theme theme() {
                return SettingsRegressionDemo.Theme.LIGHT;
            }

            @Override
            public String render() {
                return "InjectedButton";
            }

            @Override
            public void onClick(Runnable newCallback) {
                callback = newCallback;
            }

            @Override
            public void click() {
                callback.run();
            }
        };
    }

    @Override
    public SettingsRegressionDemo.Checkbox createCheckbox() {
        createCheckboxCalls++;
        return new SettingsRegressionDemo.Checkbox() {
            private boolean checked;

            @Override
            public SettingsRegressionDemo.Theme theme() {
                return SettingsRegressionDemo.Theme.LIGHT;
            }

            @Override
            public String render() {
                return "InjectedCheckbox";
            }

            @Override
            public void setChecked(boolean value) {
                checked = value;
            }

            @Override
            public boolean isChecked() {
                return checked;
            }
        };
    }
}

@Test
void refactored_client_uses_injected_factory() {
    var factory = new RecordingFactory();
    var panel = new SettingsRegressionDemo.SettingsPanel(factory);

    assertEquals(1, factory.createButtonCalls);
    assertEquals(1, factory.createCheckboxCalls);

    assertEquals(
        "InjectedButton | InjectedCheckbox | notifications=false",
        panel.render()
    );

    panel.setNotificationsEnabled(true);
    panel.save();
    assertEquals(List.of(true), panel.savedEvents());
}
~~~

A `SettingsPanel` instantiating concrete Light products itself would not produce `InjectedButton | InjectedCheckbox`, so this test accurately checks the refactoring goal of **moving product creation to the factory**.

### 6.4. Checking Configuration Errors After Refactoring

The example also has a new contract: disallowing panel creation from a mixed-family factory or receiving a `null` factory. These are **input validation** tests, kept separate from equivalence tests against legacy.

~~~java
@Test
void rejects_null_factory() {
    assertThrows(NullPointerException.class,
        () -> new SettingsRegressionDemo.SettingsPanel(null));
}

@Test
void rejects_mixed_product_families() {
    SettingsRegressionDemo.UiFactory mixed =
        new SettingsRegressionDemo.UiFactory() {
            @Override
            public SettingsRegressionDemo.Button createButton() {
                return new SettingsRegressionDemo.LightButton();
            }

            @Override
            public SettingsRegressionDemo.Checkbox createCheckbox() {
                return new SettingsRegressionDemo.DarkCheckbox();
            }
        };

    assertThrows(IllegalArgumentException.class,
        () -> new SettingsRegressionDemo.SettingsPanel(mixed));
}
~~~

The sample test suite in Section 6 has **7 test executions** in total: 1 legacy baseline, 1 legacy/refactored Light comparison, 2 Light/Dark parameterized runs, 1 recording factory, and 2 invalid-input checks.

## 7. Regression Testing Matrix Recommended for Refactoring PRs

A matrix helps reviewers see **which tests preserve old behavior** and **which tests protect new features or architecture**.

| ID | Test/scenario | Old version | New version Light | New version Dark | Objective |
| --- | --- | :---: | :---: | :---: | --- |
| **RG-01** | Default render | ✓ | ✓ | ✓ | Initial values are right |
| **RG-02** | Toggle notifications | ✓ | ✓ | ✓ | State changes properly |
| **RG-03** | Save twice | ✓ | ✓ | ✓ | Saves `[true, false]` in right order |
| **RG-04** | Output of same Light family | ✓ | ✓ | — | Old behavior unchanged |
| **RG-05** | Same-family Button/Checkbox | N/A | ✓ | ✓ | Concrete products not mixed |
| **RG-06** | Uses injected factory | N/A | ✓ | ✓ | Client does not choose concrete products |
| **RG-07** | Reject `null` or mixed factory | N/A | ✓ | ✓ | Protects new initialization contract |

A ✓ mark means **verification required**, not an actual execution result. N/A indicates cases not applicable to the old design. When running CI, attach PASS/FAIL status and the corresponding test report link; never mark PASS merely because test code was written.

**Important point:** Do not dump every line into a single giant `assertEquals(legacy, newClient)`. Equivalence tests protect existing behavior; factory injection and family consistency tests protect the new design. Each failure type needs a clear failure cause.

## 8. Handling Intentional Changes in Output

During refactoring, part of the output may need to change due to new requirements. For example, switching Light to Dark, or previously the widget name was `LightButton` whereas now real UI uses stable aria-labels and style tokens.

If you compare raw strings without rules, tests can fail on legitimate differences or — worse — the team updates snapshots without inspecting their contents.

Split outputs into two parts:

| Part | Comparison policy |
| --- | --- |
| Business state: `isChecked` and Save history | Must be strictly equivalent for the same action sequence |
| Theme name or style | Compare against expected for the selected family |
| User-facing display text | Keep per old requirements or confirm new requirements |
| Generated event IDs or timestamps | Normalize if outside the contract |
| Implementation details, internal logs | Exclude from behavioral comparison unless required |
| Repository call counts or external side effects | Check whenever duplicate side-effect risk exists |

### 8.1. Example of Normalizing Unstable Output

Suppose a report has a time-dependent `generatedAt` field and a random `requestId`. Do not blindly strip these two fields from every assertion. You can inject a fixed `Clock` and `IdGenerator` in tests to control data.

If you only need to compare the business output portion, create a clearly named projection:

~~~java
record BusinessResult(
    String documentType,
    int totalItems,
    boolean exportedSuccessfully
) {}
~~~

Two versions can generate different metadata yet return the same `BusinessResult` per contract. However, if business requirements state exported files must keep the exact format and timestamp, that metadata becomes **something that must be tested**. Filtering rules must derive from specifications.

### 8.2. Golden Masters Must Be Reviewed

A golden master (snapshot or reference fixture) is useful for complex outputs, yet easily turns into *"approve all"*: updating the reference file every time a test fails just to get green. The right workflow is:

1. Confirm whether the diff stems from a new requirement or a bug.
2. Inspect a readable diff, especially monetary amounts, permissions, processing counts, and user data.
3. Update the baseline only when the requirement owner confirms the new behavior is correct.
4. Keep critical assertions independent of snapshots, such as payment counts or state transitions.

In this example, `lightBaseline()` is written with explicit expected data rather than a separate snapshot file, so reviewing changes is directly visible in code.

## 9. Testing Practices That Create a False Sense of Security

### Running Tests Only on the New Client

Without locking a baseline beforehand, new tests might only confirm the new implementation **is doing whatever it chose to do**, failing to prove legacy business logic was preserved. Start from accepted behavior and existing tests.

### Comparing an Object Against Itself

~~~java
// Wrong: always passes unless the call itself mutates unexpectedly.
assertEquals(panel.render(), panel.render());
~~~

You need two independent implementations or an expected value written from the contract, and you should run scenarios involving multiple state operations.

### Deriving Expected Values from Actual Output

~~~java
String expected = newPanel.render();
assertEquals(expected, newPanel.render());
~~~

This is not valid regression testing. When using differential testing, put **legacy and refactored into two instances** receiving the same inputs; also check against an approved baseline.

### Testing Only One State

An initial `render()` test can pass even if the Save callback no longer runs. Drive the entire interaction sequence through the system and check **side effects** such as saved data, emitted events, or sent requests.

### Failing to Verify Family Consistency

The new client could use `LightButton` with `DarkCheckbox`. Both satisfy product interfaces yet do not belong to the same family. Verify both the family invariant and outputs in new tests.

### Sharing Mutable Objects Across Tests

If the first test enables the Checkbox and the second assumes it is off, results depend on execution order. Each test should allocate fresh `LegacySettingsPanel` and `SettingsPanel` instances, using fake repositories or isolated test state.

### Ignoring Asynchronous Outcomes

If Save emits events or writes to a database asynchronously, asserting right after clicking can read outcomes before processing finishes. Use futures/completion callbacks or timeout-bounded wait mechanisms provided by the framework. Do not use fixed `Thread.sleep` to "wait just in case".

### Reading Internal State Directly Instead of Public Contracts

A test using reflection to inspect concrete fields can fail simply because refactoring renamed a field, even when behavior is intact. Refactoring tests should prioritize public APIs/outputs and clearly defined architectural constraints.

## 10. Using Intentional Faults to Evaluate Suite Sensitivity

Before trusting that a suite can catch regressions, predict which faults will fail which tests:

| Hypothetical fault introduced after refactoring | Test that can catch it | Explanation |
| --- | --- | --- |
| `SettingsPanel` saves `false` instead of reading current Checkbox on Save | `refactored_light_matches_legacy_and_baseline`, tests across families | `savedValues` is no longer `[true, false]` |
| `Button.click()` invokes callback twice | Baseline/differential and shared workflow tests | Save list has an extra event |
| `Checkbox` defaults to `true` | Baseline + per-family expected tests | `initially()` is wrong |
| `DarkUiFactory.createCheckbox()` returns `LightCheckbox` | `shared_workflow_is_correct_for_each_family` | `productThemes()` does not match DARK |
| Client quietly calls `new LightButton()`, ignoring passed factory | `refactored_client_uses_injected_factory` | Fake product is unused; output differs |
| Client only fixes render string without saving state accurately | Save-event recording tests | `savedValues` does not reflect actions |
| Both legacy and new client share the same bug from editing shared product | `legacy_matches_approved_light_baseline` | Fixed oracle catches the deviation |

You can use **mutation testing** to automatically swap expressions or delete calls and see whether tests "kill" faulty mutants. However, a mutation score does not replace business requirement review; tests can still miss an important unmodeled scenario.

## 11. Separating Test Levels for a Large Refactoring

Not all bugs are caught equally well by the same type of test.

| Test level | Main question | Example |
| --- | --- | --- |
| **Unit / contract** | Do concrete products still fulfill interfaces properly? | Button fires callback once, Checkbox stores state |
| **Factory invariant** | Does concrete factory create all types and right family? | Dark factory returns Button/Checkbox both in Dark |
| **Regression / characterization** | Does the same legacy scenario yield the same result? | Light baseline before/after refactoring |
| **Client integration** | Does client use injected dependency and collaborate across products? | Recording factory, notification save workflow |
| **End-to-end / UI** | Do real users see and interact correctly? | Toggle and Save on real screen |
| **Resource lifecycle** | Does swapping/closing products leak resources? | Handlers, listeners, sessions disposed on time |

If before refactoring real concrete products were used while after refactoring only mocks are tested, the suite can miss bugs in concrete factories. Combine **tests using real factories** with **fake/recording factories** checking dependency injection.

For systems with databases, queues, or external APIs, add tests for write counts and transactions where needed. Use sufficiently isolated fakes or test environments to verify consequences without unintended side effects.

## 12. Repository Adoption Workflow

A suitable workflow when refactoring clients from concrete products to Abstract Factory:

1. **Scope behavior:** List operations and outputs currently relied on by users; document key inputs and errors.
2. **Lock baseline:** Write characterization tests for legacy code, adding independent oracles for confirmed requirements.
3. **Make tests deterministic:** Isolate databases/networks, fix seeds and clocks, avoid test order dependencies.
4. **Introduce product interfaces:** Keep old business logic, extract shared operations into abstractions.
5. **Create concrete factory for old family:** The new factory returns the exact concrete products legacy uses.
6. **Inject factory into client:** Replace `new` concrete products in client with `factory.createX()`, preserving callbacks and state transitions.
7. **Run comparison with identical data:** Compare `ScenarioTrace` of old and new versions, inspecting every difference individually.
8. **Extend with new family:** Add the new factory and re-run the shared contract; do not force Dark output to match Light.
9. **Update callers and remove old paths:** Only once call sites have switched to the new API and regression tests pass, remove unused legacy instantiation code.
10. **Verify at integration level:** For real UI/DB, additionally verify user behavior and side effects that in-memory tests cannot simulate.

For large systems, you can put the new version behind a feature flag to roll out gradually. Avoid letting both implementations execute **real side effects** during comparison (e.g., both charging payments or sending emails). To run parallel comparisons, run only on read-only data, sandboxes, or defined dry-run mechanisms.

### 12.1. Change Report Template for Reviewers

| Question | Evidence to provide |
| --- | --- |
| Which behaviors were preserved? | List of scenarios and approved baselines |
| Which behaviors changed intentionally? | New requirement, e.g., Dark supported |
| Where did code change responsibilities? | Client drops `new` concrete products; composition root selects factory |
| Were any factory implementations missed? | Matrix of all concrete families and product contracts |
| Were error cases tested? | `null` factory, mixed family, product exceptions if any |
| Actual run results? | JUnit report/CI run, rather than claiming PASS from sample code alone |

## 13. Self-Practice Exercise

An invoice export system has a client `InvoicePage` creating `PdfHeader` and `PdfTable` itself. The requirement is to refactor to `InvoiceFactory` to support both PDF and HTML.

### Problem Statement

1. Pick three pre-refactoring business scenarios: invoice with zero lines, one line, and multiple lines with total amount.
2. Write golden baselines for line count, total amount, and approved PDF output structure.
3. Create `Header`, `Table`, and `InvoiceFactory`; migrate `InvoicePage` to constructor injection.
4. Run **the same three PDF scenarios** on the legacy client and refactored client, comparing business metrics.
5. Create `HtmlInvoiceFactory`. Write separate HTML expectations while preserving total amount, line count, and data order.
6. Write a recording factory proving the client calls `createHeader()` and `createTable()` instead of instantiating `PdfHeader` itself.
7. Inject an intentional fault: `HtmlInvoiceFactory.createTable()` mistakenly returns `PdfTable`. Pick an assertion that catches it.
8. Explain why both old and new versions must not run to **issue two real invoices** just for comparison.

### Solution Hint

Create a shared result record for both formats:

~~~java
record InvoiceTrace(
    int lineCount,
    long totalMinorUnits,
    List<String> itemIds,
    boolean exported
) {}
~~~

Compare `InvoiceTrace` per contract for **identical input data**, and verify format/metadata separately for PDF or HTML. Use integer minor currency units or `BigDecimal` per business rules; do not use `double` for exact monetary totals.

If both old and new PDF tests give `totalMinorUnits=10000` yet reverse line item order, a suite checking only totals misses a regression. Therefore, ordered `itemIds` is part of the projection if invoices require preserving line order.

## 14. Completion Checklist

- [ ] Clearly identified old behavior to preserve and new behavior allowed to change.
- [ ] Independent baseline exists before editing clients or concrete products.
- [ ] Driver runs **the same action sequence and same inputs** for legacy/refactored.
- [ ] Compares state, output, and key side effects, not just constructors.
- [ ] Refactored client accepts `AbstractFactory` via constructor and uses product interfaces.
- [ ] Tests verify the client genuinely calls the injected factory.
- [ ] All existing concrete families run through shared contract tests.
- [ ] Verified right family, complete product types, and collaboration scenarios.
- [ ] Fixtures/tests are independent, sharing no mutable state or relying on clocks/randomness.
- [ ] Intentional differences are documented, reviewed, and do not mask other regressions.
- [ ] Real side effects are not executed in parallel for differential testing.
- [ ] Actual test results and CI evidence are recorded when applying to the project.

## 15. Key Takeaways

Refactoring to Abstract Factory can change **the entire object creation path** while still needing to preserve what users observe. A reliable strategy is locking down a **baseline of existing behavior**, running the same **interaction scenario** on legacy and refactored versions, and comparing **outputs, state, and side effects** using independent expectations.

For the same Light family, old and new results must be equivalent per contract. For the new Dark family, shared behavior must still hold while variant differences are tested against Dark expectations. Combining regression tests, product tests, family consistency tests, and a recording factory protects both the **behavior** and the **architectural goal** of the refactoring.
