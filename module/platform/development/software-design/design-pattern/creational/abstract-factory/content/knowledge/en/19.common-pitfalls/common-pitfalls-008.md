# Swapping Factories While Keeping Old Products, Caching with the Wrong Scope, or Missing Resource Cleanup

In the `SOFTWARE_DESIGN_DESIGN_PATTERN_CREATIONAL_ABSTRACT_FACTORY` module — **Learning About Abstract Factory in Design Patterns** — we use **Abstract Factory** to create objects belonging to a consistent **product family**. For example, `LightFactory` creates `LightButton` and `LightDialog`, while `DarkFactory` creates the corresponding Dark-theme components. This design prevents clients from depending directly on concrete class names.

However, when an application **swaps factories at runtime**, a set of bugs can emerge even when interface structures are completely sound: retaining products already created by the old factory, reusing a cache across the wrong scope, or forgetting to release resources owned by the factory/products. This lesson belongs to the **Common Pitfalls** chapter and focuses on **lifecycle and ownership** of factories, products, and resources in these scenarios.

> Abstract Factory specifies **how to request creation of a product family**. The pattern does not automatically replace already-created objects, invalidate caches, or close resources. Lifecycle responsibilities must be designed explicitly.

## 1. Scenario: Switching from Light to Dark UI

A settings screen has two product types:

| Product Type | Light Family | Dark Family |
| --- | --- | --- |
| `Button` | `LightButton` | `DarkButton` |
| `Dialog` | `LightDialog` | `DarkDialog` |
| Factory | `LightFactory` | `DarkFactory` |
| UI resources | Icons, fonts, styles for Light | Icons, fonts, styles for Dark |

At startup, the application obtains a factory from configuration and builds the screen:

```java
UiFactory factory = new LightFactory();
Button saveButton = factory.createButton();
Dialog confirmDialog = factory.createDialog();
```

When the user switches to Dark, if only the `factory` variable is reassigned:

```java
factory = new DarkFactory(); // Changes only where future products are created.

// These two products were still created by the previous Light factory.
saveButton.render("Save");
confirmDialog.render("Confirm?");
```

We still see Light components. If the old factory's resources (such as icon sets, fonts, or native sessions) have already been closed, Light products still holding references to those resources may even **fail when used**.

Swapping a factory changes **the object-creation configuration for subsequent creations**; existing objects do not automatically transform into concrete products of the new family.

## 2. Three Pitfalls That Commonly Appear Together

### 2.1. Swapping the Factory While Retaining Old Products

For example, a screen stores `Button` and `Dialog` in class fields. When the user switches themes, the controller updates `currentFactory` without rebuilding the screen:

```java
// Bug sketch; assumes classes already exist.
class SettingsControllerWithStaleProducts {
    UiFactory currentFactory = new LightFactory();
    Button save = currentFactory.createButton();
    Dialog confirm = currentFactory.createDialog();

    void switchToDark() {
        currentFactory = new DarkFactory();
        // save and confirm are still Light products.
    }
}
```

The consequence can be **mixed families**: the pre-created button remains Light, whereas a dialog created after switching the factory is Dark. When user state is present, rebuilding must preserve relevant data (such as input values, scroll position, focus) instead of accidentally losing it.

### 2.2. Caching Without Tying to Family or Lifecycle

Suppose a system uses a global cache for icons:

```java
// Bug sketch: cache uses only the icon name as its key.
static final Map<String, Icon> ICONS = new HashMap<>();

Icon getIcon(String name, Theme theme) {
    return ICONS.computeIfAbsent(name,
            key -> loadIcon(theme, key));
}
```

The first time `"save"` is fetched in Light, the cache stores the Light version. After switching to Dark, requesting `"save"` **returns the Light icon** because the key omits the theme. The sketch assumes `Map`, `Icon`, `Theme`, and `loadIcon` exist; this is an example to illustrate the bug, not a standalone program.

Two fixes depending on requirements:

- **Factory-scoped cache:** each `LightFactory`/`DarkFactory` owns its own cache, which is closed/cleared when that factory's lifecycle ends.
- **Shared cache with a complete key:** the key must at least distinguish every factor affecting the output, such as theme, asset version, resolution, and environment, paired with proper lifecycle/eviction management.

Adding only theme to the key **is not enough** if assets also depend on scale, locale, permissions, or other factors. Avoid sharing native resources across incompatible sessions.

### 2.3. Missing Close, Closing Too Early, or Double Closing

A concrete factory may hold a connection pool, image set, fonts, native context, listeners, or helper threads. Products may also own subscriptions or handles of their own. If the factory is swapped without closing the old objects, resources can leak. Conversely, **closing the factory before finishing/closing old products** can cause those products to access already-freed resources.

| Mistake | Possible symptom | Remediation rule |
| --- | --- | --- |
| Not closing old screen/products | Listeners still receive events; memory or handle count climbs | Place cleanup hooks when the screen ends |
| Not closing old factory resources | Caches, connections, or contexts remain retained | Identify the factory owner and close when no longer used |
| Closing factory while products are still active | `IllegalStateException`, closed handles, or UI failures | Stop using and close products before closing shared resources |
| Closing resources shared by multiple screens too early | Other screens break | Ownership scope must match usage scope, or use managed sharing |
| Closing multiple times when API does not support it | Exceptions or repeated release operations | Design idempotent close when reasonable and define the owner clearly |

**Note:** not every product needs `close()`. Pure data objects holding no resources may need no cleanup. For native, network, file-handle, or event-subscription resources, follow the lifecycle rules of the library in use.

## 3. Establish Ownership Before Swapping Factories

A testable design should answer: **who creates, who uses, and who closes** each kind of object?

| Object | Creator | Owner in example | When to close? |
| --- | --- | --- | --- |
| `UiFactory` | Controller/composition root | Controller | When swapping factories or shutting down the app |
| `Button`, `Dialog` | Factory creates; screen receives | Screen | When the screen is replaced or closed |
| Icon/style cache | Factory or factory's resource object | Factory | Same lifecycle as the factory |
| User state | Screen/controller logic | Controller or state model | Preserved across theme changes as required |

In this example, **the factory creates products but does not own individual product lifecycles** after handing them to the screen. The factory **owns shared resources**. Hence the cleanup order is: **screen closes its products → controller closes the factory and shared resources**.

If the same factory is **shared across multiple screens**, no single screen can arbitrarily close the factory when it disappears. In that case, the factory needs a broader lifetime than the consuming screens or a proper reference-counting/resource-management mechanism.

```mermaid
flowchart TD
    A["Controller using LightFactory + LightScreen"] --> B["User requests Dark"]
    B --> C["Create DarkFactory"]
    C --> D["Build complete DarkScreen with DarkFactory"]
    D --> E{"New screen created successfully?"}
    E -->|No| F["Close newly created Dark products/resources; keep Light"]
    E -->|Yes| G["Switch active screen to Dark"]
    G --> H["Close products belonging to LightScreen"]
    H --> I["Close LightFactory and Light cache"]
    I --> J["Continue using DarkScreen"]
```

We prepare **the new factory and screen before tearing down the old one**, so if creating the new one fails, the old screen can remain active. In real GUI applications, swapping widget trees and restoring state may need to run on the **UI thread**; exact activation and rollback mechanics depend on the framework.

## 4. Complete Java Example: Managing Factory, Cache, and Cleanup

The example below **simulates** UI resources with `ThemeResources`, asset caching with a `Map`, and products with strings. All operations are assumed to run sequentially on one thread, so `HashMap` and `closed` flags have no synchronization. The goal is to clarify **ownership** and **lifecycle**; with real resources, follow threading and disposal rules of the toolkit.

Save as `FactoryLifecyclePitfallsDemo.java`:

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;

public class FactoryLifecyclePitfallsDemo {
    enum Theme {
        LIGHT, DARK
    }

    // Shared resources owned by exactly one factory instance.
    static final class ThemeResources implements AutoCloseable {
        private final Theme theme;
        private final Map<String, String> assetCache = new HashMap<>();
        private boolean closed;

        ThemeResources(Theme theme) {
            this.theme = Objects.requireNonNull(theme, "theme");
        }

        Theme theme() {
            return theme;
        }

        String asset(String name) {
            if (closed) {
                throw new IllegalStateException("ThemeResources is closed");
            }
            return assetCache.computeIfAbsent(name,
                    key -> theme.name() + "/" + key);
        }

        @Override
        public void close() {
            if (!closed) {
                closed = true;
                assetCache.clear();
            }
        }
    }

    // Common product contracts.
    interface UiProduct extends AutoCloseable {
        Theme theme();
        boolean isClosed();
        @Override
        void close();
    }

    interface Button extends UiProduct {
        String render(String label);
    }

    interface Dialog extends UiProduct {
        String render(String question);
    }

    interface UiFactory extends AutoCloseable {
        Theme theme();
        Button createButton();
        Dialog createDialog();
        @Override
        void close();
    }

    // Product has its own lifecycle but uses assets from factory resources.
    static abstract class ProductBase implements UiProduct {
        private final ThemeResources resources;
        private boolean closed;

        ProductBase(ThemeResources resources) {
            this.resources = Objects.requireNonNull(
                    resources, "resources");
        }

        @Override
        public Theme theme() {
            return resources.theme();
        }

        @Override
        public boolean isClosed() {
            return closed;
        }

        protected final String asset(String name) {
            if (closed) {
                throw new IllegalStateException("Product is closed");
            }
            return resources.asset(name);
        }

        @Override
        public void close() {
            closed = true; // Idempotent in this simulation.
        }
    }

    // Concrete products for both families.
    static final class LightButton extends ProductBase implements Button {
        LightButton(ThemeResources resources) {
            super(resources);
        }

        @Override
        public String render(String label) {
            return "[LIGHT] Button: " + label
                    + " [asset=" + asset("button") + "]";
        }
    }

    static final class LightDialog extends ProductBase implements Dialog {
        LightDialog(ThemeResources resources) {
            super(resources);
        }

        @Override
        public String render(String question) {
            return "[LIGHT] Dialog: " + question
                    + " [asset=" + asset("dialog") + "]";
        }
    }

    static final class DarkButton extends ProductBase implements Button {
        DarkButton(ThemeResources resources) {
            super(resources);
        }

        @Override
        public String render(String label) {
            return "[DARK] Button: " + label
                    + " [asset=" + asset("button") + "]";
        }
    }

    static final class DarkDialog extends ProductBase implements Dialog {
        DarkDialog(ThemeResources resources) {
            super(resources);
        }

        @Override
        public String render(String question) {
            return "[DARK] Dialog: " + question
                    + " [asset=" + asset("dialog") + "]";
        }
    }

    // Only one factory owns its own ThemeResources.
    static abstract class ThemeFactory implements UiFactory {
        private final ThemeResources resources;
        private boolean closed;

        ThemeFactory(Theme theme) {
            resources = new ThemeResources(theme);
        }

        @Override
        public final Theme theme() {
            return resources.theme();
        }

        protected final ThemeResources resources() {
            if (closed) {
                throw new IllegalStateException("Factory is closed");
            }
            return resources;
        }

        @Override
        public final void close() {
            if (!closed) {
                closed = true;
                resources.close();
            }
        }
    }

    static final class LightFactory extends ThemeFactory {
        LightFactory() {
            super(Theme.LIGHT);
        }

        @Override
        public Button createButton() {
            return new LightButton(resources());
        }

        @Override
        public Dialog createDialog() {
            return new LightDialog(resources());
        }
    }

    static final class DarkFactory extends ThemeFactory {
        DarkFactory() {
            super(Theme.DARK);
        }

        @Override
        public Button createButton() {
            return new DarkButton(resources());
        }

        @Override
        public Dialog createDialog() {
            return new DarkDialog(resources());
        }
    }

    // Screen owns the products handed over by the factory.
    static final class SettingsScreen implements AutoCloseable {
        private final Button button;
        private final Dialog dialog;
        private boolean closed;

        SettingsScreen(UiFactory factory) {
            Objects.requireNonNull(factory, "factory");
            Button newButton = Objects.requireNonNull(
                    factory.createButton(), "button");
            Dialog newDialog;
            try {
                newDialog = Objects.requireNonNull(
                        factory.createDialog(), "dialog");
            } catch (RuntimeException failure) {
                newButton.close();
                throw failure;
            }
            this.button = newButton;
            this.dialog = newDialog;
        }

        String render() {
            if (closed) {
                throw new IllegalStateException("Screen is closed");
            }
            if (button.theme() != dialog.theme()) {
                throw new IllegalStateException(
                        "Button and Dialog belong to different families");
            }
            return button.render("Save") + "\n"
                    + dialog.render("Confirm?");
        }

        // Only for illustrating lifecycle checks in main.
        Button buttonForDiagnostics() {
            return button;
        }

        @Override
        public void close() {
            if (!closed) {
                closed = true;
                dialog.close();
                button.close();
            }
        }
    }

    // Controller is the owner of the active factory and screen.
    static final class ThemeController implements AutoCloseable {
        private UiFactory factory;
        private SettingsScreen screen;
        private boolean closed;

        ThemeController(UiFactory initialFactory) {
            switchTo(initialFactory);
        }

        void switchTo(UiFactory nextFactory) {
            if (closed) {
                throw new IllegalStateException("Controller is closed");
            }
            Objects.requireNonNull(nextFactory, "nextFactory");
            if (nextFactory == factory) {
                return;
            }

            // Prepare the new product set; on failure, clean up new resources.
            SettingsScreen replacement;
            try {
                replacement = new SettingsScreen(nextFactory);
            } catch (RuntimeException failure) {
                nextFactory.close();
                throw failure;
            }

            SettingsScreen oldScreen = screen;
            UiFactory oldFactory = factory;
            screen = replacement;
            factory = nextFactory;

            // Close old products before closing old factory's shared resources.
            if (oldScreen != null) {
                oldScreen.close();
            }
            if (oldFactory != null) {
                oldFactory.close();
            }
        }

        String render() {
            if (closed) {
                throw new IllegalStateException("Controller is closed");
            }
            return screen.render();
        }

        Button buttonForDiagnostics() {
            return screen.buttonForDiagnostics();
        }

        @Override
        public void close() {
            if (!closed) {
                closed = true;
                if (screen != null) {
                    screen.close();
                }
                if (factory != null) {
                    factory.close();
                }
            }
        }
    }

    public static void main(String[] args) {
        try (ThemeController controller =
                     new ThemeController(new LightFactory())) {
            System.out.println(controller.render());

            Button oldButton = controller.buttonForDiagnostics();
            controller.switchTo(new DarkFactory());
            System.out.println(controller.render());

            if (!oldButton.isClosed()) {
                throw new AssertionError("Old product was not closed");
            }

            boolean rejected = false;
            try {
                oldButton.render("Retry");
            } catch (IllegalStateException expected) {
                rejected = true;
            }
            if (!rejected) {
                throw new AssertionError(
                        "Closed product could still be used");
            }
        }
        System.out.println(
                "PASS: closed old products and scoped cache per factory");
    }
}
```

Compile and run in the directory containing the file:

```bash
javac -encoding UTF-8 FactoryLifecyclePitfallsDemo.java
java FactoryLifecyclePitfallsDemo
```

Expected output:

```text
[LIGHT] Button: Save [asset=LIGHT/button]
[LIGHT] Dialog: Confirm? [asset=LIGHT/dialog]
[DARK] Button: Save [asset=DARK/button]
[DARK] Dialog: Confirm? [asset=DARK/dialog]
PASS: closed old products and scoped cache per factory
```

Observe three key outcomes:

1. **No family mixing when switching:** both new lines are Dark because the screen was rebuilt from `DarkFactory`. Neither old product was reused in the Dark screen.
2. **Properly scoped cache:** each `ThemeResources` holds its corresponding factory's `assetCache`. The same `"button"` key yields `LIGHT/button` in Light and `DARK/button` in Dark.
3. **Ordered resource cleanup:** the controller closes the old `SettingsScreen` (products) before closing the old `LightFactory` (shared cache/resources). `oldButton.isClosed()` and calling `oldButton.render()` after switching demonstrate that the old product has been invalidated.

This code sample **illustrates a sequential environment with no exceptions thrown from `close()`**. With real resources, closing itself can fail; cleanup must still proceed for remaining resources (e.g., `try/finally`, error logging, and suppressed exceptions). With GUI frameworks, closing widgets must also obey framework threading/lifecycle constraints.

## 5. Scoping and Keying Caches Properly

A helpful mindset is to ask two questions for **every cache**: “Which inputs does the result depend on?” and “How long should the resource be retained?”

| Cached data kind | Usually appropriate scope | Notes |
| --- | --- | --- |
| Icons/styles specific to one theme | Factory/theme session | Clear or close when the theme session ends |
| Immutable assets shared across all themes | Application-wide shared cache | Verify assets are theme-independent and do not have a shorter lifecycle |
| Assets depending on theme, locale, DPI, version | Shared cache with complete key, or per-session cache | Avoid name-only keys; handle invalidation/versioning |
| Widgets holding focus, listeners, or user state | Usually owned by the screen/component | Do not treat as freely shareable assets |
| Connections/pools used by multiple clients | Application scope or dedicated manager service | Do not let one screen close them while other clients still use them |

An example of a complete shared cache key can be a dedicated data type:

```java
// Sketch: an asset depending on theme and scale.
record AssetKey(Theme theme, String name, int scale) {}
```

`record` requires Java 16 or later; if the project uses an earlier Java version, replace it with an immutable class having proper `equals()` and `hashCode()`. The complete example in Section 4 does not use `record`.

Also avoid caching keyed by **a closed factory object**. Putting `factory` in a key does not make an already-closed resource valid. If a resource has bounded usage or context coupling, cache within the owner's scope and release it at the right time.

## 6. Do Not Let Theme Switching Lose User State

The example code mainly rebuilds `Button` and `Dialog`, so it does not store interactive data. In a real application, a screen may have text fields, checkbox states, active tabs, or scroll positions. Before replacing the factory and screen, identify **which state must outlive widgets**.

One design approach is storing state in a UI-independent model:

```java
// Structural illustration; not part of the runnable example in Section 4.
final class SettingsState {
    String displayName;
    boolean notificationsEnabled;
}

// When switching themes:
// 1. Keep the active SettingsState.
// 2. Create the new factory and widgets.
// 3. Bind/restore state onto the new widgets.
// 4. Swap the displayed UI, then dispose old widgets and factory.
```

If the UI framework supports dynamic theming, you can **update styles in place** without recreating every widget. Even then, you must still determine whether old style resources need releasing and whether caches are invalidated properly. Abstract Factory is a strategy for organizing **instantiation**; it does not require every theme-switching application to tear down and rebuild the entire screen.

## 7. Verify Lifecycles Instead of Only Inspecting the UI

Testing that it “looks Dark” is not enough to catch leaks. Verify across multiple layers:

| Check | How to perform | Expected outcome |
| --- | --- | --- |
| Products after switch | Call new factory and inspect both Button and Dialog | Every product of the new screen belongs to one family |
| Old products | Retain a test reference and try using after disposal | Per lifecycle contract, closed products no longer operate |
| Cache | Switch Light → Dark → Light, access same asset name | Assets match the right theme/version, no stale data |
| Open/close resource count | Instrument constructors and `close()` | Live resource count returns to expected baseline |
| Failure building new screen | Force `createDialog()` to throw an exception | Partially created new parts are cleaned up; old screen stays working |
| Failure during close | Simulate exception inside cleanup | Still attempts to close remaining resources without skipping |
| Late callbacks | Simulate a callback/task finishing after theme switch | Old callback does not touch the closed screen |
| User state | Enter data, then switch themes | Data is restored according to business requirements |

### Watch Out for Mid-Creation Failures

In the example's `SettingsScreen`, if `createButton()` succeeds yet `createDialog()` fails, the constructor closes the newly created button before rethrowing the error. Then `ThemeController.switchTo()` closes the target factory, while the active screen **remains unreplaced**. Without handling this case, partially created products/resources can leak.

When a factory opens multiple resources in its constructor, the factory itself must also clean up if initialization **is incomplete**. With a real GUI, “build the screen first, then attach it to the UI tree” must also follow framework constraints.

### Watch Out for Asynchronous Callbacks

Suppose the Light screen triggers an avatar load, and then the user switches to Dark. When the Light screen's callback arrives late, it must not update closed widgets or hold references preventing old widgets from being reclaimed. You can:

- Cancel associated subscriptions/tasks in `close()` when the API supports it.
- Check closed state or a generation token before updating.
- Move long-lived data into a screen-independent model/controller, rendering only onto whichever widget set is currently active.

In a multithreaded system, add synchronization or dispatch onto an appropriate thread. `ThemeController` illustrated in Section 4 **is not thread-safe**; do not use it directly to manage widgets across multiple threads.

## 8. Partial Fixes and How to Spot Them

**“Just swap the factory reference.”** This affects only future product-creation calls. Identify which products already exist and pick a mechanism to update or rebuild them.

**“Putting all assets in a static cache is fastest.”** If keys are insufficient or invalidation is missing, memory and data from old families can linger. Use global caches only with clear scope management.

**“Close the factory right after `createButton()`.”** If products use resources owned by the factory, closing immediately leaves products unsafe to use. Define ownership contracts; shared resource lifetimes must cover the usage lifetime of dependent products.

**“The factory must close every product it ever created.”** Not always true. If the screen owns its products, the factory should not silently close objects the screen is still using. If the factory owns shared resources, there must still be a mechanism to stop using and release them at the right time.

**“Using `AutoCloseable` guarantees no leaks.”** The interface merely exposes a close method; the owner must still call it at the right time. Use `try-with-resources` where lexical scope fits, and framework lifecycle hooks for objects with complex lifetimes.

**“Tear down the entire application on every theme switch.”** That can be overkill. Only resources tied to the old theme or session need updating/closing; theme-independent shared resources can live on if owned properly.

## 9. Hands-On Exercises

**Exercise 1 — Spot stale products.** Create a `SettingsScreen` with `LightFactory`, then reassign the factory variable to `DarkFactory` without rebuilding the screen. Predict the render output and explain the difference between *a new factory reference* and *already-created products*.

**Exercise 2 — Wrong-scope cache.** Write a shared `Map<String, String>` cache for both Light/Dark keyed only by asset name. Call `getIcon("save", LIGHT)` then `getIcon("save", DARK)`, and note the bug. Fix it using per-factory caching or a theme-inclusive key and re-verify.

**Exercise 3 — Measure resource leaks.** Add an active `ThemeResources` counter: increment on creation and decrement exactly once on close. Loop 100 Light/Dark switches, then close the controller. Live resource count must return to 0. Avoid double-closing causing a negative count.

**Exercise 4 — Failure creating the new screen.** Create a factory that intentionally throws an exception inside `createDialog()`. Verify that the newly created button is closed, the new factory is closed, and `ThemeController` can still render the old screen.

**Exercise 5 — Preserving state and late tasks.** Simulate a name input field and a data-loading callback completing after a theme switch. Design a widget-independent model and cancellation or generation checking so the stale callback cannot update a closed screen.

**Self-assessment questions:** Who owns the products, and who owns the factory's resources? Which closing order is safe when they depend on one another? When does a cache need theme in its key, and when should the cache live inside a factory? Why do successful compilation and swapping the factory properly still not prove the absence of leaks?

## Conclusion

The three pitfalls — **keeping old products after swapping factories**, **wrongly scoped caches**, and **missing resource cleanup** — all stem from failing to clearly manage **the lifecycle of objects created by Abstract Factory**. Define ownership, prepare the new product set before replacing the old one, close products before the shared resources they depend on, and key/scope caches accurately. When user state or asynchronous tasks exist, add mechanisms to preserve data and prevent late operations on closed objects. Abstract Factory handles creating the right family; **lifecycle safety and resource cleanup** must be ensured through dedicated design and testing.
