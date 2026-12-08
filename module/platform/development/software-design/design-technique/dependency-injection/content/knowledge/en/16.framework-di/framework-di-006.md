# Distinguishing General DI Rules from Framework-Specific Behavior

When starting to learn **Dependency Injection (DI)** in plain Java, we manually create repositories, services, and controllers and pass them into constructors. When moving to Spring, Jakarta CDI, or Guice, initialization code may be handed over to a **DI container**. Along with that come many syntax elements and concepts such as beans, bindings, component scanning, qualifiers, scopes, proxies, and lifecycle callbacks. If learners equate those mechanisms with DI itself, it is easy to assume that doing DI requires annotations or a framework.

**The core principle of DI is framework-independent:** a component using a collaborator needs to receive that collaborator from outside, rather than deciding to create it itself. Constructor injection is one clear way to express that need. **Inversion of Control (IoC)** describes shifting control over creation and wiring out of business objects. The composition root is where the application selects implementations and builds the dependency graph, whether written by hand or assisted by a container.

This lesson belongs to the **DI in Frameworks** chapter and focuses on distinguishing **design rules applicable in plain Java** from **behavior defined individually by each framework**. We will use a runnable framework-free example, see how a container replaces the wiring portion, and analyze areas commonly confused: component discovery, implementation selection, generics/qualifiers, scopes, lifecycles, proxies, lazy initialization, circular dependencies, and testing strategies.

## 1. Three Layers to View Separately

In an application with DI, distinguish:

1. **Dependency design:** `BookingService` needs a `BookingRepository` and an `AuditSink` to complete its work. This is a relationship between application roles.
2. **Wiring:** the startup area decides whether to use `InMemoryBookingRepository` or `JdbcBookingRepository`, constructs the objects, and passes the right instances into the service.
3. **Framework mechanics:** how the container discovers components, selects which bean/binding, manages scopes, and invokes callbacks at specific times.

```mermaid
flowchart TD
    subgraph Design["Framework-independent design"]
        S["BookingService"]
        R["BookingRepository"]
        A["AuditSink"]
        S --> R
        S --> A
    end
    subgraph Wiring["Wiring at composition root"]
        C["Configuration"]
        I["Repository implementation"]
        C --> I
        I --> S2["new BookingService(repo, audit)"]
        A2["Audit implementation"] --> S2
    end
    subgraph Runtime["Framework-specific container"]
        D["Discovery/registration"]
        B["Binding/qualifier"]
        L["Scope/lifecycle/proxy"]
        D --> B
        B --> L
    end
    Runtime -. "can automate" .-> Wiring
```

The diagram does not mean the three layers operate completely independently. The container relies on declarations and configuration to build the right graph. What to remember is that **service design should not depend on how a particular container locates and instantiates the service**, unless the application has a valid reason requiring dedicated APIs.

| Question | General DI rule | Framework-dependent part |
| --- | --- | --- |
| What does the service need? | Declare collaborators directly, preferring constructors for required dependencies | Whether `@Inject`/`@Autowired` is required or the container recognizes constructors by convention |
| Which implementation is used? | Composition root configures a choice matching the contract | Bindings, bean names, qualifiers, profiles, candidate priority order |
| How long does an object live? | Chosen based on state, shareability, and ownership | Scope names, per-request creation mechanics, proxies, cleanup rules |
| When is an object created? | Must be created before use while preserving valid invariants | Eager/lazy initialization, providers, proxies, and access mechanics |
| When are configuration errors detected? | Try to validate early where the graph is built | At startup vs. at lookup time, error messages, diagnostic tools |
| How is it tested? | Services can be constructed in plain Java with fake collaborators | How test containers run, overriding bindings/beans, test profiles/contexts |

## 2. What Is Always True About Constructor Injection?

Business contracts can remain identical between plain Java and any DI container:

```java
interface BookingRepository {
    void save(Booking booking);
}

interface AuditSink {
    void created(String bookingId);
}

final class BookingService {
    private final BookingRepository repository;
    private final AuditSink auditSink;

    BookingService(BookingRepository repository, AuditSink auditSink) {
        this.repository =
            java.util.Objects.requireNonNull(repository, "repository");
        this.auditSink =
            java.util.Objects.requireNonNull(auditSink, "auditSink");
    }

    Booking create(String bookingId) {
        Booking booking = new Booking(bookingId);
        repository.save(booking);
        auditSink.created(booking.id());
        return booking;
    }
}
```

From the constructor signature alone, a reader knows `BookingService` needs **two required dependencies**. Calling `new BookingService(null, auditSink)` fails immediately at construction time. No annotation, library, or container is required to express or verify this relationship.

Design properties that can be preserved when adopting a framework:

- **Explicit direct dependencies:** the service needs `BookingRepository` and `AuditSink`, rather than looking them up in a global registry.
- **Construction invariants:** the constructor requires all collaborators and validates inputs.
- **Contract-oriented:** the service depends on the `BookingRepository` role, not JDBC config, environment names, or client construction details.
- **Substitutability:** the composition root or tests can pass a different implementation without changing `create(...)` logic.
- **Plain-Java testability:** instantiate the service directly via `new` with fakes without booting a framework.

`private final` prevents reassigning the reference after the constructor; it does **not** make the repository immutable or thread-safe. Nor do DI and `null` checks guarantee by themselves that a real repository is connected or persists data consistently.

## 3. Complete Plain-Java Example: Assembling the Graph Manually

Before looking at framework examples, let us run an application without a container. Every implementation decision appears in `ManualDiDemo.main(...)`.

Create `ManualDiDemo.java`:

```java
import java.util.Map;
import java.util.Objects;
import java.util.concurrent.ConcurrentHashMap;

final class Booking {
    private final String id;

    Booking(String id) {
        if (id == null || !id.matches("[A-Za-z0-9-]+")) {
            throw new IllegalArgumentException("Invalid bookingId");
        }
        this.id = id;
    }

    String id() {
        return id;
    }
}

interface BookingRepository {
    void save(Booking booking);
    Booking find(String id);
}

final class InMemoryBookingRepository implements BookingRepository {
    private final Map<String, Booking> data = new ConcurrentHashMap<>();

    @Override
    public void save(Booking booking) {
        Objects.requireNonNull(booking, "booking");
        if (data.putIfAbsent(booking.id(), booking) != null) {
            throw new IllegalStateException("Booking already exists");
        }
    }

    @Override
    public Booking find(String id) {
        return data.get(id);
    }
}

interface AuditSink {
    void created(String bookingId);
}

final class ConsoleAuditSink implements AuditSink {
    @Override
    public void created(String bookingId) {
        System.out.println("AUDIT created=" + bookingId);
    }
}

final class BookingService {
    private final BookingRepository repository;
    private final AuditSink audit;

    BookingService(BookingRepository repository, AuditSink audit) {
        this.repository = Objects.requireNonNull(repository, "repository");
        this.audit = Objects.requireNonNull(audit, "audit");
    }

    Booking create(String bookingId) {
        Booking booking = new Booking(bookingId);
        repository.save(booking);
        audit.created(booking.id());
        return booking;
    }
}

final class BookingEndpoint {
    private final BookingService service;

    BookingEndpoint(BookingService service) {
        this.service = Objects.requireNonNull(service, "service");
    }

    Booking handleCreate(String bookingId) {
        return service.create(bookingId);
    }
}

public class ManualDiDemo {
    public static void main(String[] args) {
        // Composition root: choose implementations and wire objects.
        InMemoryBookingRepository repository =
            new InMemoryBookingRepository();
        AuditSink audit = new ConsoleAuditSink();
        BookingService service = new BookingService(repository, audit);
        BookingEndpoint endpoint = new BookingEndpoint(service);

        Booking result = endpoint.handleCreate("BK-001");
        System.out.println("CREATED " + result.id());
        System.out.println("SAVED " + (repository.find("BK-001") == result));
    }
}
```

Compile and run with JDK 8 or later:

```bash
javac ManualDiDemo.java
java ManualDiDemo
```

Output:

```text
AUDIT created=BK-001
CREATED BK-001
SAVED true
```

This code already uses DI without a framework. `BookingEndpoint` receives the service, the service receives the repository and audit sink, and `main` constructs the entire graph. When the repository needs replacing, we change **the creation and wiring statements at the composition root**, without editing `BookingService.create(...)`. If a client needs closing, the composition root or a designated lifecycle-management component handles cleanup.

## 4. When Using a Container, What Is Delegated?

In manual DI, startup code directly calls constructors:

```java
BookingRepository repository = new InMemoryBookingRepository();
AuditSink audit = new ConsoleAuditSink();
BookingService service = new BookingService(repository, audit);
BookingEndpoint endpoint = new BookingEndpoint(service);
```

In a container, we typically **register components or bindings**, and then the container uses configuration to retrieve or instantiate objects and pass them into constructors. Depending on the framework, registrations may come from Java code, annotations, XML, configuration modules, or other sources.

```text
Read config/registrations
    -> determine which instance BookingRepository needs
    -> determine which instance AuditSink needs
    -> create or retrieve repository and audit according to scope
    -> invoke BookingService(repository, audit)
    -> create or retrieve BookingEndpoint(service)
    -> hand endpoint to request-handling layer
```

**Concrete example with Spring Framework** using `@Bean` methods:

```java
// Spring Framework-specific illustration.
// Requires Spring dependencies and the business classes from the example above.
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class BookingConfiguration {
    @Bean
    BookingRepository bookingRepository() {
        return new InMemoryBookingRepository();
    }

    @Bean
    AuditSink auditSink() {
        return new ConsoleAuditSink();
    }

    @Bean
    BookingService bookingService(
            BookingRepository repository, AuditSink audit) {
        return new BookingService(repository, audit);
    }

    @Bean
    BookingEndpoint bookingEndpoint(BookingService service) {
        return new BookingEndpoint(service);
    }
}
```

In the Spring example, `@Bean` methods declare managed objects; the container resolves the parameters of those configuration methods and uses them for wiring. `BookingService` and `BookingEndpoint` still use ordinary Java constructors. Here **there is no need to put `@Component` or `@Autowired` on the service** because the `@Bean` methods already declare how to create them. This snippet only runs when Spring Framework is present and the configuration class is loaded into an application context; it is not standalone plain Java runnable with `javac` alone.

Another option in Spring is registering components with stereotype annotations and component scanning, letting the container select constructors according to Spring rules. Jakarta CDI typically talks about *beans*, *qualifiers*, *scopes*, and `@Inject`; Guice typically uses *modules*, *bindings*, and `@Inject`. **Annotation names and how containers process them are rules specific to each framework and version**, not the general definition of DI.

## 5. Comparison Table: General Principles vs. Specific Mechanisms

| Topic | Framework-independent principle | What to check in the framework you use |
| --- | --- | --- |
| **Component discovery** | There must be a place to declare or construct collaborators | Package scanning, bean config, modules/bindings, auto-configuration, and registration conditions |
| **Constructor injection** | Caller supplies all dependencies needed to create a valid instance | Which constructor the container picks, whether annotations are required, how overloads are handled |
| **Implementation selection** | Every injection point must receive the right role | Qualifiers, named bindings, profiles, priority, primary/default candidate |
| **Scope** | Instances can be shared or created separately by lifecycle | Singleton, application, request, session, prototype/transient; actual reach of each scope |
| **Lazy creation** | A dependency may only be created when truly needed | Lazy beans, providers, proxies, when missing-binding errors surface |
| **Lifecycle** | Resources need an owner and cleanup rules | Init/destroy callbacks, closing container-managed objects, shutdown |
| **Circular dependencies** | Constructor cycles are difficult or impossible to wire normally | How the container detects, rejects, or applies proxies/lazy creation |
| **Testing** | Unit tests can inject fakes directly | Booting test contexts, overriding bindings/beans, test profiles |

When reading framework documentation, ask: **is this a way the framework implements DI, or a requirement of dependency design itself?** For example, `@Autowired` is a Spring API, whereas "the service receives the repository via constructor" is a Spring-independent design rule.

## 6. Component Discovery and Registration Are Framework-Specific Mechanisms

DI does not dictate that a container must automatically discover every class in a project. Frameworks may require:

- **Explicit registration:** declaring bindings or object-creation methods.
- **Class scanning:** finding annotated classes in configured packages.
- **Conditional auto-configuration:** registering components when specific libraries or properties are present.
- **Factories/producers:** invoking an object-creation method when the container needs an instance.

Each approach raises its own operational questions: which packages are scanned, which classes are actually registered, who gets chosen when two candidates exist, and whether missing candidates in the active configuration cause an error.

Putting an annotation on a class **does not mean every `new ClassName()` goes through the container**. If you manually `new` an object, container dependency/lifecycle management may not apply to that object. Conversely, an object created by the container from a factory method can still be a managed component even if its class bears no annotations.

Do not assume "the framework always scans the entire classpath" by default. Scan scopes, auto-configuration, and bootstrap mechanics differ across Spring, Jakarta CDI, Guice, and individual configurations.

## 7. Selecting Implementations: One Contract May Have Multiple Candidates

Suppose a system has two repositories:

```java
final class InMemoryBookingRepository implements BookingRepository { /* ... */ }
final class JdbcBookingRepository implements BookingRepository { /* ... */ }
```

`BookingService(BookingRepository repository, AuditSink audit)` only asks for the repository **role**; it does not state which implementation to pick. In plain Java, the composition root makes that decision by passing a concrete variable:

```java
BookingRepository repository = new InMemoryBookingRepository();
BookingService service = new BookingService(repository, audit);
```

With a container, **selection rules** must be registered. Depending on the framework, you can use qualifiers, bean/binding names, environment profiles, explicit bindings, or a documented precedence rule. There is no universal qualifier syntax across all containers; matching a bean name to a constructor parameter name is **not a universal guarantee**.

Distinguish two situations:

| Situation | Example | How to think about it |
| --- | --- | --- |
| Choosing **one implementation for one role** by environment | LOCAL uses memory, PRODUCTION uses JDBC | Selected in composition root/container configuration; service keeps the same contract |
| Needing **two instances of the same type for different roles** | Primary repository and archive repository | Use role-specific contracts or explicit qualifiers; verify order/identity when injecting |

A wrong choice may still compile if both candidates implement the same interface. Thus, **wiring tests** are needed to verify the right component is selected, alongside business unit tests.

### Generics do not solve every ambiguity

With `Store<Booking>` and `Store<Customer>`, Java checks the difference at generic source-type level. Containers may read generic signatures at injection points and support generic-type bindings, though support varies. When **two `Store<Booking>`** beans serve two distinct roles, generics alone are not enough to distinguish them either.

Type erasure means `new InMemoryStore<Booking>()` and `new InMemoryStore<Customer>()` do not become two separate runtime classes. Therefore, do not treat `getClass()` of an object as a complete mechanism for identifying generic types. At implementation selection points, rely on **role contracts and proper binding configuration**, not assumptions about type erasure.

## 8. Scope and Proxies: Same Name Can Mean Different Behavior

Scope choices must come from **state, shareability, and resource ownership**:

- A service holding no per-request data can be shared if its dependencies and concurrency rules allow.
- A request context valid only for one request should not be retained directly by a long-lived service.
- A connection pool can be shared at application level; connections borrowed from the pool are normally returned after each operation.
- A factory can be long-lived, while the object it creates is held only for a single task.

In containers, labels like `singleton`, `application`, `request`, `session`, `prototype`, or `transient` do not necessarily share the exact meaning, instantiation timing, or cleanup behavior across every library.

**A singleton's reach is normally tied to one container or application context**, not a single instance across an entire cluster. Nor does `final` automatically make a singleton safe across multiple threads.

### Short-scoped dependencies retained inside long-lived objects

```text
Application-scoped BookingService
  -> RequestScoped RequestContext
```

If, when constructing the service, the container passes **a specific request context instance** directly into the constructor and the service retains it permanently, that instance may expire or belong to another request. This is a **captive dependency**. Some containers supply scoped proxies or providers to retrieve the active request's instance; others reject improper injection or require different configuration.

Do not assume "injecting request-scoped into singleton is always forbidden" or "the framework always fixes it completely." Verify **whether the injected object is the real instance or a proxy/provider**, how the proxy resolves contextual data, and what happens when called outside a valid scope.

### Lazy and provider do not equal a new scope

A lazy reference can **delay creation timing** while the scope remains singleton. A provider can return the same instance or different instances depending on its binding. If a singleton calls `get()` on a provider **once and stores the result in a field**, lazy retrieval does not automatically turn it into a fresh object per request.

Separate the questions:

1. When is the dependency **resolved or created**?
2. Under what conditions is **the same instance** reused?
3. Who is responsible for **closing or returning** the resource after use?

## 9. Lifecycles and Ownership Do Not Vanish with a Container

When a repository needs a `DataSource`, a shared pool can be chosen and injected into the repository. The composition root/container must ensure the pool is created before use and closed after consumers have stopped.

```mermaid
flowchart TD
    Root["Composition root / Container"] --> Pool["DataSource / Connection pool"]
    Pool --> Repo["JdbcBookingRepository"]
    Repo --> Service["BookingService"]
    Service --> Request["Booking request"]
    Request --> Borrow["Borrow connection per operation"]
    Borrow --> Return["Return connection via close()"]
    Pool --> Shutdown["Close pool when application stops"]
```

Many frameworks support init/destroy callbacks or automatically detect closable types according to their own rules. Yet you cannot conclude "the container closes every `AutoCloseable` object": behavior still depends on **whether the object is container-managed, which scope is active, and which lifecycle mechanism is enabled**. Transient/prototype objects returned to a caller may require the caller to close them itself.

In plain Java, ownership can be expressed with `try-with-resources` when a resource belongs to a bounded scope:

```java
// Illustrative pattern: DatabaseClient implements AutoCloseable.
try (DatabaseClient client = new DatabaseClient(config)) {
    BookingRepository repo = new JdbcBookingRepository(client);
    BookingService service = new BookingService(repo, audit);
    runApplication(service);
} // client.close() runs when ownership scope ends.
```

This snippet only illustrates ownership; `DatabaseClient` and `runApplication` are not in `ManualDiDemo.java`. In a long-running server, shutdown must stop accepting requests and drain active work before closing shared clients.

## 10. Circular Dependencies and Multiple Constructors: Do Not Rely on Magic

```text
ServiceA -> ServiceB -> ServiceC -> ServiceA
```

If each service's constructor requires a complete instance of the next service, **manual DI cannot construct the cycle in normal sequence**. Nor does a container make a cycle sound by design. A framework may detect and reject it; certain setter, proxy, or lazy-creation mechanisms may allow wiring in specific cases.

The preferred solution is revisiting **responsibilities and dependency direction**. Extract a shared role, use events if the business workflow fits, or design an abstraction that reduces coupling. Adding a service locator or lazy provider solely to bypass the error sometimes makes cycles harder to detect.

With **multiple constructors**, the general question is "which initialization path preserves all invariants?" The framework-specific question is "which constructor is chosen and why?" For instance, do not infer from one framework auto-detecting a single constructor that every framework behaves identically. Keep one clear injection constructor for required dependencies or configure constructor selection explicitly per the active rules.

## 11. Testing: What Needs No Framework vs. What Needs a Container?

A unit test of `BookingService` can be written in plain Java without creating an application context or injector:

Create `ManualDiDemoTest.java` **in the same directory** as `ManualDiDemo.java`:

```java
public class ManualDiDemoTest {
    static final class RecordingRepository implements BookingRepository {
        Booking saved;
        int saveCount;

        @Override
        public void save(Booking booking) {
            saved = booking;
            saveCount++;
        }

        @Override
        public Booking find(String id) {
            return saved != null && saved.id().equals(id) ? saved : null;
        }
    }

    static final class RecordingAuditSink implements AuditSink {
        String bookingId;
        int calls;

        @Override
        public void created(String bookingId) {
            this.bookingId = bookingId;
            calls++;
        }
    }

    public static void main(String[] args) {
        RecordingRepository repository = new RecordingRepository();
        RecordingAuditSink audit = new RecordingAuditSink();
        BookingService service = new BookingService(repository, audit);
        BookingEndpoint endpoint = new BookingEndpoint(service);

        Booking booking = endpoint.handleCreate("BK-TEST");

        check(repository.saved == booking, "Did not save expected booking");
        check(repository.saveCount == 1, "Must save exactly once");
        check("BK-TEST".equals(audit.bookingId), "Wrong audit booking");
        check(audit.calls == 1, "Must write audit exactly once");

        boolean rejected = false;
        try {
            new BookingService(null, audit);
        } catch (NullPointerException expected) {
            rejected = true;
        }
        check(rejected, "Constructor must reject null repository");

        System.out.println("ManualDiDemoTest PASSED");
    }

    static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }
}
```

Run:

```bash
javac ManualDiDemo.java ManualDiDemoTest.java
java ManualDiDemoTest
```

Expected output:

```text
ManualDiDemoTest PASSED
```

This test confirms the service receives and uses both collaborators properly; it does not say which bean/binding Spring, CDI, or Guice will select. To verify the real framework, a separate testing layer is needed:

| Test level | Goal | Container needed? |
| --- | --- | --- |
| **Service unit test** | Business rules and calls through contracts | No; pass fakes via constructor |
| **Wiring test** | Container resolves the right repository, audit, constructor, and qualifiers | Yes, if testing container wiring itself |
| **Scope/lifecycle test** | Whether instances are shared or per-request, callbacks/cleanup work properly | Usually requires the corresponding framework context |
| **Adapter integration test** | JDBC repository executes SQL/schema/transactions properly | Needs test resources; may or may not use a container |

Do not boot the whole framework just to prove a plain-Java data validation check. Conversely, unit-testing services with fakes **cannot prove** that application context bindings/profiles and lifecycles are correct.

## 12. Common Misconceptions

| Misconception | Why it is wrong | Accurate view |
| --- | --- | --- |
| "DI is `@Autowired` or `@Inject`." | Annotations are only one way for a framework to identify injection points | DI exists even with manual wiring |
| "With annotations, every object is managed by the container." | Manually `new`'d objects may sit outside container lifecycle | Check where the object is created/registered |
| "The framework always finds a unique implementation." | Candidates may be missing or multiple may match | Configure bindings/qualifiers explicitly and test startup |
| "Generic types are always enough to choose beans." | Type erasure, raw types, and multiple candidates for the same `T` can still be ambiguous | Verify generic metadata and specific resolution rules |
| "Singleton means thread-safe." | A singleton can hold mutable state and be invoked concurrently | Inspect state, sharing, and scope boundaries |
| "Injecting request-scoped into singleton is always safe." | Captive dependencies can occur if short-lived instances are retained | Understand proxies/providers and resolution timing |
| "Lazy means a new object every time it is used." | Lazy controls creation timing; identity depends on scope | Check both laziness and scope |
| "The container always cleans up every object on shutdown." | Managed vs. unmanaged objects and scopes follow different cleanup rules | Clarify ownership and lifecycle callbacks |
| "The container solved the circular dependency, so the design is fine." | Proxies/lazy creation can mask a responsibility cycle | Review and separate responsibilities when needed |
| "Unit tests of services with mocks already test wiring." | Unit tests do not check how the container selects beans | Write dedicated wiring tests for configuration/container |

## 13. Process for Reading an Unfamiliar DI System

1. **Start from business constructors:** which contracts does `BookingService` accept, and are they required?
2. **Locate the composition root or bootstrap:** where does the application start the context/injector; which files/modules/configs are loaded?
3. **Find how components are registered:** are they created via configuration methods, bindings, component scanning, or producers?
4. **Identify the real implementations:** if multiple candidates exist, which qualifier, profile, or condition decides? Does misconfiguration fail fast?
5. **Check scope and identity:** who shares the same instance, what state is held, are proxies or providers involved?
6. **Check lifecycle:** who owns connection pools and resources; which shutdown/callbacks are actually applied?
7. **Separate tests:** container-free unit tests for business design; framework-based wiring and scope tests; integration tests for adapters.
8. **Cross-check documentation for the exact version in use:** rules for constructor selection, beans, scopes, proxies, laziness, and lifecycles are where frameworks differ most.

Following these steps lets you trace from entry points to each dependency using verifiable source code and configuration, rather than assuming "the framework knows what to do."

## 14. Practice Exercises

**Exercise 1 — Identify general rules.** An `OrderService` has a constructor accepting `PaymentGateway`. In Spring, the gateway is supplied by a `@Bean`; in plain Java, it is passed via `new OrderService(gateway)`. Identify which part is the constructor injection principle and which part is Spring's registration mechanism.

**Exercise 2 — Missing or duplicate bindings.** An application has two implementations of `BookingRepository`. Describe how a manual composition root selects the right implementation and what additional declarations a container needs to avoid ambiguity. *Hint:* check your framework's qualifiers/bindings/profiles and write a startup test.

**Exercise 3 — Scope.** `BookingService` is configured as singleton yet its constructor receives a `RequestContext`. If the container injects the current request instance directly into the service, what can happen when the request ends? State two ways to fix this: passing context per method or using a properly scoped resolution mechanism (if supported by the framework).

**Exercise 4 — Lazy is not transient.** A provider is injected into a singleton and returns a new object on `get()`. If the singleton calls `get()` once in its constructor and stores the result in a field, will the object be fresh per request? *Answer:* no, it remains the object retained from when the singleton was constructed. Redefine when the provider is invoked.

**Exercise 5 — Lifecycle.** A shared `DataSource` is created by the container. A service calls `dataSource.close()` after every request. Who is violating ownership? Explain how to return borrowed connections per operation and close the pool at the end of the appropriate lifecycle.

**Exercise 6 — Testing two boundaries.** Write a `BookingService` unit test using a fake repository as in section 11. Then design a separate wiring test for your framework proving the application context/injector selects the right repository for the test environment. State what evidence each test provides.

**Exercise 7 — Annotation mistake.** A developer puts a DI framework annotation on `BookingService`, then creates the service with `new BookingService(...)` elsewhere. Explain which part remains plain Java and why you cannot assume by default that the container manages an instance created outside it.

**Key takeaway:** DI/IoC design lives in **dependency contracts, constructor injection, composition roots, scope choices, and lifecycle ownership**. A framework can automate discovery, selection, creation, and cleanup of objects, yet **how it performs those steps is framework-specific behavior that must be checked against documentation and tested in practice**. Mastering the shared core in plain Java helps you use DI containers deliberately, explain wiring errors, and keep business code loosely coupled from frameworks.
