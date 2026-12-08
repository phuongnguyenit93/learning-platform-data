# Compile-Time Checkability vs. Runtime Configuration Errors

One reason to use **Dependency Injection (DI)** in Java is to make relationships between objects explicit and verifiable. However, **when verification happens** is a major design tradeoff: the compiler can catch many type and constructor signature errors, whereas assembly decisions driven by configuration, registries, providers, or DI containers may only be verified **when the application starts up or when a dependency is requested**.

Suppose `BookingService` needs a `ReceiptSink`. The line `new BookingService(new EmailReceiptSink(), clock)` can be checked immediately by Java at compile time for type compatibility. By contrast, if the application reads `delivery.mode=email` and asks a container to locate the matching implementation, the Java compiler generally **cannot prove** that the deployment environment has exactly one matching binding, that the factory returns a valid object, or that the email server is running.

This lesson belongs to the **Design Tradeoffs** chapter of the **DEPENDENCY_INJECTION** module. We will distinguish **type safety** from **wiring/configuration validity**, compare **constructor injection**, **composition roots**, **Inversion of Control (IoC)**, and DI containers; explore how to surface errors earlier without losing configuration flexibility; and then practice and test in **plain Java**.

## 1. What does the compiler check, and what lies beyond its reach?

The Java compiler checks information available from **source code and static types**:

- Does a constructor call have the right parameter count, types, and visibility?
- Does a class implement the interface contract it declares?
- Is a reference of type `ReceiptSink` passed where `ReceiptSink` is required?
- Does a method call exist on the declared type and accept matching arguments?

For instance, given the contract:

```java
interface ReceiptSink {
    void send(String message);
}

final class BookingService {
    private final ReceiptSink sink;

    BookingService(ReceiptSink sink) {
        this.sink = java.util.Objects.requireNonNull(sink, "sink");
    }
}
```

the following lines **intentionally do not compile**:

```java
// COUNTER-EXAMPLE LINES, DO NOT PUT IN THE PRACTICE FILE:
new BookingService();             // Error: missing required parameter.
new BookingService(new Object()); // Error: Object is not ReceiptSink.
// sink.send(42);                 // Error: send(...) requires String.
```

Java rejects those calls before execution. This is a substantial benefit of **explicitly typed constructor injection**: required dependencies appear in the signature, and callers must supply type-compatible arguments.

However, the compiler **does not guarantee** objects are non-null. `new BookingService(null)` still compiles because `null` is compatible with reference types; `Objects.requireNonNull` rejects that value **at runtime**. Nor can the compiler prove that a `ReceiptSink` will send successfully over the network, is thread-safe, has a valid lifecycle, or obeys every business invariant.

### 1.1. Separating two concepts

| Concept | Practical question | Example |
| --- | --- | --- |
| **Type safety** | Does the object have the right type and use the right API? | `ReceiptSink` has method `send(String)` |
| **Wiring validity** | Is the right matching instance supplied to the consumer in this environment? | Config `EMAIL` finds exactly one registered adapter |
| **Configuration validity** | Are configuration values valid and complete? | `delivery.mode` is one of the supported choices |
| **Lifecycle validity** | Is the instance still alive and used within its proper scope? | Do not close a shared client before consumers finish |
| **Runtime behavior** | Does the component work properly with external resources? | Real email gateway accepts and processes requests |

Many errors in the last four groups can only be detected when **real configuration and runtime state** are known. A DI container does not magically let the compiler know configuration values that only exist after packaging or deployment.

## 2. Points where errors can be detected in a DI application

There are not just "compile time" and "business execution." There are multiple checkpoints:

```mermaid
flowchart LR
    Code["Java code"] --> Compile["Compile"]
    Compile --> Build["Build / static graph check, if any"]
    Build --> Startup["Startup and config validation"]
    Startup --> Resolve["Bean / factory / provider resolution"]
    Resolve --> Request["Request handling"]
    Request --> Outside["External resources: DB / HTTP"]
```

| Error | Earliest feasible detection point | Why |
| --- | --- | --- |
| Missing constructor arg or wrong type | **Compile time** | Complete type info exists in source |
| Missing binding in statically generated graph | **Build/compile time**, if the tool validates the full graph | Graph is known at build time |
| Value `delivery.mode=unknown` | **Startup** during parsing/validation | Value is only supplied by environment |
| No sender registered for selected mode | **Startup/resolution** | Registry is built from runtime config |
| Two beans eligible at an injection point | **Graph check:** build, deployment, or startup depending on tool | Qualifier/selection policy must be applied |
| Factory returns `null` or throws | **When factory is invoked** | Factory body executes at runtime |
| Provider invoked for the first time in a request | **Potentially delayed until first request** | Dependency is created lazily |
| DB connection fails | **During connection check or DB usage** | External system state changes over time |
| Shared bean closed early by a consumer | **Runtime or lifecycle tests** | Validity depends on usage order and ownership |

**Fail fast** is the strategy of shifting checkable errors to the earliest reasonable point. It does not turn external resource failures into compile errors. For example, an application can check DB connectivity at startup, yet the DB can still drop connections later.

### 2.1. Path from manual DI to a container

**Explicit manual wiring:**

```java
ReceiptSink sink = new ConsoleReceiptSink();
BookingService service = new BookingService(sink);
```

The compiler knows the types and signatures, while the **composition root** author decides which instance is supplied. This snippet involves no dynamic config selection.

**Dynamic registry/factory:**

```java
ReceiptSink sink = registry.resolve(modeFromConfig);
BookingService service = new BookingService(sink);
```

The compiler knows `resolve(...)` returns `ReceiptSink` and the constructor accepts `ReceiptSink`, yet **cannot deduce that the registry will hold a binding for `modeFromConfig` in every deployment**. This is a runtime verification boundary.

**DI container:**

A container can accept declarations of types, qualifiers, producers, scopes, or registration conditions. Some tools **generate graphs and validate at build time**, while other containers **resolve at deployment, startup, or bean request time**. Do not claim "annotations mean all DI errors are caught at compile time" or "all DI errors can only surface on an HTTP request." Detection time depends on the **tool, version, initialization mode, and dependency characteristics**.

## 3. Tradeoff between static wiring and flexible configuration

A small system with one stable implementation rarely needs dynamic adapter selection. An explicitly written composition root shows the reader immediately what the graph looks like.

When a system deploys across multiple environments, tenants, plugins, or conditional adapters, **selecting implementations via configuration** brings flexibility, at the cost of a new class of failures: **a valid configuration value does not guarantee a valid registration**.

| Approach | Benefits | Costs and risks |
| --- | --- | --- |
| Constructor injection and explicit `new` at root | Graph is easy to see, compiler catches type/signature errors, minimal hidden mechanics | Code/wiring edits needed to swap variants; large graphs need module organization |
| Custom typed factory | Creation rules have clear names; independently injectable and testable | Can fail when called; must manage instances, errors, and ownership |
| Key/config-based registry | Single build supports multiple variants, extensible | Missing/duplicate keys, bad configs, wrong adapter selected |
| Runtime-configured DI container | Supports bindings, qualifiers, scopes, lifecycles, and graph automation | Must verify discovery, bean conflicts, initialization conditions, and lazy failures |
| Build/compile-time graph-checking DI tool | Catches missing/invalid bindings early for determinable graphs | Less flexible for fully dynamic runtime graphs; does not eliminate I/O/config errors |

Neither extreme always wins. **Early checks** reduce deployment failures, while **dynamic selection** adapts to configuration without editing source code. The goal is to keep **types and contracts clear**, then add validation for information that only exists at runtime.

### 3.1. A typed registry can still be misconfigured

Suppose a registry uses `Map<DeliveryMode, Supplier<ReceiptSink>>`. Generics ensure registered factories have compatible return types; Java rejects an incompatible `Supplier<UnrelatedType>`. Yet the compiler does not know:

- How many keys are registered at startup?
- Did two modules register the same `EMAIL` key?
- Which key does the production config file pick?
- Does the factory throw an exception or return `null`?
- Does the factory return an already-closed instance or one with the wrong scope?

That is why **type-safe registries** and **runtime validation** are **complementary** layers of protection, not substitutes for one another.

## 4. Plain Java example: one consumer, two composition styles

Let us build `OrderService`, which sends a receipt notification after confirming an order. The service only needs `ReceiptSink` and `Clock`. There are two assembly points:

1. `composeExplicit(...)`: Caller passes a **pre-selected `ReceiptSink` instance**.
2. `composeFromConfiguration(...)`: Caller passes a `delivery.mode` string and a registry; the composition root parses the mode, picks the factory, creates the instance, and injects it.

Both approaches keep `OrderService` independent of the registry and configuration source.

```mermaid
flowchart TB
    subgraph Direct["Explicit wiring"]
        Chosen["ReceiptSink instance"] --> S1["OrderService"]
        Fixed1["Clock"] --> S1
    end
    subgraph Dynamic["Configuration-driven wiring"]
        Value["delivery.mode = memory"] --> Parse["Parse DeliveryMode"]
        Parse --> Registry["SinkRegistry"]
        Registry --> Factory["Selected factory"]
        Factory --> Sink["ReceiptSink instance"]
        Sink --> S2["OrderService"]
        Fixed2["Clock"] --> S2
    end
```

Save the following program as **`WiringTradeoffExample.java`**. It uses JDK 11 or later and requires no DI container or external libraries:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.EnumMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.function.Supplier;

public final class WiringTradeoffExample {
    private WiringTradeoffExample() {}

    public enum DeliveryMode {
        MEMORY, CONSOLE
    }

    public interface ReceiptSink {
        void send(String message);
    }

    public static final class RecordingReceiptSink implements ReceiptSink {
        private final List<String> messages = new ArrayList<>();

        @Override
        public void send(String message) {
            messages.add(Objects.requireNonNull(message, "message"));
        }

        public List<String> messages() {
            return List.copyOf(messages);
        }
    }

    public static final class ConsoleReceiptSink implements ReceiptSink {
        @Override
        public void send(String message) {
            System.out.println("Console: " + message);
        }
    }

    // Consumer knows only typed contracts, not the registry.
    public static final class OrderService {
        private final ReceiptSink sink;
        private final Clock clock;

        public OrderService(ReceiptSink sink, Clock clock) {
            this.sink = Objects.requireNonNull(sink, "sink");
            this.clock = Objects.requireNonNull(clock, "clock");
        }

        public String confirm(String orderId) {
            if (orderId == null || orderId.trim().isEmpty()) {
                throw new IllegalArgumentException(
                    "orderId must not be blank");
            }

            String receipt =
                "receipt:" + orderId + "@" + clock.instant();
            sink.send(receipt);
            return receipt;
        }
    }

    // A simple typed registry: mode -> factory.
    public static final class SinkRegistry {
        private final Map<DeliveryMode, Supplier<? extends ReceiptSink>>
            factories = new EnumMap<>(DeliveryMode.class);

        public void bind(
                DeliveryMode mode,
                Supplier<? extends ReceiptSink> factory) {
            Objects.requireNonNull(mode, "mode");
            Objects.requireNonNull(factory, "factory");

            if (factories.putIfAbsent(mode, factory) != null) {
                throw new IllegalArgumentException(
                    "Duplicate binding for " + mode);
            }
        }

        public ReceiptSink resolve(DeliveryMode mode) {
            Objects.requireNonNull(mode, "mode");
            Supplier<? extends ReceiptSink> factory = factories.get(mode);

            if (factory == null) {
                throw new IllegalStateException(
                    "Missing binding for " + mode);
            }
            return Objects.requireNonNull(
                factory.get(),
                "Factory returned null for " + mode);
        }
    }

    public static final class AppGraph {
        public final OrderService orders;
        public final ReceiptSink sink;
        public final DeliveryMode mode;

        private AppGraph(
                OrderService orders,
                ReceiptSink sink,
                DeliveryMode mode) {
            this.orders = orders;
            this.sink = sink;
            this.mode = mode;
        }
    }

    // Option A: compiler verifies parameter types at the wiring point.
    public static OrderService composeExplicit(
            ReceiptSink sink, Clock clock) {
        return new OrderService(sink, clock);
    }

    // Config value is only known when the application runs.
    public static DeliveryMode parseMode(String rawValue) {
        if (rawValue == null || rawValue.trim().isEmpty()) {
            throw new IllegalArgumentException(
                "delivery.mode is required");
        }

        String normalized = rawValue.trim().toUpperCase(Locale.ROOT);
        try {
            return DeliveryMode.valueOf(normalized);
        } catch (IllegalArgumentException error) {
            throw new IllegalArgumentException(
                "Unsupported delivery.mode: " + rawValue, error);
        }
    }

    // Option B: validate configuration first, then find binding and create instance.
    public static AppGraph composeFromConfiguration(
            String rawMode,
            SinkRegistry registry,
            Clock clock) {
        Objects.requireNonNull(registry, "registry");
        Objects.requireNonNull(clock, "clock");

        DeliveryMode mode = parseMode(rawMode);
        ReceiptSink sink = registry.resolve(mode);
        return new AppGraph(new OrderService(sink, clock), sink, mode);
    }

    public static void main(String[] args) {
        Clock clock = Clock.fixed(
            Instant.parse("2026-01-10T10:15:30Z"), ZoneOffset.UTC);

        // A: Pass pre-built object with explicit type.
        RecordingReceiptSink directSink = new RecordingReceiptSink();
        OrderService direct = composeExplicit(directSink, clock);
        direct.confirm("OD-100");
        System.out.println("Direct: " + directSink.messages());

        // B: Select factory from configuration value.
        SinkRegistry registry = new SinkRegistry();
        registry.bind(DeliveryMode.CONSOLE, ConsoleReceiptSink::new);
        registry.bind(DeliveryMode.MEMORY, RecordingReceiptSink::new);

        AppGraph chosen =
            composeFromConfiguration("memory", registry, clock);
        chosen.orders.confirm("OD-200");
        System.out.println("Mode: " + chosen.mode);
        System.out.println(
            "Adapter: " + chosen.sink.getClass().getSimpleName());
        System.out.println("Selected: "
            + ((RecordingReceiptSink) chosen.sink).messages());
    }
}
```

Compile and run:

```bash
javac WiringTradeoffExample.java
java WiringTradeoffExample
```

Expected output:

```text
Direct: [receipt:OD-100@2026-01-10T10:15:30Z]
Mode: MEMORY
Adapter: RecordingReceiptSink
Selected: [receipt:OD-200@2026-01-10T10:15:30Z]
```

In `main()`, casting to `RecordingReceiptSink` serves only to **observe demo output** since the mode was explicitly set to `memory`. `OrderService` never needs to cast or know concrete adapters; the business class depends solely on `ReceiptSink`. In real systems, avoid casting down to implementations inside business logic to access specific behaviors.

### 4.1. What the compiler actually guarantees in the example

Java requires the arguments of `composeExplicit(...)` to be compatible with `ReceiptSink` and `Clock`. The registry also accepts only a `Supplier` whose return type is compatible with `ReceiptSink`. If `ReceiptSink.send(...)` is renamed, un-updated implementations or callers are caught at compile time.

Yet both `composeExplicit(...)` and `composeFromConfiguration(...)` can still receive `null` at runtime; the constructor uses `Objects.requireNonNull` to reject it early. Any class implementing `ReceiptSink` satisfies Java's type system, yet **the implementation's behavior** can still fail or violate the contract.

### 4.2. New failure points when using a registry

`composeFromConfiguration(...)` executes three steps **that can fail at runtime**:

1. `parseMode(rawMode)`: rejects blank or unsupported modes.
2. `registry.resolve(mode)`: rejects valid modes with no binding.
3. `factory.get()`: may throw during instantiation or return `null`; the example catches `null` at graph construction.

`SinkRegistry.bind(...)` also rejects duplicate registrations for the same `DeliveryMode` instead of silently overwriting. That is a **fail-fast** policy implemented by the composition root/registry; it is **not an automatic property of `EnumMap`**.

Without validation, a missing binding could surface much later as a `NullPointerException` inside business logic, far harder to diagnose than `Missing binding for MEMORY` at startup.

### 4.3. Registering a factory does not mean an instance is created

`registry.bind(MEMORY, RecordingReceiptSink::new)` only stores a capability to instantiate. Registration itself does not invoke `RecordingReceiptSink`'s constructor; instantiation happens when `resolve(MEMORY)` runs. If `MEMORY` is not chosen, its factory may never run.

This is another tradeoff: dynamic configuration can avoid creating unused components, yet a bug inside an unselected factory may **go undetected at startup**. If the system needs to verify all profiles/bindings, you need separate graph checks per choice or pre-use validation tooling.

## 5. Plain Java tests: deliberately identifying failure points

Let us write a framework-free test suite distinguishing type errors that fail to compile from configuration errors **only observable at runtime**. The intentionally ill-typed snippets from Section 1 are omitted from this test file because non-compilable code cannot sit inside a program intended to run cleanly.

Save the following code as **`WiringTradeoffCheck.java`** in the same directory as `WiringTradeoffExample.java`:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;

public final class WiringTradeoffCheck {
    private static final Clock FIXED_CLOCK = Clock.fixed(
        Instant.parse("2026-01-10T10:15:30Z"), ZoneOffset.UTC);

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    private static void expectFailure(
            Runnable action,
            Class<? extends Throwable> expectedType,
            String messageFragment) {
        try {
            action.run();
        } catch (Throwable error) {
            if (expectedType.isInstance(error)
                    && error.getMessage() != null
                    && error.getMessage().contains(messageFragment)) {
                return;
            }
            throw new AssertionError(
                "Unexpected failure: " + error, error);
        }
        throw new AssertionError(
            "Expected failure containing: " + messageFragment);
    }

    private static void typedCompositionUsesProvidedInstance() {
        WiringTradeoffExample.RecordingReceiptSink sink =
            new WiringTradeoffExample.RecordingReceiptSink();
        WiringTradeoffExample.OrderService service =
            WiringTradeoffExample.composeExplicit(sink, FIXED_CLOCK);
        String result = service.confirm("OD-TYPED");

        check(result.equals(
                "receipt:OD-TYPED@2026-01-10T10:15:30Z"),
              "Service must use injected Clock");
        check(sink.messages().equals(List.of(result)),
              "Service must use the instance provided by caller");
    }

    private static void dynamicConfigurationSelectsOnlyOneFactory() {
        AtomicInteger selectedCalls = new AtomicInteger();
        AtomicInteger unusedCalls = new AtomicInteger();
        WiringTradeoffExample.RecordingReceiptSink memory =
            new WiringTradeoffExample.RecordingReceiptSink();
        WiringTradeoffExample.SinkRegistry registry =
            new WiringTradeoffExample.SinkRegistry();

        registry.bind(WiringTradeoffExample.DeliveryMode.MEMORY, () -> {
            selectedCalls.incrementAndGet();
            return memory;
        });
        registry.bind(WiringTradeoffExample.DeliveryMode.CONSOLE, () -> {
            unusedCalls.incrementAndGet();
            return message -> {};
        });

        check(selectedCalls.get() == 0 && unusedCalls.get() == 0,
              "Binding must not create objects by itself");

        WiringTradeoffExample.AppGraph graph =
            WiringTradeoffExample.composeFromConfiguration(
                "memory", registry, FIXED_CLOCK);
        check(graph.mode == WiringTradeoffExample.DeliveryMode.MEMORY,
              "Wrong mode selected");
        check(graph.sink == memory, "Selected factory must be used");
        check(selectedCalls.get() == 1 && unusedCalls.get() == 0,
              "Only chosen factory should be invoked once");

        graph.orders.confirm("OD-DYNAMIC");
        check(memory.messages().size() == 1,
              "Selected adapter must observe service's call");
    }

    private static void invalidModeFailsBeforeFactoryCreation() {
        AtomicInteger creates = new AtomicInteger();
        WiringTradeoffExample.SinkRegistry registry =
            new WiringTradeoffExample.SinkRegistry();
        registry.bind(WiringTradeoffExample.DeliveryMode.MEMORY, () -> {
            creates.incrementAndGet();
            return message -> {};
        });
        expectFailure(
            () -> WiringTradeoffExample.composeFromConfiguration(
                "unknown", registry, FIXED_CLOCK),
            IllegalArgumentException.class, "Unsupported delivery.mode");
        expectFailure(
            () -> WiringTradeoffExample.composeFromConfiguration(
                " ", registry, FIXED_CLOCK),
            IllegalArgumentException.class, "delivery.mode is required");
        check(creates.get() == 0,
              "Invalid configuration must not allocate an adapter");
    }

    private static void missingBindingFailsAtResolution() {
        WiringTradeoffExample.SinkRegistry registry =
            new WiringTradeoffExample.SinkRegistry();
        expectFailure(
            () -> WiringTradeoffExample.composeFromConfiguration(
                "memory", registry, FIXED_CLOCK),
            IllegalStateException.class, "Missing binding for MEMORY");
    }

    private static void duplicateBindingFailsAtRegistration() {
        WiringTradeoffExample.SinkRegistry registry =
            new WiringTradeoffExample.SinkRegistry();
        registry.bind(
            WiringTradeoffExample.DeliveryMode.MEMORY,
            WiringTradeoffExample.RecordingReceiptSink::new);

        expectFailure(
            () -> registry.bind(
                WiringTradeoffExample.DeliveryMode.MEMORY,
                WiringTradeoffExample.RecordingReceiptSink::new),
            IllegalArgumentException.class, "Duplicate binding for MEMORY");
    }

    private static void nullFactoryResultFailsAtComposition() {
        WiringTradeoffExample.SinkRegistry registry =
            new WiringTradeoffExample.SinkRegistry();
        registry.bind(
            WiringTradeoffExample.DeliveryMode.MEMORY, () -> null);
        expectFailure(
            () -> WiringTradeoffExample.composeFromConfiguration(
                "memory", registry, FIXED_CLOCK),
            NullPointerException.class,
            "Factory returned null for MEMORY");
    }

    private static void providerFailureIsDeferredUntilResolution() {
        AtomicInteger calls = new AtomicInteger();
        WiringTradeoffExample.SinkRegistry registry =
            new WiringTradeoffExample.SinkRegistry();
        registry.bind(WiringTradeoffExample.DeliveryMode.MEMORY, () -> {
            calls.incrementAndGet();
            throw new IllegalStateException("Factory unavailable");
        });
        check(calls.get() == 0, "Registering provider must not invoke it");

        expectFailure(
            () -> WiringTradeoffExample.composeFromConfiguration(
                "memory", registry, FIXED_CLOCK),
            IllegalStateException.class, "Factory unavailable");
        check(calls.get() == 1, "Provider should run at resolution time");
    }

    private static void nullStillCompilesButIsRejectedAtRuntime() {
        expectFailure(
            () -> WiringTradeoffExample.composeExplicit(
                null, FIXED_CLOCK),
            NullPointerException.class, "sink");
    }

    private static void factoryDecidesReuseAcrossGraphs() {
        WiringTradeoffExample.SinkRegistry freshRegistry =
            new WiringTradeoffExample.SinkRegistry();
        freshRegistry.bind(
            WiringTradeoffExample.DeliveryMode.MEMORY,
            WiringTradeoffExample.RecordingReceiptSink::new);

        WiringTradeoffExample.AppGraph first =
            WiringTradeoffExample.composeFromConfiguration(
                "memory", freshRegistry, FIXED_CLOCK);
        WiringTradeoffExample.AppGraph second =
            WiringTradeoffExample.composeFromConfiguration(
                "memory", freshRegistry, FIXED_CLOCK);
        check(first.sink != second.sink,
              "Constructor factory should create distinct instances");

        WiringTradeoffExample.RecordingReceiptSink shared =
            new WiringTradeoffExample.RecordingReceiptSink();
        WiringTradeoffExample.SinkRegistry sharedRegistry =
            new WiringTradeoffExample.SinkRegistry();
        sharedRegistry.bind(
            WiringTradeoffExample.DeliveryMode.MEMORY, () -> shared);

        check(WiringTradeoffExample.composeFromConfiguration(
                "memory", sharedRegistry, FIXED_CLOCK).sink == shared,
              "Factory may return an existing instance");
        check(WiringTradeoffExample.composeFromConfiguration(
                "memory", sharedRegistry, FIXED_CLOCK).sink == shared,
              "Supplier does not inherently mean new instance");
    }

    public static void main(String[] args) {
        typedCompositionUsesProvidedInstance();
        dynamicConfigurationSelectsOnlyOneFactory();
        invalidModeFailsBeforeFactoryCreation();
        missingBindingFailsAtResolution();
        duplicateBindingFailsAtRegistration();
        nullFactoryResultFailsAtComposition();
        providerFailureIsDeferredUntilResolution();
        nullStillCompilesButIsRejectedAtRuntime();
        factoryDecidesReuseAcrossGraphs();
        System.out.println("PASS: 9 compile/runtime DI boundary checks");
    }
}
```

Compile and run:

```bash
javac WiringTradeoffExample.java WiringTradeoffCheck.java
java WiringTradeoffCheck
```

Expected output when all checks pass:

```text
PASS: 9 compile/runtime DI boundary checks
```

The `check(...)` calls throw `AssertionError` on failure, so no `-ea` flag is needed. These are **plain Java tests**, starting no container and connecting to no external resources.

| Check | What it proves |
| --- | --- |
| `typedCompositionUsesProvidedInstance` | Constructor receives the supplied collaborator; business logic uses the fixed clock |
| `dynamicConfigurationSelectsOnlyOneFactory` | Registry does not invoke factories on bind; only the chosen factory is called |
| `invalidModeFailsBeforeFactoryCreation` | Invalid modes are rejected before allocating an adapter |
| `missingBindingFailsAtResolution` | Valid mode with no binding raises a configuration error |
| `duplicateBindingFailsAtRegistration` | Duplicate keys are caught on registration |
| `nullFactoryResultFailsAtComposition` | A typed factory can still return `null` at runtime |
| `providerFailureIsDeferredUntilResolution` | Errors inside a provider only surface when the provider runs |
| `nullStillCompilesButIsRejectedAtRuntime` | The compiler does not automatically enforce non-null references |
| `factoryDecidesReuseAcrossGraphs` | Reuse vs. fresh creation is a factory policy, not decided by `Supplier` |

Note: **no runtime test replaces compiling an ill-typed snippet**. The syntax/type errors in Section 1 are handled by the compiler; the nine checks here focus on contracts the compiler cannot prove.

## 6. When using a DI container: avoid two extreme conclusions

### 6.1. "Using a container loses all type safety" — false

Modern container APIs still widely use **Java types** and check compatibility in registration code. For instance, Guice has binding DSLs typed with `Class<T>`, CDI resolves beans by type/qualifier, and other configuration mechanisms support validation or annotation processing. Calling a method with the wrong type still fails to compile.

The true boundary is that **the complete graph and runtime selection conditions** are not always visible to the Java compiler. Some DI frameworks or code generators can verify many binding relationships at build time; configuration values, external resources, and runtime situations still require separate verification.

### 6.2. "Containers always catch errors right at startup" — also false

Depending on the container and configuration, missing bean/binding errors can appear at deployment, startup, injector creation, bean lookup, or first provider invocation. Lazy mechanisms, conditional registrations, and inactive scopes can defer when errors surface.

| Situation | What to verify |
| --- | --- |
| Two valid beans match an injection point | Is there an explicit qualifier or resolution policy? |
| A bean/adapter is created only when used | Are bindings and factories validated at bootstrap? |
| `dev` profile differs from `prod` | Are configurations tested for **every supported profile**? |
| An optional module | Does omitting the module leave a required dependency unsatisfied? |
| Provider returns a request-scoped object | Is a request context active when the provider is called? |
| Singleton shares a mutable client | Is it thread-safe and is the cleanup owner right? |

In **Jakarta CDI**, types and qualifiers are central to bean resolution; the runtime can detect unsatisfied or ambiguous dependencies during application deployment validation. In **Guice**, modules/injectors and bindings supply resolution info; providers and lazily created objects can still fail later. If your project uses a build-time graph-analyzing DI tool, leverage those checks—yet still test real configurations and infrastructure.

### 6.3. Do not mask errors with a service locator

Counter-example:

```java
final class HardToInspectService {
    void process(String id) {
        // Pseudocode: dependency does not appear in the constructor.
        ReceiptSink sink = GlobalRegistry.get(ReceiptSink.class);
        sink.send(id);
    }
}
```

`GlobalRegistry` here is purely hypothetical. Dynamic lookups buried inside business logic destroy the ability to read the graph from constructors; failures may stay hidden until execution hits that branch. When only the composition root/container adapter performs lookups and injects a typed `ReceiptSink` into consumers, errors are concentrated at the assembly point and the service is far easier to unit test.

## 7. How to surface configuration errors early while keeping flexibility?

A combined design is often effective:

1. **Keep consumer contracts typed:** Constructors accept `ReceiptSink`, `Clock`, and required dependencies; do not accept a global registry unless dynamic selection behavior is genuinely needed.
2. **Parse configuration into dedicated types:** Parse `"memory"` into an enum, timeouts into `Duration`; do not pass raw ambiguous strings deep into business logic.
3. **Register by explicit keys/qualifiers:** Use `putIfAbsent` or duplicate-detecting APIs; never silently overwrite bindings.
4. **Validate before opening expensive resources:** Check modes, required keys, and config relationships before opening clients or pools.
5. **Eagerly construct key entry points at startup when reasonable:** Resolve critical-path dependencies early instead of waiting for the first request to reveal a missing binding.
6. **Test unselected profiles too** if they are supported: verify graph configurations for each important variant.
7. **Keep business tests container-free:** Use fake `ReceiptSink` and `Clock.fixed` in unit tests; do not boot a framework just to check inputs.
8. **Add container smoke tests for production wiring:** Verify bean discovery, qualifiers, bindings, scopes, and lifecycles.
9. **Add integration/health checks:** Databases, HTTP, and real resources must be tested beyond the compiler and wiring tests.

You do not necessarily have to instantiate **every real resource** just to "fail fast": connecting to external systems during bootstrap can slow startup or fail on temporarily unavailable resources. Distinguish **static config/graph validation** from **connection health checks**, setting strictness to fit operational goals.

### 7.1. Read error signals instead of hiding them behind fallbacks

When a **required** mode lacks a binding, fail with clear context like `Missing binding for MEMORY`. Do not silently substitute a no-op sender just to get the app booted. If a fallback is an intentional business requirement, document its trigger conditions, observability, and limits.

When two bindings share a key, report a duplicate rather than picking "last wins" or "first wins." When a provider throws, preserve the cause alongside mode/registration context for diagnosis; do not turn it into `null` and let a distant service throw a `NullPointerException`.

## 8. Scopes and lifecycles: errors the compiler rarely catches

A program can be **completely type-safe** yet mismanage resources:

| Type-safe Java design | What can still go wrong? | Appropriate verification |
| --- | --- | --- |
| Singleton holds a request-bound connection | Connection expires when the request ends | Scope/lifecycle integration test |
| Two services receive the same `AutoCloseable` client | First service closes the client early | Ownership and shutdown test |
| Factory returns a type-compatible `ReceiptSink` | Factory returns a closed or non-thread-safe mutable instance | Contract/concurrency test |
| Provider returns an object for the current context | Context is not active on a worker thread | Container/context test |
| Two distinct adapter instances point to the same DB | Data is not isolated as `!=` might suggest | Integration/transaction test |

Constructor injection does not create scopes by itself; it only supplies references. The composition root or container decides how widely an instance is shared, who owns the resource, and when `close()` is called. Compile-time checks are no substitute for an explicit lifecycle contract.

### 8.1. Error detection order does not equal severity

Type errors are easy to catch early, yet are not necessarily more severe than misusing transactions, leaking data across tenants, or dropping connections during checkout. **Prioritize testing by business risk**, not merely by whether an error can be caught at build time or startup.

Refactoring from manual DI to a container must also preserve prior behavior: the right adapters, the right effect ordering, the right errors on missing dependencies, proper scope/ownership, and independent unit tests.

## 9. Testing matrix by risk type

| What to prove | Preferred tool/test level | Conclusion NOT to infer |
| --- | --- | --- |
| APIs and constructors are called with right types | Java compiler | All values are non-null |
| Service handles business logic correctly | Plain Java unit test with fakes | Production bindings are right |
| Config strings parse/validate properly | Parser/configuration unit test | Factories exist |
| Registry has all keys with no duplicates | Composition/configuration test | Adapters work with external systems |
| Right bean/binding chosen in container | Container smoke/integration test | All requests succeed |
| Scopes and lifecycle callbacks are accurate | Container lifecycle test | Adapters are definitely thread-safe |
| DB/HTTP/queue actually responds | Adapter integration test / health check | Can never fail later |
| Behavior unchanged after refactor | Regression/contract test | Zero future bugs remain |

Investing in multi-layer validation is not redundant when each layer has a **distinct goal and piece of evidence**. Unit tests, composition tests, and adapter integration tests should complement one another rather than repeating the exact same happy path.

## 10. Self-check scenario

An application has `PaymentService(PaymentGateway gateway, Clock clock)`. There are two implementations: `CardGateway` and `BankTransferGateway`. At deployment, a config file sets `payment.mode=card`. A container factory can create a gateway based on the mode and connection settings.

Answer the following:

1. If code calls `new PaymentService(new Object(), clock)`, **when** does the error appear?
2. If `payment.mode=crypto` is unsupported yet the code compiles, at **which boundary** should the error be caught?
3. If two bindings share the `card` qualifier, how should the conflict be reported or resolved without depending on discovery order?
4. If the provider only runs on the first transaction and a secret is missing, why might the application start cleanly and fail only later?
5. Why does `@Singleton` or `Scopes.SINGLETON` not automatically guarantee a client is safe under concurrent requests?
6. Which tests can run using `new PaymentService(fakeGateway, fixedClock)` and which require starting the container?
7. If you want a single build artifact to deploy both `card` and `bank`, what benefit does runtime flexibility bring, and what checks must you trade for it?

One direction for answers: the Java compiler catches passing an incompatible `Object` for `PaymentGateway`; the configuration parser rejects invalid modes; the registry/container catches missing or ambiguous bindings; producers/factories can fail when invoked; scope and integration tests verify clients under real lifecycles. Maintain typed constructor injection for consumers and place selection policies in the composition root/container to balance **early checking** with **deployment flexibility**.

**Takeaway:** **Compile-time type safety verifies Java contracts, whereas dynamic assembly correctness must be verified against real configurations and lifecycles.** Explicit constructor injection creates many opportunities for early error detection; factories, registries, and DI containers bring configuration flexibility yet can defer some errors until startup or first use. Good design does not pick one extreme: it uses **explicit types, early validation, clear composition roots, and boundary-appropriate tests** to capture the benefits of both.
