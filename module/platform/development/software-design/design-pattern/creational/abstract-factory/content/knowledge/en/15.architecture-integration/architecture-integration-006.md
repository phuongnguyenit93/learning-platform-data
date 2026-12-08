# Passing Configuration and Shared Dependencies Without Turning the Factory into a Service Locator

**Abstract Factory** is a creational design pattern that uses a single contract to create **products belonging to the same family**. For example, an application supports two UI families, Light and Dark; each family has a matching Button and Checkbox. In real systems, creating these products often also requires **configuration** (accent color, theme, locale) and **shared dependencies** (a clock, event-recording service, cache, or infrastructure connection).

In the **Architecture Integration** chapter, the issue is not whether an object can be passed into a constructor. The issue is **whether the path of dependencies is explicit and controllable**. If every factory is allowed to look up arbitrary services from a global container, Abstract Factory can gradually turn into a **Service Locator**: code hides what it needs and becomes hard to test in isolation.

This lesson shows how to place configuration and dependencies in the **composition root**, pass them explicitly via concrete factory constructors, share them appropriately among same-family products, and distinguish product-creation responsibility from service-lookup responsibility.

## 1. The Integration Problem: One Product Family, Multiple Inputs

Suppose `SettingsScreen` consists of two **product types**:

- **Button**: displays a button and handles press actions.
- **Checkbox**: displays a checkbox and handles toggle actions.

The application supports two **product families**:

| Family | Button | Checkbox | Display rule |
| --- | --- | --- | --- |
| Light | LightButton | LightCheckbox | Light background, dark text |
| Dark | DarkButton | DarkCheckbox | Dark background, light text |

Besides UI style, both Button and Checkbox need to share three values:

| Input | Role | Where it should be decided |
| --- | --- | --- |
| **UiConfig** | Selected theme and accent color | Read/validated in the composition root |
| **Clock** | Provides the timestamp when recording actions | Created or obtained from infrastructure in the composition root |
| **EventSink** | Records interaction events to the configured destination | Implementation wired in the composition root |

**UiConfig is configuration data**; **Clock and EventSink are service dependencies**. This distinction matters: configuration is typically **read and validated once**, whereas service dependencies may have their own lifecycles and need to be shared or closed in the right place.

### A Common Problematic Organization

A concrete factory opens config files, creates a clock, looks up a logger itself, and repeats that every time someone requests a Button:

~~~java
// Pseudocode illustrating a design to avoid.
Button createButton() {
    String theme = GlobalSettings.get("ui.theme");
    EventSink sink = ServiceLocator.get(EventSink.class);
    Clock clock = ServiceLocator.get(Clock.class);
    return makeButton(theme, clock, sink);
}
~~~

What is being hidden? The factory's signature does not reveal that it needs a Clock, EventSink, or which configuration it requires. A unit test cannot supply fake dependencies through a clear API; mutating global state can affect other screens. Furthermore, the factory is taking on the responsibility of **choosing infrastructure services** on top of **creating a product family**.

In the following sections, all inputs are assembled first and then passed explicitly into the factory.

## 2. Responsibility Boundaries Between Composition Root, Factory, and Client

**The composition root** is the top-level place that wires objects for an execution scope, such as the `main()` method, the application's dependency injection configuration, or a request entry point. Here, the application is allowed to know the concrete classes to select.

~~~mermaid
flowchart TB
    Source["Arguments / config file"] --> Root["Composition root"]
    Root --> Config["Validated UiConfig"]
    Root --> Clock["Clock"]
    Root --> Sink["EventSink"]
    Root --> Select["Select LightGuiFactory or DarkGuiFactory"]
    Config --> Select
    Clock --> Select
    Sink --> Select
    Select --> Contract["GuiFactory"]
    Contract --> Screen["SettingsScreen"]
    Select --> Button["Same-family Button"]
    Select --> Checkbox["Same-family Checkbox"]
    Button --> Screen
    Checkbox --> Screen
~~~

The diagram shows **the allocation and dependency-passing flow**; it does not imply every object can fetch arbitrary dependencies from the composition root itself.

Each component has a specific responsibility:

1. **Composition root:** reads and validates configuration; selects the family; creates/obtains infrastructure dependencies; decides sharing scope and lifecycle ownership.
2. **Abstract factory (`GuiFactory`):** declares product-creation operations by **type**, such as `createButton()` and `createCheckbox()`.
3. **Concrete factory:** receives what it genuinely needs via constructor; uses them to create variants belonging to **one family**.
4. **Concrete product:** receives configuration already translated into needed data and the services it uses; does not look up services in a container itself.
5. **Client (`SettingsScreen`):** depends only on GuiFactory, Button, and Checkbox; does not need to know the concrete theme or where EventSink is created.

This way, replacing `LightGuiFactory` with `DarkGuiFactory` affects only the wiring step. Dependencies serving multiple products are still allocated deliberately, and client code contains no service-lookup logic.

## 3. Passing Configuration as Meaningful Typed Values

A factory needs to understand **values relevant to product creation**; it does not necessarily need to read `System.getProperty`, YAML, JSON, or environment variables directly.

For example, UI configuration containing **theme** and **accentColor**:

~~~java
enum Theme {
    LIGHT, DARK
}

final class UiConfig {
    final Theme theme;
    final String accentColor;

    UiConfig(Theme theme, String accentColor) {
        this.theme = java.util.Objects.requireNonNull(theme, "theme");
        String accent = java.util.Objects.requireNonNull(
                accentColor, "accentColor").trim();
        if (accent.isEmpty()) {
            throw new IllegalArgumentException("accentColor is empty");
        }
        this.accentColor = accent;
    }
}
~~~

This is an **immutable value object**: no setters; input data is validated upon construction. In a real project, you can use a record if the Java version allows it, or a configuration-binding library. The core rule remains **translating external data into a typed, validated configuration contract**.

A Light factory can convert `UiConfig` into a `Palette` with matching background and foreground colors, then share **the same immutable Palette** with both Button and Checkbox. Only the parameters that products actually need reach the products.

### Why Not Pass One Giant Object Holding All Configurations?

If you pass a huge `Map<String, Object>` or the entire application-wide configuration object into every product, they may accidentally depend on unrelated keys. A change in another module could then affect the UI.

Prefer:

- **Domain-specific configuration** like `UiConfig` or `Palette`, with concrete fields.
- **Immutable values** so products within a family do not observe unexpected configuration changes at runtime.
- **Early validation** of required values and unsupported combinations.

If the theme must change while the application is running, define an explicit process to **recreate the factory/products** or update state. Mutating a configuration variable does not automatically turn already-created Light Buttons into Dark ones.

## 4. Passing Shared Dependencies via Constructor Injection

For services like `Clock` or `EventSink`, the concrete factory should declare its dependencies **once** in its constructor:

~~~java
// Conceptual code: Palette, Clock, and EventSink types are declared elsewhere.
final class LightGuiFactory implements GuiFactory {
    private final Palette palette;
    private final Clock clock;
    private final EventSink events;

    LightGuiFactory(UiConfig config, Clock clock, EventSink events) {
        if (config.theme != Theme.LIGHT) {
            throw new IllegalArgumentException("Factory theme mismatch");
        }
        this.palette = Palette.forLight(config.accentColor);
        this.clock = java.util.Objects.requireNonNull(clock);
        this.events = java.util.Objects.requireNonNull(events);
    }

    public Button createButton() {
        return new LightButton(palette, clock, events);
    }

    public Checkbox createCheckbox() {
        return new LightCheckbox(palette, clock, events);
    }
}
~~~

The snippet above outlines the structure; a compilable, standalone runnable Java version is in Section 5.

**Key point:** the factory **does not create a new EventSink on every `createButton()` call**. It reuses the already-allocated object shared according to the scope decided by the composition root.

This brings benefits:

- **Consistency:** products from the same factory use the same configuration set and the same event sink.
- **Testability:** substituting `EventSink` or `Clock` with fake versions is straightforward via the constructor.
- **Lifecycle management:** the creator of the service controls when resources are opened and closed.
- **Readability:** anyone looking at the constructor immediately sees what the factory depends on.

**Not every dependency has to be a singleton.** A shared Clock usually suits many products, whereas a transactional connection or an object holding per-request state may need a shorter scope. The rule is **sharing appropriately based on lifecycle and concurrency safety**, not defaulting to process-wide sharing.

## 5. Complete Java Example: Config + Clock + EventSink

The example below runs in **a single `Main.java` file**, uses no external libraries, and is compatible with Java 8 and above. To make output easy to compare, `Clock.fixed` uses a fixed instant; in a real system, the composition root can supply `Clock.systemUTC()`.

~~~java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Locale;
import java.util.Objects;

public class Main {
    enum Theme {
        LIGHT, DARK
    }

    // UI-domain configuration, immutable after creation.
    static final class UiConfig {
        final Theme theme;
        final String accentColor;

        UiConfig(Theme theme, String accentColor) {
            this.theme = Objects.requireNonNull(theme, "theme");
            String accent = Objects.requireNonNull(
                    accentColor, "accentColor").trim();
            if (accent.isEmpty()) {
                throw new IllegalArgumentException("Accent color must not be empty");
            }
            this.accentColor = accent;
        }
    }

    static final class Palette {
        final String background;
        final String foreground;
        final String accent;

        Palette(String background, String foreground, String accent) {
            this.background = Objects.requireNonNull(background);
            this.foreground = Objects.requireNonNull(foreground);
            this.accent = Objects.requireNonNull(accent);
        }
    }

    // Infrastructure service replaceable in tests.
    interface EventSink {
        void record(String action, Instant at);
    }

    static final class ConsoleEventSink implements EventSink {
        @Override
        public void record(String action, Instant at) {
            System.out.println("AUDIT " + at + " " + action);
        }
    }

    // Abstract Products: client does not need to know Light or Dark.
    interface Button {
        String render();
        void press();
    }

    interface Checkbox {
        String render();
        void toggle();
    }

    // Abstract Factory only declares the product types to create.
    interface GuiFactory {
        Button createButton();
        Checkbox createCheckbox();
    }

    // Light family: each product receives dependencies explicitly.
    static final class LightButton implements Button {
        private final Palette palette;
        private final Clock clock;
        private final EventSink events;

        LightButton(Palette palette, Clock clock, EventSink events) {
            this.palette = Objects.requireNonNull(palette);
            this.clock = Objects.requireNonNull(clock);
            this.events = Objects.requireNonNull(events);
        }

        @Override
        public String render() {
            return "[Light] Button bg=" + palette.background
                    + " fg=" + palette.foreground
                    + " accent=" + palette.accent;
        }

        @Override
        public void press() {
            events.record("light.button.press", clock.instant());
        }
    }

    static final class LightCheckbox implements Checkbox {
        private final Palette palette;
        private final Clock clock;
        private final EventSink events;

        LightCheckbox(Palette palette, Clock clock, EventSink events) {
            this.palette = Objects.requireNonNull(palette);
            this.clock = Objects.requireNonNull(clock);
            this.events = Objects.requireNonNull(events);
        }

        @Override
        public String render() {
            return "[Light] Checkbox bg=" + palette.background
                    + " fg=" + palette.foreground
                    + " accent=" + palette.accent;
        }

        @Override
        public void toggle() {
            events.record("light.checkbox.toggle", clock.instant());
        }
    }

    // Dark family: different variant, same product interfaces.
    static final class DarkButton implements Button {
        private final Palette palette;
        private final Clock clock;
        private final EventSink events;

        DarkButton(Palette palette, Clock clock, EventSink events) {
            this.palette = Objects.requireNonNull(palette);
            this.clock = Objects.requireNonNull(clock);
            this.events = Objects.requireNonNull(events);
        }

        @Override
        public String render() {
            return "[Dark] Button bg=" + palette.background
                    + " fg=" + palette.foreground
                    + " accent=" + palette.accent;
        }

        @Override
        public void press() {
            events.record("dark.button.press", clock.instant());
        }
    }

    static final class DarkCheckbox implements Checkbox {
        private final Palette palette;
        private final Clock clock;
        private final EventSink events;

        DarkCheckbox(Palette palette, Clock clock, EventSink events) {
            this.palette = Objects.requireNonNull(palette);
            this.clock = Objects.requireNonNull(clock);
            this.events = Objects.requireNonNull(events);
        }

        @Override
        public String render() {
            return "[Dark] Checkbox bg=" + palette.background
                    + " fg=" + palette.foreground
                    + " accent=" + palette.accent;
        }

        @Override
        public void toggle() {
            events.record("dark.checkbox.toggle", clock.instant());
        }
    }

    // Concrete factories: hold a wired set of inputs.
    static final class LightGuiFactory implements GuiFactory {
        private final Palette palette;
        private final Clock clock;
        private final EventSink events;

        LightGuiFactory(UiConfig config, Clock clock, EventSink events) {
            Objects.requireNonNull(config, "config");
            if (config.theme != Theme.LIGHT) {
                throw new IllegalArgumentException("LIGHT configuration required");
            }
            this.palette = new Palette("white", "black", config.accentColor);
            this.clock = Objects.requireNonNull(clock, "clock");
            this.events = Objects.requireNonNull(events, "events");
        }

        @Override
        public Button createButton() {
            return new LightButton(palette, clock, events);
        }

        @Override
        public Checkbox createCheckbox() {
            return new LightCheckbox(palette, clock, events);
        }
    }

    static final class DarkGuiFactory implements GuiFactory {
        private final Palette palette;
        private final Clock clock;
        private final EventSink events;

        DarkGuiFactory(UiConfig config, Clock clock, EventSink events) {
            Objects.requireNonNull(config, "config");
            if (config.theme != Theme.DARK) {
                throw new IllegalArgumentException("DARK configuration required");
            }
            this.palette = new Palette("black", "white", config.accentColor);
            this.clock = Objects.requireNonNull(clock, "clock");
            this.events = Objects.requireNonNull(events, "events");
        }

        @Override
        public Button createButton() {
            return new DarkButton(palette, clock, events);
        }

        @Override
        public Checkbox createCheckbox() {
            return new DarkCheckbox(palette, clock, events);
        }
    }

    // Client requests the product suite only through the abstract factory.
    static final class SettingsScreen {
        private final Button button;
        private final Checkbox checkbox;

        SettingsScreen(GuiFactory factory) {
            Objects.requireNonNull(factory, "factory");
            button = Objects.requireNonNull(
                    factory.createButton(), "button");
            checkbox = Objects.requireNonNull(
                    factory.createCheckbox(), "checkbox");
        }

        String render() {
            return button.render() + System.lineSeparator()
                    + checkbox.render();
        }

        void simulateInteraction() {
            button.press();
            checkbox.toggle();
        }
    }

    private static Theme parseTheme(String text) {
        String value = Objects.requireNonNull(text, "theme")
                .trim().toLowerCase(Locale.ROOT);
        if ("light".equals(value)) {
            return Theme.LIGHT;
        }
        if ("dark".equals(value)) {
            return Theme.DARK;
        }
        throw new IllegalArgumentException("Unsupported theme: " + text);
    }

    // Composition root: implementations and lifecycles are chosen only here.
    public static void main(String[] args) {
        if (args.length > 2) {
            throw new IllegalArgumentException(
                    "Usage: java Main [light|dark] [accentColor]");
        }

        Theme theme = args.length == 0
                ? Theme.LIGHT : parseTheme(args[0]);
        String accent = args.length < 2 ? "blue" : args[1];
        UiConfig config = new UiConfig(theme, accent);

        // Fix the time so the example has deterministic output.
        Clock clock = Clock.fixed(
                Instant.parse("2026-01-01T00:00:00Z"),
                ZoneOffset.UTC);
        EventSink events = new ConsoleEventSink();

        GuiFactory factory = config.theme == Theme.LIGHT
                ? new LightGuiFactory(config, clock, events)
                : new DarkGuiFactory(config, clock, events);

        SettingsScreen screen = new SettingsScreen(factory);
        System.out.println(screen.render());
        screen.simulateInteraction();
    }
}
~~~

### Compiling and Running

Save the code above to `Main.java` and use JDK 8 or higher:

~~~text
javac -encoding UTF-8 Main.java
java Main
~~~

Output:

~~~text
[Light] Button bg=white fg=black accent=blue
[Light] Checkbox bg=white fg=black accent=blue
AUDIT 2026-01-01T00:00:00Z light.button.press
AUDIT 2026-01-01T00:00:00Z light.checkbox.toggle
~~~

Switch theme and accent color via arguments alone:

~~~text
java Main dark cyan
~~~

Output:

~~~text
[Dark] Button bg=black fg=white accent=cyan
[Dark] Checkbox bg=black fg=white accent=cyan
AUDIT 2026-01-01T00:00:00Z dark.button.press
AUDIT 2026-01-01T00:00:00Z dark.checkbox.toggle
~~~

**What to observe:** `SettingsScreen` does not read startup arguments, does not know `ConsoleEventSink`, and has no `if` branch checking Light/Dark. Both products receive **the same Palette, Clock, and EventSink instances** forwarded by the factory; implementations of different families only change **how products are created and the UI rules**.

`Clock.fixed` is only for deterministic output in documentation. In a real environment, the composition root can use `Clock.systemUTC()`, a per-request Clock, or an externally supplied time service, depending on testing and operational needs.

## 6. How Does a Factory Differ from a Service Locator?

Both mechanisms can create or return objects, yet their **dependency contracts** differ:

| Criterion | Explicitly wired Abstract Factory | Service Locator |
| --- | --- | --- |
| **Purpose** | Creates a **related product suite** of the selected family | Looks up arbitrary services by key/type |
| **API** | `createButton()`, `createCheckbox()` by product type | `get(Class<T>)`, `resolve("name")`, ... |
| **Factory dependencies** | Visible in the constructor or typed configuration API | Can be hidden behind container calls |
| **What the client knows** | Product contracts and the injected factory | Client may need to know the locator and service keys |
| **Testability** | Pass fake Clock/EventSink/factory directly | Often requires configuring or mutating a global locator |
| **Scope of responsibility** | Creates a group of objects by a consistent rule | Manages/finds many services, prone to unbounded growth |

This describes the **common Service Locator form** when used as a hidden or global dependency. A **registry in the composition root** used to pick a factory is not automatically an anti-pattern. The problem arises when business code or concrete factories **are allowed to pull arbitrary dependencies** from a registry/container everywhere.

### Anti-Pattern Example: Factory Acting as a Service Locator

~~~java
// Pseudocode: not a standalone Java program.
final class ProblematicGuiFactory implements GuiFactory {
    public Button createButton() {
        Clock clock = GlobalServices.get(Clock.class);
        EventSink events = GlobalServices.get(EventSink.class);
        UiConfig config = GlobalServices.get(UiConfig.class);
        return new LightButton(
                Palette.forLight(config.accentColor), clock, events);
    }

    public Checkbox createCheckbox() {
        return GlobalServices.get(Checkbox.class);
    }
}
~~~

Here, `ProblematicGuiFactory` both hides Clock/EventSink/UiConfig and asks the container for an arbitrary Checkbox, **without proving it belongs to the Light family**. Testing the factory depends on application-wide service registration state; when a service is missing, the error only surfaces when calling `createButton()`.

In the better design, required inputs appear right in the constructor:

~~~java
// Signature illustration; the implementation is in the full example.
LightGuiFactory(UiConfig config, Clock clock, EventSink events);
~~~

This is a **constructor signature** for comparison, not a standalone Java statement. It helps code reviewers and DI tools identify dependencies before the factory starts creating products.

### Can a DI Container Be Used Together with Abstract Factory?

**Yes.** A DI container can instantiate Clock, EventSink, and UiConfig, then construct a concrete factory and inject it into SettingsScreen. If the family must be selected from configuration, the composition root can declare a **typed provider** method/configuration to build the appropriate factory.

Using a container in the **composition root** for wiring is a normal organizational choice. Inside business classes and concrete products, continue receiving **the exact dependencies each class needs**, rather than passing in the entire `ApplicationContext`, `Injector`, or a generic `ServiceProvider` and querying arbitrarily.

If a dependency must be created **on demand** (lazily) or multiple times, you can inject a small factory or a `Supplier<T>` of that specific type. Injecting a `Supplier<Connection>` strictly for creating connections **differs from** injecting a general locator capable of returning any service.

## 7. Choosing Scope and Lifecycle for Shared Dependencies

An object being "shared" does not mean **shared process-wide forever**. Tie sharing decisions to the true lifecycle of resources and products:

| Dependency or value | Typically sensible scope | What to control |
| --- | --- | --- |
| **Immutable UiConfig/Palette** | One factory or one configuration session | When configuration changes, recreate or follow an explicit update flow |
| **Stateless Clock** | Shared across multiple factories/products | Do not confuse a test fake Clock with production time sources |
| **EventSink/Logger** | Application-wide or domain-wide | Safety under concurrent calls; lifecycle and flushing |
| **Connection/Transaction** | Per request or per unit of work | Do not arbitrarily share stateful connections across threads and requests |
| **HTTP client or pool** | Application-wide if the implementation supports it | Configuration, resource ownership, and timely closing |
| **UserSession** | Per user session or request | Do not store in a singleton factory and leak user state |

If a factory holds a dependency created by the composition root, usually **the factory does not close that dependency on its own**; the lifecycle owner decides when to close it. Conversely, if the factory actually creates a resource it owns, the contract must specify release semantics (such as `AutoCloseable`) and the client must handle it properly.

### Scope Mismatch Bug

A singleton factory accidentally receives `RequestContext` (holding the current user) in its constructor, then lives long-term across all requests. The factory can retain stale request data or mix up information between users.

The fix is to **place the factory in the matching scope** or **pass the request context into a typed operation** if business logic requires it:

~~~java
// Illustrates an API creating request-dependent products.
interface RequestButtonFactory {
    Button createButton(RequestContext context);
}
~~~

This snippet only shows an **example signature**, not a complete program. `RequestContext` is a domain type to be defined in the application. Do not pass an entire container or a map holding all request data into the factory just to avoid describing dependencies.

## 8. Testing and Verifying Integration Boundaries

A good design lets you test two concerns independently:

1. **The factory creates the right family:** LightGuiFactory creates both LightButton and LightCheckbox with the same color rules; DarkGuiFactory creates Dark variants.
2. **Dependencies are forwarded properly:** both Button and Checkbox record events through the injected EventSink and use the supplied Clock.

In tests, you can use a `Clock.fixed` and a fake EventSink that appends events to a list instead of printing to the console:

~~~java
// Place inside the Main class of the example, or move interfaces to a shared API.
static final class RecordingEventSink implements EventSink {
    final java.util.List<String> events = new java.util.ArrayList<>();

    @Override
    public void record(String action, java.time.Instant at) {
        events.add(at + " " + action);
    }
}
~~~

When creating `LightGuiFactory(config, fixedClock, recordingSink)` and invoking `press()` and `toggle()`, the list must contain exactly two Light events with the expected timestamp. There is no need to modify global state or boot a full DI container to verify this behavior.

In multi-threaded applications, the fake above is **only for sequential tests**; `ArrayList` is not safe if multiple threads write concurrently. Choose fakes and real EventSinks suited to your concurrency model.

### Helpful Questions During Code Review

| Question | Good sign | Sign needing a fix |
| --- | --- | --- |
| Where does the factory get Clock/Logger from? | Constructor states dependencies clearly | Calls `GlobalServices.get(...)` inside creation methods |
| Who reads the config file? | Composition root or configuration module | Individual Buttons/Checkboxes read it themselves |
| Who chooses Light or Dark? | One wiring location with clear rules | Each client decides itself and mixes families |
| Do multiple products share the same configuration? | Factory passes the same validated Palette | Each product computes/reads colors itself and can diverge |
| Does the factory hold an overly broad lifecycle? | Scope matches the retained dependencies | Singleton holds user/request context |
| Can it be tested with fake dependencies? | Inject Clock/EventSink/factory directly | Tests must mutate a registry or global variables |
| Does the client know the container? | Client receives GuiFactory or needed products | Client calls `container.resolve(...)` in many places |

## 9. Design Variants Worth Considering

### 9.1. Using a Typed Dependency Group When Constructors Grow Too Long

When multiple dependencies **truly always travel together** in the same scope, they can be grouped into an object with clear fields, such as `UiRuntimeDependencies` containing `Clock` and `EventSink`. This does not automatically become a Service Locator if the group is **explicitly declared, strongly typed**, has no `get(Class<T>)` API, and holds only related components.

However, if the grouping object gradually accumulates dozens of unrelated services and every class receives the entire bundle, it turns into a **dependency bag** obscuring responsibilities. Prefer focused constructors for the small set of dependencies actually needed.

### 9.2. Factory Creating Multiple Products with Shared Information

In the example, Palette is created **once inside the concrete factory**, then passed to both Button and Checkbox. With immutable configuration data, this lets members of the family share **the same snapshot**.

If one product requires specific settings, the factory can build an appropriate value object for that product type. What matters is that **coordination rules stay in one place**, not that every product receives the exact same parameter list.

### 9.3. Multiple Configurations Coexisting

An application may open two windows, one Light and one Dark. In that case, the composition root can create **two distinct concrete factories** with separate `UiConfig` values, while still sharing Clock or EventSink if sharing is valid.

This is easy when there is no global singleton forcing each process to have only one theme. **One factory represents one family within a usage scope**, not necessarily a single factory across every screen.

### 9.4. Selecting a Factory from a Registry While Still Avoiding Service Locator

When adding more families, the composition root can use a registry mapping **theme ID → GuiFactory provider**. The registry exists solely to **select and construct the factory**; SettingsScreen still receives a concrete GuiFactory.

Do not let SettingsScreen receive a general registry and call `registry.get(EventSink.class)`, `registry.get(Clock.class)`, and so on. That changes the client's contract from "I need a factory to build a UI family" to "I can look up any service myself," making the architecture hard to control.

## 10. Common Mistakes

**Mistake 1 — Factory reads configuration on every product creation.** When values change between two calls, Button and Checkbox can carry two different snapshots. Read/validate configuration in the composition root and supply an appropriate immutable snapshot.

**Mistake 2 — Factory takes the whole DI container and resolves arbitrarily.** The constructor looks simple yet hides many dependencies; hard to test and prone to differing behavior across environments. Inject Clock, EventSink, or a narrowly typed factory/supplier directly.

**Mistake 3 — Creating expensive resources on every `createButton()`.** If every button opens a network connection or its own thread pool, cost and resource management escalate needlessly. Use a resource manager/pool supplied and managed under an appropriate scope.

**Mistake 4 — Making every dependency a singleton.** Objects holding user or transactional state should not be shared application-wide. Pick scopes based on lifecycle, concurrency safety, and resource ownership.

**Mistake 5 — Returning products from any arbitrary provider.** If the Light factory pulls any Checkbox from a locator, it might receive a Dark variant. Concrete factories must take responsibility for creating **a consistent product suite**, while enforcing any additional constraints needed.

**Mistake 6 — Putting theme selection inside the client.** Each SettingsScreen checking the theme and creating LightButton/DarkCheckbox loses the benefit of swapping families. Have the client receive a chosen GuiFactory passed from outside.

**Mistake 7 — Assuming having a DI container automatically means Abstract Factory is done right.** DI solves **dependency provisioning**, whereas Abstract Factory expresses rules for **creating related products**. Use DI to wire the factory, but still define product interfaces and per-family invariants.

## 11. Practice Exercises

**Exercise A — Replace real dependencies with fakes:** starting from `Main.java` in Section 5, write `RecordingEventSink` and use `Clock.fixed` with a different timestamp. Verify both Light products record events into the same sink with the exact timestamp without editing Button/Checkbox code.

**Exercise B — Extract theme selection:** move the Light/Dark selection logic into a function in the composition root taking UiConfig, Clock, and EventSink. Ensure SettingsScreen still neither receives nor queries a general service registry.

**Exercise C — Add the HighContrast family:** write HighContrastButton, HighContrastCheckbox, and HighContrastGuiFactory, passing the same explicit dependencies via constructor. Produce products with high-contrast colors while keeping both product interfaces and SettingsScreen unchanged.

**Exercise D — Review a Service Locator:** find calls like `GlobalServices.get(...)` in a self-made example. For each call, identify the dependency actually needed and update the constructor or factory signature to represent it. Explain how to substitute a fake in a unit test.

**Exercise E — Fix a scope mismatch:** suppose EventSink holds the current request's user ID. Analyze why a singleton LightGuiFactory should not hold an EventSink carrying the first request's state; design a per-request factory or pass a typed context to avoid accidental sharing.

## 12. Key Takeaways

- **The composition root** reads configuration, selects the family, and decides dependency lifecycles. Concrete factories focus on **creating related products**.
- **Typed, immutable configuration** ensures products use the same validated snapshot. **Constructor injection** keeps factory dependencies visible.
- **Shared dependencies** must be shared under the right scope. Do not automatically turn all resources into singletons or let each product allocate expensive resources.
- **Service Locator** typically exposes a generic service-lookup API and creates hidden dependencies; a **registry used in the composition root** or a DI container wiring objects is not automatically wrong.
- **Abstract Factory and DI complement each other**: DI supplies the needed dependencies, while Abstract Factory ensures members are created according to a product family's rules.

When integrating Abstract Factory into a large system, trace **the path of each dependency**. If you can point to where it is created, which API carries it into the factory, what scope shares it, and who closes it, the architecture will stay testable and avoid turning the factory into an unruly Service Locator.
