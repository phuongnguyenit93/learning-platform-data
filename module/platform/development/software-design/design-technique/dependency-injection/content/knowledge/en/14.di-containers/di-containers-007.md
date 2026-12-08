# Reflection, Code Generation, and Trade-offs in Wiring Mechanisms

When learning **Dependency Injection (DI)** in plain Java, we typically create collaborators and pass them directly into constructors:

```java
EventStore store = new InMemoryEventStore();
AuditService service = new AuditService(store, clock);
```

As the object graph grows, a **DI container** can replace manual wiring code: finding constructors, determining which dependency corresponds to which parameter, creating instances, and managing scopes. There are multiple ways to implement this mechanism. Two prominent directions are **using reflection at runtime** and **generating wiring code before runtime** (*code generation*, typically at compile/build or AOT time).

What is important to understand is: **the wiring mechanism does not change the essence of DI**. Business classes should still expose collaborators via constructors; the composition root still decides implementations and lifecycles; per-call data still flows through business APIs. Reflection and code generation are ways to execute the *composition* part, each with its own benefits and costs.

This lesson belongs to the **DI Containers** chapter of the Dependency Injection module, using Java 17 examples you can read and run without a framework. Before adopting a real container, we need to understand what it can verify, where it can fail, and why scope decisions cannot be delegated entirely to an object-creation technique.

## 1. What Tasks Does a Container Need to Perform?

Suppose `AuditService` receives an `EventStore` and a `Clock`:

```java
final class AuditService {
    private final EventStore store;
    private final Clock clock;

    AuditService(EventStore store, Clock clock) {
        this.store = Objects.requireNonNull(store);
        this.clock = Objects.requireNonNull(clock);
    }
}
```

To create `AuditService`, a wiring mechanism must answer at least four questions:

1. **Which dependencies are required?** The constructor needs `EventStore` and `Clock`.
2. **Which implementation is selected?** `EventStore` is an interface; it might use `InMemoryEventStore`, `JdbcEventStore`, or a fake in tests.
3. **Which instance is supplied?** Share one `EventStore`, create a new one on every resolution, or provide one per request/transaction?
4. **Who owns and closes resources?** If the implementation opens files, pools, or clients, you must know when those resources are released.

Object relationships can be represented as a graph:

```text
                 Composition root
                       │
             selects implementation
                       │
                       ▼
         ┌────────────────────────┐
         │       AuditService     │
         └──────────┬─────────────┘
                    │ constructor
             ┌──────┴────────┐
             ▼               ▼
         EventStore         Clock
             │
             ▼
      InMemoryEventStore
```

Writing `new` manually is one way to assemble the graph. A DI container uses configuration and a resolution mechanism to assemble a similar graph. Some containers combine multiple techniques: using reflection for some components, generated code for others, or prebuilt metadata and user-supplied factories.

## 2. What Is Reflection in Wiring Mechanisms?

**Reflection** allows a Java program to inspect class types and members at runtime: examining constructors, parameters, annotations, and invoking constructors via APIs such as `Class`, `Constructor`, or `Method`.

Core example:

```java
Constructor<AuditService> constructor =
        AuditService.class.getConstructor(EventStore.class, Clock.class);

AuditService service = constructor.newInstance(store, clock);
```

This snippet assumes `AuditService` has a `public` constructor with that exact signature; it requires importing `java.lang.reflect.Constructor` and handling reflection's checked exceptions. If the constructor is non-public, access is subject to Java access control and the module system.

A reflection-based resolver typically follows this flow:

```text
                     Runtime
                        │
              Request AuditService
                        │
                        ▼
           Read constructor metadata
                        │
                        ▼
           Needs EventStore and Clock?
                        │
             ┌──────────┴──────────┐
             ▼                     ▼
       Find binding          Find registered
      EventStore → ...        Clock instance
             │                     │
             └──────────┬──────────┘
                        ▼
            Constructor.newInstance(...)
                        │
                        ▼
                Valid AuditService
```

If `AuditService` needs another collaborator, the resolver can inspect the new constructor parameter **without changing the graph-traversal code**. That is one reason reflection is convenient for general-purpose containers.

However, reflection only tells us **which types a class requests**. It does not know on its own which implementation to choose, which scope is appropriate, which qualifier takes precedence, or who closes resources. Those decisions still require registrations, conventions, annotations, and container logic.

### Reflection Does Not Necessarily Appear on Every Business Call

A container can use reflection **when building the object graph**, after which services invoke collaborators through normal Java interfaces:

```java
AuditService service = containerResolveAuditService();

// After wiring, this is an ordinary Java method call.
service.record("order-created");
```

Therefore, do not conclude that "because a container uses reflection, every call in the application is slowed down by reflection." Metadata/constructor overhead may sit mostly at startup or first resolution; containers can cache metadata or apply other optimizations. Actual performance depends on the implementation, object-creation frequency, scopes, and business workload.

## 3. What Is Code Generation for Wiring?

With **code generation**, a tool reads dependency descriptions **before the application runs**, then emits source code or bytecode that calls the required constructors directly.

For example, from a known graph, a tool might generate code equivalent to:

```java
final class GeneratedApplicationGraph {
    static AuditService createAuditService(Clock clock) {
        EventStore store = new InMemoryEventStore();
        return new AuditService(store, clock);
    }
}
```

This is a **sample of code that could be generated**, not an example of a specific annotation processor. `AuditService` still uses constructor injection as before; the only difference is that choosing and invoking constructors has been expressed as explicit Java statements.

Diagram of the two phases:

```text
Pre-runtime code generation:

   Java source + metadata/registrations
                  │
                  ▼
      Processor / source generator
                  │
                  ▼
      GeneratedApplicationGraph.java
                  │
                  ▼
            Java compiler
                  │
                  ▼
         Application bytecode
                  │
               Runtime
                  │
                  ▼
     Direct new and constructor calls
                  │
                  ▼
             Object graph
```

In the Java ecosystem, code generation may happen through **annotation processing** during compilation, a build step generating source, bytecode generation, or an **Ahead-of-Time (AOT)** step performing additional application analysis. These techniques are not strictly synonymous:

- **Annotation processor:** a tool reading annotations and source structures exposed by the compiler to produce new sources/metadata.
- **Source/bytecode generator:** produces wiring code from known information; does not necessarily rely on annotations.
- **AOT processing:** analyzes and prepares part of the work before runtime; may include code generation, optimized metadata, or configuration for a specific deployment target.
- **Runtime reflection:** may still exist in other parts of the same application even when the container uses generated code for the graph.

Therefore, the primary contrast in this lesson is **"discovering and wiring dependencies primarily at runtime"** versus **"preparing many wiring decisions during the build"**, rather than forcing every framework strictly into one camp.

## 4. Java 17 Example: One Graph, Two Wiring Mechanisms

The following example intentionally writes a **minimal** reflection resolver and compares it against a factory invoking constructors directly. It illustrates the mechanism rather than aiming to build a production DI container.

Save the entire snippet to `WiringMechanismsDemo.java`:

```java
import java.lang.reflect.Constructor;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Modifier;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.Map;
import java.util.Objects;

public final class WiringMechanismsDemo {

    // Collaborator contract.
    interface EventStore {
        String save(String event);
    }

    static final class InMemoryEventStore implements EventStore {
        public InMemoryEventStore() {}

        @Override
        public String save(String event) {
            return "stored(" + event + ")";
        }
    }

    // Consumer knows only the contract, not the wiring mechanism.
    static final class AuditService {
        private final EventStore store;
        private final Clock clock;

        public AuditService(EventStore store, Clock clock) {
            this.store = Objects.requireNonNull(store, "store");
            this.clock = Objects.requireNonNull(clock, "clock");
        }

        String record(String message) {
            Objects.requireNonNull(message, "message");
            return store.save(clock.instant() + "|" + message);
        }
    }

    // Illustrative resolver: one public constructor per class.
    static final class ReflectiveResolver {
        private final Map<Class<?>, Class<?>> bindings;
        private final Map<Class<?>, Object> suppliedInstances;

        ReflectiveResolver(
                Map<Class<?>, Class<?>> bindings,
                Map<Class<?>, Object> suppliedInstances) {
            this.bindings = Map.copyOf(
                    Objects.requireNonNull(bindings, "bindings"));
            this.suppliedInstances = Map.copyOf(
                    Objects.requireNonNull(
                        suppliedInstances, "suppliedInstances"));
        }

        <T> T resolve(Class<T> requestedType) {
            Objects.requireNonNull(requestedType, "requestedType");
            return requestedType.cast(
                    create(requestedType, new ArrayDeque<>()));
        }

        private Object create(
                Class<?> requestedType, Deque<Class<?>> path) {
            Object supplied = suppliedInstances.get(requestedType);
            if (supplied != null) {
                return supplied;
            }

            Class<?> implementation =
                    bindings.getOrDefault(requestedType, requestedType);

            if (!requestedType.isAssignableFrom(implementation)) {
                throw new IllegalStateException(
                    "Binding does not implement "
                        + requestedType.getName());
            }
            if (implementation.isInterface()
                    || Modifier.isAbstract(
                        implementation.getModifiers())) {
                throw new IllegalStateException(
                    "No concrete binding for " + requestedType.getName());
            }
            if (path.contains(implementation)) {
                throw new IllegalStateException(
                    "Circular dependency: " + path
                        + " -> " + implementation.getName());
            }

            path.addLast(implementation);
            try {
                Constructor<?>[] constructors =
                        implementation.getConstructors();

                if (constructors.length != 1) {
                    throw new IllegalStateException(
                        "Expected exactly one public constructor: "
                            + implementation.getName());
                }

                Constructor<?> constructor = constructors[0];
                Class<?>[] types = constructor.getParameterTypes();
                Object[] dependencies = new Object[types.length];

                for (int i = 0; i < types.length; i++) {
                    dependencies[i] = create(types[i], path);
                }

                return constructor.newInstance(dependencies);

            } catch (InvocationTargetException failure) {
                throw new IllegalStateException(
                    "Constructor failed for "
                        + implementation.getName(),
                    failure.getCause());
            } catch (ReflectiveOperationException failure) {
                throw new IllegalStateException(
                    "Cannot construct " + implementation.getName(),
                    failure);
            } finally {
                path.removeLast();
            }
        }
    }

    // Hand-written factory simulating code a generator might emit.
    static final class GeneratedStyleGraph {
        static AuditService createAuditService(Clock clock) {
            EventStore store = new InMemoryEventStore();
            return new AuditService(store, clock);
        }
    }

    public static void main(String[] args) {
        Clock fixedClock = Clock.fixed(
            Instant.parse("2026-01-01T00:00:00Z"),
            ZoneOffset.UTC
        );

        ReflectiveResolver resolver = new ReflectiveResolver(
            Map.of(EventStore.class, InMemoryEventStore.class),
            Map.of(Clock.class, fixedClock)
        );

        AuditService reflection =
                resolver.resolve(AuditService.class);
        AuditService generatedStyle =
                GeneratedStyleGraph.createAuditService(fixedClock);

        System.out.println(
            "reflection=" + reflection.record("order-created"));
        System.out.println(
            "generated-style="
                + generatedStyle.record("order-created"));
    }
}
```

Run with JDK 17 or higher:

```bash
javac WiringMechanismsDemo.java
java WiringMechanismsDemo
```

Expected output:

```text
reflection=stored(2026-01-01T00:00:00Z|order-created)
generated-style=stored(2026-01-01T00:00:00Z|order-created)
```

### Reading the Reflection Branch

`ReflectiveResolver.resolve(AuditService.class)` initiates a graph resolution. It reads `AuditService`'s public constructor and sees two parameters: `EventStore` and `Clock`:

- For `EventStore`, the `bindings` map specifies `InMemoryEventStore`, so the resolver proceeds to inspect its constructor and create an instance.
- For `Clock`, the `suppliedInstances` map already provides an instance; the resolver reuses it.
- Once all arguments are ready, the resolver calls `Constructor.newInstance(...)` to construct `AuditService`.

The `bindings` map answers **"which implementation should be used?"**. The `suppliedInstances` map partially answers **"which existing instance should be used?"**. Using a fixed `Clock` also makes tests deterministic rather than depending on system time.

To avoid infinite recursion on constructor cycles, the resolver maintains a `path` per resolution. If A is being constructed and needs B, and B in turn needs A, the resolver detects the repeated type in the path and fails. This is only a basic cycle check: real containers may need to handle providers, lazy dependencies, qualifiers, and graphs with multiple registrations.

### Reading the Generated-Code Branch

`GeneratedStyleGraph.createAuditService(fixedClock)` does not need to infer constructors via reflection at runtime. It already has the wiring path:

```java
EventStore store = new InMemoryEventStore();
return new AuditService(store, clock);
```

If someone changes `AuditService`'s constructor without updating the factory, the Java compiler reports an error right at `new AuditService(...)`. In a real code-generation system, the generation step must run as part of the build process so the factory stays updated.

Both branches use **constructor injection**; business logic inside `AuditService.record(...)` needs no knowledge of the wiring mechanism. That is the most important design payoff of placing DI boundaries in the right spot.

### Intentional Limitations of the Illustrative Resolver

The small resolver above does **not** include the full capabilities of a DI container:

- Accepts **exactly one public constructor** per concrete class, with no `@Inject` rules or complex constructor selection.
- Binds only by `Class<?>`; does not understand qualifiers, names, full generic types, or multiple registrations for the same interface.
- Creates new objects by default on resolution and does not cache them; `suppliedInstances` only supplies pre-registered instances. This is **not** a scope manager.
- Does not implement lifecycle hooks, automatic resource closing, thread-safety checks, circular proxies, interception, or transactions.
- Does not support arbitrary private constructors; the Java module system can restrict reflective access. The example uses public constructors to avoid depending on opening access rights.
- Does not clearly distinguish business exceptions thrown by constructors from a production container's error policies; the example wraps them to add context.

Do not put this resolver into production. It is a learning tool to see **how reflection discovers and invokes constructors**, and compare it against knowing the graph ahead of time in generated code.

## 5. Plain Java Testing: Output, Binding Errors, and Resolution Timing

Save `WiringMechanismsCheck.java` alongside `WiringMechanismsDemo.java`:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Map;

public final class WiringMechanismsCheck {
    public static void main(String[] args) {
        Clock clock = Clock.fixed(
            Instant.parse("2026-01-01T00:00:00Z"),
            ZoneOffset.UTC
        );

        var resolver = new WiringMechanismsDemo.ReflectiveResolver(
            Map.of(
                WiringMechanismsDemo.EventStore.class,
                WiringMechanismsDemo.InMemoryEventStore.class),
            Map.of(Clock.class, clock)
        );

        var reflective = resolver.resolve(
            WiringMechanismsDemo.AuditService.class);
        var generated =
            WiringMechanismsDemo.GeneratedStyleGraph
                .createAuditService(clock);

        String expected =
            "stored(2026-01-01T00:00:00Z|created)";

        if (!expected.equals(reflective.record("created"))
                || !expected.equals(generated.record("created"))) {
            throw new AssertionError(
                "The two compositions produced different behavior");
        }

        // Example resolver builds a new graph on each resolution.
        if (resolver.resolve(WiringMechanismsDemo.AuditService.class)
                == resolver.resolve(
                    WiringMechanismsDemo.AuditService.class)) {
            throw new AssertionError(
                "Expected a new service per resolution");
        }

        // Missing mapping for EventStore: fails at runtime resolution.
        var incomplete = new WiringMechanismsDemo.ReflectiveResolver(
            Map.of(), Map.of(Clock.class, clock)
        );

        boolean bindingFailed = false;
        try {
            incomplete.resolve(
                WiringMechanismsDemo.AuditService.class);
        } catch (IllegalStateException expectedFailure) {
            bindingFailed = expectedFailure.getMessage()
                .contains("No concrete binding");
        }

        if (!bindingFailed) {
            throw new AssertionError(
                "Expected an error for missing EventStore binding");
        }

        // With constructor injection, tests use fakes directly.
        WiringMechanismsDemo.EventStore fake =
            event -> "fake:" + event;

        var service = new WiringMechanismsDemo.AuditService(
            fake, clock
        );

        if (!"fake:2026-01-01T00:00:00Z|created"
                .equals(service.record("created"))) {
            throw new AssertionError(
                "Service did not use the injected fake");
        }

        System.out.println("PASS");
    }
}
```

Run:

```bash
javac WiringMechanismsDemo.java WiringMechanismsCheck.java
java WiringMechanismsCheck
```

Expected output: `PASS`.

The test illustrates three things: two wiring mechanisms can supply **behaviorally equivalent** collaborators; a reflective resolver may only catch missing bindings **at resolution time**; and business classes can still be tested with fakes directly via constructors, without running any container.

Also remember: the sample resolver chose a **create-new** policy for non-pre-registered classes. Having two calls to `resolve(AuditService.class)` return two distinct instances is a **policy of this resolver**, not a mandatory property of reflection. A reflective container can still provide singletons, request scopes, or transients; generated code can do the same.

## 6. Comparison Table: Reflection vs. Code Generation

| Aspect | Primarily Runtime Reflection | Primarily Pre-Runtime Code Generation |
|---|---|---|
| How dependencies are discovered | Reads metadata and constructors while the app runs or during resolution | Analyzes source/metadata at build time, prepares graph-creation calls |
| Runtime graph flexibility | Can be more flexible if registry mechanisms permit | Often needs anticipated graph or selection branches; can still call dynamic factories |
| Detecting missing bindings | Can be at startup if container validates/eagerly creates; later if lazy | Can be early at compile/build when info is complete; cannot catch every runtime config |
| Build-time cost | Little or no separate codegen step | Adds processor, generated code, build step, and potential toolchain failures |
| Startup cost | May need to scan metadata, inspect constructors, and build graph | Can reduce dynamic discovery work; still must instantiate objects and open resources |
| Resolution overhead | May incur lookup/reflective construction; can cache or optimize | Usually invokes factories/constructors directly; still has scope lookups and conditions |
| Debugging | May require reading resolution traces and container config | Can inspect generated source, though stack traces include generated classes/methods |
| Dynamic plugins | Convenient when new types/annotations must be discovered at runtime | Requires designing appropriate registries/extension points; may still use reflection |
| Native/AOT packaging | Requires attention to reflective-access metadata under closed-world analysis | Often friendlier to pre-runtime analysis, depending on stack |
| Scope and disposal | Determined by container and configuration | Also determined by container and configuration |

**Do not conclude "generated code is always faster" or "reflection is always slow" without measuring.** Most time in business applications may be spent in I/O, databases, serialization, or algorithms rather than constructors. Object-graph creation cost stands out primarily in applications that restart constantly, instantiate huge bean counts, or resolve transients at very high frequencies.

A reflection-based container that introspects once and caches metadata can perform well. A code-generated factory container that allocates too many objects or repeatedly opens connections can still be slow. Results depend on **graph design and specific workloads**.

## 7. When Are Errors Detected: Compile, Build, Startup, or Request?

One advertised benefit of code generation is **"early error detection."** That holds in many cases, yet you must distinguish which errors can be determined ahead of time.

### Errors Detectable from Source/Types

If a factory was generated with:

```java
return new AuditService(store, clock);
```

and the constructor changes to:

```java
AuditService(EventStore store, Clock clock, RetryPolicy retry)
```

then the old factory will fail to compile. The compiler reports a signature mismatch; an appropriate generator can regenerate the factory with the new dependency or report a missing binding during the build phase.

### Errors That Only Surface When Specific Configuration Takes Effect

Suppose the application chooses `EventStore` from an environment variable `STORAGE_MODE`:

```text
STORAGE_MODE=memory   → InMemoryEventStore
STORAGE_MODE=jdbc     → JdbcEventStore
STORAGE_MODE=unknown  → configuration error
```

Even if generated code contains factories for both implementations, the value `unknown` may still only be read when the application runs. Verifying environment variables, credentials, network, and readiness must have proper runtime checks.

### Errors That Surface Only on Lazy or Dynamic Branches

A container may register many components yet only instantiate some when requested. If validation checks only the graph used at startup, missing dependencies on rarely called branches may stay hidden until runtime. **Eager validation** or build-time graph analysis can broaden checks, yet you must verify whether the specific mechanism covers every registration and branch.

| Error | Earliest Achievable Detection Point |
|---|---|
| Wrong parameter count in `new` inside generated code | Compile |
| Missing binding for a fixed dependency when generator knows the whole graph | Build/compile |
| Duplicate qualifier or ambiguous mapping | Build or startup, depending on container |
| Invalid key in environment configuration | Startup when parsing config |
| Bad credentials or unavailable database | Startup/readiness or runtime |
| Provider creates dependency from request data and finds no implementation | When the runtime branch executes |
| Singleton holds a closed request resource | Can be caught via scope validation; sometimes only surfaces in tests/runtime |

A reliable wiring pipeline combines **compiler checks**, **composition-root validation**, **readiness checks**, **graph testing**, and **operational error handling**, rather than pinning all expectations on reflection or code generation alone.

## 8. Runtime Flexibility and Extension Boundaries

Reflection is helpful if an application genuinely must discover classes or plugins from runtime metadata—for example, a plugin host loading new modules, scanning implementations matching a contract, and supplying them to the graph.

Yet "having reflection" does not mean **the container is allowed to automatically select every class it finds**. The application must control:

- **Trust boundary:** is the plugin permitted to load/run, who approves it, and how is it isolated?
- **Contract:** does the class genuinely satisfy the system's interface and preconditions?
- **Qualifier/key:** if multiple classes satisfy an interface, which instance is chosen?
- **Lifecycle:** when swapping plugins, do old instances still have running work?
- **Errors:** if a plugin lacks a constructor or binding, when is the error reported?

Generated code can still support dynamic choices **across a known list of options** via generated factories or switches:

```java
// Illustrative code when implementations are all known at build time.
EventStore createStore(StorageMode mode) {
    return switch (mode) {
        case MEMORY -> new InMemoryEventStore();
        case JDBC -> new JdbcEventStore(config);
    };
}
```

This snippet is pseudocode because `StorageMode`, `JdbcEventStore`, and `config` depend on the application. Runtime still chooses `mode`; generated code simply pre-builds the object-construction paths. If you must load **classes completely unknown at build time**, the system may need plugin loaders, reflection, service providers, or other dynamic approaches.

## 9. Reflection, the Java Module System, and Native Images

On a standard JVM, reflection obeys Java access rules. `getConstructors()` only lists public constructors; accessing non-public members may require `getDeclaredConstructors()` and reflective access mechanisms. With the **Java Platform Module System (JPMS)**, deep access into packages has strict boundaries; depending on configuration, packages must be opened via module `opens` directives or library-supported mechanisms.

Hence, a reflection-based container must respect **module encapsulation rules**, rather than treating `setAccessible(true)` as a universal solution for every package and runtime.

In **native image or closed-world AOT** environments, build tools must know ahead of time which classes, constructors, or members may be accessed dynamically. Certain forms of reflective access require metadata, registrations/hints, or toolchain-supported analysis. Generated code calling constructors directly can make type relationships and call sites easier to analyze, yet **that does not mean the entire application is free of reflection**: JSON serialization, plugin loading, proxies, or other libraries may still need special handling.

Common trade-offs:

| Goal | What to Consider |
|---|---|
| JVM deployment, small application | Simplicity and readability of composition may outweigh wiring micro-optimizations |
| Fast startup, frequent cold starts | Measure scan, graph creation, and initialization time; consider build-time preparation |
| Native image packaging | Verify reflective metadata and AOT support across both framework and libraries |
| Plugins added at runtime | Need clear discovery/loader mechanisms, security checks, and lifecycles |
| Multiple Java modules with strict encapsulation | Rely on public contracts or controlled module opening instead of private access |

Do not pick a framework based solely on a slogan like "zero reflection." Check the **exact version, features actually used, packaging target, and measurements on your application**.

## 10. Scope and Ownership Are Independent of Object Creation Mechanism

Whether a resolver discovers constructors via reflection or a generated factory calls `new` directly, **scope** still must be designed:

- **Application/singleton:** uses one instance scoped to a container/application. Consider thread safety and closing resources at shutdown.
- **Request/transaction-scoped:** consumers within the same scope can share an instance; other scopes receive different instances, and resources terminate at the right boundary.
- **Transient/prototype:** each resolution can create a new instance; yet if a singleton holds a reference to that instance, its effective lifetime extends to the singleton's lifetime.

Both reflective resolvers and code-generated wiring can add caches, providers, or scope objects. Conceptual example:

```text
ApplicationGraph
   ├── singleton ClientPool ─────────────┐
   │                                     │
   ├── RequestScope #1                   │
   │    ├── UnitOfWork #1 ───────────────┤
   │    └── RequestHandler #1            │
   │                                     │
   └── RequestScope #2                   │
        ├── UnitOfWork #2 ───────────────┘
        └── RequestHandler #2
```

If a shared `ClientPool` needs closing at shutdown, the root/container is a logical owner. If `UnitOfWork` is a transaction resource, the scope/caller must terminate it on time; a container that knows constructors does not automatically ensure transactions commit/rollback properly.

A classic bug is **captive dependency**: a singleton directly holding a dependency valid only during a request. Switching from reflection to generated code does not fix that scope bug. You may need to fix the lifetime, pass request data via methods, or inject a factory/provider to resolve the dependency in the active scope.

### Disposal Order Is Also a Composition Responsibility

If `JobWorker` uses `Repository` and the repository uses `ClientPool`, shutdown must ensure the worker stops processing before dependencies it still needs are closed. For simple graphs, disposal order typically reverses creation order:

```text
Create: ClientPool → Repository → JobWorker
Close:  JobWorker → Repository → ClientPool
```

A container with lifecycle management can help here, yet you must check destroy-hook contracts, bean closing order, and cleanup obligations if startup fails. These constraints exist for both generated code and reflection.

## 11. When to Use Reflection, Code Generation, or Manual Wiring?

There is no single right choice for every system. Evaluate the **actual complexity of the graph** and operational requirements.

| Situation | Approach Worth Considering | Rationale |
|---|---|---|
| Small CLI tool, few services, stable graph | Plain Java, manual constructor injection | Minimal config, very easy to read and debug |
| Framework app with built-in DI container | Use supported mechanism for that exact version | Leverage scopes, lifecycles, and integration |
| Many dynamic bindings, runtime plugins/discovery | Controlled reflection/registry | Metadata observability and dynamic loading |
| Cold-start-sensitive workload with good AOT support | Build-time codegen/AOT or optimized config | Moves some work into the build |
| Native image with restricted reflective access | Solution with solid metadata and AOT tooling | Reduces hard-to-track dynamic access config |
| Multiple runtime-selected modes, finite implementations | Dedicated factory/selector, optionally code-generated | Explicit selection path and easy to test |

Whichever you pick, keep three responsibilities clear:

1. **Business classes** declare needed collaborators, preferring constructor injection for required dependencies.
2. **Composition root** selects implementations, scopes, and graph assembly.
3. **Lifecycle boundary** handles readiness, shutdown, and cleanup of owned resources.

If business classes call `container.get(...)` directly to hunt down multiple dependencies, the code leans toward **Service Locator**. That can still work, yet it hides real collaborators and makes tests harder to focus. Having a `resolve` API on a container does not obligate the application to call that API inside business classes.

## 12. How to Measure and Evaluate Rather Than Judging by Technique Name

When comparing real solutions, measure costs separately:

- **Build time:** how much time does annotation processing/AOT add, and is generated source easy to inspect on error?
- **Startup:** how long do config parsing, metadata scanning, graph construction, bean initialization, and readiness take?
- **Memory:** how much memory do metadata caches, generated classes, the object graph, and retained resources hold?
- **Resolution hot path:** are objects actually resolved many times per request, or is the graph built once and reused?
- **Reliability:** how early are missing bindings caught, are dependency cycles reported clearly, and is failure cleanup thorough?
- **Changeability:** when adding a new implementation, qualifier, plugin, test fake, or scope, which places must change?

For benchmarking, control warm-up, JIT, iteration counts, load conditions, and I/O activity. A microbenchmark comparing `Constructor.newInstance` against `new` does not represent a container's overall impact: containers may cache metadata, and real business workloads usually dwarf object instantiation.

To debug graph failures, look for the **failing dependency path**, for example:

```text
OrderHandler
  → OrderService
    → PaymentGateway
      → Missing binding / ambiguous qualifier
```

A message like that helps far more than merely seeing "cannot create OrderHandler." Generated code typically shows stack traces in generated factories; reflective containers can fail at resolution with dependency paths. Both need sufficient observability for diagnosis.

## 13. Common Pitfalls

| Misconception or Bug | Consequence | Accurate Perspective |
|---|---|---|
| "DI means reflection" | Fails to recognize manual constructor injection or generated code | DI is how collaborators are supplied; wiring mechanism is a separate choice |
| "Generated code is always faster" | Premature optimization when cost lies in I/O or graph design | Measure real workloads; distinguish build/startup/runtime |
| "Reflection only fails when the first request arrives" | Overlooks eager validation/startup checks | Reflective containers can still validate graphs early |
| "Code generation catches all errors before compile" | Ignores runtime config and infrastructure | Catches early only what tools know during the build |
| "Having an interface finds the right implementation automatically" | Missing or ambiguous bindings | Declare selections/qualifiers intentionally |
| "Transient means every method gets a new object" | Instances stay alive unintentionally long | Understand resolution boundaries and providers |
| "Container manages scopes, so ownership isn't needed" | Resource leaks, premature pool closing, captive dependencies | Design lifecycles and closing rights explicitly |
| "Reflection requires opening all private members" | Clashes with encapsulation/module access and maintainability | Prefer public contracts or controlled module opening |
| "Native images cannot use reflection" | Misjudges toolchain capabilities | Verify registration/metadata/AOT support in the stack |
| "Codegen means no runtime selection is possible" | Rigid factory design | Can generate branches and select from runtime data |
| "Using a container means business services resolve dependencies themselves" | Hides collaborators and complicates unit tests | Inject dependencies into constructors from the composition boundary |

## 14. Practice Exercises

**Exercise 1 — Swapping reflective bindings.** In `WiringMechanismsDemo`, add `ConsoleEventStore implements EventStore` and change the map to `EventStore.class → ConsoleEventStore.class`. Observe that `AuditService` needs no edits. Answer for yourself: where does implementation selection live?

**Exercise 2 — Introducing a constructor error.** Add a required dependency to `AuditService`. Observe how the reflective resolver reports the missing binding at `resolve` time; then update `GeneratedStyleGraph` to supply the dependency. Distinguish compile-time error timing vs. runtime error timing in the two branches.

**Exercise 3 — Testing circular dependency detection.** Create two classes with public constructors: `First(Second second)` and `Second(First first)`. Resolve `First.class` via the resolver. Explain why dependency-path tracking is needed and why global singletons / Service Locator are not proper fixes for cyclic designs.

**Exercise 4 — Designing scope.** Suppose `EventStore` is stateless and should share one instance application-wide. Add this instance to `suppliedInstances` and compare references across resolutions. Next, describe how to add a request scope without leaking instances to other requests.

**Exercise 5 — Cleanup on startup failure.** Replace `InMemoryEventStore` with `ClosableEventStore implements EventStore, AutoCloseable`. Design ownership in the composition root to close all created resources if `AuditService` fails to wire, and close in reverse dependency order at shutdown.

**Exercise 6 — Choosing technology.** Given two contexts: (a) a CLI running 5 commands with a 4-class graph; (b) a multi-module service booting thousands of times a day and requiring a native image, state criteria for choosing manual wiring, a reflection container, or codegen/AOT. Avoid fixed conclusions based solely on class count.

### Self-Check Questions

1. At which phase does reflection inspect constructors? What work can code generation move to build time?
2. Why is constructor injection still DI when constructed with manual `new` calls?
3. Can a reflection container detect missing dependencies at startup? What conditions does that depend on?
4. Does code generation guarantee environment variables are valid and databases are always ready?
5. Will a transient injected into a singleton recreate itself on every method call?
6. Can code generation be used while still supporting picking one of two implementations by runtime mode?
7. Why might a native-image application need reflective metadata configuration?
8. Do reflection or codegen automatically guarantee connections close in the right order?

**Suggested answers:** (1) runtime; codegen can prepare factories/graphs before runtime; (2) dependencies are supplied from outside; (3) yes, if registrations/branches are validated or initialized eagerly; (4) no; (5) no, resolution boundaries must be defined; (6) yes, through known branches or factories; (7) closed-world tools need to know about dynamic accesses; (8) no, ownership and lifecycles must be defined.

## Takeaways

- **Reflection and code generation are two mechanisms supporting wiring**, not two different definitions of DI. Business classes still receive collaborators via constructors and the composition root remains responsible for implementation selection.
- **Reflection** discovers metadata at runtime, aiding dynamic configuration/discovery while requiring proper validation, caching, module access, and lifecycle design.
- **Code generation/AOT** prepares object-creation paths before runtime, reducing dynamic discovery and catching some errors earlier, while adding build requirements and not eliminating all runtime errors.
- **Performance differences must be measured on real workloads.** Scope, object count, I/O, readiness, and whether lazy initialization is used all influence results.
- **Scope and ownership do not depend on wiring technology.** Singletons, request scopes, transients, cleanup, and closing order must still be designed explicitly.
- **Plain Java is enough to grasp the essence:** write constructor injection, try a simple reflective resolver, compare it against a direct constructor-calling factory, and only then learn a specific DI container's configuration.
