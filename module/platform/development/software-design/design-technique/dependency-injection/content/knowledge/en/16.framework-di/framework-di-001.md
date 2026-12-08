# Mapping Manual DI to Framework Registration and Resolution

In the **DI in Frameworks** chapter of the **Dependency Injection** module, the key transition is not replacing every `new` statement with an annotation. It is shifting **the responsibility of assembling objects** from explicit statements in a **composition root** to **registration definitions and resolution rules** managed by a DI container.

When writing plain Java, we can create repositories, pricing policies, and services using constructor injection. When using a framework such as Spring or CDI, constructors still express the same required dependencies; the difference is that the container receives the declarations, locates the implementations, creates instances in the appropriate scope, and passes them into the constructors. **Inversion of Control (IoC)** is reflected in the fact that the business service does not decide who creates and wires its collaborators.

A high-quality migration must **preserve dependency contracts, business boundaries, scopes, and resource ownership**, not merely make the application start up.

After this lesson, you will be able to:

- Map step by step from `new` and manual constructor injection to framework **registration**, **resolution**, and **injection**.
- Distinguish a **bean definition** from an **actual instance**, **registration** from **implementation selection**, and **scope** from **resource lifecycle**.
- Use a plain Java 11 example as a baseline, then compare it against Spring configuration using `@Configuration` and `@Bean`.
- Understand the roles of `@Component`, `@Inject`, qualifiers, providers, factories, and scopes when using Spring/CDI.
- Recognize errors involving missing bindings, duplicate candidates, circular dependencies, incompatible scopes, and service locators.
- Keep plain-Java tests in the business layer, while adding container configuration checks and infrastructure integration tests in the right places.

## 1. What stays constant: the service still depends on contracts

Suppose a car rental application has a use case for creating a booking. It needs:

1. `PricingPolicy` to calculate the total price.
2. `BookingRepository` to persist the booking.
3. `BookingNotifier` to send a confirmation notification.
4. `RentalSettings` containing validated pricing and maximum rental day limits.

The consumer's design does not depend on how assembly is performed:

```java
final class BookingService {
    private final PricingPolicy pricing;
    private final BookingRepository repository;
    private final BookingNotifier notifier;
    private final RentalSettings settings;

    BookingService(
            PricingPolicy pricing,
            BookingRepository repository,
            BookingNotifier notifier,
            RentalSettings settings) {
        this.pricing = java.util.Objects.requireNonNull(pricing);
        this.repository = java.util.Objects.requireNonNull(repository);
        this.notifier = java.util.Objects.requireNonNull(notifier);
        this.settings = java.util.Objects.requireNonNull(settings);
    }
    // The book(...) method only uses the supplied dependencies.
}
```

The abbreviated snippet above illustrates the constructor signature; a **self-contained, runnable plain-Java** example is in section 4.

`BookingService` does not read environment variables itself, does not call `new JdbcBookingRepository(...)`, and does not query a registry to find the notifier. When migrating from manual DI to a DI container, **this constructor does not need to change** if the contracts and usage remain unchanged.

That is an important criterion for evaluating a migration: **business code needs little or no awareness of the container**.

## 2. From `new` statements to registration definitions

In plain Java, the composition root decides the implementations:

```java
RentalSettings settings = new RentalSettings(200_000L, 30);
PricingPolicy pricing = new WeeklyPricing();
BookingRepository repository = new InMemoryBookingRepository();
BookingNotifier notifier = new ConsoleBookingNotifier();
BookingService service =
        new BookingService(pricing, repository, notifier, settings);
```

This is a summarized wiring example; the types are defined in full in section 4. In a framework, the equivalent decisions need to be expressed as **bean/binding definitions**.

| Manual DI | Framework DI concept | Question answered |
| --- | --- | --- |
| `new WeeklyPricing()` | Register a definition providing `PricingPolicy` | Who knows how to create this implementation? |
| `new InMemoryBookingRepository()` | Register a bean/producer for `BookingRepository` | Which adapter is wired to this port? |
| `new BookingService(pricing, repo, notifier, settings)` | Constructor injection or parameterized factory method | When creating the service, where does the container obtain its dependencies? |
| Local variable holding an instance for sharing | Singleton/application scope or equivalent scope | Should the instance be recreated or reused? |
| Creating a separate instance per request | Request scope, provider, or appropriate factory | When is a new instance created? |
| `try-with-resources`/`close()` at the root | Lifecycle callback or bean destroy method | Who owns and reclaims the resource? |
| Choosing `WeeklyPricing` instead of `StandardPricing` | Qualifier, bean name, conditional registration, or explicit selection | When multiple candidates exist, who decides which one to use? |

**Registration is not immediate creation.** Depending on the container and scope, a definition may be used to create a bean at startup or when requested later. **Resolution** is the process by which the container determines which definition satisfies an injection point, based on type, qualifiers, and framework rules. **Injection** is passing the resolved instance into a constructor, method, or field via a supported mechanism.

### 2.1. Mental flow from manual to framework

```mermaid
flowchart TD
    Manual["Plain Java: composition root"] --> Create["Choose implementation and new objects"]
    Create --> Inject["Pass via constructor"]
    Registry["Framework: bean definitions / bindings"] --> Resolve["Container resolves type + qualifier + scope"]
    Resolve --> Make["Create or retrieve existing instance"]
    Make --> Inject
    Inject --> Service["BookingService uses contracts"]
```

Underneath, the consumer still calls `pricing.total(...)`, `repository.save(...)`, and `notifier.confirmed(...)`. **A DI container does not change business rules**; it replaces the wiring mechanism and manages the instances behind those contracts.

## 3. Responsibilities inside and outside the container

When moving to a framework, there are usually three clear areas:

| Area | What does it know? | What should it not do? |
| --- | --- | --- |
| **Domain/application service** | The contracts and values needed to execute the use case | Fetch beans from the container itself, decide the environment itself, instantiate adapters itself |
| **Infrastructure adapter** | How to implement database access, API calls, notifications; technical dependencies of the adapter | Force the domain to know JDBC, HTTP, or framework annotation details |
| **Composition root / configuration** | Bean definitions, implementation choices, configuration parameters, and lifecycle | Contain business algorithms or leak the registry mechanism into consumers |

In Spring, configuration can be `@Configuration` classes with `@Bean` methods, scanned `@Component` classes, or a controlled combination. In CDI, the conceptual equivalents are bean discovery, producers, injection points, and scopes. **Each framework has specific rules**; do not treat annotations as identical just because the conceptual names are similar.

Not every class requires an interface. An immutable `RentalSettings` can be registered under its concrete type; a `BookingRepository` port has a reason to exist because infrastructure must be isolated. A DI container does not by itself make every abstraction necessary.

## 4. Baseline for comparison: plain Java 11, no container

Save the following content into a file named `ManualWiringDemo.java`. The example is compatible with **Java 11 and later**, is self-contained with all required types, includes a composition root, and tests using fakes.

```bash
javac ManualWiringDemo.java
java ManualWiringDemo
```

```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public final class ManualWiringDemo {
    // Configuration is a validated value, not self-reading from the environment.
    static final class RentalSettings {
        final long dailyRate;
        final int maxDays;

        RentalSettings(long dailyRate, int maxDays) {
            if (dailyRate <= 0 || maxDays < 1) {
                throw new IllegalArgumentException("Invalid rental settings");
            }
            this.dailyRate = dailyRate;
            this.maxDays = maxDays;
        }
    }

    static final class Booking {
        final String id;
        final int days;
        final long totalPrice;

        Booking(String id, int days, long totalPrice) {
            this.id = Objects.requireNonNull(id);
            this.days = days;
            this.totalPrice = totalPrice;
        }
    }

    interface PricingPolicy {
        long total(long dailyRate, int days);
    }

    static final class WeeklyPricing implements PricingPolicy {
        @Override
        public long total(long dailyRate, int days) {
            if (dailyRate <= 0 || days < 1) {
                throw new IllegalArgumentException("Invalid pricing input");
            }
            long gross = Math.multiplyExact(dailyRate, days);
            return days >= 7 ? gross - gross / 10 : gross;
        }
    }

    interface BookingRepository {
        void save(Booking booking);
        Booking find(String id);
    }

    static final class InMemoryBookingRepository
            implements BookingRepository {
        private final Map<String, Booking> data = new HashMap<>();

        @Override
        public void save(Booking booking) {
            Objects.requireNonNull(booking);
            if (data.putIfAbsent(booking.id, booking) != null) {
                throw new IllegalArgumentException("Duplicate booking ID");
            }
        }

        @Override
        public Booking find(String id) {
            return data.get(id);
        }
    }

    interface BookingNotifier {
        void confirmed(Booking booking);
    }

    static final class ConsoleBookingNotifier implements BookingNotifier {
        @Override
        public void confirmed(Booking booking) {
            System.out.println("Confirmed " + booking.id);
        }
    }

    static final class BookingService {
        private final PricingPolicy pricing;
        private final BookingRepository repository;
        private final BookingNotifier notifier;
        private final RentalSettings settings;

        BookingService(
                PricingPolicy pricing,
                BookingRepository repository,
                BookingNotifier notifier,
                RentalSettings settings) {
            this.pricing = Objects.requireNonNull(pricing, "pricing");
            this.repository = Objects.requireNonNull(repository, "repository");
            this.notifier = Objects.requireNonNull(notifier, "notifier");
            this.settings = Objects.requireNonNull(settings, "settings");
        }

        Booking book(String id, int days) {
            if (id == null || id.isBlank()) {
                throw new IllegalArgumentException("Booking ID required");
            }
            if (days < 1 || days > settings.maxDays) {
                throw new IllegalArgumentException("Days out of range");
            }
            Booking booking = new Booking(
                    id, days, pricing.total(settings.dailyRate, days));
            repository.save(booking);
            notifier.confirmed(booking);
            return booking;
        }
    }

    // Outputs of the composition root can be grouped if needed at startup.
    static final class Graph {
        final BookingService service;
        final InMemoryBookingRepository repository;

        Graph(BookingService service,
              InMemoryBookingRepository repository) {
            this.service = Objects.requireNonNull(service);
            this.repository = Objects.requireNonNull(repository);
        }
    }

    static Graph compose() {
        RentalSettings settings = new RentalSettings(200_000L, 30);
        PricingPolicy pricing = new WeeklyPricing();
        InMemoryBookingRepository repository = new InMemoryBookingRepository();
        BookingNotifier notifier = new ConsoleBookingNotifier();
        BookingService service =
                new BookingService(pricing, repository, notifier, settings);
        return new Graph(service, repository);
    }

    static void testWithFakes() {
        RentalSettings settings = new RentalSettings(100_000L, 10);
        InMemoryBookingRepository repository = new InMemoryBookingRepository();
        List<Booking> notified = new ArrayList<>();
        BookingNotifier fakeNotifier = notified::add;

        BookingService service = new BookingService(
                new WeeklyPricing(), repository, fakeNotifier, settings);
        Booking booking = service.book("TEST-01", 2);
        if (booking.totalPrice != 200_000L
                || repository.find("TEST-01") != booking
                || notified.size() != 1 || notified.get(0) != booking) {
            throw new AssertionError("Incorrect booking flow");
        }
        System.out.println("Plain Java test: PASS");
    }

    public static void main(String[] args) {
        Graph graph = compose();
        Booking booking = graph.service.book("BK-001", 7);
        if (booking.totalPrice != 1_260_000L
                || graph.repository.find("BK-001") != booking) {
            throw new AssertionError("Incorrect booking result");
        }
        System.out.println("Total price: " + booking.totalPrice + " VND");
        testWithFakes();
    }
}
```

Expected output:

```text
Confirmed BK-001
Total price: 1260000 VND
Plain Java test: PASS
```

At a rate of `200_000` VND/day, a 7-day rental has a gross price of `1_400_000` VND, minus a 10% discount equals **1_260_000 VND**. The dependency graph wired in `compose()`:

```text
ManualWiringDemo.compose()
    -> RentalSettings
    -> WeeklyPricing implements PricingPolicy
    -> InMemoryBookingRepository implements BookingRepository
    -> ConsoleBookingNotifier implements BookingNotifier
    -> BookingService(pricing, repository, notifier, settings)
```

**Key point:** `BookingService` does not know `compose()` exists. Therefore, when replacing the assembly mechanism with a framework, the service does not need to know about the container; only the configuration at the application boundary changes.

## 5. Mapping to Spring with `@Configuration` and `@Bean`

With Spring Framework, an easy-to-follow migration approach is to **keep the business classes unchanged** and move the decisions from `compose()` into `@Bean` methods inside a `@Configuration` class.

The snippet below uses the nested types from `ManualWiringDemo.java` in section 4. Place both files in the same package so the package-private types in the example are accessible. **The Spring example requires the `spring-context` dependency and a JDK version compatible with the Spring version being used** (for example, Spring Framework 6 requires Java 17 or later). The plain Java section above still runs on Java 11 without Spring.

```java
import org.springframework.context.annotation.AnnotationConfigApplicationContext;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

public final class SpringWiringDemo {
    @Configuration(proxyBeanMethods = false)
    static class RentalConfiguration {
        @Bean
        ManualWiringDemo.RentalSettings rentalSettings() {
            return new ManualWiringDemo.RentalSettings(200_000L, 30);
        }

        @Bean
        ManualWiringDemo.PricingPolicy pricingPolicy() {
            return new ManualWiringDemo.WeeklyPricing();
        }

        @Bean
        ManualWiringDemo.BookingRepository bookingRepository() {
            return new ManualWiringDemo.InMemoryBookingRepository();
        }

        @Bean
        ManualWiringDemo.BookingNotifier bookingNotifier() {
            return new ManualWiringDemo.ConsoleBookingNotifier();
        }

        @Bean
        ManualWiringDemo.BookingService bookingService(
                ManualWiringDemo.PricingPolicy pricing,
                ManualWiringDemo.BookingRepository repository,
                ManualWiringDemo.BookingNotifier notifier,
                ManualWiringDemo.RentalSettings settings) {
            return new ManualWiringDemo.BookingService(
                    pricing, repository, notifier, settings);
        }
    }

    public static void main(String[] args) {
        try (AnnotationConfigApplicationContext context =
                new AnnotationConfigApplicationContext(
                        RentalConfiguration.class)) {
            ManualWiringDemo.BookingService service =
                    context.getBean(ManualWiringDemo.BookingService.class);
            ManualWiringDemo.Booking booking = service.book("BK-SPRING", 7);
            if (booking.totalPrice != 1_260_000L) {
                throw new AssertionError("Incorrect Spring wiring");
            }
            System.out.println("Spring total: " + booking.totalPrice);
        }
    }
}
```

If the classpath is configured properly for Spring, the business outcome matches the plain Java section: the 7-day rental total is **1,260,000 VND**. This example uses `getBean(...)` **only at the entry point** to obtain the root service, rather than calling the container from inside `BookingService`.

### 5.1. Reading the resolution process step by step

1. `new AnnotationConfigApplicationContext(RentalConfiguration.class)` creates the Spring context and processes the declared bean definitions.
2. The `@Bean pricingPolicy()` method registers how to provide a `PricingPolicy`; similarly, the other methods create the repository, notifier, and settings.
3. `@Bean bookingService(...)` declares that when creating `BookingService`, the container needs to resolve four parameters by type (along with Spring's qualifier and candidate rules).
4. In this configuration, each parameter has exactly one compatible bean, so the container has enough information to create the service.
5. The default scope for this kind of bean in Spring is **singleton within an application context**: multiple consumers in the same context can receive the same instance, which does not mean a JVM-wide singleton.
6. When `context.close()` is called, Spring executes the destruction sequence for context-managed beans according to applicable lifecycle callbacks. The in-memory example opens no resources that need closing.

**Note on `proxyBeanMethods = false`:** Spring still resolves `@Bean` method parameters through the container. We **do not call** `pricingPolicy()` directly from `bookingService()`; because if called like a normal Java method, the result may bypass the shared bean lookup mechanism. Passing parameters into the bean factory method makes dependency relationships explicit and less reliant on configuration class proxies.

### 5.2. A controlled mapping

| `ManualWiringDemo.compose()` | `SpringWiringDemo.RentalConfiguration` |
| --- | --- |
| `new RentalSettings(...)` | `@Bean rentalSettings()` |
| `new WeeklyPricing()` | `@Bean pricingPolicy()` |
| `new InMemoryBookingRepository()` | `@Bean bookingRepository()` |
| `new ConsoleBookingNotifier()` | `@Bean bookingNotifier()` |
| `new BookingService(pricing, repo, notifier, settings)` | `@Bean bookingService(pricing, repo, notifier, settings)` |
| `graph.service.book(...)` | Entry point retrieves root bean then calls `service.book(...)` |

In both approaches, **the dependency diagram of `BookingService` stays unchanged**. That is the expected outcome when business code is properly separated from the composition root from the start.

## 6. Component scanning and constructor injection

Spring also supports scanning classes annotated with `@Component`, `@Service`, or `@Repository` to register beans. For a Spring-managed class with only **one constructor**, Spring's automatic constructor injection can resolve the parameters without annotating that constructor with `@Autowired`.

**Illustrative** example, not named identically to the `BookingService` class in the standalone file in section 4:

```java
import org.springframework.stereotype.Service;

@Service
public final class BookingApplicationService {
    private final BookingRepository repository;
    private final PricingPolicy pricing;

    public BookingApplicationService(
            BookingRepository repository,
            PricingPolicy pricing) {
        this.repository = repository;
        this.pricing = pricing;
    }
}
```

The types `BookingRepository` and `PricingPolicy` here are understood as contracts in an actual application package, not code to be used directly with the nested types in section 4. For Spring to see the service and its dependencies, appropriate component scanning/imports or `@Bean` definitions must be configured.

**The two registration approaches are not mutually exclusive**, but do not accidentally register *the same service* both via `@Service` scanning and via another `@Bean`, creating two unintended candidates. You can choose a clear strategy per module: explicit configuration for adapters/integration parts and controlled scanning for suitable services.

### 6.1. CDI maps the same idea

In CDI/Jakarta Dependency Injection, a constructor can be marked with `@Inject`; a `@Produces` producer acts as a declaration of how to create a dependency; qualifiers distinguish beans of the same type; scopes such as `@ApplicationScoped` and `@RequestScoped` control lifecycle according to CDI.

Conceptual example:

```java
// Conceptual CDI sketch, not part of the standalone Java 11 file.
@ApplicationScoped
class BookingService {
    private final PricingPolicy pricing;

    @Inject
    BookingService(PricingPolicy pricing) {
        this.pricing = pricing;
    }
}
```

With CDI, dependencies and annotations are provided by the corresponding CDI API and runtime; syntax, discovery, producers, and scoped proxies are not completely identical to Spring. **Do not copy Spring's rules verbatim into CDI** just because both are called DI containers.

## 7. When multiple implementations exist: registration differs from selection

In section 5 there was only one `PricingPolicy` bean. Suppose we add `StandardPricing` alongside `WeeklyPricing`. If the injection point still simply requests `PricingPolicy` while multiple valid candidates exist, the container needs a selection rule:

```mermaid
flowchart TD
    Checkout["BookingService<br/>needs PricingPolicy"] --> Type["PricingPolicy"]
    Type --> Weekly["weeklyPricing<br/>WeeklyPricing"]
    Type --> Standard["standardPricing<br/>StandardPricing"]
    Type --> Choice{"Which candidate to choose?"}
    Choice --> Qualifier["Intentional qualifier / binding"]
```

In Spring, a bean can be specified via a qualifier:

```java
// Illustrative configuration snippet when two policies coexist.
@Bean("weeklyPricing")
PricingPolicy weeklyPricing() {
    return new WeeklyPricing();
}

@Bean("standardPricing")
PricingPolicy standardPricing() {
    return new StandardPricing();
}

@Bean
BookingService bookingService(
        @Qualifier("weeklyPricing") PricingPolicy policy,
        BookingRepository repository,
        BookingNotifier notifier,
        RentalSettings settings) {
    return new BookingService(policy, repository, notifier, settings);
}
```

The class names in this snippet are **top-level** forms extracted from the example for illustration; when used in a project, organize packages, imports, and Spring configuration appropriately. It replaces the corresponding bean methods in section 5; **do not add it alongside** the old `pricingPolicy()` bean.

Besides qualifiers, Spring also has `@Primary`, conditional/configuration mechanisms, and other bean selection rules. CDI has its own qualifiers. **Do not pick an implementation arbitrarily just to silence an ambiguous error**: the pricing policy is a business decision; the selection point must be explicit and testable.

If a use case needs **all** policies (for example, running multiple promotion rules) instead of exactly one policy, model a collection or selector with a clear contract, including ordering and combination rules. Do not confuse the need for multiple implementations with a configuration error.

## 8. Scope: create once, create many times, and short-lived dependencies

A DI container manages bean **scope**, but scope is not the same as declaring a field `final` in a service. A field `private final BookingRepository repository` does not indicate whether the repository is a singleton, request-scoped, a proxy, or an instance created per call.

| Scope/need | What does manual DI typically do? | What does a framework typically support? |
| --- | --- | --- |
| A shared stateless policy | Create one instance at the composition root, inject into multiple services | Singleton/application scope |
| A new object per request | Factory/provider creates per request | Request scope or provider via container API |
| A new instance every time it is needed | `Supplier<T>` or factory with a create-new contract | Prototype/dependent scope, depending on framework |
| A short-lived transaction/session | Factory opens session, `try-with-resources` closes it | Scoped bean/factory with transaction manager |
| A resource like a pool/network client | Root owns and closes on shutdown | Container-managed bean lifecycle/destroy hook if appropriate |

### 8.1. The trap of a singleton holding a prototype or request instance

Suppose `CheckoutService` is a singleton and its constructor receives a `BookingSession` created per request. If the session is created **once** while constructing the singleton, the service can retain the same session across multiple requests. In Spring, declaring a dependency as `prototype` does not automatically cause a singleton to receive a **new instance on every method call**: the singleton's constructor still runs according to the singleton's lifecycle. When per-operation creation is needed, explicitly design a `BookingSessionFactory` or a mechanism such as an appropriately scoped provider.

Some frameworks provide proxies for request scope; they can delegate calls to the current instance. However, **a proxy does not make using a request context outside a request valid**, nor does it automatically guarantee thread safety.

### 8.2. Resource ownership does not automatically transfer just from bean registration

If the container creates and owns a connection pool, an appropriate shutdown mechanism must be configured. If the root creates an HTTP client externally and merely registers that instance, **you cannot assume by default** that the container will close the client just like a bean it created itself; this depends on the registration method and framework lifecycle.

A consumer should not call `pool.close()` during a request just because it holds a reference to the pool. With JDBC, code borrowing a connection normally closes the logical connection per operation to return it to the pool, while the pool is closed when the application runtime/context shuts down. Similarly, a shared `ExecutorService` needs an owner that stops accepting tasks, waits for running work, and then shuts down in proper order.

## 9. Verifying the graph when the container is responsible for resolution

With plain Java, a missing constructor parameter can surface immediately at compile time in the `new BookingService(...)` call. With a container, errors often shift to the **graph resolution** step according to the active definitions.

| Symptom | Example | How to handle |
| --- | --- | --- |
| **Missing bean/binding** | `BookingService` requires `BookingRepository` but no adapter is registered | Add the definition or import the right configuration module |
| **Ambiguity** | Two `PricingPolicy` beans both match an injection point | Use a qualifier or an intentional selection rule |
| **Constructor cycle** | `BookingService → PaymentService → BookingService` | Review responsibilities; consider extracting a coordinator |
| **Wrong scope** | Singleton holds a request-bound session | Use a factory/provider/scoped proxy if truly needed, and manage ownership |
| **Bean creation failure** | Missing config property or connection pool fails to connect | Validate configuration, fail fast, and reclaim already opened resources |
| **Failure in a lazy bean** | Dependency was not created at startup | Test critical lazily created branches |

**Successful startup does not guarantee everything runs correctly.** A lazily created bean or a different profile configuration may only fail when used. Nor does a valid graph prove the database is reachable, the HTTP client won't time out, or a pricing policy calculates correctly.

During migration, keep verification levels separate:

1. **Plain-Java unit tests:** verify algorithms and use cases by supplying fake/in-memory adapters through the constructor.
2. **Container wiring tests:** start the context with the main configuration, ensuring required dependencies are resolved and qualifiers are correct.
3. **Integration tests:** use real adapters to verify connectivity, transactions, network errors, and shutdown.

There is no need to turn every unit test into a test that boots Spring. A `BookingService` that keeps a normal constructor can still be instantiated with `new BookingService(...)` in fast, container-independent tests.

## 10. Process for migrating an application from manual DI to a framework

Instead of sprinkling annotations across the codebase, follow a verifiable roadmap:

### Step 1 — Identify the current composition root

Find where adapters, policies, and root services are created. Document the list of edges, configurations, scopes, and resources that must be closed. If `new` logic is scattered inside services, **extract creation responsibility first** before replacing the mechanism with a framework.

### Step 2 — Preserve constructors and business contracts

Consumers receive the dependencies they genuinely need via constructors; do not introduce container APIs or service locators into the domain. Do not mechanically create interfaces just because the framework supports autowiring by interface.

### Step 3 — Register components with clear owners

Use `@Bean`/producers to register adapters that require configuration, network clients, pools, or validated values. Component scanning can be used for suitable services. Define names, qualifiers, environment conditions, and scopes **before** the application depends on them.

### Step 4 — Hand resolution over to the container

Replace `new BookingService(...)` statements at the root with a bean definition or a container-constructed service via constructor. Ensure each injection point has the exact set of candidates required. Only use `getBean(...)` at the entry point or integration boundaries with clear justification; **do not look up beans by name inside business logic**.

### Step 5 — Define scopes and lifecycle

List singletons, request/session beans, factories/providers, and resources with `close` or `shutdown`. For shared services, verify that stateful dependencies are managed safely; for request-scoped state, avoid holding short-lived instances inside singletons improperly.

### Step 6 — Test equivalence

Keep a container-independent behavioral test suite to compare manual wiring and framework wiring. Add context tests for environment configuration, different qualifiers/beans, startup error handling, and then integration test adapters that perform I/O.

### Step 7 — Use framework capabilities only when needed

Providers, conditional beans, laziness, interceptors, and scoped proxies are useful when solving a concrete requirement. Do not add them merely to mask circular dependencies or replace an unmodeled business decision.

## 11. Common mistakes

| Mistake | Consequence | How to improve |
| --- | --- | --- |
| Using `ApplicationContext.getBean(...)` inside every service | Service locator, hidden dependencies | Constructor injection with explicit types/contracts |
| Both component-scanning and declaring another bean for the same role without control | Two candidates or duplicate bean names | Pick one clear registration strategy and test the context |
| Putting `@Component` on every data class | Unnecessary beans and confusing lifecycles | Manage only suitable services/adapters; create value objects per context |
| Letting the container arbitrarily pick a policy when multiple implementations exist | Possible ambiguity or wrong pricing rule used | Intentional qualifier/default/selector |
| Assuming a singleton bean is thread-safe | Risk of race conditions with mutable state | Audit concurrency and dependency scopes |
| Injecting a short-lived session/transaction directly into a singleton | Holding an object with the wrong lifecycle | Factory/provider/scoped mechanism as needed |
| Enabling circular references/proxies just to start up | Masks an unresolved responsibility cycle | Refactor a coordinator or split contracts |
| Omitting `close`/shutdown because the container "will take care of it" | Connection, thread, or client leaks | Identify the owner and configure valid destroy callbacks |
| Running all unit tests with a framework context | Slow and hard to distinguish business vs wiring bugs | Keep plain-Java tests and add selective wiring tests |
| Treating Spring and CDI annotations as having identical semantics | Wrong bean discovery, qualifiers, or scopes | Follow the documentation for the actual container and version |

## 12. Self-assessment

**Exercise 1 — Mapping registration.** Plain Java has `PricingPolicy policy = new WeeklyPricing();` and `new BookingService(policy, repo, notifier, settings)`. In Spring with `@Bean`, how are the two corresponding actions expressed?

*Hint:* Declare a `@Bean` providing `PricingPolicy` and another `@Bean` providing `BookingService` with its dependencies as parameters. The container resolves the parameters from active bean definitions.

**Exercise 2 — Leaving the service unchanged.** Why does `BookingService` in section 4 not need to extend a Spring class or call `getBean` when moving to `SpringWiringDemo`?

*Hint:* The consumer already receives its contracts through the constructor. What changes is the dependency supplier, not the business behavior.

**Exercise 3 — Two beans of the same type.** A context has both `WeeklyPricing` and `StandardPricing` providing `PricingPolicy`. The constructor only asks for `PricingPolicy`. What must be done?

*Hint:* The container's resolution rules must identify an unambiguous candidate; use a sensible qualifier/default or a business selector when selection per request is needed. Do not rely on accidental registration order.

**Exercise 4 — Prototype inside a singleton.** A singleton receives an instance from a prototype bean directly via its constructor. Is it guaranteed that every method call on the singleton receives a new instance?

*Hint:* No. The singleton's constructor only runs when the singleton is created; to get a new instance per operation, use a factory/provider or an appropriate scope mechanism.

**Exercise 5 — Component scanning.** You annotated `BookingService` with `@Service` and still have another `@Bean bookingService(...)`. If both beans satisfy an injection point, what problem occurs?

*Hint:* There is a risk of ambiguity or duplicate registration; check bean names and active configuration, and choose one clear registration approach.

**Exercise 6 — Bean lifecycle.** The container creates a connection pool and a repository using that pool. Who should close a connection after each transaction, and who closes the pool when the context shuts down?

*Hint:* The component borrowing the connection returns the lease/connection per transaction; the container/runtime owning the pool closes it on shutdown according to the configured lifecycle. The repository does not close the pool itself after a single request.

**Exercise 7 — Testing scope.** The context starts up successfully, yet `BookingService.book(...)` could calculate the wrong price. What kinds of tests need to be added?

*Hint:* Plain-Java algorithm/functional tests and integration tests for external adapters. A wiring test does not prove business rules are correct.

## 13. Pre-migration checklist for framework DI

- Does business code already use **constructor injection** rather than instantiating or looking up infrastructure itself?
- Have you identified the **composition root** and the implementation, configuration, and scope decisions made there?
- Does each object-creation statement in manual DI have a **corresponding bean definition/registration** if the container needs to own it?
- For every injection point, are the type, generics, qualifiers, and candidate set unambiguous in the target environment?
- Have you avoided registering the same component multiple times via both scanning and `@Bean` unintentionally?
- Have you distinguished singleton, request, and prototype scopes, factories/providers, and ownership of closable resources?
- Have you checked for constructor cycles, missing dependencies, critical lazy beans, and differences between test and production configs?
- Does shutting down the container close pools, clients, and executors according to contract and in a safe order?
- Have you preserved plain-Java unit tests for consumers and added wiring/integration tests at necessary boundaries?
- If the framework were replaced, could domain/application services still be constructed and tested using plain constructors?

**Mapping manual DI to a framework** does not eliminate the role of the composition root; it **shifts how assembly is expressed and executed** to container-managed registration, resolution, and lifecycle. Constructors remain the place to declare required dependencies, contracts remain defined by the design, and implementation selection and scoping policies must be controlled intentionally. Mastering plain Java before adopting a container helps you read DI configuration as an **explainable, testable object graph**, rather than treating annotations as an automatic mechanism you do not need to understand.
