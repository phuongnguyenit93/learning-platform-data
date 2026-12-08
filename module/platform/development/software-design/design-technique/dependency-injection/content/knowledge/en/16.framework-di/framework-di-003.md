# Distinguishing Component Discovery Annotations from Dependency Contract Design

## 1. Two Different Questions in Framework DI

When first using a DI framework, people often see lines like `@Component`, `@Service`, or `@Repository` and assume "adding annotations means Dependency Injection is designed properly." In reality, **component discovery** and **dependency contract design** solve **two different problems**:

- **Discovery/registration:** *Which classes or factories does the container know to manage?* For example, a framework scans configured packages, detects classes marked with `@Component`, and registers bean definitions.
- **Contract:** *What capabilities does the business class truly need, of what types, and how much is it allowed to know about infrastructure?* For example, `BookingService` needs an operation `BookingRepository.saveConfirmed(...)`, without knowing JDBC, HTTP, or the bean name chosen by the framework.

From there arises a third question: **wiring** — given the registered components, which instance must the container choose to supply to the corresponding constructor parameter?

| Problem to solve | Question | Example | What does it not guarantee automatically? |
| --- | --- | --- | --- |
| **Component discovery** | Which classes/factories are visible to the container? | Detecting classes annotated with `@Service` or `@Component`. | Does not guarantee the class has a single responsibility or a good contract. |
| **Bean registration** | Which object definitions does the container manage? | Registering a repository via scanning or a `@Bean` method. | Does not guarantee the consumer depends on an appropriate abstraction. |
| **Dependency resolution/wiring** | Which object is supplied to a constructor? | Providing a `BookingRepository` bean to `BookingService`. | Does not guarantee the choice fits business rules or has a valid scope. |
| **Dependency contract design** | What behaviors is the consumer allowed to know and request? | A `BookingRepository` port defined by the application. | Does not automatically register an implementation or instantiate an object. |

In the **DI in Frameworks** chapter of the **DEPENDENCY_INJECTION** module, we continue studying **Dependency Injection** and **Inversion of Control (IoC)**: separating *using dependencies* from *creating and assembling objects*. Thinking in terms of **constructor injection, composition root, scope, and lifecycle** remains unchanged when moving from plain Java to a DI container. Annotations are merely **one way to provide metadata/configuration** so the framework can participate in that process.

> **Key message:** Annotations help the container *know what to manage or inject*; a good contract helps business logic *know only what it truly needs*. Those are two independent axes.

## 2. Common Annotations and Their Scope of Responsibility

The names below illustrate **Spring Framework/Spring Boot**. This is an example from **one ecosystem**, not a universal rule for every Java container. Some frameworks use different annotations, different discovery rules, or explicit registration without component scanning.

| Annotation or mechanism | General role in Spring | Does it design a business abstraction? |
| --- | --- | --- |
| `@Component` | Marks a class as a component candidate when inside an appropriate scan scope. | **No.** The class may still depend on concrete classes or interfaces. |
| `@Service` | A specialized component stereotype, typically indicating a service role. | **No.** A role name does not guarantee the Single Responsibility Principle. |
| `@Repository` | Stereotype for a data-access class; certain exception-translation mechanisms attach to this role. | **No.** Does not automatically shape a repository contract around use-case needs. |
| `@Controller` / `@RestController` | Marks a web/controller component in the appropriate context. | **No.** Does not replace designing the boundary between controller and application. |
| `@ComponentScan` | Configures the scope for finding component candidates. | **No.** Scanning more packages does not mean lower coupling. |
| `@Configuration` and `@Bean` | Allows declaring configuration and explicit bean-creation methods. | **Not automatically.** However, this is the proper place to select implementations during wiring. |
| `@Autowired` | Expresses an injection point/requirement in Spring; a single constructor can usually be recognized without writing this annotation. | **No.** A constructor accepting the wrong types is still a poor contract. |
| `@Qualifier` / `@Primary` | Helps distinguish candidates when multiple beans are type-compatible. | **No.** This is bean selection configuration, not the business meaning of a port. |
| `@Scope` / lazy configuration | Affects scope and instantiation timing per container mechanisms. | **No.** They do not make a stateful adapter thread-safe. |

An important detail about Java: **annotations are not magic executed automatically by the language**. Java lets you declare metadata; a framework must have a mechanism to read, process, and construct components from that metadata. If you simply run `javac`/`java` on an annotated class without a running container, discovery annotations will not instantiate and inject a repository on their own.

Nor do all beans originate from component scanning. A bean can be registered via `@Bean`, framework configuration, integration modules, or programmatic registration APIs. Therefore, do not equate **"managed bean"** with **"class annotated with `@Component`"**.

## 3. Why Adding `@Service` Does Not Solve Coupling

Consider an example describing a business class:

```java
// Illustrative Spring code; infrastructure types are hypothetical.
@Service
public class BookingService {
    private final JdbcBookingRepository repository;

    public BookingService(JdbcBookingRepository repository) {
        this.repository = repository;
    }

    public void confirm(String bookingId) {
        repository.executeSql(
                "UPDATE bookings SET confirmed = true WHERE id = ?",
                bookingId);
    }
}
```

If `JdbcBookingRepository` is discovered by Spring, the application may **inject successfully**. Yet the service still:

1. Knows the **concrete infrastructure class** `JdbcBookingRepository`.
2. Knows SQL statements and table structure outside the main responsibility of the use case.
3. May have to be modified when switching to another adapter.
4. Is hard to test with a fake that only expresses the need to record confirmation.

**A working container does not mean the architecture separates responsibilities well.** The framework only handles object creation/provision according to configuration; it does not figure out on its own that business logic should depend on a small abstraction instead of JDBC details.

Another approach that is still poor:

```java
@Service
public class BookingService {
    private final BookingRepository repository;

    public BookingService(BookingRepository repository) {
        this.repository = repository;
    }

    // Problem if BookingRepository still exposes technical APIs:
    public void confirm(String bookingId) {
        repository.executeSql(
                "UPDATE bookings SET confirmed = true WHERE id = ?",
                bookingId);
    }
}
```

Even though the consumer now depends on an **interface**, the `BookingRepository` interface here still exposes an operation meaning "execute SQL." Merely turning `JdbcBookingRepository` into an interface or moving it to another package **does not guarantee** reduced coupling along the business axis.

The question to ask before adding annotations: "What does the use case want to ask **of** storage?" The answer may be **`markConfirmed(bookingId)`**, not "run SQL."

## 4. Contracts Should Reflect the Consumer's Needs

To design according to the **Dependency Inversion Principle (DIP)**, we can let the application layer define an **outbound port**:

```java
public interface BookingRepository {
    void markConfirmed(String bookingId);
}
```

`BookingService` receives the port via its constructor:

```java
public final class BookingService {
    private final BookingRepository repository;

    public BookingService(BookingRepository repository) {
        this.repository = java.util.Objects.requireNonNull(
                repository, "repository");
    }

    public void confirm(String bookingId) {
        if (bookingId == null || bookingId.isBlank()) {
            throw new IllegalArgumentException("Invalid bookingId");
        }
        repository.markConfirmed(bookingId);
    }
}
```

The infrastructure adapter implements it:

```java
// Conceptual illustration; not a complete JDBC implementation.
public final class JdbcBookingRepository implements BookingRepository {
    // Receives required client/JDBC abstraction from bootstrap.
    // ... constructor and fields ...

    @Override
    public void markConfirmed(String bookingId) {
        // Translates the application's request into a persistence operation.
        // SQL, transactions, and error mapping are handled at the proper boundary.
    }
}
```

The snippets above illustrate **type and responsibility boundaries**, not a standalone set of files that compiles immediately like the plain-Java program in section 6.

### Who owns the abstraction?

If `BookingRepository` describes a capability needed by a use case, a reasonable place for it is **application** (or domain if the domain itself genuinely needs that contract), not inside a package dedicated solely to JDBC.

```text
com.example.booking
├── domain
│   └── Booking.java
├── application
│   ├── port
│   │   └── out
│   │       └── BookingRepository.java
│   └── usecase
│       └── BookingService.java
├── infrastructure
│   └── persistence
│       └── JdbcBookingRepository.java
└── bootstrap
    └── ApplicationConfiguration.java
```

Desired source-code dependency direction:

```mermaid
flowchart TD
    APP["application / BookingService"]
    PORT["application.port.out / BookingRepository"]
    INFRA["infrastructure / JdbcBookingRepository"]
    BOOT["bootstrap / container configuration"]
    APP -->|"uses contract"| PORT
    INFRA -->|"implements"| PORT
    BOOT -. "selects and registers components" .-> APP
    BOOT -. "selects adapter" .-> INFRA
```

At runtime, `BookingService` still **invokes methods on the adapter** through the interface. However, the service's code **does not need to import infrastructure classes**. The wiring configuration code (composition root or framework configuration module) is the part permitted to know both.

**File location is not the only criterion.** If an interface sits in `application.port.out` yet returns `ResultSet`, accepts `EntityManager`, or throws `SQLException` as part of a contract forcing business logic to handle it, infrastructure details still leak into the core. Examine method names, parameter/return types, error conventions, and contract semantics as well.

### Does every class need an interface?

No. A pure value object or simple internal calculation can be used directly. An interface is useful when it represents a **substitutable boundary or stable contract** that consumers truly need—not because you want every class prefixed with `I` or because component scanning is being used.

## 5. Component Discovery, Bean Selection, and Constructor Injection Are Separate Steps

A simplified conceptual timeline for a container:

```mermaid
flowchart LR
    SCAN["Find/discover bean definitions"]
    REG["Register candidates and metadata"]
    RESOLVE["Select bean matching dependency"]
    CREATE["Create instance, apply scope/lifecycle"]
    INJECT["Supply reference to constructor"]
    RUN["Consumer uses contract"]

    SCAN --> REG --> RESOLVE --> CREATE --> INJECT --> RUN
```

This is a **conceptual model**, not a mandatory execution order for every framework. Some beans are created lazily, some use proxies, some are registered explicitly without scanning, and containers may organize steps differently.

Separating each responsibility helps diagnose errors:

| Symptom | Possible cause group | What to check |
| --- | --- | --- |
| Container lacks a `BookingRepository` bean | Adapter is not registered or outside scan scope; missing `@Bean`/config module. | Check scan scope and implementation registration. |
| Multiple compatible `BookingRepository` beans | No unique selection rule for the injection point. | Check bean candidates, selection config, qualifier/primary if appropriate. |
| Injected successfully, yet logic remains tied to JDBC | Consumer or contract knows infrastructure details. | Refactor contracts and dependency direction; annotations will not fix this. |
| Bean injected, yet first request fails | Lazy target, unconnected resource, or external dependency failure. | Check creation timing, readiness, and runtime error handling. |
| A singleton service retains data from a previous request | Wrong scope/lifetime chosen; shared mutable state. | Separate per-request data from long-lived fields or use an appropriate scope. |

"Discovered by the container" is only **one prerequisite of wiring**. The next step is selecting an implementation that satisfies type, scope, and configuration conditions. After wiring succeeds, business policies and operational behavior still need testing.

## 6. Standalone Plain-Java Example: Right Contracts Before Framework

To avoid annotation dependency, let us build the same structure using **Java 11 or later** and an explicit composition root. Afterward we will see how a framework can replace the **wiring mechanism** without changing the nature of the contracts.

Save the entire snippet below into **`Main.java`**:

```java
import java.util.HashSet;
import java.util.Objects;
import java.util.Set;

public class Main {
    // Outbound port shaped by use-case needs.
    interface BookingRepository {
        void markConfirmed(String bookingId);
    }

    interface BookingNotifier {
        void notifyConfirmed(String bookingId, String destination);
    }

    // Policy/use case unaware of implementation classes.
    static final class BookingService {
        private final BookingRepository repository;
        private final BookingNotifier notifier;

        BookingService(BookingRepository repository, BookingNotifier notifier) {
            this.repository = Objects.requireNonNull(
                    repository, "repository");
            this.notifier = Objects.requireNonNull(
                    notifier, "notifier");
        }

        void confirm(String bookingId, String destination) {
            if (bookingId == null || bookingId.isBlank()) {
                throw new IllegalArgumentException(
                        "Invalid bookingId");
            }
            if (destination == null || destination.isBlank()) {
                throw new IllegalArgumentException(
                        "Invalid destination");
            }

            repository.markConfirmed(bookingId);
            notifier.notifyConfirmed(bookingId, destination);
        }
    }

    // Adapter knows only in-memory storage in this example.
    static final class InMemoryBookingRepository
            implements BookingRepository {
        private final Set<String> confirmed = new HashSet<>();

        @Override
        public void markConfirmed(String bookingId) {
            confirmed.add(bookingId);
        }

        boolean isConfirmed(String bookingId) {
            return confirmed.contains(bookingId);
        }
    }

    // Adapter knows only printing notifications to the console.
    static final class ConsoleBookingNotifier implements BookingNotifier {
        @Override
        public void notifyConfirmed(String bookingId, String destination) {
            System.out.println(
                    "Sent confirmation " + bookingId + " to " + destination);
        }
    }

    // Composition root: where implementations are chosen and instantiated.
    public static void main(String[] args) {
        InMemoryBookingRepository repository =
                new InMemoryBookingRepository();
        BookingNotifier notifier = new ConsoleBookingNotifier();

        BookingService service = new BookingService(repository, notifier);
        service.confirm("B-101", "customer@example.com");

        System.out.println("Saved? " + repository.isConfirmed("B-101"));
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 Main.java
java Main
```

Expected output:

```text
Sent confirmation B-101 to customer@example.com
Saved? true
```

From this code we can separate three questions:

1. **Which contracts are stable?** `BookingService` only needs `BookingRepository` and `BookingNotifier` with two behaviors named after the use case.
2. **Which implementations are supplied?** `InMemoryBookingRepository` and `ConsoleBookingNotifier`, decided by `Main.main()`.
3. **Where does a container participate if needed later?** Object creation and wiring in `main()` can be replaced by a framework's bean registration/resolution mechanism **without introducing SQL or framework metadata into the use case**.

### Testing with fakes, without component scanning

Add the following class **outside class `Main`** at the end of `Main.java`:

```java
class BookingServiceTest {
    static final class RecordingRepository
            implements Main.BookingRepository {
        String lastConfirmed;

        @Override
        public void markConfirmed(String bookingId) {
            lastConfirmed = bookingId;
        }
    }

    static final class RecordingNotifier implements Main.BookingNotifier {
        String lastBookingId;
        String lastDestination;
        int calls;

        @Override
        public void notifyConfirmed(String bookingId, String destination) {
            lastBookingId = bookingId;
            lastDestination = destination;
            calls++;
        }
    }

    public static void main(String[] args) {
        RecordingRepository repository = new RecordingRepository();
        RecordingNotifier notifier = new RecordingNotifier();

        Main.BookingService service =
                new Main.BookingService(repository, notifier);
        service.confirm("B-202", "test@example.com");

        if (!"B-202".equals(repository.lastConfirmed)) {
            throw new AssertionError("Repository received wrong ID");
        }
        if (!"B-202".equals(notifier.lastBookingId)
                || !"test@example.com".equals(notifier.lastDestination)
                || notifier.calls != 1) {
            throw new AssertionError("Notifier received wrong data");
        }

        boolean rejected = false;
        try {
            service.confirm("", "test@example.com");
        } catch (IllegalArgumentException expected) {
            rejected = true;
        }
        if (!rejected) {
            throw new AssertionError("Must reject blank bookingId");
        }

        System.out.println("PASS: contract and use case tested independently");
    }
}
```

Run:

```bash
javac -encoding UTF-8 Main.java
java BookingServiceTest
```

Expected output:

```text
PASS: contract and use case tested independently
```

The test loads no context, scans no annotations, and needs no database. This proves **the contract design is clear enough to build fakes and test behavior**. It **does not prove** that the real container discovers the right components, injects the right beans, creates the right proxies/scopes, or that production adapters work.

> **Scope note:** `HashSet` is a single-threaded sample store, not a production persistence solution or a safe data store under concurrent updates. DI does not by itself provide thread safety, transactions, or durability.

## 7. Bringing the Same Design into a Framework: Two Registration Approaches

Keeping the exact meaning of the two contracts `BookingRepository` and `BookingNotifier`, we can let a framework supply instances. The two examples below are **Spring illustrative patterns**: they require libraries, application configuration, and proper files/packages, and are **not** continuations you can paste straight into `Main.java` from section 6 to run with plain `javac`.

### Approach A — Component scanning with stereotypes

```java
// application.port.out.BookingRepository.java
public interface BookingRepository {
    void markConfirmed(String bookingId);
}

// application.usecase.BookingService.java
@org.springframework.stereotype.Service
public class BookingService {
    private final BookingRepository repository;

    public BookingService(BookingRepository repository) {
        this.repository = java.util.Objects.requireNonNull(repository);
    }

    public void confirm(String bookingId) {
        repository.markConfirmed(bookingId);
    }
}

// infrastructure.persistence.InMemoryBookingRepository.java
@org.springframework.stereotype.Repository
public class InMemoryBookingRepository implements BookingRepository {
    private final java.util.Set<String> confirmed =
            java.util.concurrent.ConcurrentHashMap.newKeySet();

    @Override
    public void markConfirmed(String bookingId) {
        confirmed.add(bookingId);
    }
}
```

The blocks in comments represent **separate files** in a Spring project, not three `public` types inside a single Java file.

If the container **is configured to scan** the appropriate packages, it can detect `BookingService` and `InMemoryBookingRepository`. Then it can resolve the `BookingRepository` parameter in the service's constructor to the registered adapter instance.

Why does **`BookingRepository` not have `@Component`**? Because an interface only expresses a **contract**, not a concrete object for the framework to instantiate via an ordinary constructor. The container needs a **corresponding implementation or factory**. Annotating an interface does not cause a matching implementation instance to materialize on its own.

**Note:** a single constructor usually does not need `@Autowired` in standard Spring usage; that is a framework convenience detail. With or without `@Autowired`, good design still comes from **required constructor parameters and their contracts**.

### Approach B — Explicit registration with `@Bean`

When you want both the service and adapters to remain completely unaware of framework annotations, Java configuration can select and wire them:

```java
// An illustrative Spring configuration pattern; do not paste into plain Main.java.
@org.springframework.context.annotation.Configuration
public class BookingConfiguration {

    @org.springframework.context.annotation.Bean
    BookingRepository bookingRepository() {
        return new InMemoryBookingRepository();
    }

    @org.springframework.context.annotation.Bean
    BookingNotifier bookingNotifier() {
        return new ConsoleBookingNotifier();
    }

    @org.springframework.context.annotation.Bean
    BookingService bookingService(
            BookingRepository repository,
            BookingNotifier notifier) {
        return new BookingService(repository, notifier);
    }
}
```

In Approach B, it is assumed that `BookingService`, `InMemoryBookingRepository`, and `ConsoleBookingNotifier` are **not simultaneously registered again via scanning**, unless configuration intentionally manages multiple beans. `@Bean` directly expresses the composition root as container configuration: this place knows concrete classes; the consumer keeps its dependency contracts.

### Comparing the two approaches

| Approach | Source of bean definitions | Pros | Watch out for |
| --- | --- | --- | --- |
| **Scan + stereotypes** | Annotations on classes and scan scope | Convenient with many components, minimal registration code. | Depends on scan scope; can over-register or miss beans; core modules may acquire framework annotations. |
| **Explicit `@Bean`** | Configuration methods creating objects | Wiring and implementation selection live in a clear place, helping keep core plain Java. | Configuration must be maintained; avoid duplicate registration alongside scanning. |
| **Manual DI** | `new` and constructors in `main()` | No container needed; clear mechanics, easy to learn and test. | As graphs, scopes/lifecycles grow complex, manual management takes more effort. |

**There is no universally right registration method.** What matters is not letting the registration mechanism dictate business contract design in reverse.

## 8. Multiple Implementations: Bean Selection Configuration Differs from Business Policy

Suppose there are two implementations:

```java
@Repository
class JdbcBookingRepository implements BookingRepository { /* ... */ }

@Repository
class InMemoryBookingRepository implements BookingRepository { /* ... */ }
```

The snippet above only **illustrates candidate classes**, not a complete Java file. If both are registered and an injection point requests a single `BookingRepository`, the container needs to know **which one to pick**. Having an interface **does not arbitrate** between two implementations on its own.

In Spring, you can use `@Qualifier`, `@Primary`, profiles/conditional registration, or a `@Bean` configuration choosing the implementation depending on design. Yet that is a **wiring decision**; it does not replace the `markConfirmed` contract.

### Avoid letting selection annotations leak infrastructure into the application

Example:

```java
@Service
class BookingService {
    BookingService(
        @Qualifier("jdbcBookingRepository") BookingRepository repository) {
        // ...
    }
}
```

This is not necessarily wrong in every system, but the bean name `jdbcBookingRepository` brings a **technology choice** into the consumer's signature. If the goal is an application unaware of implementations, move the selection decision to configuration/wiring at the boundary.

In a small project, using `@Qualifier` in appropriate places can be simple and transparent. When weighing it, ask: "If we switch the repository from JDBC to an API adapter, which classes must change?" If the service must be modified solely because of a bean name, configuration coupling has leaked into business logic.

### When selection varies per request

Another scenario is when each request needs a different strategy, such as email vs. SMS. In that case, do not pick a single fixed bean at startup and expect the container to switch dynamically by `request.channel`. Instead, inject a **narrowly contracted selector/factory** that takes request data and returns a registered strategy.

This is **runtime application selection policy**, distinct from **bean discovery** and distinct from `@Primary` used to select a default candidate at an injection point.

## 9. Scanning Is Not an "Architectural Boundary"

A system might declare:

```java
@ComponentScan("com.example")
```

The container is permitted to find components within the configured scope. That **does not enforce** rules such as:

- Does package `application` import `infrastructure`?
- Does `BookingService` retain a single business responsibility or contain SQL, HTTP, and UI formatting?
- Do `BookingRepository` methods express use-case intent or merely mirror an ORM's API?
- Are there circular dependencies between modules?
- Is per-request data being held inside a singleton?

Component discovery annotations and the **container-level** dependency graph differ from the **source-code-level** dependency graph. Even when the container wires everything successfully, source dependency direction can still be wrong.

### Do not let component scanning sprawl arbitrarily across modules

In a large system, broad scanning can accidentally register test/experimental implementations, multiple beans of the same type, or classes that should not be instantiated in the current environment. Overly narrow scanning leaves annotated classes **undiscovered**.

Therefore, package/module design and scan scope are **configuration decisions**, not inherent properties of annotations. A valid component outside the scan path still may not become a bean.

When you want explicit control over wiring across modules, use explicit configuration or deliberate registration mechanisms rather than relying on an assumption that "every `@Component` will be found."

## 10. Constructors, Scopes, and Lifecycles Still Must Be Designed Properly

A container can instantiate objects for the developer, but it cannot deduce every application invariant automatically.

### Required dependencies

The constructor should express required collaborators:

```java
BookingService(
    BookingRepository repository,
    BookingNotifier notifier)
```

Having the container supply instances does not replace `null` checks, data contracts, or business preconditions where validation is needed. A setter with an injection annotation can still mask a missing-dependency state if the class is used outside the container or configuration fails to ensure the setter ran before use.

### Scope cannot be inferred from stereotypes

Do not interpret `@Service` as "automatically safe to share" or `@Repository` as "manages transactions on its own." Scope and lifecycle are governed by the framework, configuration, and how objects are instantiated. If an instance is shared across multiple requests, internal mutable state must be safe for concurrent access.

```java
@Service
class UnsafeBookingService {
    private String currentCustomer; // Per-request state held in a field.

    void confirm(String customer) {
        currentCustomer = customer;
        // Two requests can overwrite each other before finishing.
    }
}
```

Even though the class has `@Service` and is managed by the container, state like `currentCustomer` can still race when concurrent requests share the instance. Pass per-request data via **method parameters** or design an appropriate scope.

### Proxies and instantiation timing

Containers sometimes inject a **proxy** instead of the real target—for example, to support scopes, laziness, or AOP. A consumer constructor receiving a non-`null` reference does not prove the target has been instantiated or the backend is connected.

With proxy-based interception, an internal call from the target via `this.method()` may bypass the proxy, causing behaviors like transaction/security advice not to apply as expected. These limits depend on the technology; discovery annotations do not define AOP behavior by themselves.

### Resource ownership

If an adapter holds a connection pool, HTTP client, or thread pool, clarify who creates, owns, and closes it. Some containers support lifecycle callbacks, yet a **factory/constructor that opens a resource and fails before handing it off** still needs proper internal cleanup. Never let a business consumer close a shared dependency just because it was injected into a field.

## 11. Separating Contract Unit Tests from Container Tests

**Plain-Java unit tests** in section 6 answer:

- When given a fake `BookingRepository`, does the service call `markConfirmed` properly?
- Given blank input, does the service reject it before writing data?
- Can the service operate without annotation scanning or booting the full application?

However, the following require **integration tests with the real framework/configuration** when they matter:

| Goal | Suitable test type | Why |
| --- | --- | --- |
| `BookingService` applies confirmation rules properly | Unit test with plain-Java fakes. | Does not depend on bean creation mechanics. |
| No bean missing due to wrong scan path | Context/bootstrap test. | Needs to run actual registration mechanics. |
| Multiple implementations selected per profile | Configuration/container test. | Depends on real conditions and registration. |
| Injection via qualifier/primary is right | Container wiring test. | Candidate resolution is the container's responsibility. |
| Transaction/security advice is invoked | Integration test through real proxy/interceptor. | Direct `new` in unit tests bypasses proxy behavior. |
| Target resource closed per scope | Lifecycle/integration test. | Depends on actual scope/callbacks and owner. |
| Real database or API works | Adapter/integration test with controlled infrastructure. | Fakes do not prove real adapter correctness. |

Do not force every unit test to boot the whole container just to check a simple business rule. Conversely, do not treat unit-test passes with fakes as proof that framework scanning, profiles, bean ambiguity, or proxies are configured properly.

## 12. Process for Migrating from Manual DI to Framework DI Without Losing Boundaries

1. **Write the use case in plain Java first.** Define business behavior and the collaborators the use case genuinely needs.
2. **Design abstractions around consumer needs.** Favor business-meaningful methods, suitable data types, and clear error contracts.
3. **Create separate infrastructure adapters.** Adapters know specific SQL/HTTP/SDK details; consumers do not.
4. **Wire manually once.** Construct adapters and pass them via constructor in `main()`; verify the service independently with fakes.
5. **Choose a registration mechanism when adding a framework.** Use scan/stereotypes or `@Bean`, avoiding unintended duplicate registrations.
6. **Audit candidate resolution.** Does every injection point have a suitable implementation? When multiple beans exist, where is selection configured?
7. **Audit scopes and lifecycles.** Which instances are shared; which resources need closing; is request data retained in the wrong scope?
8. **Verify framework mechanics with integration tests.** Correct scan paths, bean wiring, profiles, proxies/laziness, lifecycles, and bootstrap failures.
9. **Preserve implementation substitutability.** Try swapping an adapter in configuration; if business policy must change just because of a bean name or SQL API, revisit boundaries.
10. **Do not add abstractions purely for form.** If a class does not need an interface because there is no clear boundary, do not force one just to make scanning easier.

As the codebase grows, the metric is not **counting how many classes carry annotations**, but being able to explain clearly: **what the service needs, who owns contracts, who selects implementations, who manages lifecycles, and how far infrastructure changes reach**.

## 13. Common Pitfalls Table

| Claim or practice | Problem | How to address |
| --- | --- | --- |
| "Adding `@Service` gives you good DI design." | Stereotypes do not define dependency boundaries. | Evaluate constructors, contracts, and coupling direction. |
| "An interface with `@Component` makes the container generate an implementation." | An interface does not provide a concrete instantiable object on its own. | Register an actual adapter/factory. |
| "`@Autowired` on fields is enough instead of constructor injection." | Dependencies are hidden from the constructor, making plain-Java instantiation hard. | Prefer constructor injection for required dependencies. |
| "Having an interface makes business logic tech-independent." | The interface can still expose SQL, HTTP, ORM, or SDK types. | Design ports in the language of the use case. |
| "Scanning all packages is always safer." | Accidental component registration, duplicate beans, hard-to-control startup. | Restrict scan/registration scope deliberately. |
| "Failing to inject a bean means the interface must change." | It might simply be missing registration or a wrong scan path. | Debug container configuration before changing contracts. |
| "With two implementations, the framework always picks the right one." | The injection point may be ambiguous or pick the unintended one. | Specify selection explicitly in wiring/configuration. |
| "Putting JDBC `@Qualifier` names in every service is harmless." | Technology choices leak into consumers. | If architectural separation matters, choose beans in the composition root/config. |
| "`@Repository` makes every transaction and exception correct automatically." | Transaction/error behavior depends on framework and specific configuration. | Design error contracts, transaction boundaries, and run real tests. |
| "A shared `@Service` has thread-safe fields." | Per-request mutable state can race. | Avoid storing request data in singletons; check scopes. |
| "Bean initialization finished means the backend is always ready." | Clients may connect lazily or fail later. | Check readiness/health and handle runtime errors. |
| "Unit tests with fakes prove component scanning is right." | Tests do not run the container. | Add dedicated tests for wiring/configuration. |

## 14. Exercises and Reference Hints

### Exercise 1 — Identify two independent issues

Consider:

```java
@Service
public class PaymentService {
    private final StripeSdkClient client;

    public PaymentService(StripeSdkClient client) {
        this.client = client;
    }

    public void charge(String orderId) {
        client.sendChargeRequest(orderId);
    }
}
```

Assume `StripeSdkClient` is an external library/infrastructure class. Explain: why can the container inject successfully while business logic remains coupled to the SDK? What behavior should a `PaymentGateway` contract describe, and where should it live?

### Exercise 2 — Which annotation does what?

Classify `@Service`, `@Repository`, `@Autowired`, `@Bean`, `@Qualifier`, and a `BookingRepository` interface along three dimensions: **discovery/registration**, **wiring/bean selection**, and **contract design**. Which are annotations? Which is simply an application-defined Java type?

### Exercise 3 — Adding a second implementation

You have `InMemoryBookingRepository` and `JdbcBookingRepository`, both implementing `BookingRepository`. Why can discovering both cause an error when injecting a `BookingRepository`? Propose how to select the implementation for `dev` and `production` profiles without forcing `BookingService` to import JDBC.

### Exercise 4 — Keeping the core plain Java

Starting from the program in section 6, sketch a `@Configuration` with three `@Bean` methods creating the repository, notifier, and service. Verify that the interfaces and `BookingService`'s constructor require no framework annotations. Discuss the benefits and maintenance costs of explicit configuration versus scanning.

### Exercise 5 — Choosing test types

Classify the following checks as plain-Java unit tests or container integration tests:

- Rejecting a blank `bookingId`.
- Calling the repository with the right ID.
- Detecting a missing implementation because a package is outside the scan path.
- Choosing the right bean when two repositories coexist.
- Transaction proxy taking effect on calls from a controller.
- Closing the connection pool when the application context shuts down.

### Exercise 6 — Scope analysis

A `@Service` configured as shared holds a `currentBookingId` field and updates it on each incoming request. Why does the annotation not eliminate the race condition? Fix the design by passing request data into the method, or explain when request scope is truly needed.

### Reference hints

- **Exercise 1:** The SDK is an infrastructure detail; `PaymentService` should require a contract such as `PaymentGateway.charge(PaymentCommand)` with business semantics. The Stripe adapter implements the contract; the composition root/container selects the adapter.
- **Exercise 2:** `@Service`/`@Repository` mark scan candidates; `@Bean` registers from a factory; `@Autowired` describes an injection point; `@Qualifier` assists selection; `BookingRepository` is an application-designed Java contract and does not become a bean by itself.
- **Exercise 3:** Multiple type-compatible beans can cause ambiguous selection. Choose via profile/conditional config or explicit registration at the wiring boundary; leave `BookingService(BookingRepository)` unchanged.
- **Exercise 4:** `@Bean` configuration keeps the core framework-free and puts adapter choices in one place, in exchange for maintaining explicit wiring; avoid unintentionally re-registering the same object.
- **Exercise 5:** The first two checks are unit tests. Scanning, bean selection, transaction proxies, and lifecycles require integration tests with the real mechanisms.
- **Exercise 6:** A shared service with a mutable per-request field mixes state across threads; use method parameters or an appropriately scoped component, and do not infer thread safety from `@Service`.

**Key takeaway:** component discovery is how a container **finds and registers candidates**; a dependency contract is how the application **defines needed capabilities, dependency direction, and responsibility boundaries**. Annotations cannot substitute for abstraction design. Build clear constructors and contracts in plain Java, place implementation selection in the composition root/configuration, and then leverage the framework to automate wiring, scopes, and lifecycles as needed.
