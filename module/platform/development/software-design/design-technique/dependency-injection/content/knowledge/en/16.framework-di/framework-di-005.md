# Jakarta CDI and Guice as Examples of the Container Model

In plain Java, we can write a **composition root** using `new` statements to create repositories, clients, and services, then pass them via constructors. This makes an important principle of **Dependency Injection (DI)** clear: the class using a dependency does not need to decide how that dependency is created and assembled.

As an application grows, the number of components, implementation variants, and lifecycle scopes increases. A **DI container** can perform wiring based on declarative rules: locating required components, selecting implementations, creating objects according to scope, and supplying them where requested. **Jakarta Contexts and Dependency Injection (CDI)** and **Google Guice** are two helpful examples for understanding this model.

This lesson belongs to the **DI in Frameworks** chapter of the **DEPENDENCY_INJECTION** module. We will start from **constructor injection and composition roots in plain Java**, then compare how Jakarta CDI and Guice organize registration, dependency resolution, scopes, lifecycles, configuration, and testing. The goal is to grasp the shared model before depending on a specific container API.

> The CDI and Guice examples require their respective API libraries and runtimes on the classpath; only the **plain-Java** example runs on the JDK without external libraries. Bootstrap syntax and how libraries are added to a project depend on versions/runtimes, so this lesson focuses on stable concepts without pinning library versions.

## 1. What Work Does the Container Take Over?

Suppose `BookingService` needs `NoticeSender` and `Clock`. With manual wiring:

```java
NoticeSender sender = new ConsoleNoticeSender();
Clock clock = Clock.systemUTC();
BookingService service = new BookingService(sender, clock);
```

`BookingService` still receives dependencies solely via its constructor. When using a container, we declare the components and selection rules, then ask the container for `BookingService`. The container creates or retrieves the appropriate `NoticeSender` and `Clock` before completing construction of the service.

```mermaid
flowchart TB
    Config["Component, binding, and scope config"] --> Container["DI container"]
    Client["Application entry point"] -->|"requests BookingService"| Container
    Container -->|"resolves NoticeSender"| Sender["ConsoleNoticeSender"]
    Container -->|"resolves Clock"| Clock["Clock"]
    Container -->|"creates and supplies"| Service["BookingService"]
    Sender --> Service
    Clock --> Service
```

The container helps automate tasks that previously might have lived in the composition root:

1. **Component discovery/registration:** knowing which beans or bindings exist.
2. **Resolution:** determining which component satisfies an injection point, and whether any is missing or ambiguous.
3. **Instantiation/wiring:** creating an instance or retrieving a managed instance, then injecting via constructor, field, or method as supported by the framework.
4. **Scope management:** deciding within what boundary an instance is reused.
5. **Lifecycle management:** for supported resource types and scopes, invoking initialization/destruction callbacks or coordinating cleanup with the application.

A container **does not replace dependency contract design**. If a service calls `new JdbcRepository()`, reads environment variables itself, or fetches a singleton from a global registry, those dependencies remain coupled to the service even when the application has a container.

### 1.1. Distinguishing DI from IoC

**Dependency Injection** is supplying dependencies to a consuming object from the outside. **Inversion of Control (IoC)** is the broader principle: control over creation and assembly is moved outside business logic. In the container example, the container coordinates building the graph from application configuration; `BookingService` remains responsible for confirming bookings and requesting notifications.

Therefore, **DI does not require a container**. A container is a mechanism for automating DI, not a precondition for constructor injection, testability, or separation of concerns to exist.

## 2. Plain-Java Foundation Before Using a Container

To see clearly what a container replaces, start from a complete program with the same dependency contracts. Create `ManualBookingExample.java` (JDK 11 or later):

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class ManualBookingExample {
    public interface NoticeSender {
        void send(String message);
    }

    public static final class BookingService {
        private final NoticeSender sender;
        private final Clock clock;

        public BookingService(NoticeSender sender, Clock clock) {
            this.sender = Objects.requireNonNull(sender, "sender");
            this.clock = Objects.requireNonNull(clock, "clock");
        }

        public void confirm(String bookingId) {
            if (bookingId == null || bookingId.trim().isEmpty()) {
                throw new IllegalArgumentException("bookingId is required");
            }
            sender.send("confirmed:" + bookingId + "@" + clock.instant());
        }
    }

    public static final class RecordingSender implements NoticeSender {
        private final List<String> messages = new ArrayList<>();

        @Override
        public void send(String message) {
            messages.add(message);
        }

        public List<String> messages() {
            return List.copyOf(messages);
        }
    }

    public static void main(String[] args) {
        // Composition root: the application decides implementation and scope.
        RecordingSender sender = new RecordingSender();
        Clock clock = Clock.fixed(
            Instant.parse("2026-01-10T10:15:30Z"), ZoneOffset.UTC);

        BookingService service = new BookingService(sender, clock);
        service.confirm("BK-001");
        System.out.println(sender.messages());
    }
}
```

Run:

```bash
javac ManualBookingExample.java
java ManualBookingExample
```

Output:

```text
[confirmed:BK-001@2026-01-10T10:15:30Z]
```

In this approach, `main()` is the composition root. It chooses `RecordingSender`, provides a fixed clock, and constructs a `BookingService`. There is no container, yet **DI is already present**: collaborators are passed in from outside. Two `final` fields hold stable references after the service is constructed, and `Objects.requireNonNull` exposes missing-dependency errors right at wiring time.

Moving to CDI or Guice should mainly change **how those collaborators are created and supplied**. The `NoticeSender` contract and `BookingService`'s responsibilities can stay unchanged.

## 3. Jakarta CDI: Beans, Injection Points, and Contexts

**Jakarta CDI** is a *specification* for a bean model, injection, qualifiers, contexts, and lifecycles. Compatible runtimes implement that specification; CDI can be used in a Jakarta EE environment or a Java SE environment equipped with a suitable CDI implementation. CDI's emphasis is on **context-managed beans** and resolving beans based on type and qualifiers.

Key concepts:

| CDI concept | Purpose |
| --- | --- |
| **Bean** | A component recognized by CDI that can be managed/supplied to injection points |
| **Injection point** | A place declaring a bean need, such as a constructor parameter annotated with `@Inject` |
| **Bean type** | Types usable for resolving the bean |
| **Qualifier** | Label distinguishing beans of the same type when explicit selection is needed |
| **Scope/context** | Defines instance ownership boundaries and how instances are used per context |
| **Producer** | Method/field supplying an object built under custom rules |
| **Lifecycle callback** | Supported hooks for initializing/destroying beans at the proper stage |

An injection point `@Inject NoticeSender sender` is not enough when multiple eligible `NoticeSender` beans exist; CDI resolves beans based on **type and qualifiers**. Having no matching bean is an **unsatisfied dependency**; having multiple matching beans that cannot be disambiguated is an **ambiguous dependency**. These cases must be resolved via clear configuration/qualifiers, not by picking "whichever bean appears first."

### 3.1. CDI SE example with constructor injection

The illustrative snippet below includes a notification bean, a business bean, and a producer creating `Clock`. The API resides in the **`jakarta.*`** namespace. To run it, the project must provide the Jakarta CDI API and **a CDI runtime supporting Java SE**.

```java
import java.time.Clock;
import java.util.Objects;
import jakarta.enterprise.context.ApplicationScoped;
import jakarta.enterprise.context.Dependent;
import jakarta.enterprise.inject.Produces;
import jakarta.enterprise.inject.se.SeContainer;
import jakarta.enterprise.inject.se.SeContainerInitializer;
import jakarta.inject.Inject;

public class CdiBookingDemo {
    public interface NoticeSender {
        void send(String message);
    }

    @ApplicationScoped
    public static class ConsoleNoticeSender implements NoticeSender {
        @Override
        public void send(String message) {
            System.out.println(message);
        }
    }

    @Dependent
    public static class BookingService {
        private final NoticeSender sender;
        private final Clock clock;

        @Inject
        public BookingService(NoticeSender sender, Clock clock) {
            this.sender = Objects.requireNonNull(sender);
            this.clock = Objects.requireNonNull(clock);
        }

        public void confirm(String bookingId) {
            sender.send("confirmed:" + bookingId + "@" + clock.instant());
        }
    }

    @Dependent
    public static class ClockProducer {
        @Produces
        public Clock clock() {
            return Clock.systemUTC();
        }
    }

    public static void main(String[] args) {
        try (SeContainer container = SeContainerInitializer.newInstance()
                .addBeanClasses(
                    ConsoleNoticeSender.class,
                    BookingService.class,
                    ClockProducer.class)
                .initialize()) {
            BookingService service =
                container.select(BookingService.class).get();
            service.confirm("BK-CDI");
        }
    }
}
```

`SeContainerInitializer` boots a CDI container for Java SE and, in this example, explicitly lists the classes to include. After the runtime resolves `BookingService`, it supplies appropriate beans for `NoticeSender` and `Clock`. `ClockProducer` illustrates how to create a dependency lacking a suitable default constructor for the container to instantiate directly.

The `try-with-resources` block closes the **container**, allowing the runtime to terminate contexts and beans within the scopes it manages. **Do not infer** that any object created by the application and passed into the container will automatically be closed by the runtime. Ownership rules depend on how objects are declared/supplied to CDI.

In real projects, configure appropriate bean discovery and CDI implementation dependencies. The example uses `addBeanClasses(...)` to explicitly specify participating classes, illustrating the relationship among **registration**, **resolution**, and **wiring**.

### 3.2. Scopes: `@Dependent` and `@ApplicationScoped`

In the example:

- `ConsoleNoticeSender` has `@ApplicationScoped`: the contextual instance is used within the active application context. CDI may supply a **client proxy** at injection points for normal-scoped beans; the injected reference is not necessarily the underlying business object directly.
- `BookingService` has `@Dependent`: the bean belongs to the dependent scope and its lifecycle is tied to the owning object/context according to CDI rules. It is not an application singleton.
- `Clock` returned by the producer has no separate scope declared, so it receives the default scope rules corresponding to producer beans under the specification.

Do not treat `@ApplicationScoped` as "a single object across every JVM" or `@Dependent` as "always `new` on every method call." Scope defines **when the container creates and reuses contextual instances**, and objects may be represented through proxies.

When a resource must live for one request, session, or transaction, choose a scope suited to the runtime and active context; an application-scoped service directly holding mutable per-request data can cause state leakage.

### 3.3. Multiple beans with the same interface: using qualifiers

If we add `EmailNoticeSender` alongside `ConsoleNoticeSender` and both are eligible for `NoticeSender`, the default injection point can become ambiguous. CDI supports **qualifier annotations**:

```java
import jakarta.inject.Qualifier;
import java.lang.annotation.Retention;
import java.lang.annotation.Target;
import static java.lang.annotation.ElementType.*;
import static java.lang.annotation.RetentionPolicy.RUNTIME;

@Qualifier
@Retention(RUNTIME)
@Target({TYPE, FIELD, METHOD, PARAMETER})
@interface ExternalNotice {}

// On the chosen implementation:
// @ExternalNotice
// @ApplicationScoped
// class EmailNoticeSender implements NoticeSender { ... }

// At an injection point needing the qualified implementation:
// @Inject
// BookingService(@ExternalNotice NoticeSender sender, Clock clock) { ... }
```

This snippet only illustrates how to attach qualifiers; it is not a standalone compilable file. **Qualifiers specify selection intent**, not a guarantee that a bean is newly created or has a particular scope. If an injection point has a qualifier without a matching bean, CDI still reports an unsatisfied dependency.

## 4. Guice: Injector, Modules, and Bindings

**Google Guice** is a concrete DI library for Java. Guice uses an **`Injector`** to resolve requests, combines **bindings** from `Module`s, and supports constructor injection, providers, qualifier/binding annotations, and scopes. Unlike CDI, which is a specification with multiple runtime implementations, Guice itself is a concrete framework/container.

Key concepts:

| Guice concept | Purpose |
| --- | --- |
| **`Injector`** | Entry point and coordinator creating objects according to binding configuration |
| **`Module`** | Collection of binding rules supplied by the application |
| **`bind(A).to(B)`** | When `A` is needed, use implementation `B` according to configured rules |
| **`toInstance(...)`** | Supplies a pre-created instance |
| **Provider/`@Provides`** | Supplies objects through complex construction functions or runtime parameters |
| **Scope** | Defines how Guice-managed instances are reused |
| **Binding annotation** | Distinguishes dependencies of the same type |

### 4.1. Guice example with a registration module

The example below uses nested classes, Guice's `@Inject`, and a module declaring bindings for `NoticeSender` and `Clock`. The project requires the **Google Guice** library on the classpath to compile/run.

```java
import java.time.Clock;
import java.util.Objects;
import com.google.inject.AbstractModule;
import com.google.inject.Guice;
import com.google.inject.Inject;
import com.google.inject.Injector;
import com.google.inject.Scopes;

public class GuiceBookingDemo {
    public interface NoticeSender {
        void send(String message);
    }

    public static class ConsoleNoticeSender implements NoticeSender {
        @Override
        public void send(String message) {
            System.out.println(message);
        }
    }

    public static class BookingService {
        private final NoticeSender sender;
        private final Clock clock;

        @Inject
        public BookingService(NoticeSender sender, Clock clock) {
            this.sender = Objects.requireNonNull(sender);
            this.clock = Objects.requireNonNull(clock);
        }

        public void confirm(String bookingId) {
            sender.send("confirmed:" + bookingId + "@" + clock.instant());
        }
    }

    public static class BookingModule extends AbstractModule {
        @Override
        protected void configure() {
            bind(NoticeSender.class)
                .to(ConsoleNoticeSender.class)
                .in(Scopes.SINGLETON);

            bind(Clock.class).toInstance(Clock.systemUTC());
        }
    }

    public static void main(String[] args) {
        Injector injector = Guice.createInjector(new BookingModule());
        BookingService service = injector.getInstance(BookingService.class);
        service.confirm("BK-GUICE");
    }
}
```

`Guice.createInjector(...)` is the container startup point in this example. `BookingModule` declares that `NoticeSender` is fulfilled by `ConsoleNoticeSender` with singleton scope **within the corresponding injector**, and `Clock` uses an instance created at the composition root. `BookingService` only needs a constructor with `@Inject`; Guice can construct the service by resolving those dependencies.

`Scopes.SINGLETON` governs instance reuse for the binding inside an injector. Creating two different `Injector`s does not by default mean they must share a singleton. Similarly, `toInstance(...)` provides **an existing instance**, not a guarantee that Guice owns the resource and will close it on shutdown.

### 4.2. Providers and `@Provides` for complex construction

For clients needing configuration parameters, an equivalent producer can be defined via a `@Provides` method inside a module:

```java
import java.time.Clock;
import com.google.inject.AbstractModule;
import com.google.inject.Provides;

public class TimeModule extends AbstractModule {
    @Provides
    Clock clock() {
        return Clock.systemUTC();
    }
}
```

This is a standalone illustration. In real applications, providers can also accept injected dependencies or validated configuration data. A `@Provides` method expresses how to **create/obtain an object**, while call count and reuse still depend on the configured scope.

Guice also supports retrieval via a provider when there is a need to **obtain a dependency at usage time**, such as a fresh unit of work per task. However, **a Provider does not automatically guarantee creating a new instance**: a provider for a singleton binding can return the same instance across multiple calls.

### 4.3. Distinguishing implementations with binding annotations

When multiple `NoticeSender` implementations exist, Guice can use annotations such as `@Named` or a custom binding annotation. Example configuration by name:

```java
// Inside a Guice module:
// bind(NoticeSender.class)
//     .annotatedWith(Names.named("console"))
//     .to(ConsoleNoticeSender.class);

// At the constructor:
// @Inject
// BookingService(@Named("console") NoticeSender sender, Clock clock) { ... }
```

This snippet is a sketch: import `com.google.inject.name.Names` and `com.google.inject.name.Named` for the corresponding annotation usage, and ensure the binding matches the injection point exactly. Qualifiers/annotations that select implementations do not handle lifecycle by themselves.

## 5. Comparing the Two Container Models

Jakarta CDI and Guice can both solve the same problem: **supplying a `BookingService` with the right dependencies**. Differences lie in the component model, registration rules, scopes, and lifecycles.

| Criterion | Jakarta CDI | Google Guice |
| --- | --- | --- |
| Nature | DI/context specification with implementing runtimes | Concrete DI library |
| Common declarations | Beans, `@Inject`, qualifiers, producers, scopes | `@Inject`, modules, binding DSL, providers, scopes |
| Registration/discovery | Bean discovery or explicit registration via SE runtime | Modules/bindings, with support for instantiating concrete classes per Guice rules |
| Startup in Java SE | CDI runtime and `SeContainerInitializer` | `Guice.createInjector(...)` |
| Dependency resolution | By bean type, qualifiers, and bean eligibility rules | By binding key, type/annotation, and modules |
| Example scopes | `@Dependent`, `@ApplicationScoped`; other contexts depending on environment | Unscoped, singleton, and configured/supported scopes |
| Contextual instances | Context/proxy semantics for normal scopes | Follows scope semantics of binding/injector |
| Special object creation | `@Produces`, producer/disposer | `@Provides`, Provider, factories/bindings |
| Lifecycle management | Context semantics and CDI lifecycle callbacks | Requires explicit resource cleanup design; no default bean-destruction system matching all CDI contexts |
| What to check | Bean discovery, qualifiers, active context, proxyability | Valid bindings, scopes, instance reuse, application-coordinated cleanup |

**Do not mechanically equate** CDI's `@Dependent` with "Guice unscoped" in every scenario. Both can lead to creating multiple instances, yet CDI has distinct rules for **contextual instances, dependent objects, and destruction**; Guice has creation/reuse semantics defined by its bindings and scopes.

Similarly, `@ApplicationScoped` and `Scopes.SINGLETON` both express the idea of reusing a component broadly, yet **management scope, proxies, creation timing, and lifecycle** are not completely identical.

## 6. Rules That Must Not Be Left Ambiguous to the Container

### 6.1. Selecting exactly one implementation

A constructor requesting `NoticeSender` usually needs **one** object satisfying the contract. When multiple implementations exist, state clearly:

- Which component is used in the current environment?
- Is there a specific qualifier/key?
- When a bean/binding is missing, should startup halt or is an allowed fallback configured?
- When duplicated or ambiguous, should an error be raised or is an explicit priority defined?

For instance, product configuration might choose `sender.mode=console` or `sender.mode=email`. The composition root or container configuration mechanism must translate that value into a clear binding. `BookingService` should receive **the chosen sender**, instead of reading environment variables and instantiating adapters itself.

### 6.2. Scope and instance sharing

Clarify who must see the same state:

| Component | Selection guideline | Risk if chosen wrongly |
| --- | --- | --- |
| Immutable/shareable `Clock` | Can supply one instance to multiple services | Time tests become hard to reproduce if another clock cannot be injected |
| Thread-safe HTTP client/pool | Can be shared at application scope | A consumer closing it itself can break other consumers |
| Request-bound connection/transaction | Scoped to the appropriate unit of work | Holding a closed transaction in a long-lived service |
| Mutable shopping cart or request context data | Per request/workflow or passed as input data | User data gets mixed across requests |
| Mutable fake in unit tests | Created separately per test unless testing sharing | Tests interfere with each other through shared state |

An annotation such as `@Singleton` does not make a mutable object thread-safe. To share an instance, inspect the implementation and concurrent operations, especially for objects holding per-request state.

### 6.3. Resource ownership

A container can manage certain beans and destruction callbacks. Yet **an object receiving a dependency via its constructor does not automatically become the resource owner**. If two services receive the same client, one service should not call `close()` arbitrarily after each operation. Resources created by the application, opened inside methods, or passed into the container from outside need explicit ownership contracts.

With CDI, context and managed-bean lifecycles affect cleanup timing; hooks like `@PreDestroy` can be useful when the runtime manages the bean. With Guice, organize cleanup at the resource owner or via an added lifecycle management mechanism. In both cases, know **who closes, when, and whether any task is still using the resource**.

### 6.4. Wiring errors vs. runtime errors

Distinguish the error categories:

| Error | Example | Where best caught |
| --- | --- | --- |
| No matching dependency | `BookingService` needs `Clock` without any binding/producer | During graph resolution/creation |
| Ambiguous multiple dependencies | Two senders match the same injection point | When validating bindings/beans |
| Invalid config value | Negative timeout or unsupported mode | When parsing and validating configuration |
| Wrong scope or circular dependency | Singleton retains request object; constructor cycle | During graph/scope design and validation |
| Real adapter fails to connect | Database disconnected or HTTP error | Integration tests, health checks, or runtime |
| Resource closed prematurely | Shared client closed by one consumer via `close()` | Lifecycle tests, integration/concurrency tests |

A container can catch many binding errors at startup or dependency resolution, yet **not every error appears at startup**: lazy creation, providers, inactive contexts, and external resources can cause failures to surface later.

## 7. Business Testing Should Still Run in Plain Java

When replacing the composition root with a container, a unit test of `BookingService` should still verify business rules through **injected collaborators**, without booting the container. This keeps tests fast and focused on behavior.

Create `ManualBookingCheck.java` in the same directory as `ManualBookingExample.java`:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.List;

public final class ManualBookingCheck {
    private static final Instant FIXED_TIME =
        Instant.parse("2026-01-10T10:15:30Z");
    private static final Clock FIXED_CLOCK =
        Clock.fixed(FIXED_TIME, ZoneOffset.UTC);

    public static void main(String[] args) {
        fakeReceivesExpectedMessage();
        invalidInputDoesNotSend();
        missingDependencyFailsAtConstruction();
        failurePropagatesFromCollaborator();
        differentInstancesStayIndependent();
        System.out.println("PASS: 5 plain-Java DI checks");
    }

    private static void fakeReceivesExpectedMessage() {
        List<String> messages = new ArrayList<>();
        ManualBookingExample.BookingService service =
            new ManualBookingExample.BookingService(
                messages::add, FIXED_CLOCK);

        service.confirm("BK-T1");
        check(messages.equals(List.of(
            "confirmed:BK-T1@2026-01-10T10:15:30Z")),
            "Expected message with injected clock");
    }

    private static void invalidInputDoesNotSend() {
        List<String> messages = new ArrayList<>();
        ManualBookingExample.BookingService service =
            new ManualBookingExample.BookingService(
                messages::add, FIXED_CLOCK);

        boolean rejected = false;
        try {
            service.confirm(" ");
        } catch (IllegalArgumentException expected) {
            rejected = true;
        }
        check(rejected && messages.isEmpty(),
            "Invalid booking must not trigger a send");
    }

    private static void missingDependencyFailsAtConstruction() {
        boolean rejected = false;
        try {
            new ManualBookingExample.BookingService(null, FIXED_CLOCK);
        } catch (NullPointerException expected) {
            rejected = "sender".equals(expected.getMessage());
        }
        check(rejected, "Missing sender must fail immediately");
    }

    private static void failurePropagatesFromCollaborator() {
        ManualBookingExample.NoticeSender failing = message -> {
            throw new IllegalStateException("Send failed");
        };
        ManualBookingExample.BookingService service =
            new ManualBookingExample.BookingService(failing, FIXED_CLOCK);

        boolean propagated = false;
        try {
            service.confirm("BK-T2");
        } catch (IllegalStateException expected) {
            propagated = "Send failed".equals(expected.getMessage());
        }
        check(propagated, "Sender failure must not be swallowed");
    }

    private static void differentInstancesStayIndependent() {
        ManualBookingExample.RecordingSender first =
            new ManualBookingExample.RecordingSender();
        ManualBookingExample.RecordingSender second =
            new ManualBookingExample.RecordingSender();

        ManualBookingExample.BookingService a =
            new ManualBookingExample.BookingService(first, FIXED_CLOCK);
        ManualBookingExample.BookingService b =
            new ManualBookingExample.BookingService(second, FIXED_CLOCK);

        a.confirm("BK-FIRST");
        check(first.messages().size() == 1,
            "First instance must receive message");
        check(second.messages().isEmpty(),
            "Second instance must keep independent in-memory state");
    }

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }
}
```

Run with JDK 11 or later:

```bash
javac ManualBookingExample.java ManualBookingCheck.java
java ManualBookingCheck
```

Expected output:

```text
PASS: 5 plain-Java DI checks
```

The `check(...)` assertions explicitly throw `AssertionError`, so they take effect without the `-ea` flag. They verify **the consumer and supplied dependencies**: right message, right timestamp, no send on invalid input, missing dependency caught, and fake isolation across tests.

Such a unit test **does not confirm** that CDI or Guice is configured properly. Containers require a separate integration testing layer to check beans/bindings, qualifiers, scopes, and lifecycles.

### 7.1. Dividing testing objectives

| Test level | Execution | What does it prove? |
| --- | --- | --- |
| **Plain-Java unit test** | `new BookingService(fake, fixedClock)` | Consumer logic and collaborator contracts |
| **Container smoke test** | Boot CDI SE or Guice Injector and request `BookingService` | Bindings, producers, qualifiers, and basic graph creation |
| **Scope/lifecycle test** | Resolve multiple times, compare state/references appropriately, and close context | Reuse rules, contexts, and observable cleanup |
| **Adapter integration test** | Use test DB/HTTP/mail | Real resource configuration, connection errors, transactions/delivery |

Do not replace unit tests with a heavy container-booting test for every business branch. Conversely, you cannot rely solely on fakes to conclude the production application will start up with the real container.

## 8. Notes When Moving from Plain Java to CDI or Guice

A practical workflow:

1. **Keep contracts at the consumer.** Service constructors continue declaring required dependencies; avoid service locators and direct `new` inside business logic.
2. **Centralize wiring.** With CDI, define bean discovery/producers/qualifiers; with Guice, define the necessary modules and bindings.
3. **Select exactly one implementation for single-valued injection points.** If multiple candidates exist, configure qualifiers/keys or explicit selection decisions.
4. **Configure typed values before creating adapters.** Timeouts, endpoints, profiles, tokens, and parameters must be parsed and validated in the right place; do not make business services understand configuration sources.
5. **Decide scope from state and lifecycle.** Identify which instances are shared, which are per-request/transaction, and who manages cleanup.
6. **Separate consumer tests from container tests.** Logic can be tested in plain Java; registration/context behavior needs smoke tests in the runtime.
7. **Test failure paths.** Missing beans/bindings, two ambiguous candidates, factory exceptions, closed resources, and container shutdown.
8. **Verify deployability.** Bean discovery/classpath, dependency versions, proxyability, context environment, and lifecycle rules must match the real runtime.

### Common mistakes

**Assuming `@Inject` creates everything by itself.** The annotation tells the runtime where an injection point is, yet a valid bean or binding is still required for resolution. `Clock` required a producer or binding in the examples above.

**Confusing annotation names across ecosystems.** Framework versions may support different injection namespaces such as `jakarta.inject`, `javax.inject`, or proprietary APIs. Do not swap imports arbitrarily assuming compatibility; follow the specific API/runtime in use.

**Fetching dependencies from the container everywhere.** Calling `injector.getInstance(...)` or `container.select(...).get()` deep in business logic turns the container into a service locator, hiding direct dependencies. Container lookups should normally be limited to bootstrap or integration layers with clear responsibility.

**Holding request-scoped beans in singletons without understanding proxies/contexts.** With CDI, a client proxy can resolve the contextual instance at call time, yet requires an active context; with Guice, it requires the scope/provider mechanism configured by the system. Never infer from an annotation name that every instance works on any thread.

**Confusing singletons with concurrency-safe resources.** Reusing an instance via the container does not automatically synchronize state; you must know whether an adapter is thread-safe.

**Assuming the container always closes resources automatically.** Lifecycles depend on runtime, scope, resource origin, and registered hooks; a client created manually inside a method still needs cleanup per contract.

**Ignoring circular dependencies.** Two constructors requiring each other are usually a sign responsibilities need review. Providers or proxies can defer certain creation paths, but do not fix circular logic by themselves.

## 9. Case Study Exercise

A payment application has `PaymentService` needing `PaymentGateway` and `Clock`. Two implementations exist: `CardGateway` and `BankTransferGateway`. The application wants to choose the gateway from startup configuration; `PaymentService` handles multiple requests; and each payment also needs its own transaction.

Answer these questions:

1. In **plain Java**, what must the composition root create/accept to supply the right `PaymentGateway` to `PaymentService`?
2. In **CDI**, what beans, qualifiers/producers, or selection mechanism should be designed to avoid ambiguous injection points?
3. In **Guice**, how can binding keys and modules express the gateway choice?
4. Why should a mutable transaction not be held in a singleton `PaymentService`? Which part can use a factory/provider?
5. Which unit tests can run simply via `new PaymentService(fakeGateway, fixedClock)`? What additional checks does a container smoke test need?
6. Who is responsible for closing `PaymentGateway` if it wraps a shared network client, and who is responsible for finishing each payment's own transaction?

One solution outline: parse gateway configuration into a typed value at bootstrap; choose one explicit implementation in the composition root / CDI registration / Guice module; inject `PaymentGateway` via constructor. Transactions must be created and ended per unit of work, never holding the previous payment's state in a singleton. Plain-Java tests use a fake gateway and fixed clock; container tests check bindings/qualifiers/scopes; integration tests verify real connectivity and transactions.

**Takeaway:** Jakarta CDI and Guice are two realizations of the **DI container model**: accepting component rules, resolving injection points, creating or retrieving objects, and supplying them by scope. They automate wiring, yet do not replace designing contracts, processing order, thread safety, or resource ownership. Mastering **constructor injection, composition roots, and plain-Java testing** is the foundation for using either tool deliberately.
