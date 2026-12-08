# Distinguishing Startup Variant Selection from Runtime Variant Switching

In **Abstract Factory**, a concrete factory represents a **compatible product family**: `LightUiFactory` creates `LightButton` and `LightDialog`, while `DarkUiFactory` creates `DarkButton` and `DarkDialog`. The client receives the `UiFactory` interface to use products without needing to know concrete classes. However, the design differs significantly depending on the requirement: **selecting a factory at application startup** versus **allowing factory replacement while the application is running**.

This lesson belongs to the **Variant Selection** chapter of the **SOFTWARE_DESIGN_DESIGN_PATTERN_CREATIONAL_ABSTRACT_FACTORY** module, covering Abstract Factory in the creational design patterns group. The focus is on determining **when a factory is selected, the effective scope of that selection, how to preserve a single product family within each task, and the lifecycle management cost when switching variants**.

## 1. Two Requirements That Sound Similar but Mean Different Things

Suppose software has a light theme (`light`) and a dark theme (`dark`), and must create both a button (`Button`) and a dialog (`Dialog`). Both approaches can use the exact same interfaces and concrete factories; the difference is **how long they are selected and used**.

| Question | Startup Selection | Runtime Switching |
| --- | --- | --- |
| When is `ConcreteFactory` chosen? | In bootstrap/composition root at startup | When configuration or context changes during execution |
| How long is the factory effective? | Usually until the process or component is reinitialized | Per config version, user session, request, or task |
| What does the client receive? | A selected `UiFactory` via constructor | A per-task factory snapshot or a provider supplying snapshots |
| Want to switch `light` to `dark`? | Typically change config and restart/rewire the app | Select a new factory and route subsequent tasks to it |
| Previously created objects? | Continue existing until destroyed or recreated | **Do not automatically switch families** just because the factory reference changed |
| Main risks | Misconfiguration at bootstrap; hard to hot-swap if requirements change | Mixing families across moments, concurrency races, unreleased old resources |
| Implementation effort | Usually simple, easy to test | Must define switch points, consistent state, and lifecycle |

"Runtime variant switching" should not be misunderstood as having every client re-read fresh configuration before each product creation call. In Abstract Factory, the core principle must remain intact: **one usage context must use one consistent factory to create the entire family of related products**.

## 2. Selecting the Factory Once at Startup

This approach fits when the variant is a **fixed property across the application's lifetime**: for example, a backend using only PostgreSQL or SQL Server per deployment environment; an integration process choosing a single provider SDK suite; or a desktop app using a theme determined at launch.

Simple flow:

```mermaid
flowchart TD
    Config["Startup config: theme=dark"]
    Parse["Normalize and validate theme"]
    Bootstrap["Composition root selects DarkUiFactory"]
    Client["Dashboard receives UiFactory via constructor"]
    Products["Create DarkButton + DarkDialog"]
    Config --> Parse --> Bootstrap --> Client --> Products
```

Example of wiring in `main`:

```java
Theme theme = Theme.parse(configuredTheme);
UiFactory selectedFactory = switch (theme) {
    case LIGHT -> new LightUiFactory();
    case DARK -> new DarkUiFactory();
};

Dashboard dashboard = new Dashboard(selectedFactory);
dashboard.render();
```

This is an **illustrative snippet**, using `Theme`, `Dashboard`, and `UiFactory` types defined in the project. Once `selectedFactory` is passed into `Dashboard`, the `Dashboard` object continues holding the same reference. Editing environment variables or configuration files **does not change the object referenced by `selectedFactory`**. Applying new configuration requires restarting or having an explicit rewiring mechanism.

### Why Is Startup Selection Often a Good Default?

- The variant selection decision is centralized at the composition root; clients are unaware of configuration.
- Each client receives a stable factory; creating `Button` and `Dialog` at different times still produces the same family as long as the concrete factory honors its contract.
- Minimal mutable state, low concurrency risk, and predictable resource lifetimes.
- Misconfiguration can be detected **before accepting work** (fail fast).

However, this model **cannot satisfy** requirements to change the UI immediately when a user clicks a theme toggle or switch providers per tenant without restarting.

## 3. Runtime Variant Switching Means Changing the **Wiring Context**

If users are allowed to switch themes without exiting the application, we need a boundary defining **when the new factory takes effect**. An intuitive approach is: already-started tasks keep the old factory; new tasks take the new snapshot.

```mermaid
sequenceDiagram
    participant U as User
    participant M as ThemeManager
    participant A as Task A
    participant B as Task B
    U->>M: Initial config LIGHT
    A->>M: snapshot()
    M-->>A: LightUiFactory
    U->>M: Request switch to DARK
    M->>M: Create DarkUiFactory and publish new snapshot
    A->>A: Continue using retained LightUiFactory
    B->>M: snapshot()
    M-->>B: DarkUiFactory
    B->>B: Create DarkButton and DarkDialog
```

**Per-task consistency** is key. If a task uses `LightButton` at the start and gets `DarkDialog` at the end simply because configuration changed mid-flight, Abstract Factory no longer protects *same-family* semantics.

On the other hand, if business requirements force all in-flight tasks to switch to the new variant immediately, **holding the old snapshot until the task finishes is not enough**. You must then explicitly define a strategy to stop, cancel, restart, or migrate state for active tasks. The pattern itself does not provide this hot-swap mechanism.

## 4. Anti-Pattern: Selecting a Factory Multiple Times Within One Task

The snippet below is risky even when `currentFactory()` always returns a valid factory:

```java
// Anti-pattern: provider may change between two calls.
Button button = provider.currentFactory().createButton();

// Another thread or user switches theme from LIGHT to DARK here.

Dialog dialog = provider.currentFactory().createDialog();
return button.render() + " | " + dialog.render();
```

If the first call returns `LightUiFactory` and the second call returns `DarkUiFactory`, the task produces a `LightButton` and `DarkDialog` pair. Each call satisfies its interface and runs without error, yet the result is inconsistent.

The fix is to **capture a snapshot before creating the product set**:

```java
// Read variant selection state only once for the current task.
UiFactory factory = provider.currentFactory();

Button button = factory.createButton();
Dialog dialog = factory.createDialog();
return button.render() + " | " + dialog.render();
```

Both snippets are illustrative bodies assuming the provider is safe under concurrent access. Snapshotting the reference only protects you if **the factory itself and its internal configuration are not abruptly mutated** at runtime. If a factory reads a mutable `currentTheme` field inside every `create*()`, holding the same reference **can still produce mixed-family products**.

## 5. Complete Java 17 Example: One-Time Selection and Runtime Switching

The example in `VariantSwitchDemo.java` uses two families `LIGHT`/`DARK`; each factory creates `Button` and `Dialog`. You can run it to see the difference between a `Dashboard` receiving a factory at startup and a `ThemeManager` publishing new snapshots at runtime.

```java
import java.util.Locale;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicReference;

public final class VariantSwitchDemo {
    enum Theme {
        LIGHT, DARK;

        static Theme parse(String raw) {
            if (raw == null || raw.isBlank()) {
                throw new IllegalArgumentException("Theme cannot be blank");
            }
            return switch (raw.trim().toLowerCase(Locale.ROOT)) {
                case "light" -> LIGHT;
                case "dark" -> DARK;
                default -> throw new IllegalArgumentException("Unknown theme: " + raw);
            };
        }
    }

    interface Button {
        String render();
    }

    interface Dialog {
        String render();
    }

    interface UiFactory {
        Button createButton();
        Dialog createDialog();
    }

    record LightButton() implements Button {
        @Override
        public String render() { return "LIGHT button"; }
    }

    record LightDialog() implements Dialog {
        @Override
        public String render() { return "LIGHT dialog"; }
    }

    record DarkButton() implements Button {
        @Override
        public String render() { return "DARK button"; }
    }

    record DarkDialog() implements Dialog {
        @Override
        public String render() { return "DARK dialog"; }
    }

    static final class LightUiFactory implements UiFactory {
        @Override
        public Button createButton() { return new LightButton(); }

        @Override
        public Dialog createDialog() { return new LightDialog(); }
    }

    static final class DarkUiFactory implements UiFactory {
        @Override
        public Button createButton() { return new DarkButton(); }

        @Override
        public Dialog createDialog() { return new DarkDialog(); }
    }

    // Factory selection function knows only theme and ConcreteFactories.
    static UiFactory selectFactory(Theme theme) {
        return switch (Objects.requireNonNull(theme)) {
            case LIGHT -> new LightUiFactory();
            case DARK -> new DarkUiFactory();
        };
    }

    // Packages theme and factory into an immutable state.
    record ThemeSnapshot(Theme theme, UiFactory factory) {
        ThemeSnapshot {
            Objects.requireNonNull(theme);
            Objects.requireNonNull(factory);
        }
    }

    static final class ThemeManager {
        private final AtomicReference<ThemeSnapshot> current;

        ThemeManager(Theme initialTheme) {
            current = new AtomicReference<>(build(initialTheme));
        }

        private static ThemeSnapshot build(Theme theme) {
            return new ThemeSnapshot(theme, selectFactory(theme));
        }

        ThemeSnapshot snapshot() {
            return current.get();
        }

        void switchTo(Theme newTheme) {
            // Finish building valid state before publishing to new tasks.
            ThemeSnapshot replacement = build(newTheme);
            current.set(replacement);
        }
    }

    static final class Dashboard {
        private final UiFactory factory;

        Dashboard(UiFactory factory) {
            this.factory = Objects.requireNonNull(factory);
        }

        String render() {
            Button button = factory.createButton();
            Dialog dialog = factory.createDialog();
            return button.render() + " | " + dialog.render();
        }
    }

    public static void main(String[] args) {
        if (args.length > 1) {
            throw new IllegalArgumentException("Expected at most one theme");
        }

        // Case A: application's variant is chosen at startup.
        Theme startupTheme = Theme.parse(args.length == 0 ? "light" : args[0]);
        UiFactory fixedFactory = selectFactory(startupTheme);
        Dashboard fixedDashboard = new Dashboard(fixedFactory);
        System.out.println("startup: " + fixedDashboard.render());

        // Case B: managing a factory snapshot that can be swapped at runtime.
        ThemeManager manager = new ThemeManager(Theme.LIGHT);
        ThemeSnapshot inProgress = manager.snapshot();
        System.out.println("runtime before: "
                + new Dashboard(inProgress.factory()).render());

        manager.switchTo(Theme.DARK);

        // Task already holding the LIGHT snapshot is not altered mid-way.
        System.out.println("runtime existing: "
                + new Dashboard(inProgress.factory()).render());

        // New task sees the DARK snapshot.
        ThemeSnapshot next = manager.snapshot();
        System.out.println("runtime next: "
                + new Dashboard(next.factory()).render());
    }
}
```

Compile/run with JDK 17 or newer:

```bash
javac -encoding UTF-8 VariantSwitchDemo.java
java VariantSwitchDemo light
```

Expected output:

```text
startup: LIGHT button | LIGHT dialog
runtime before: LIGHT button | LIGHT dialog
runtime existing: LIGHT button | LIGHT dialog
runtime next: DARK button | DARK dialog
```

If you run `java VariantSwitchDemo dark`, only the **`startup`** line changes to `DARK button | DARK dialog`: this example intentionally demonstrates two **independent** mechanisms in one program, not a single synchronized setting across both.

Explanation of decisions:

1. `fixedDashboard` keeps `fixedFactory` from startup; afterward it does not follow any other configuration.
2. `ThemeManager` holds an `AtomicReference<ThemeSnapshot>`; each snapshot contains **both the variant name and the corresponding factory**.
3. `switchTo()` builds the new snapshot first, then publishes it with a single `set()`. If building the snapshot fails before `set()`, the old state remains intact.
4. `inProgress` already captured the old snapshot, so `Button` and `Dialog` created by that task are both `LIGHT`. A new task calling `snapshot()` after `set()` receives `DARK`.

`AtomicReference` guarantees that updating/reading the snapshot reference is **atomically published** and safe for concurrent reader threads. It **does not automatically manage** resource lifecycles or refresh already-rendered UI; nor does the example prove any parallel request-processing mechanism. If multiple updates occur concurrently and version ordering is required, `compareAndSet`, locks, or another coordination mechanism may be needed.

## 6. What Happens to Already-Created Products?

Switching `ThemeManager.current` to `DarkUiFactory` only affects **future factory selections**. Previously created `LightButton` and `LightDialog` objects do not become `DarkButton` or `DarkDialog`. To display a screen with the new dark theme, there must be a policy to **re-render/recreate components** or allow components to update their styling through another mechanism supported by the UI framework.

Distinguish three cases:

| Existing Component | After Switching to `DARK` | Action Needed to Apply Immediately |
| --- | --- | --- |
| `Dashboard` with `LightUiFactory` injected via constructor | Still creates `LIGHT` products | Recreate `Dashboard` with the new factory or design it to take a snapshot per render pass |
| In-flight task holding a `ThemeSnapshot(LIGHT, ...)` | Completes using the `LIGHT` family | Let it finish if allowed; otherwise cancel and restart in a controlled way |
| `LightButton` widget already rendered on screen | Remains a widget of the old family | Re-render the entire affected region or update theme via framework-specific API |
| New task started after snapshot swap | Receives `DarkUiFactory` | No special step needed beyond taking a new snapshot |

This is especially critical when **switching infrastructure providers**, not just themes. A request that stores a file and publishes an event within the same task must not use the old provider's storage and the new provider's publisher. Hot-swapping database connections or cloud providers also requires evaluating in-flight data, service continuity, and open resources.

## 7. Scope of the Variant: Whole Application, Session, Request, or Task?

"Runtime switching" does not always mean a global variable. Before designing a selector/provider, determine the **effective scope** of the decision:

| Scope | Example | Suitable Way to Select Factory |
| --- | --- | --- |
| Process-wide | Service using one fixed database dialect | Select once at startup; inject stable factory |
| Hot-swappable app-wide | Desktop app with a theme toggle button | Manager publishes new snapshot; new screens/tasks receive new factory |
| Per user session | Each account chooses its own theme or widget language | Factory bound to session or session context, without affecting other users |
| Per tenant | Tenant A uses provider A, Tenant B uses provider B | Select factory from verified tenant config at the request boundary |
| Per task/request | Export job producing PDF/HTML per run option | Select one factory for **the entire job**, passed through all product-creation steps |

In a multi-tenant system, storing `currentTenant` in a `static` variable and changing it before each request is a source of concurrency bugs. It is better to pass a verified context to the selector or attach the selected factory to the **request scope**. That is selecting a variant per request context, **not constantly flipping a shared global configuration back and forth**.

### If a Client Needs a Fresh Factory Whenever Each Task Starts

You can inject a provider exposing a `snapshot()` API into a long-lived object. However, the client must call the provider **once at the start of the task** and use the factory in that snapshot throughout. Example:

```java
// Illustrative code inside a service receiving ThemeManager via constructor.
ThemeSnapshot snapshot = themeManager.snapshot();
UiFactory factory = snapshot.factory();

Button button = factory.createButton();
Dialog dialog = factory.createDialog();
return button.render() + " | " + dialog.render();
```

Naming the snapshot API clearly also avoids the misconception that calling `currentFactory()` twice in the same task is equivalent.

## 8. Consistency and Concurrency When Hot-Swapping

There is no need to introduce concurrency into a simple startup model. When runtime switching is required, at a minimum define these invariants:

- **Atomic snapshot:** every element of a snapshot (theme name, factory, config version) must describe the same choice.
- **One factory per operation:** create all related products from the same snapshot; never switch factories mid-workflow.
- **Do not mutate the factory's theme:** a published `UiFactory` should keep stable family-creation behavior, or have appropriate synchronization/consistency guarantees.
- **Change ordering:** when two concurrent switch requests arrive, define a "last-write-wins" rule or version control via compare-and-set.
- **In-flight tasks:** decide whether they finish with the old factory, get canceled, or must restart.
- **Transition failure:** if building/initializing the new factory fails, do not publish a partially working new state.

`AtomicReference` is suited for a **pointer to an immutable snapshot**, but it does not make internal objects thread-safe. For factories creating HTTP clients, sessions, or stateful objects, you must ensure thread safety, scope, and resource ownership. A new factory being ready as a Java object does not guarantee it is ready at the infrastructure connection level.

## 9. Lifecycle Management When a Factory Owns Resources

In the UI example, factories create simple objects so disposal costs can be ignored. In a backend, a concrete factory may hold a connection pool, HTTP client, or thread pool. Switching providers at runtime adds another workflow:

```mermaid
flowchart TD
    Request["Provider switch request"]
    Validate["Validate new configuration"]
    Build["Create new factory and resources"]
    Ready{"New factory ready?"}
    Publish["Publish new snapshot"]
    Drain["Let old tasks finish or cancel cleanly"]
    Release["Close resources only when no consumers remain"]
    Abort["Keep old config, report error"]

    Request --> Validate --> Build --> Ready
    Ready -->|Yes| Publish --> Drain --> Release
    Ready -->|No| Abort
```

Calling `oldFactory.close()` right after `AtomicReference.set(newFactory)` can break requests still holding the old factory. Resource-owning systems need an appropriate **drain / reference counting / versioned lifecycle** policy. If initializing the new factory fails after allocating partial resources, clean up what was opened. If the system requires rollback, you must determine how to prevent executing irreversible actions across both providers simultaneously.

Theme switching and database provider switching are both "runtime switching" in name, yet **their risks are not equivalent**. For data/infrastructure, evaluate transaction impact, connections, idempotency, routing, and already-accepted operations before switching.

## 10. Testing Both Selection Mechanisms

For **startup selection**, the key tests are: valid config values map to the right factory, unfamiliar values fail fast, and the client works with product interfaces without importing concrete classes. There is no need to simulate hot-swapping if the product does not support that feature.

For **runtime switching**, also test snapshot consistency and old/new tasks. The JUnit 5 example below uses nested classes in `VariantSwitchDemo` (testing in the default package of the demo file; real projects should use explicit packages):

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class VariantSwitchDemoTest {
    @Test
    void existingWorkUsesOldFamilyAndNewWorkUsesNewFamily() {
        var manager = new VariantSwitchDemo.ThemeManager(
                VariantSwitchDemo.Theme.LIGHT);

        var ongoing = manager.snapshot();
        manager.switchTo(VariantSwitchDemo.Theme.DARK);

        assertEquals("LIGHT button | LIGHT dialog",
                new VariantSwitchDemo.Dashboard(ongoing.factory()).render());
        assertEquals("DARK button | DARK dialog",
                new VariantSwitchDemo.Dashboard(manager.snapshot().factory()).render());
    }

    @Test
    void invalidThemeIsRejected() {
        assertThrows(IllegalArgumentException.class,
                () -> VariantSwitchDemo.Theme.parse("unknown"));
    }
}
```

This illustrative test requires the JUnit Jupiter dependency. It verifies **behavior with old and new snapshots**, though it does not prove real race conditions, resource lifecycles, or zero-downtime handoffs. For stateful/resourceful factories, add integration tests for active tasks during a swap and for new-factory initialization failures.

Another important test scenario: **two consecutive switch requests**. For example `LIGHT → DARK → LIGHT`—tasks that grabbed a snapshot at each stage must still use that snapshot's factory; new tasks only see the latest active version. If there is version-update logic, also test two concurrent updates to ensure the ordering policy holds.

## 11. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Re-reading environment variables on every `create*()` | One workflow can produce products from two different families | Normalize selection at the boundary and take a snapshot per workflow |
| Factory holds a mutable `currentTheme` field | One factory instance can switch families between two calls | Use immutable concrete factories per family and swap snapshot references |
| Swapping factory in manager and expecting old widgets to update | Already-displayed UI stays in the old family | Re-render or recreate components per UI framework rules |
| Injecting factory at startup and expecting all clients to follow updates | Clients retain their initial reference | Design a provider/snapshot mechanism for clients that must support hot-swapping |
| Calling `provider.currentFactory()` twice in one task | Can mix `LightButton` and `DarkDialog` | Capture one snapshot at the start of the task |
| Closing the old factory immediately after `set()` | In-flight requests using old resources may fail | Drain/ref-count and close only after no consumers remain |
| Updating `static currentTenant` on incoming requests | Other tenants/requests can be misrouted | Select factory per request/tenant context, avoid mutable globals |
| Not validating configuration before publishing | New clients may receive an unready factory | Build/validate first, publish snapshot atomically once ready |
| Storing theme state and factory in two independent variables | Logged/stored theme may mismatch the actual factory | Bundle them in one immutable snapshot |
| Using a runtime switching design without a hot-swap requirement | Increases configuration, concurrency, and resource complexity | Use startup selection when the variant is fixed |

## 12. Which Design Should You Choose for a Specific Scenario?

Consider three requirements:

**A.** A reporting service uses one database dialect configured via `DB_VENDOR` from deployment files; it only changes on redeployment. Selecting the factory **at startup** is enough. Supporting runtime database switching would introduce connection-pool and transaction management requirements the product does not need.

**B.** Users want to switch light/dark themes directly in the settings screen. You need **runtime switching** at the render/session boundary: when the theme changes, update the snapshot and re-render affected components using one consistent factory. Old components do not transform merely because the factory changed.

**C.** Each tenant chooses a cloud provider, and multiple tenants run concurrently. Do not use a single global provider variable mutated by requests. Select the factory **from each task's tenant context** and hold that choice for the entire workflow; tenants do not need to flip a process-wide setting.

| Condition | Design Direction to Consider |
| --- | --- |
| Variant is stable throughout application lifetime | Startup selection, constructor injection |
| Users switch variants immediately, old tasks need not migrate | Runtime snapshot, new tasks pick up new factory |
| Multiple requests have independent choices | Factory scoped to request/session/tenant |
| In-flight tasks must stop or migrate to new provider | Hot swap with explicit cancel/drain/restart protocol |
| Factory holds network/connection pool resources | Manage readiness, ownership, and lifecycle before publishing/reclaiming |

## 13. Pre-Implementation Review Checklist

- [ ] Clearly determined whether variant changes occur **only at startup** or are required **at runtime**.
- [ ] Defined selection scope: process-wide, application, session, tenant, or task.
- [ ] Configuration is validated and mapped to an appropriate `ConcreteFactory` at the composition root.
- [ ] Clients use the Abstract Factory interface and do not pick individual concrete products themselves.
- [ ] With runtime switching, one workflow holds **the same factory snapshot** from start to finish.
- [ ] Variant state is published consistently, avoiding separate theme and factory variables that could diverge.
- [ ] Defined how previously created products, widgets, and tasks are handled on switch.
- [ ] If the factory owns resources, there is a strategy for initialization, health/readiness, and release once no consumers remain.
- [ ] Tests cover invalid config, old/new snapshots, product compatibility, and behavior at switch boundaries.
- [ ] Avoid building complex hot-swap machinery if configuration only changes on restart.

**Remember:** Abstract Factory helps guarantee that one factory creates **a consistent product family**, but **it does not decide for you when the application is allowed to swap factories**. When chosen only at startup, the structure is simple and the factory is stable. When switching at runtime, define the effective boundary, keep one factory per task, publish snapshots safely, and handle old products/resources properly. Only when those rules are explicit does switching between Concrete Factories avoid the risk of mixing product families.
