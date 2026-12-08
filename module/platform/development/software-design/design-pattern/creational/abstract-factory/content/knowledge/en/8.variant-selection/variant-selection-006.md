# Controlled Factory Switching and Recreating Products Dependent on the Old Family

## 1. Why Is Switching a Factory Not Just Replacing a Reference?

**Abstract Factory** lets a client request multiple compatible product types through a shared factory. For example, `LightUiFactory` creates `LightButton` and `LightCheckbox`, while `DarkUiFactory` creates `DarkButton` and `DarkCheckbox`. When an application supports switching between Light ↔ Dark themes at runtime, an important question arises: **What happens to products already created from the old factory?**

Consider the code:

~~~java
UiFactory factory = new LightUiFactory();
Button button = factory.createButton();
Checkbox checkbox = factory.createCheckbox();

// After a theme selection action:
factory = new DarkUiFactory();
~~~

Reassigning the `factory` variable **does not turn the existing `button` and `checkbox` objects into Dark**. They remain the Light objects allocated earlier. If the client merely creates a new `DarkDialog` from the new factory, a screen can accidentally mix multiple product families.

This lesson belongs to the **Variant Selection** chapter of the Abstract Factory module, focusing on **controlled factory switching and recreating products dependent on the old family**. It helps you:

1. Identify which products must be recreated when switching variants.
2. Separate business state to be preserved from family-dependent presentation state.
3. Build a complete new set of products **before** putting it into use.
4. Handle failures during initialization so the old screen remains operational.
5. Release old products according to proper ownership and resource ordering.
6. Test switching across success, failure, and repeated-action paths.

The example uses **Java 17+**, two UI families (Light/Dark), and illustrative tests using JUnit Jupiter 5. The command-line app uses `render()` returning strings to demonstrate changes; a real UI framework will have a widget/tree replacement step and typically must commit on the UI thread.

## 2. Three Categories of State to Distinguish

When switching factories, not all state should be discarded. Distinguish:

| State Category | Example | Handling When Switching Families |
| --- | --- | --- |
| **Business state** | User enabled notifications (`notificationsEnabled = true`), form data, language choice | Keep in model/controller, reapply to the new product set |
| **Presentation state** | Theme tokens, CSS classes, renderers, Light/Dark styling, concretely created widgets | Recreate or update via the official mechanism of the new family |
| **Lifecycle-bound resources** | Listeners, subscriptions, file handles, bitmaps, native widgets, sessions, leases | Identify the owner and close/dispose per contract after safe transition |

A common mistake is storing business state **only inside the old widget**. When the widget is replaced, user data disappears. In the example, `SettingsHost` holds `notificationsEnabled` independently of `Checkbox`. The new Checkbox is initialized with that value.

**Key invariant:** Whenever the client exposes an active screen, Button and Checkbox must belong to the same family as the currently active choice, and the screen's business state must be preserved.

Formally:

\[
\forall p \in \operatorname{Products}(\operatorname{activeView}),
\quad p.\operatorname{theme}() = \operatorname{selectedTheme}
\]

This invariant does not require every product globally across the application to share one theme; it applies to **a scope that must stay consistent**, such as a screen or UI session.

## 3. Who Selects the Factory and Who Is Responsible for Replacing Products?

In a controlled design, there are four roles:

- **Composition root / factory selector:** Receives the Light/Dark choice and selects or creates the appropriate concrete factory. This layer is allowed to know `LightUiFactory` and `DarkUiFactory`.
- **SettingsHost (owner/controller):** Holds business state, manages the current screen session, and coordinates replacing the entire product set.
- **SettingsView:** Owns the product handles returned by the factory; responsible for releasing them when no longer in use.
- **Concrete factory and concrete products:** The factory creates its family's product set; products implement interfaces and have their own lifecycles.

~~~mermaid
flowchart TB
    Picker["Theme choice / composition root"] -->|"selects UiFactory"| Host["SettingsHost"]
    Host -->|"prepares from new factory"| Next["New SettingsView"]
    Host -->|"currently owns"| Old["Old SettingsView"]
    Next -->|"owns"| NewButton["New Button"]
    Next -->|"owns"| NewCheck["New Checkbox"]
    Old -->|"owns"| OldButton["Old Button"]
    Old -->|"owns"| OldCheck["Old Checkbox"]
    Host -->|"snapshots/restores business state"| Model["notificationsEnabled"]
~~~

**A factory does not necessarily own products after returning them.** In the example, the factory transfers ownership of product handles to `SettingsView`. If an implementation uses a shared pool, a widget may own its lease without closing the entire pool. Actual lifecycles must be stated clearly in the contract.

## 4. Two-Phase Family-Switching Workflow

Do not replace one product as soon as it is obtained and display it immediately. Instead, use a **prepare → validate → commit → cleanup** workflow.

| Step | Action | Invariant to Preserve |
| --- | --- | --- |
| **0. Receive request** | User selects target family, e.g., Dark | Old screen remains in Light family |
| **1. Snapshot state** | Capture business values to keep, e.g., notifications = true | No user data is lost |
| **2. Prepare** | Use target factory to create Button, Checkbox and apply state | Old set remains usable |
| **3. Validate** | Check non-null, right family, completeness of products and required contracts | Do not publish an incomplete or mixed-family set |
| **4. Commit** | Move **the entire** new set into the active slot in one coordinated step | Client never observes a half-Light, half-Dark screen |
| **5. Cleanup** | Detach listeners and close old products per ownership rules | Do not retain unused old resources |

If **prepare or validate fails**, close any newly created products and **keep the old active view**. This is *pre-commit rollback*.

If **cleanup of the old set fails after commit**, the new set has already become active. Do not silently call this a rollback: report the cleanup error separately and handle old resources according to system policy. The Java example below returns a `SwitchOutcome` result to distinguish a successful switch from a cleanup failure.

~~~mermaid
sequenceDiagram
    autonumber
    actor User as User
    participant Host as SettingsHost
    participant NewFactory as DarkUiFactory
    participant NewView as New View
    participant OldView as Old Light View

    User->>Host: select DARK
    Host->>Host: snapshot notificationsEnabled
    Host->>NewFactory: createButton()
    NewFactory-->>Host: DarkButton
    Host->>NewFactory: createCheckbox()
    NewFactory-->>Host: DarkCheckbox
    Host->>NewView: apply model and verify same family
    alt Prepare succeeds
        Host->>Host: activeView = NewView, theme = DARK
        Host->>OldView: close()
        Host-->>User: SwitchOutcome(changed=true, cleanupError?)
    else Prepare fails
        Host->>NewView: clean up created products
        Host-->>User: report error; activeView remains Light
    end
~~~

The diagram models the flow of responsibilities; with asynchronous preparation, the commit step must be synchronized with the UI operation thread and current state.

## 5. Java Example: Model Holds State, View Holds Products

The entire program below can be placed in `ControlledSwitchDemo.java`. Products are simulated objects with `close()` to illustrate lifecycle management. Their `close()` method is defined not to throw checked exceptions, even though `AutoCloseable` generally permits throwing exceptions.

### 5.1. Abstract Factory and Abstract Products

~~~java
import java.util.Objects;

public final class ControlledSwitchDemo {

    enum Theme {
        LIGHT, DARK
    }

    interface UiProduct extends AutoCloseable {
        Theme theme();
        String render();

        @Override
        void close(); // example-specific contract: no checked exceptions
    }

    interface Button extends UiProduct {}

    interface Checkbox extends UiProduct {
        boolean isChecked();
        void setChecked(boolean value);
    }

    interface UiFactory {
        Button createButton();
        Checkbox createCheckbox();
    }

    // Concrete products and factories continue in Section 5.2.
}
~~~

**To run standalone**, assemble the code snippets from Sections 5.1–5.4 sequentially inside the `ControlledSwitchDemo` class (keep `import` at the top of the file, and place each nested class inside the outer class body). Section 5.5 provides `main()`; do not create multiple `ControlledSwitchDemo` classes.

### 5.2. Concrete Products Belonging to Two Families

~~~java
static abstract class BaseProduct implements UiProduct {
    private final Theme theme;
    private boolean closed;

    BaseProduct(Theme theme) {
        this.theme = Objects.requireNonNull(theme);
    }

    @Override
    public final Theme theme() {
        return theme;
    }

    final void requireOpen() {
        if (closed) {
            throw new IllegalStateException("Product already closed");
        }
    }

    @Override
    public void close() {
        closed = true;
    }
}

static abstract class BaseButton extends BaseProduct
        implements Button {

    BaseButton(Theme theme) {
        super(theme);
    }

    @Override
    public final String render() {
        requireOpen();
        return theme() == Theme.LIGHT ? "LightButton" : "DarkButton";
    }
}

static abstract class BaseCheckbox extends BaseProduct
        implements Checkbox {

    private boolean checked;

    BaseCheckbox(Theme theme) {
        super(theme);
    }

    @Override
    public final boolean isChecked() {
        requireOpen();
        return checked;
    }

    @Override
    public final void setChecked(boolean value) {
        requireOpen();
        checked = value;
    }

    @Override
    public final String render() {
        requireOpen();
        String prefix = theme() == Theme.LIGHT
            ? "LightCheckbox" : "DarkCheckbox";
        return prefix + "(" + checked + ")";
    }
}

static final class LightButton extends BaseButton {
    LightButton() { super(Theme.LIGHT); }
}

static final class LightCheckbox extends BaseCheckbox {
    LightCheckbox() { super(Theme.LIGHT); }
}

static final class DarkButton extends BaseButton {
    DarkButton() { super(Theme.DARK); }
}

static final class DarkCheckbox extends BaseCheckbox {
    DarkCheckbox() { super(Theme.DARK); }
}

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
~~~

`BaseProduct` only reduces boilerplate in the illustration. Abstract Factory **does not require** concrete products to share a base class; each family can use different renderers, libraries, and techniques as long as it implements the interfaces properly.

### 5.3. SettingsView Prepares the Full Product Set and Cleans Up on Failure

A `SettingsView` owns **two product handles**, holds them by interface types, and exposes a `prepare` constructor/factory method. During preparation, the object is not yet published to the client.

~~~java
static final class SettingsView implements AutoCloseable {
    private final Button button;
    private final Checkbox checkbox;

    private SettingsView(Button button, Checkbox checkbox) {
        this.button = button;
        this.checkbox = checkbox;
    }

    static SettingsView prepare(
            UiFactory factory,
            Theme expected,
            boolean notificationsEnabled) {

        Objects.requireNonNull(factory, "factory");
        Objects.requireNonNull(expected, "expected");

        Button button = null;
        Checkbox checkbox = null;

        try {
            button = Objects.requireNonNull(
                factory.createButton(),
                "createButton returned null"
            );
            checkbox = Objects.requireNonNull(
                factory.createCheckbox(),
                "createCheckbox returned null"
            );

            // Oracle comes from the host's selection, not from the factory.
            if (button.theme() != expected || checkbox.theme() != expected) {
                throw new IllegalStateException(
                    "Factory produced a mixed or unexpected family"
                );
            }

            checkbox.setChecked(notificationsEnabled);
            return new SettingsView(button, checkbox);
        } catch (RuntimeException | Error cause) {
            // Only handles created successfully need cleanup.
            closeOnFailure(checkbox, cause);
            closeOnFailure(button, cause);
            throw cause;
        }
    }

    private static void closeOnFailure(
            UiProduct product, Throwable cause) {
        if (product == null) {
            return;
        }
        try {
            product.close();
        } catch (RuntimeException | Error closeError) {
            if (cause != closeError) {
                cause.addSuppressed(closeError);
            }
        }
    }

    void setNotificationsEnabled(boolean value) {
        checkbox.setChecked(value);
    }

    String render() {
        return button.render() + " | " + checkbox.render();
    }

    @Override
    public void close() {
        // Close in reverse creation order; still attempt to close button if
        // checkbox.close() fails.
        RuntimeException first = null;

        try {
            checkbox.close();
        } catch (RuntimeException ex) {
            first = ex;
        }

        try {
            button.close();
        } catch (RuntimeException ex) {
            if (first == null) {
                first = ex;
            } else if (first != ex) {
                first.addSuppressed(ex);
            }
        }

        if (first != null) {
            throw first;
        }
    }
}
~~~

Three points to note:

- `SettingsView.prepare()` verifies **the exact target family** before returning the view. The `expected` value comes from the host's known choice, not from a self-reported `factory.theme()` method.
- When `createButton()` succeeds but `createCheckbox()` throws, `button` is still closed. When the factory returns a wrong-family product, **both created handles** are closed.
- `SettingsView.close()` attempts to close both handles even if one close throws `RuntimeException`. The example handles normal errors; for serious `Error`s, production requires separate failure/shutdown conventions.

Here, the view has **permission to close** products because the `UiFactory` contract transfers newly created product handles to the view. If a factory returns shared singletons, ownership must be designed differently; do not apply the example's closing mechanism mechanically.

### 5.4. SettingsHost: Prepare First, Commit Atomically, Then Clean Up the Old Set

`SettingsHost` is the controller responsible for holding business state and managing the active view. Its `synchronized` methods simulate a simple synchronization boundary, avoiding concurrent switch operations in the command-line demo.

~~~java
record SwitchOutcome(
    boolean changed,
    RuntimeException cleanupError
) {
    boolean cleanupSucceeded() {
        return cleanupError == null;
    }
}

static final class SettingsHost implements AutoCloseable {
    private Theme selectedTheme;
    private boolean notificationsEnabled;
    private SettingsView activeView;

    SettingsHost(UiFactory initialFactory, Theme initialTheme) {
        selectedTheme = Objects.requireNonNull(
            initialTheme, "initialTheme"
        );
        activeView = SettingsView.prepare(
            initialFactory, initialTheme, false
        );
    }

    synchronized Theme selectedTheme() {
        ensureOpen();
        return selectedTheme;
    }

    synchronized void setNotificationsEnabled(boolean enabled) {
        ensureOpen();
        // Only update the model once the view operation succeeds.
        activeView.setNotificationsEnabled(enabled);
        notificationsEnabled = enabled;
    }

    synchronized boolean notificationsEnabled() {
        ensureOpen();
        return notificationsEnabled;
    }

    synchronized String render() {
        ensureOpen();
        return activeView.render();
    }

    synchronized SwitchOutcome changeTo(
            Theme target, UiFactory targetFactory) {

        ensureOpen();
        Objects.requireNonNull(target, "target");
        Objects.requireNonNull(targetFactory, "targetFactory");

        // Example policy: re-selecting the current family is a no-op.
        if (target == selectedTheme) {
            return new SwitchOutcome(false, null);
        }

        // PREPARE: if this throws, activeView/theme remain untouched.
        SettingsView replacement = SettingsView.prepare(
            targetFactory, target, notificationsEnabled
        );

        // COMMIT: publish the entire new set within the same critical section.
        SettingsView previous = activeView;
        activeView = replacement;
        selectedTheme = target;

        // CLEANUP: errors here are post-commit errors; report separately.
        RuntimeException cleanupError = null;
        try {
            previous.close();
        } catch (RuntimeException ex) {
            cleanupError = ex;
        }

        return new SwitchOutcome(true, cleanupError);
    }

    private void ensureOpen() {
        if (activeView == null) {
            throw new IllegalStateException("SettingsHost is closed");
        }
    }

    @Override
    public synchronized void close() {
        if (activeView != null) {
            SettingsView last = activeView;
            activeView = null;
            last.close();
        }
    }
}
~~~

**Responsibilities are clearly divided:**

- `SettingsHost` owns the active `SettingsView`.
- `SettingsView` owns the Button and Checkbox created for it.
- The factory is a dependency passed in for construction; this example **does not own or close the factory**.
- The `notificationsEnabled` model lives on `SettingsHost`, so it is not lost when a new view is created.
- `changeTo()` does not publish the new view if creation or family validation fails.

The **no-op when re-selecting the same family** policy avoids unnecessary resource creation. If an application needs to *reload* the current theme after configuration changes, define an explicit `refresh()` operation or a flag allowing rebuild; do not quietly alter the semantics of no-op.

For multi-threaded UIs and asynchronous rendering, `synchronized` does not automatically synchronize with the UI framework's event loop. You must coordinate callbacks/in-flight operations and commit on the thread mandated by the framework; Section 10 analyzes this further.

### 5.5. Composition Root: Where the Concrete Factory Is Selected

The final snippet belongs inside the same `ControlledSwitchDemo`:

~~~java
public static void main(String[] args) {
    // Only the composition root knows which concrete factory is chosen.
    try (SettingsHost host = new SettingsHost(
            new LightUiFactory(), Theme.LIGHT)) {

        host.setNotificationsEnabled(true);
        System.out.println(host.render());

        SwitchOutcome outcome = host.changeTo(
            Theme.DARK, new DarkUiFactory()
        );

        if (!outcome.cleanupSucceeded()) {
            // A real application should use an appropriate logger/monitoring.
            System.err.println(
                "Old-view cleanup failed: "
                    + outcome.cleanupError().getMessage()
            );
        }

        System.out.println(host.render());
        System.out.println(
            "Current theme: " + host.selectedTheme()
        );
        System.out.println(
            "Notifications: " + host.notificationsEnabled()
        );
    }
}
~~~

Compile and run:

~~~bash
javac ControlledSwitchDemo.java
java ControlledSwitchDemo
~~~

Expected output:

~~~text
LightButton | LightCheckbox(true)
DarkButton | DarkCheckbox(true)
Current theme: DARK
Notifications: true
~~~

`notificationsEnabled` remains `true` after switching to Dark. This is proof in the example that **business state on the host is reapplied to the new products**.

Note that snippets 5.1–5.5 are **parts of a single Java file**. Do not place `static` nested classes at top level. When using packages in a real project, keep the test file in the same package to access package-private nested types.

## 6. Why Is Simply Reassigning the Factory Variable Wrong?

A client might hold both the factory and products long-term:

~~~java
final class BrokenSettingsScreen {
    private UiFactory factory;
    private final Button button;
    private final Checkbox checkbox;

    BrokenSettingsScreen(UiFactory factory) {
        this.factory = factory;
        this.button = factory.createButton();
        this.checkbox = factory.createCheckbox();
    }

    void selectDark() {
        factory = new DarkUiFactory();
        // button and checkbox are still products from the old factory.
    }
}
~~~

After `selectDark()`, `factory` points to Dark while the product fields still point to Light. Abstract Factory provides no automatic mechanism to update those references.

This snippet is a **faulty sketch** based on the example interfaces to illustrate the failure. If old products also hold resources, merely swapping the factory can cause leaks.

Proper replacement must follow an explicit policy:

1. **Recreate all family-dependent products** within a consistent scope.
2. **Transfer preserved business state** into the new products.
3. **Swap all observable references** in a coordinated manner.
4. **Clean up old products** once confirmed no consumers remain.

Some UI frameworks allow theme switching via **style tokens on the same widget** rather than creating new widgets. If products have a contract for direct theme updates that guarantees consistency, that can be an alternative path. However, **once an Abstract Factory architecture creates family-dependent concrete products that do not support mutating their own family**, replacing the factory alone is not enough: you must recreate the products or design a deliberate update mechanism.

## 7. State Matrix Before, During, and After Switching

| Moment | `selectedTheme` | Active View | Checkbox Value | Condition |
| --- | --- | --- | --- | --- |
| Initialize Light | LIGHT | LightButton + LightCheckbox | false | Ready for interaction |
| User enables notifications | LIGHT | LightButton + LightCheckbox | true | Host model is also true |
| Start preparing Dark | LIGHT | **Still Light** | true | Dark products not yet published |
| Dark preparation succeeds | LIGHT | Still Light before commit | true | Dark products have been validated |
| Commit | DARK | DarkButton + DarkCheckbox | true | View + theme swapped together inside sync block |
| Cleanup | DARK | Dark keeps operating | true | Old Light products closed |

If an error occurs during Dark preparation, the table stops at **Light active**. There is never an active state containing DarkButton alongside LightCheckbox.

When new products require expensive resources (images, network, sessions), preparation may need an off-screen buffer or temporary view not yet attached to the UI. Attach the new view to the display tree only after commit conditions are met.

## 8. Distinguishing Pre-Commit Rollback from Post-Commit Cleanup Failure

### 8.1. Failure When Building the New View

Failures can occur at multiple points:

- `createButton()` throws an exception before returning a product.
- `createButton()` succeeds, then `createCheckbox()` throws an exception.
- The factory returns `null`.
- The factory returns a Checkbox from a different family than the target theme.
- The new product cannot accept business state (`setChecked` fails).
- Resources inside a concrete product fail to initialize (files, sockets, native views).

In every **pre-commit** case, `SettingsView.prepare()` tracks the handles already obtained, closes them, and rethrows the error. `SettingsHost.changeTo()` has not modified `activeView` or `selectedTheme`, so the user continues seeing the old screen.

**Cleanup responsibility is clearly delineated:** If a concrete factory opens auxiliary resources and throws *before returning a product*, the factory itself must clean up undelivered resources. `SettingsView` can only close handles successfully returned by the factory.

### 8.2. Failure When Closing Old Products

After commit, the user has switched to Dark. If `LightCheckbox.close()` fails:

- `SettingsView.close()` still attempts to close `LightButton`.
- `SettingsHost.changeTo()` returns `SwitchOutcome(changed=true, cleanupError=...)`.
- The client must **check `cleanupSucceeded()`** and log/alert or escalate the error to a resource-handling mechanism.
- Do not automatically reset the theme back to Light: the Light set may already be partially closed and non-functional.

In production code, the consequence of a cleanup failure must be decided by resource type: log and continue, retry safely, or raise high-severity alerts if there is a leak risk. Retrying close is valid only if the resource contract allows it.

### 8.3. Do Not Switch Families While Old Operations Still Depend on Resources

If an old Button is emitting events, an animation has not finished, or an async request still uses an old renderer, closing immediately can be wrong. There are three architectural choices:

- **Wait for or cleanly cancel** old work before running cleanup.
- **Detach listeners and disable the old view**, ensuring callbacks never touch closed resources.
- **Keep a lease/refcount** until the last consumer finishes if concurrent execution across the transition is needed.

The choice depends on the UI framework and product contracts. In the synchronous demo, no callbacks or running tasks exist, so calling `previous.close()` immediately after commit is valid.

## 9. Testing Family Switching with a Recording Factory

A good test suite must verify **the new family is used**, **the model is preserved**, **old handles are closed**, and **preparation failure does not break the old screen**. Checking only that a Dark string appears is insufficient.

The following tests use JUnit Jupiter 5 and the `ControlledSwitchDemo` class from Section 5. Place them in `ControlledSwitchDemoTest.java` in the same package.

### 9.1. Fake Factory Tracking Creation and Closing

~~~java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;

class ControlledSwitchDemoTest {

    static final class RecordingButton
            implements ControlledSwitchDemo.Button {

        final ControlledSwitchDemo.Theme theme;
        final boolean failClose;
        int closeCalls;

        RecordingButton(
                ControlledSwitchDemo.Theme theme, boolean failClose) {
            this.theme = theme;
            this.failClose = failClose;
        }

        @Override
        public ControlledSwitchDemo.Theme theme() {
            return theme;
        }

        @Override
        public String render() {
            return "RecordingButton";
        }

        @Override
        public void close() {
            closeCalls++;
            if (failClose) {
                throw new IllegalStateException("forced close failure");
            }
        }
    }

    static final class RecordingCheckbox
            implements ControlledSwitchDemo.Checkbox {

        final ControlledSwitchDemo.Theme theme;
        boolean checked;
        int closeCalls;

        RecordingCheckbox(ControlledSwitchDemo.Theme theme) {
            this.theme = theme;
        }

        @Override
        public ControlledSwitchDemo.Theme theme() {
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

        @Override
        public String render() {
            return "RecordingCheckbox(" + checked + ")";
        }

        @Override
        public void close() {
            closeCalls++;
        }
    }

    static final class RecordingFactory
            implements ControlledSwitchDemo.UiFactory {

        final ControlledSwitchDemo.Theme buttonTheme;
        final ControlledSwitchDemo.Theme checkboxTheme;
        final boolean failCheckboxCreation;
        final boolean failButtonClose;

        RecordingButton button;
        RecordingCheckbox checkbox;

        RecordingFactory(
                ControlledSwitchDemo.Theme buttonTheme,
                ControlledSwitchDemo.Theme checkboxTheme,
                boolean failCheckboxCreation,
                boolean failButtonClose) {
            this.buttonTheme = buttonTheme;
            this.checkboxTheme = checkboxTheme;
            this.failCheckboxCreation = failCheckboxCreation;
            this.failButtonClose = failButtonClose;
        }

        @Override
        public ControlledSwitchDemo.Button createButton() {
            button = new RecordingButton(buttonTheme, failButtonClose);
            return button;
        }

        @Override
        public ControlledSwitchDemo.Checkbox createCheckbox() {
            if (failCheckboxCreation) {
                throw new IllegalStateException("cannot create checkbox");
            }
            checkbox = new RecordingCheckbox(checkboxTheme);
            return checkbox;
        }
    }

    // Place the tests from Section 9.2 inside this class.
}
~~~

### 9.2. Test Suite for Critical Transition Paths

~~~java
@Test
void switching_preserves_state_and_closes_old_products() {
    var light = new RecordingFactory(
        ControlledSwitchDemo.Theme.LIGHT,
        ControlledSwitchDemo.Theme.LIGHT,
        false, false
    );
    var dark = new RecordingFactory(
        ControlledSwitchDemo.Theme.DARK,
        ControlledSwitchDemo.Theme.DARK,
        false, false
    );

    try (var host = new ControlledSwitchDemo.SettingsHost(
            light, ControlledSwitchDemo.Theme.LIGHT)) {

        host.setNotificationsEnabled(true);

        var result = host.changeTo(
            ControlledSwitchDemo.Theme.DARK, dark
        );

        assertTrue(result.changed());
        assertTrue(result.cleanupSucceeded());
        assertEquals(ControlledSwitchDemo.Theme.DARK,
            host.selectedTheme());
        assertTrue(host.notificationsEnabled());
        assertTrue(dark.checkbox.isChecked());

        assertEquals(1, light.button.closeCalls);
        assertEquals(1, light.checkbox.closeCalls);
        assertEquals(0, dark.button.closeCalls);
        assertEquals(0, dark.checkbox.closeCalls);
    }

    // When host closes, Dark products are also closed exactly once.
    assertEquals(1, dark.button.closeCalls);
    assertEquals(1, dark.checkbox.closeCalls);
}

@Test
void failing_to_create_new_product_keeps_old_view() {
    var light = new RecordingFactory(
        ControlledSwitchDemo.Theme.LIGHT,
        ControlledSwitchDemo.Theme.LIGHT,
        false, false
    );
    var broken = new RecordingFactory(
        ControlledSwitchDemo.Theme.DARK,
        ControlledSwitchDemo.Theme.DARK,
        true, false
    );

    try (var host = new ControlledSwitchDemo.SettingsHost(
            light, ControlledSwitchDemo.Theme.LIGHT)) {

        host.setNotificationsEnabled(true);
        String oldRender = host.render();

        assertThrows(IllegalStateException.class, () ->
            host.changeTo(ControlledSwitchDemo.Theme.DARK, broken));

        assertEquals(oldRender, host.render());
        assertEquals(ControlledSwitchDemo.Theme.LIGHT,
            host.selectedTheme());
        assertTrue(host.notificationsEnabled());

        assertEquals(1, broken.button.closeCalls);
        assertEquals(0, light.button.closeCalls);
        assertEquals(0, light.checkbox.closeCalls);
    }
}

@Test
void mixed_family_is_rejected_before_commit() {
    var light = new RecordingFactory(
        ControlledSwitchDemo.Theme.LIGHT,
        ControlledSwitchDemo.Theme.LIGHT,
        false, false
    );
    var mixed = new RecordingFactory(
        ControlledSwitchDemo.Theme.DARK,
        ControlledSwitchDemo.Theme.LIGHT,
        false, false
    );

    try (var host = new ControlledSwitchDemo.SettingsHost(
            light, ControlledSwitchDemo.Theme.LIGHT)) {

        assertThrows(IllegalStateException.class, () ->
            host.changeTo(ControlledSwitchDemo.Theme.DARK, mixed));

        assertEquals(ControlledSwitchDemo.Theme.LIGHT,
            host.selectedTheme());
        assertEquals(1, mixed.button.closeCalls);
        assertEquals(1, mixed.checkbox.closeCalls);
        assertEquals(0, light.button.closeCalls);
    }
}

@Test
void old_view_cleanup_failure_does_not_undo_commit() {
    var light = new RecordingFactory(
        ControlledSwitchDemo.Theme.LIGHT,
        ControlledSwitchDemo.Theme.LIGHT,
        false, true // LightButton.close() intentionally fails
    );
    var dark = new RecordingFactory(
        ControlledSwitchDemo.Theme.DARK,
        ControlledSwitchDemo.Theme.DARK,
        false, false
    );

    try (var host = new ControlledSwitchDemo.SettingsHost(
            light, ControlledSwitchDemo.Theme.LIGHT)) {

        var result = host.changeTo(
            ControlledSwitchDemo.Theme.DARK, dark);

        assertTrue(result.changed());
        assertFalse(result.cleanupSucceeded());
        assertNotNull(result.cleanupError());
        assertEquals("forced close failure",
            result.cleanupError().getMessage());

        // Commit completed; host does not revert to the Light view.
        assertEquals(ControlledSwitchDemo.Theme.DARK,
            host.selectedTheme());
        assertEquals(1, light.button.closeCalls);
        assertEquals(1, light.checkbox.closeCalls);
    }
}

@Test
void selecting_same_theme_is_a_no_op() {
    var light = new RecordingFactory(
        ControlledSwitchDemo.Theme.LIGHT,
        ControlledSwitchDemo.Theme.LIGHT,
        false, false
    );
    try (var host = new ControlledSwitchDemo.SettingsHost(
            light, ControlledSwitchDemo.Theme.LIGHT)) {

        var result = host.changeTo(
            ControlledSwitchDemo.Theme.LIGHT, light);

        assertFalse(result.changed());
        assertTrue(result.cleanupSucceeded());
        assertEquals(0, light.button.closeCalls);
        assertEquals(0, light.checkbox.closeCalls);
    }
}
~~~

Place the `@Test` methods inside `ControlledSwitchDemoTest` from Section 9.1. Because `SettingsHost` is nested in `ControlledSwitchDemo` and the classes are in the same package, tests can access non-`private` nested types in the example.

### 9.3. Coverage Matrix

| Test | Switch | Prepare | Commit | Cleanup | Expected Result |
| --- | --- | --- | --- | --- | --- |
| `switching_preserves_state_and_closes_old_products` | Light → Dark | Succeeds | Yes | Succeeds | Dark active; model preserved; Light closed |
| `failing_to_create_new_product_keeps_old_view` | Light → Dark | Fails mid-way | No | Cleans up created Dark product | Light remains active |
| `mixed_family_is_rejected_before_commit` | Light → Dark | Mixed-family products | No | Cleans up entire new set | Light remains active |
| `old_view_cleanup_failure_does_not_undo_commit` | Light → Dark | Succeeds | Yes | Reports error | Dark active; cleanup error observed |
| `selecting_same_theme_is_a_no_op` | Light → Light | Skipped | No | No | No new products created/closed |

These illustrative tests are **proposed source code**, not collected execution results. When applying to a real system, add the Dark → Light direction, `setChecked` failure tests, missing-product tests, and tests for resources/handlers used by the UI framework.

## 10. With Multiple Threads, Event Loops, or Asynchronous Work

The example uses `synchronized` to ensure operations on `SettingsHost` run sequentially and never publish a half-built view. In multi-threaded applications or real UIs, switching requires additional coordination:

**UI thread:** Widgets typically must be created, attached, or destroyed on the thread mandated by the framework. Do not construct/update the UI tree on a worker thread if the framework forbids it. You can preload assets off the UI thread and commit the view-attachment step on the UI thread.

**In-flight work:** An old callback or request may still hold a reference to a Light product when the host has switched to Dark. Before cleanup, detach listeners or ensure uses of old products have completed. Locking only the host does not protect references already leaked outside.

**Two rapid consecutive theme requests:** The user picks Dark, then immediately picks Light. If preparation is asynchronous, a late-arriving Dark result could overwrite the newer Light choice. Attach a **revision/generation number** to each request and commit only when the request is still the latest:

~~~text
request#41: select DARK → start preparing Dark
request#42: select LIGHT → start preparing Light
request#42: finishes first → check revision=42 → commit Light
request#41: finishes later → revision=41 is stale → discard newly created Dark view
~~~

The revision technique must pair with cleanup when discarding stale results and synchronized checking at commit. If business state can change during preparation, either hold a model lock until the right snapshot/commit point or **reapply the latest snapshot right before commit**; avoid putting stale state into the new view.

**Do not hold locks across slow network operations:** `synchronized changeTo()` in the demo calls prepare synchronously inside the lock because the simulated products are lightweight. With factories making network calls or potentially blocking, split the workflow to prepare outside the critical section, then validate the revision and commit briefly inside it. That also requires defining who owns and cancels half-prepared resources.

## 11. Selecting a Concrete Factory Without Coupling the Client to Concrete Classes

To keep `SettingsHost` unaware of how `LightUiFactory` or `DarkUiFactory` is instantiated, the external coordinator can provide a helper:

~~~java
static ControlledSwitchDemo.UiFactory selectFactory(
        ControlledSwitchDemo.Theme theme) {
    return switch (theme) {
        case LIGHT -> new ControlledSwitchDemo.LightUiFactory();
        case DARK -> new ControlledSwitchDemo.DarkUiFactory();
    };
}
~~~

This selection logic belongs to **composition root** code, not `SettingsView` logic. When the user chooses Dark, the outer controller calls:

~~~java
var target = ControlledSwitchDemo.Theme.DARK;
var factory = selectFactory(target);
var result = host.changeTo(target, factory);
~~~

Here `host` is a previously created `ControlledSwitchDemo.SettingsHost`; the snippet only illustrates a call from an external adapter. In a real system with a DI container, config map, or plugin registry, factory selection can go through a registry; the rule remains: **clients needing products only see interfaces**.

To avoid passing mismatched theme and factory arguments, bundle the selection into a trusted configuration object `FactorySelection(theme, factory)` or design a resolver that validates the binding. Even with a wrapper object, tests should still verify actual outputs returned by the factory, because a wrong binding could attach the wrong concrete factory.

## 12. Error-Prone Ways to Switch Families

### 12.1. Replacing the Factory While Keeping Old Products

This is the root mistake: a new factory reference does not update already-allocated products. This typically arises when a client stores products in fields while the theme-switch method updates only the factory field.

### 12.2. Replacing Button Immediately, Then Replacing Checkbox Later

If the active view is updated piecemeal, callbacks or renders can observe a mixed-family screen. Prepare the full set, validate, then commit using a mechanism synchronized with the framework.

### 12.3. Creating New Products and Forgetting Business State

If a new Checkbox defaults to `false`, the user loses their enabled setting. Store state in the model/controller; reapply it after instantiation and before commit.

### 12.4. Closing Old Products Before Knowing Whether the New Family Can Be Created

If creating Dark fails after closing Light, the application is left with no active view. Prefer preparing the new set while the old view remains safe, then closing the old one after commit. If resources only allow one family open at a time, design a different transition protocol with clear checkpoints/recovery; never claim parallel preparation is always possible.

### 12.5. Factory Returns a Wrong-Family Product That Still Matches the Interface

`DarkUiFactory.createCheckbox()` returning `LightCheckbox` still compiles because both implement `Checkbox`. You must check family invariants, not just `instanceof Checkbox` or non-null.

### 12.6. Swallowing Cleanup Errors After Commit

Closing old products can fail and leak listeners/sessions/handles. `SwitchOutcome.cleanupError` in the example preserves this error so callers can log or escalate it. Never report "cleanly disposed" when cleanup did not actually succeed.

### 12.7. Handing Product References to External Components Without Lifecycle Management

If another component holds a direct `LightButton` reference after the host switches to Dark, closing or recreating inside the host will not update that external reference. Use a stable facade, a state-snapshot API, view-replacement notifications, or explicit ownership/lease mechanisms; prevent callers from continuing to use closed old products.

### 12.8. Reusing a Product Instance Across Two Families Without a Clear Contract

To save overhead, a factory may cache products. If the same instance is used across sessions or themes, ensure the product can genuinely switch families, keeps independent state, and closing does not disrupt other consumers. Never assume `createX()` always returns a new instance or always returns a shared instance; that decision belongs to the product/factory contract.

## 13. Steps to Apply in Production Code

1. **Map ownership paths:** Identify which controller holds the factory, which component holds products, and which resources belong to bootstrap/pools.
2. **List family dependencies:** Widgets, service adapters, renderers, formatters, listeners, subscriptions, view models—include only family-dependent parts in rebuilds, without wiping business state.
3. **Define invariants:** The product set must stay consistent; verify types, families, required data, and restored state.
4. **Design prepare:** Build the new view isolated from the active view, cleaning up all created resources if an error occurs.
5. **Design commit:** Publish the new view only when all conditions pass; synchronize on the right thread, and prevent stale switch requests from overwriting newer ones.
6. **Design cleanup:** Detach callbacks, complete or cancel old tasks, close resources in order; report post-commit cleanup failures.
7. **Write tests:** Success in both directions, failures creating each product type, wrong family, no-op, business state preservation, close failures, and multi-threaded/async cases if applicable.
8. **Measure in production:** Monitor theme-switch latency, open resource counts, initialization and cleanup errors, and verify no mixed-family screens occur.

This workflow applies equally when the switched family is a **database driver**, **report-export formatter suite**, **service provider**, or **UI widget set**; only the closing order and transferred data differ.

## 14. Practice Exercise

A reporting application has two factories:

- `PdfReportFactory` creates `PdfHeader` and `PdfTable`.
- `HtmlReportFactory` creates `HtmlHeader` and `HtmlTable`.

The user is authoring a PDF report with a date filter, a list of selected rows, and unsaved notes. When switching the export format from PDF to HTML, the application must use HTML Header/Table while **never losing** the values being edited.

**Tasks:**

1. Identify which state is business state to preserve and which components are family-dependent products to recreate.
2. Draw a sequence diagram for the `PDF → HTML` request with prepare, validate, commit, and cleanup phases.
3. Suppose `HtmlTable` throws an exception in its constructor: specify who closes the already-created `HtmlHeader` and which view remains active.
4. Suppose `PdfHeader.close()` fails **after HTML has been committed**: which format should the system display and how should the error be reported?
5. Write `ReportHost.changeTo(ExportFormat target, ExportFactory factory)` using the factory via interface and returning a result that distinguishes preparation errors from cleanup errors.
6. Write tests from `PDF → HTML` and `HTML → PDF` verifying both products share the same format; add a test for two consecutive switch commands in an asynchronous environment.

**Hint:** Store date filter, selected rows, and notes in `ReportModel`. `ReportView` owns only the same-format Header/Table. HTML preparation must succeed before publishing; on failure, keep PDF. Post-commit, if PDF cleanup fails, track the resource error without reverting to a PDF view that may already be partially closed.

## 15. Self-Assessment Checklist

- [ ] Variant selection happens at the composition root/selector, not scattered inside clients.
- [ ] Switching factories also identifies **which old products must be replaced**, rather than only swapping the factory reference.
- [ ] Business state lives outside family-dependent products or has an explicit snapshot/restore mechanism.
- [ ] The new product set is built completely and verified for **the right family** before commit.
- [ ] On prepare/validate failure, all newly acquired handles are cleaned up and the old view keeps running.
- [ ] Commit ensures consumers never observe a mixed-family view or half-switched state.
- [ ] Old products are closed per ownership once no active usage depends on them.
- [ ] **Post-commit** cleanup errors are reported separately; never treated as a rollback automatically.
- [ ] Repeated/no-op switch requests have an explicit policy.
- [ ] When async or multi-threaded, stale requests cannot overwrite newer ones and old callbacks cannot touch closed resources.
- [ ] Tests cover success paths, pre-commit rollback, wrong family, and cleanup failure.

## 16. Remember

In Abstract Factory, the factory determines **the family of products created on subsequent calls**; it does not transform already-existing products. Therefore, safe variant switching requires re-identifying **the entire set of products dependent on the old family** and transitioning via **prepare → validate → commit → cleanup**. Keep business state in the model, publish the new set only once consistent, and handle pre-commit and post-commit errors separately so the system both preserves data and controls resource lifecycles cleanly.
