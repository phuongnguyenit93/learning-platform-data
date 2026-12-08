# Using Fake Factories and Fake Products to Test Clients Independently of Infrastructure

## 1. Lesson Objectives

In the **Abstract Factory** pattern from *Creational Design Patterns*, clients create and use a **family of related products** through interfaces. That design is especially useful for testing: instead of launching a real UI, calling external services, or loading infrastructure libraries, tests can pass the client a **fake factory** that produces simple in-memory **fake products**.

This lesson belongs to the **Testing** chapter of the **Abstract Factory in Design Patterns** topic. After completing it, you will be able to:

- Identify dependency boundaries among the **client**, **AbstractFactory**, **AbstractProduct**, and infrastructure-bound implementations.
- Build a **fake factory** that implements the factory interface and supplies all **fake products** of the types the client needs.
- Use fake products to return controlled data, record invocations, and verify results without a GUI toolkit or external systems.
- Test success branches, conditional branches, and operations that the client asked products to perform.
- Understand what fake unit tests **prove** and what must be verified separately using **contract tests/integration tests** on real concrete factories.

The example uses **Java 17+** with no test library or DI framework. Checks run via simple assertion helpers in `main`. You can transfer the exact same idea to JUnit once you understand the testing flow.

## 2. Why Does Abstract Factory Make Testing Easier?

Suppose a notification settings screen must create:

1. A "Nhận thông báo" (Enable notifications) `Checkbox` holding a checked or unchecked state.
2. A "Lưu" (Save) `Button`; the button is enabled only when the checkbox is checked.

A real application might use Swing, JavaFX, or another UI library. If the client instantiates toolkit widgets directly, client tests may have to initialize a graphics environment, drive an event loop, or suffer OS-specific issues.

An example of tight coupling to infrastructure:

```java
// Illustrates the problem: client instantiates infrastructure widgets directly.
final class HardToTestScreen {
    void show() {
        javax.swing.JCheckBox box =
                new javax.swing.JCheckBox("Nhận thông báo");
        javax.swing.JButton button =
                new javax.swing.JButton("Lưu");

        button.setEnabled(box.isSelected());
        // Subsequent steps still depend on Swing UI.
    }
}
```

This snippet is valid Java syntax, yet to test just the **button enable/disable decision**, you have to deal with Swing classes even though the logic only needs two behaviors: reading the checkbox state and setting the button state.

With Abstract Factory, we define interfaces capturing those exact needs:

```java
interface Button {
    void setEnabled(boolean enabled);
    void render();
}

interface Checkbox {
    boolean isChecked();
    void render();
}

interface GUIFactory {
    Button createButton(String label);
    Checkbox createCheckbox(String label, boolean initiallyChecked);
}
```

The client sees only `GUIFactory`, `Button`, and `Checkbox`. At application runtime, the composition root can pass a `SwingGUIFactory` or another concrete factory for real infrastructure. During unit tests, we pass `FakeGUIFactory`.

```mermaid
flowchart TB
    C["NotificationSettingsScreen (client)"]
    A["GUIFactory + Button + Checkbox (interfaces)"]
    P["Concrete GUI factory + real widgets"]
    T["FakeGUIFactory + FakeButton + FakeCheckbox"]
    C -->|"depends on"| A
    P -. "implements" .-> A
    T -. "implements" .-> A
    R["Run application"] --> P
    U["Unit test"] --> T
```

**Design principle to recognize:** the client **does not know** whether it receives real or fake products; it simply invokes behaviors on product interfaces. This is the implementation substitutability that Abstract Factory enables.

## 3. Distinguishing Fake Factories, Fake Products, and Other Test Doubles

In this lesson, a **fake factory** is a small test implementation of `GUIFactory`; it **creates and returns fake products** rather than real widgets. A fake product is an object implementing `Button` or `Checkbox` that operates completely in memory.

| Component | In the Real Application | In Unit Tests |
|---|---|---|
| AbstractFactory | `GUIFactory` | **Still `GUIFactory`** |
| AbstractProduct A | `Button` | **Still `Button`** |
| AbstractProduct B | `Checkbox` | **Still `Checkbox`** |
| ConcreteFactory | `SwingGUIFactory` or another toolkit's factory | `FakeGUIFactory` |
| ConcreteProduct A | Real button widget/its adapter | `FakeButton` |
| ConcreteProduct B | Real checkbox widget/its adapter | `FakeCheckbox` |
| Client | `NotificationSettingsScreen` | **The exact same client**, algorithm unchanged |

A few closely related testing terms:

- **Stub:** returns canned data, usually without recording interaction history.
- **Fake:** has a simplified yet working implementation, typically using in-memory data; e.g., a fake checkbox holding a `checked` state.
- **Spy:** records invocations and arguments so tests can inspect them.
- **Mock:** an object with pre-configured interaction expectations that are verified, typically supported by a framework.

A fake product can **also record calls** to support assertions, meaning it carries some spy characteristics. The goal is not to debate terminology, but to keep test implementations **small, controlled, and free of real infrastructure**.

A fake factory differs from a standalone fake product: if you only fake `Button` while the client still runs `new SwingCheckbox(...)`, the unit test remains tied to the toolkit. A factory swaps **the entire set of products** the client needs.

## 4. The Client Under Test

Here is the sample business logic: if notifications are checked, the "Lưu" button is enabled; if unchecked, the button is disabled.

```java
import java.util.Objects;

final class NotificationSettingsScreen {
    private final GUIFactory factory;

    NotificationSettingsScreen(GUIFactory factory) {
        this.factory = Objects.requireNonNull(factory, "factory");
    }

    void show(boolean initiallyChecked) {
        Checkbox notifications = factory.createCheckbox(
                "Nhận thông báo", initiallyChecked);
        Button save = factory.createButton("Lưu");

        save.setEnabled(notifications.isChecked());

        notifications.render();
        save.render();
    }
}
```

Here:

- The client receives **`GUIFactory` via its constructor**. This is simple dependency injection without needing a DI framework.
- The client requests two **product types** through the factory without calling constructors of concrete products.
- The logic under test is `save.setEnabled(notifications.isChecked())`.
- The client calls `render()` to tell each product to display itself.
- The client does not know whether the UI is Light, Dark, Swing, JavaFX, or fake.

We want to verify three groups of behaviors: **creating the right products with the right arguments**, **setting button state according to the checkbox**, and **requesting each product to render**. There is no need to inspect pixels or start a real UI to prove these behaviors.

## 5. Building FakeButton and FakeCheckbox

### 5.1. FakeButton: Storing State and Recording Commands

`FakeButton` must properly implement `Button`. It can record the latest `setEnabled` argument and how many times `render` was called:

```java
final class FakeButton implements Button {
    final String label;
    boolean enabled;
    int setEnabledCalls;
    int renderCalls;

    FakeButton(String label) {
        this.label = label;
    }

    @Override
    public void setEnabled(boolean enabled) {
        this.enabled = enabled;
        setEnabledCalls++;
    }

    @Override
    public void render() {
        renderCalls++;
    }
}
```

In the test, after running the client, we can check:

- `label` is `"Lưu"`.
- `setEnabledCalls == 1`.
- `enabled` matches the checkbox state.
- `renderCalls == 1`.

The fake does not need to draw a button. It only needs to fulfill the behaviors the client actually uses.

### 5.2. FakeCheckbox: Providing Controlled Input Data

`FakeCheckbox` stores its `checked` state and counts how many times the client read that state:

```java
final class FakeCheckbox implements Checkbox {
    final String label;
    final boolean checked;
    int isCheckedCalls;
    int renderCalls;

    FakeCheckbox(String label, boolean checked) {
        this.label = label;
        this.checked = checked;
    }

    @Override
    public boolean isChecked() {
        isCheckedCalls++;
        return checked;
    }

    @Override
    public void render() {
        renderCalls++;
    }
}
```

With this fake, the test can choose two cases:

- `checked = true`: the "Lưu" button must be enabled.
- `checked = false`: the "Lưu" button must be disabled.

Because the state is supplied via the constructor, the test does not depend on click events, event-loop timing, or hidden toolkit state. `isCheckedCalls` also tells us whether the client read the checkbox.

## 6. FakeGUIFactory: Replacing the Entire Product Family

The fake factory implements the **exact production interface used by the client**, without inventing a test-only interface:

```java
final class FakeGUIFactory implements GUIFactory {
    int buttonCreates;
    int checkboxCreates;

    FakeButton lastButton;
    FakeCheckbox lastCheckbox;

    @Override
    public Button createButton(String label) {
        buttonCreates++;
        lastButton = new FakeButton(label);
        return lastButton;
    }

    @Override
    public Checkbox createCheckbox(
            String label, boolean initiallyChecked) {
        checkboxCreates++;
        lastCheckbox =
                new FakeCheckbox(label, initiallyChecked);
        return lastCheckbox;
    }
}
```

The fake factory has two responsibilities:

1. **Supplying usable products:** every returned object implements its corresponding product interface.
2. **Providing observation points for tests:** the test holds a `FakeGUIFactory` variable and can inspect `lastButton`, `lastCheckbox`, and creation counts.

The client still receives a variable of type `GUIFactory`; only test code knows the fake's internal structure. Thus, adding counters or history fields inside the fake does not require editing client code.

**Fake scope:** we instantiate a fresh `FakeGUIFactory` per test case, so counters and references do not leak from one test case to another. In this example, each `create...` call returns a new fake product, suitable for simple checks. If the real product API promises reuse or resource management, fakes and tests must reflect **that exact lifecycle contract**.

## 7. Standalone Java 17 Example: Testing Both Client Branches

The following code is a **complete** program. Place it verbatim into `Demo.java`. All tests run in memory and **initialize zero infrastructure widgets**.

```java
import java.util.Objects;

// AbstractProduct A
interface Button {
    void setEnabled(boolean enabled);
    void render();
}

// AbstractProduct B
interface Checkbox {
    boolean isChecked();
    void render();
}

// AbstractFactory
interface GUIFactory {
    Button createButton(String label);
    Checkbox createCheckbox(
            String label, boolean initiallyChecked);
}

// Client under test
final class NotificationSettingsScreen {
    private final GUIFactory factory;

    NotificationSettingsScreen(GUIFactory factory) {
        this.factory = Objects.requireNonNull(factory, "factory");
    }

    void show(boolean initiallyChecked) {
        Checkbox notifications = factory.createCheckbox(
                "Nhận thông báo", initiallyChecked);
        Button save = factory.createButton("Lưu");

        save.setEnabled(notifications.isChecked());
        notifications.render();
        save.render();
    }
}

// FakeProduct A
final class FakeButton implements Button {
    final String label;
    boolean enabled;
    int setEnabledCalls;
    int renderCalls;

    FakeButton(String label) {
        this.label = label;
    }

    @Override
    public void setEnabled(boolean enabled) {
        this.enabled = enabled;
        setEnabledCalls++;
    }

    @Override
    public void render() {
        renderCalls++;
    }
}

// FakeProduct B
final class FakeCheckbox implements Checkbox {
    final String label;
    final boolean checked;
    int isCheckedCalls;
    int renderCalls;

    FakeCheckbox(String label, boolean checked) {
        this.label = label;
        this.checked = checked;
    }

    @Override
    public boolean isChecked() {
        isCheckedCalls++;
        return checked;
    }

    @Override
    public void render() {
        renderCalls++;
    }
}

// FakeFactory: creates a complete set of FakeProducts per the interfaces
final class FakeGUIFactory implements GUIFactory {
    int buttonCreates;
    int checkboxCreates;
    FakeButton lastButton;
    FakeCheckbox lastCheckbox;

    @Override
    public Button createButton(String label) {
        buttonCreates++;
        lastButton = new FakeButton(label);
        return lastButton;
    }

    @Override
    public Checkbox createCheckbox(
            String label, boolean initiallyChecked) {
        checkboxCreates++;
        lastCheckbox = new FakeCheckbox(
                label, initiallyChecked);
        return lastCheckbox;
    }
}

public class Demo {
    static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    static void verifyClient(boolean initiallyChecked) {
        // Arrange: a fresh fake factory for each test case.
        FakeGUIFactory fake = new FakeGUIFactory();
        NotificationSettingsScreen client =
                new NotificationSettingsScreen(fake);

        // Act: run the exact client logic under test.
        client.show(initiallyChecked);

        // Assert: factory was called with the right types and counts.
        check(fake.buttonCreates == 1,
                "Must create exactly one button");
        check(fake.checkboxCreates == 1,
                "Must create exactly one checkbox");
        check(fake.lastButton != null,
                "Fake button was not created");
        check(fake.lastCheckbox != null,
                "Fake checkbox was not created");

        // Assert: data passed into the factory was preserved.
        check("Lưu".equals(fake.lastButton.label),
                "Wrong button label");
        check("Nhận thông báo".equals(fake.lastCheckbox.label),
                "Wrong checkbox label");
        check(fake.lastCheckbox.checked == initiallyChecked,
                "Wrong checkbox initial state");

        // Assert: client applied the business rule properly.
        check(fake.lastButton.enabled == initiallyChecked,
                "Button enabled state differs from checkbox");
        check(fake.lastButton.setEnabledCalls == 1,
                "Button state must be set once");
        check(fake.lastCheckbox.isCheckedCalls == 1,
                "Client must read checkbox state once");

        // Assert: client asked both products to render.
        check(fake.lastButton.renderCalls == 1,
                "Button must be rendered once");
        check(fake.lastCheckbox.renderCalls == 1,
                "Checkbox must be rendered once");
    }

    public static void main(String[] args) {
        verifyClient(true);
        System.out.println("PASS: checked -> button enabled");

        verifyClient(false);
        System.out.println("PASS: unchecked -> button disabled");

        System.out.println("PASS: all client tests");
    }
}
```

Compile and run with the JDK:

```powershell
javac -encoding UTF-8 Demo.java
java Demo
```

Expected output:

```text
PASS: checked -> button enabled
PASS: unchecked -> button disabled
PASS: all client tests
```

If a check fails, `check(...)` throws `AssertionError`, halting the program and reporting the failure location. This is enough to illustrate the **Arrange – Act – Assert** structure without depending on JUnit or Mockito.

### Why Run Both Branches?

If you only test `initiallyChecked = true`, a buggy implementation that always enables the button will still pass. Adding `false` catches the bug where the button is enabled even though the checkbox is unchecked.

Similarly, if the test only checks `buttonCreates == 1`, the client might create the right button without passing the right label or updating its state. Fake products make it possible to observe **behavior after the factory returns products**, not merely factory calls.

## 8. Reading Assertions Properly

A client test using a fake factory typically has three groups of assertions:

| Group | Verification Question | Example |
|---|---|---|
| **Product-creation interaction** | Which product types and how many did the client request? | `buttonCreates == 1` and `checkboxCreates == 1` |
| **Arguments and output via contract** | What data did the client pass and how did it handle results? | Label `"Lưu"`, `initiallyChecked`; button enabled/disabled appropriately |
| **Interaction with fake products** | Did the client perform the right actions on the products? | `setEnabledCalls == 1`, `renderCalls == 1` |

**Do not over-assert implementation details.** If the contract only requires "the client puts the button in the right state", forcing `setEnabled` to be called strictly once can make tests brittle if valid logic changes to two idempotent calls. Counters in the example are helpful for illustration; in real code, prefer assertions tied to **mandatory behavior**.

Also distinguish between:

- `fake.lastButton.enabled == initiallyChecked` checks the **observable outcome on the fake**.
- `fake.lastButton.setEnabledCalls == 1` checks the client's **interaction pattern**.

These two can be asserted at different strictness levels depending on the contract. Some applications must verify exact command counts (e.g., transactions or side effects); others only care about final state.

## 9. Why Is This Testing Approach Independent of Infrastructure?

In the full program:

- There is no `new SwingButton(...)`, `new JFrame(...)`, database connection, or network call.
- `NotificationSettingsScreen` imports no toolkit widget classes; it takes only `GUIFactory` and uses product interfaces.
- `FakeGUIFactory` creates both `FakeButton` and `FakeCheckbox` and keeps state in memory.
- Tests control the input (`true` or `false`) and inspect the client's response.
- There are no real click events, event loops, pixel rendering, or dependencies on the test runner's machine state.

This is a **client unit test**. It proves that **when products obey the stated contract**, the client requests the right products and uses checkbox state to control the button.

It **does not prove** that a `SwingGUIFactory`, `DarkGUIFactory`, or other production factory works properly: those implementations were never executed. In particular, fakes do not verify colors, layouts, real resources, UI-thread timing, or widget accessibility.

### Comparing Test Scopes

| Goal | Testing with Fake Factory/Products | Testing with Real Concrete Factory |
|---|---|---|
| Client logic calls the right factory methods | **Well-suited** | Can be checked, though usually more costly |
| Client logic sets the right button state | **Well-suited** | Can also be verified |
| Client needs no toolkit initialization in unit tests | **Well-suited** | Not the goal |
| Real factory creates the complete Dark/Light family | **Insufficient** | **Requires contract/integration tests** |
| Real widgets render, handle events, or close resources | **Insufficient** | Requires appropriate integration/UI tests |
| Compatibility between two real products of the same family | **Insufficient** | Requires dedicated tests on concrete families |

Thus, fakes **isolate client responsibilities**. Other test suites take care of **factory implementations** and **real infrastructure**.

## 10. Combining Fake Unit Tests with Product-Family Contract Tests

Abstract Factory also carries the promise that **each concrete factory supplies product types from a compatible family**. Fake unit tests do not prove that on their own.

Suppose you have `DarkGUIFactory` implementing `GUIFactory`, creating two toolkit widget adapters. You need a **contract test suite** running on the real factory to verify:

1. `createButton("Lưu")` returns a valid `Button`.
2. `createCheckbox("Nhận thông báo", false)` returns a valid `Checkbox` with the right initial state.
3. Both products belong to the Dark family per the system's theme conventions.
4. `setEnabled(false)` and `isChecked()` carry compatible semantics with the contract.
5. If products own closeable resources, lifecycles and ownership are handled properly.

Diagram of complementary test layers:

```mermaid
flowchart LR
    UT["Client unit tests"] --> FF["FakeGUIFactory"]
    FF --> FP["FakeButton / FakeCheckbox"]
    CT["Factory contract tests"] --> CF["DarkGUIFactory / LightGUIFactory"]
    CF --> CP["Real concrete products"]
    IT["Integration / UI tests"] --> INF["Real toolkit and infrastructure"]
```

In unit tests, fake factories allow verifying client logic **without starting infrastructure**. In contract/integration tests, real implementations catch bugs masked by fakes: for example, a Dark factory returning a Light-styled Checkbox, `render()` corrupting state, or widgets only permitting operations on the UI thread.

Avoid turning fakes into complex clones of real widgets. The more production logic you copy into a fake, the higher the risk that tests merely confirm the **same bug in both places**.

## 11. Common Design and Testing Mistakes

### 11.1. Fake Factory Returning Objects Without the Right Product Interface

```java
// Poor: client loses product type information.
interface WeakGUIFactory {
    Object createButton(String label);
}
```

If tests have to cast `(FakeButton) factory.createButton(...)` inside the client, the abstraction was designed poorly. The factory interface must return `Button`; test code can hold a `FakeGUIFactory` reference to inspect fake internals, while the client remains unaware of fake classes.

### 11.2. Fake Providing Only One Product Type

If the client needs both `Button` and `Checkbox` yet the fake factory returns `Button` and `null` for the checkbox, tests will fail due to a missing fake dependency rather than testing client logic. The fake factory must satisfy the **entire contract** used by the client.

### 11.3. Test Asserts Against Its Own Fake Without Running the Client

```java
FakeGUIFactory fake = new FakeGUIFactory();
Button button = fake.createButton("Lưu");

// This check proves nothing about what the client did.
if (button == null) {
    throw new AssertionError("Button is missing");
}
```

Rather than calling the factory directly to inspect it, the test must instantiate **`NotificationSettingsScreen(fake)` and run `show(...)`**, then inspect what the client requested and handled.

### 11.4. Client Still Instantiates Concrete Products Directly

```java
// Poor: accepts a factory yet still instantiates real products directly.
void show() {
    Button save = new DarkButton("Lưu");
    // ...
}
```

A fake factory cannot intercept hardcoded constructor calls inside the client. Move all related product creation into the factory and **inject the factory into the client**.

### 11.5. Reusing One Shared Fake Across All Tests

A singleton fake with mutable counters and state can let an earlier test alter the outcome of a later test. Supply a **fresh fake per test case**, or reset it explicitly before each run. The example in section 7 instantiates `new FakeGUIFactory()` inside every `verifyClient(...)` call.

### 11.6. Believing Fake Unit Tests Verify Real UI

FakeButton merely increments `renderCalls`; it draws nothing. Unit tests can PASS even when the real adapter fails to render. Place real verification in dedicated integration/UI tests and keep clear boundaries on what each test type guarantees.

### 11.7. Fakes Containing Too Much Logic

If FakeCheckbox has to simulate an entire event loop, theme, keyboard focus, and thread scheduling, tests become hard to read and maintain. Re-examine the **contract required by the client**, separate responsibilities in product interfaces, and include in fakes only the behavior needed to verify client logic.

## 12. Scaling Testing Techniques as Clients Grow More Complex

### Testing Conditional and Error Branches

When the client gains additional rules—such as disallowing Save until terms are accepted—drive those states through fake products or factory parameters, then build a **test case table**. Each case needs inputs, expected behavior, and specific assertions.

| Checkbox State | Expected Button State | Test Result |
|---|---|---|
| `true` | Enabled | Button is enabled |
| `false` | Disabled | Button is disabled |

When real factories can throw exceptions (e.g., unable to construct a product due to configuration), a separate fake can deliberately throw that exception to test that the client handles the contract properly. Do not assume every factory is allowed to return `null`; test that only if the API explicitly defines it.

### Using JUnit 5 When Already in the Project

This lesson uses `main` to avoid external libraries. If your project already includes JUnit 5, you can turn `verifyClient(true)` and `verifyClient(false)` into `@Test` cases or a `@ParameterizedTest`. The **Arrange – Act – Assert** structure and fake-factory injection remain identical.

Condensed example (this snippet **requires JUnit 5 and the classes from section 7**; it does not run standalone):

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

class NotificationSettingsScreenTest {
    @ParameterizedTest
    @ValueSource(booleans = {true, false})
    void saveButtonFollowsNotificationCheckbox(boolean checked) {
        FakeGUIFactory fake = new FakeGUIFactory();

        new NotificationSettingsScreen(fake).show(checked);

        assertEquals(checked, fake.lastButton.enabled);
        assertEquals(1, fake.buttonCreates);
        assertEquals(1, fake.checkboxCreates);
    }
}
```

In a real project, place fakes in a test package so they never become a production dependency. Placing all classes in one file in section 7 is solely to **illustrate a self-contained runnable flow**.

### Checking Call Order Only When Truly Required

If call order is meaningful to business logic, the fake can record events in a `List<String>`, such as `"create-checkbox"`, `"read-checkbox"`, `"set-button-enabled"`. After running the client, the test compares the expected event sequence. Add order checks only when **ordering is part of the contract**; otherwise, outcome-based assertions are far less brittle.

### Using Fakes for Other Product Families

The same principles apply when the product family is not a GUI:

- A `ReportFactory` providing `ReportWriter` and `ChartRenderer`: fakes write report data in memory without touching disk or calling services.
- A `DatabaseDialectFactory` providing `QueryBuilder` and `TypeMapper`: fakes return deterministic results to test query assembly without connecting to a database.
- A `CloudFactory` providing `StorageClient` and `QueueClient`: fake products keep an in-memory operation list without making network requests.

These examples make sense only if the products genuinely form a **collaborating family** sharing a factory contract. Do not adopt Abstract Factory solely to fake individual unrelated dependencies.

## 13. Practice Exercises

**Exercise 1 — Catching a bug with the `false` branch.** In `NotificationSettingsScreen.show`, intentionally change:

```java
save.setEnabled(notifications.isChecked());
```

to:

```java
save.setEnabled(true);
```

Re-run the tests. Predict which case fails and why. Then revert the change.

**Exercise 2 — Catching wrong arguments.** Try changing the client to `factory.createButton("Xác nhận")` instead of `"Lưu"`. Which check in the fake catches this bug? Do you need a real GUI?

**Exercise 3 — Adding Checkbox behavior.** Add `void setChecked(boolean checked)` to the `Checkbox` product interface, implement it in `FakeCheckbox`, and add client logic toggling state based on an input event. Which state transitions need testing, and why should fakes keep per-instance state?

**Exercise 4 — Writing tests for another fake factory.** Suppose a screen cares only about two product interfaces, `Label` and `Dialog`, with a `DialogFactory` supplying both. Design a fake factory returning two fake products that lets the client call `show` and records calls without any GUI toolkit. Identify at least one logic branch to test.

<details>
<summary>Answer hints</summary>

- **Exercise 1:** `verifyClient(true)` can still PASS because the button happens to be enabled as expected; `verifyClient(false)` must FAIL at the assertion checking button enabled state.
- **Exercise 2:** The `"Lưu".equals(fake.lastButton.label)` assertion catches the wrong label. No real GUI is needed.
- **Exercise 3:** You need to verify Checkbox before/after states and the corresponding button-update command. Fresh fakes per test prevent state leakage.
- **Exercise 4:** FakeFactory implements `DialogFactory`, returns objects implementing `Label`/`Dialog`, and records client calls; the test executes the client itself before inspecting state.

</details>

## 14. Pre-Completion Checklist

- [ ] The client receives **AbstractFactory** via constructor or parameter; it never instantiates concrete products directly.
- [ ] The factory interface returns the right **product interface** for each type.
- [ ] The fake factory implements all factory methods used by the client.
- [ ] Fake products implement observable behavior and necessary input data.
- [ ] Each test case gets an independent fake, controls inputs, and records outcomes.
- [ ] Tests **run the real client** through the fake before executing assertions.
- [ ] At least two cases cover critical conditional branches.
- [ ] Assertions tie to the contract and behavior under verification, avoiding meaningless detail coupling.
- [ ] Unit test results with fakes are not used to conclude that concrete factories or production infrastructure work properly.
- [ ] Separate plans exist to test real product-family contracts and required integrations.

**Key takeaway:** a **fake factory** swaps out the creation of **an entire family of fake products**, while **fake products** supply controlled data and observe client actions. Thanks to Abstract Factory and product interfaces, tests verify client logic **independently of GUI, network, or external infrastructure**. To ensure the real system works end-to-end, complement these with contract and integration tests for production concrete factories and products.
