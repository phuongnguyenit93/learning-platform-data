# Unresolved Dependency Due to Missing Registration or Contract Mismatch

A common error when applying **Dependency Injection (DI)** is that an application cannot instantiate a service because it fails to find a suitable object to pass into the constructor. For example, `BookingService` declares that it needs `BookingRepository`, but the composition root or DI container only knows how to create `InMemoryBookingRepository` and **has not registered it for the `BookingRepository` role** under the selection mechanism in use. Another cause is that the application registers the object under a **different contract** from the one the service actually requires.

The error message may appear at startup, when retrieving the first bean, or when a provider/lazy dependency is invoked. An effective analysis technique is to trace the path **injection point → requested type and role → registered candidates → selection rules → provided instance**. You should not patch the error by introducing `new` or direct container lookups into business logic just to get the application past initialization.

This lesson belongs to the **DI Diagnostics** chapter in the **Dependency Injection and Inversion of Control (IoC)** content. We start with plain Java to understand wiring accurately, test missing binding and wrong-key registration errors, and then connect these concepts to component scanning, qualifiers, generic types, configuration conditions, and lifecycles of DI containers.

## 1. What Does "Unresolved Dependency" Actually Mean?

Consider the constructor:

```java
final class BookingService {
    private final BookingRepository repository;

    BookingService(BookingRepository repository) {
        this.repository =
            java.util.Objects.requireNonNull(repository, "repository");
    }
}
```

With **manual DI**, the caller must have a valid `BookingRepository` and pass it in:

```java
BookingRepository repository = new InMemoryBookingRepository();
BookingService service = new BookingService(repository);
```

With a **DI container**, the caller might only ask the container to provide `BookingService`. The container must figure out how to supply an instance that satisfies the `BookingRepository` contract. If no suitable candidate exists, **resolution** fails.

```mermaid
flowchart TD
    Start["Entry point requests BookingService"] --> Constructor["BookingService requires BookingRepository"]
    Constructor --> Registry["Find binding/bean matching contract"]
    Registry --> Count{"Number of matching candidates?"}
    Count -->|"0"| Missing["Missing registration or contract mismatch"]
    Count -->|"1"| Create["Create or retrieve instance by scope"]
    Count -->|">1"| Ambiguous["Ambiguous: selection rule/qualifier needed"]
    Create --> Inject["Pass into constructor"]
    Inject --> Ready["BookingService ready"]
```

Here, **having no candidate** and **having multiple ambiguous candidates** are two distinct errors. This lesson focuses on the case with no candidate due to missing registration or contract mismatch; we still need to recognize ambiguity errors to avoid fixing in the wrong direction.

| Symptom | Possible Cause | First Question to Ask |
| --- | --- | --- |
| No binding for `BookingRepository` | Implementation not registered or binding not loaded | "Who declared how to provide `BookingRepository`?" |
| `InMemoryBookingRepository` exists but `BookingRepository` still cannot be injected | Registered only under concrete class or bean not recognized by interface | "Does the registration point expose the right contract?" |
| A similar class `BookingStore` exists but service needs `BookingRepository` | Two incompatible contracts | "Does the implementation actually satisfy the requested contract?" |
| Right class, but bean only exists in another profile | Environment configuration excludes the candidate | "Which registration conditions are currently active?" |
| Two implementations for the same contract | Cannot determine a unique candidate | "Is there a clear qualifier, binding name, or precedence rule?" |
| Error only occurs when calling provider | Resolution is deferred | "Is the dependency resolved at startup or at use time?" |

## 2. Distinguishing Three Error Boundaries

**Compile-time type errors** and **runtime resolution errors** are not the same thing:

```java
// NON-COMPILING SKETCH: BookingService requires BookingRepository.
BookingService service = new BookingService(new ConsoleAuditSink());
// The compiler detects that ConsoleAuditSink is not a BookingRepository.
```

Java can prevent this error immediately when code uses strongly typed constructors. However, if the service is created indirectly via a container or a configuration registry, the author of the configuration might omit a registration, use the wrong key, or activate the wrong profile. In that case, the service code still compiles, but the **object graph cannot be constructed at runtime**.

At the same time, successful resolution **does not guarantee the service runs correctly**:

1. **Compile-time:** is the constructor called with compatible types?
2. **Resolution/wiring:** is there a proper binding to create and inject the instance?
3. **Runtime behavior:** does the injected instance have the right policy, scope, and ability to work with real resources?

For example, a `JdbcBookingRepository` that is successfully provided can still fail when connecting to the database; that is an infrastructure error during use or initialization, not proof that the `BookingRepository` binding is missing. You must identify the **first step that actually fails** before applying a fix.

## 3. Start Diagnosing from the Injection Point, Not Random Annotations

Suppose the program reports that it cannot create `BookingEndpoint` because it cannot create `BookingService`, due to a missing `BookingRepository`.

```text
BookingEndpoint
  requires BookingService
    requires BookingRepository
      ERROR: no binding/bean matching BookingRepository
```

The failing entry point may be `BookingEndpoint`, but **the dependency that needs fixing is `BookingRepository`**. Open the service's constructor directly and note down:

- **Full requested type:** `BookingRepository`, not a class with a similar name.
- **Role:** primary repository, archive repository, or a qualified variant?
- **Generic type:** for example `Store<Booking>` instead of raw `Store`.
- **Presence conditions:** in which environment or module is the bean/binding registered?
- **Instance source:** constructor, factory/producer, container configuration, or manual composition root?

```mermaid
flowchart LR
    Endpoint["BookingEndpoint"] --> Service["BookingService"]
    Service --> Contract["BookingRepository (contract to inject)"]
    Impl["InMemoryBookingRepository"] -. "implements" .-> Contract
    Binding["Binding/registration"] --> Impl
    Binding -. "must link to the right key" .-> Contract
```

A class can implement an interface and still not be discovered or registered by the container in the way the container expects. **The `implements` relationship and binding registration are two separate things to verify.**

## 4. Plain Java Example: Simulating Registration and Resolution

To see the error clearly, we build a **small binding table used only inside the composition root**. This is a learning tool that simulates a container's lookup mechanism, **not advice to put a service locator into business logic**. `BookingService` still receives its collaborators solely through its constructor and knows nothing about the binding table.

The example demonstrates three states:

1. Having the repository but **missing** `AuditSink`.
2. Registering `InMemoryBookingRepository` **by concrete class**, while the consumer asks for `BookingRepository`.
3. Registering **both contracts properly**, creating the graph and processing a booking.

Create the file `DiResolutionDemo.java`:

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;

final class Booking {
    private final String id;

    Booking(String id) {
        if (id == null || !id.matches("[A-Za-z0-9-]+")) {
            throw new IllegalArgumentException("bookingId khong hop le");
        }
        this.id = id;
    }

    String id() {
        return id;
    }
}

interface BookingRepository {
    void save(Booking booking);
    Booking findById(String id);
}

interface AuditSink {
    void created(String bookingId);
}

final class InMemoryBookingRepository implements BookingRepository {
    private final Map<String, Booking> bookings = new HashMap<>();

    @Override
    public void save(Booking booking) {
        Objects.requireNonNull(booking, "booking");
        if (bookings.putIfAbsent(booking.id(), booking) != null) {
            throw new IllegalStateException("bookingId da ton tai");
        }
    }

    @Override
    public Booking findById(String id) {
        return bookings.get(id);
    }
}

final class ConsoleAuditSink implements AuditSink {
    @Override
    public void created(String bookingId) {
        System.out.println("AUDIT " + bookingId + " CREATED");
    }
}

final class BookingService {
    private final BookingRepository repository;
    private final AuditSink audit;

    BookingService(BookingRepository repository, AuditSink audit) {
        this.repository =
            Objects.requireNonNull(repository, "repository");
        this.audit = Objects.requireNonNull(audit, "audit");
    }

    Booking create(String id) {
        Booking booking = new Booking(id);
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

    Booking handleCreate(String id) {
        return service.create(id);
    }
}

final class MissingBindingException extends IllegalStateException {
    MissingBindingException(String message) {
        super(message);
    }
}

final class RootBindings {
    // Chi su dung tai composition root; KHONG inject registry vao service.
    private final Map<Class<?>, Object> bindings = new HashMap<>();

    <T> RootBindings register(Class<T> contract, T implementation) {
        Objects.requireNonNull(contract, "contract");
        Objects.requireNonNull(implementation, "implementation");

        if (bindings.containsKey(contract)) {
            throw new IllegalStateException(
                "Duplicate binding for " + contract.getSimpleName());
        }
        bindings.put(contract, implementation);
        return this;
    }

    <T> T require(Class<T> contract, String requiredBy) {
        Objects.requireNonNull(contract, "contract");
        Object instance = bindings.get(contract);
        if (instance == null) {
            throw new MissingBindingException(
                "No binding for " + contract.getSimpleName()
                + " required by " + requiredBy);
        }
        return contract.cast(instance);
    }
}

final class CompositionRoot {
    private CompositionRoot() {
    }

    static BookingEndpoint assemble(RootBindings bindings) {
        BookingRepository repository =
            bindings.require(BookingRepository.class, "BookingService");
        AuditSink audit =
            bindings.require(AuditSink.class, "BookingService");
        BookingService service = new BookingService(repository, audit);
        return new BookingEndpoint(service);
    }
}

public class DiResolutionDemo {
    public static void main(String[] args) {
        // 1. Co BookingRepository nhung chua dang ky AuditSink.
        RootBindings missing = new RootBindings()
            .register(BookingRepository.class,
                new InMemoryBookingRepository());
        try {
            CompositionRoot.assemble(missing);
        } catch (MissingBindingException expected) {
            System.out.println("DIAG missing: " + expected.getMessage());
        }

        // 2. Dang ky theo concrete class khong phai theo interface.
        RootBindings wrongKey = new RootBindings()
            .register(InMemoryBookingRepository.class,
                new InMemoryBookingRepository())
            .register(AuditSink.class, new ConsoleAuditSink());
        try {
            CompositionRoot.assemble(wrongKey);
        } catch (MissingBindingException expected) {
            System.out.println("DIAG wrong-key: " + expected.getMessage());
        }

        // 3. Dang ky dung nhung hop dong ma service yeu cau.
        InMemoryBookingRepository storage =
            new InMemoryBookingRepository();
        RootBindings correct = new RootBindings()
            .register(BookingRepository.class, storage)
            .register(AuditSink.class, new ConsoleAuditSink());

        BookingEndpoint endpoint = CompositionRoot.assemble(correct);
        Booking booking = endpoint.handleCreate("BK-001");
        System.out.println("DONE " + booking.id()
            + " stored=" + (storage.findById("BK-001") == booking));
    }
}
```

Compile and run with **JDK 8 or later**:

```bash
javac DiResolutionDemo.java
java DiResolutionDemo
```

Output:

```text
DIAG missing: No binding for AuditSink required by BookingService
DIAG wrong-key: No binding for BookingRepository required by BookingService
AUDIT BK-001 CREATED
DONE BK-001 stored=true
```

### Reading the Exact Meaning of Each Error

**Case 1:** `BookingRepository` already has a matching binding. `CompositionRoot.assemble(...)` retrieves it successfully, but fails to find `AuditSink`. You need to register an `AuditSink`, not modify `BookingService` to skip auditing or make the service call `new ConsoleAuditSink()` itself.

**Case 2:** The repository object exists and the class implements `BookingRepository`. However, the illustrative registry stores it under the key `InMemoryBookingRepository.class`, while the composition root requests the key `BookingRepository.class`. The two keys differ, so the lookup fails. Fix it by registering **under the contract the consumer requires**:

```java
RootBindings root = new RootBindings()
    .register(BookingRepository.class, new InMemoryBookingRepository())
    .register(AuditSink.class, new ConsoleAuditSink());
```

A real DI framework may automatically recognize implemented interfaces, or require explicit binding registration. **Do not generalize the exact-key rule of this educational registry to every container.** It only exposes the principle: *having an implementing class* is different from *being configured as a matching candidate at the injection point*.

**Case 3:** The registry holds enough bindings for assembly to create `BookingService` and `BookingEndpoint`. `BookingService` is completely unaware that `RootBindings` exists; it still uses plain Java constructor injection. This is the boundary to protect when moving from manual DI to a container.

### Why Shouldn't the Binding Table Leak into Business Logic?

If you change the constructor to `BookingService(RootBindings bindings)` and let the service call `bindings.require(...)` itself, real dependencies become hidden behind a general registry. Reading the service then requires tracing dynamic lookups, and tests must construct a registry instead of injecting fakes directly. That turns the **composition root into a service locator**. The binding table in this lesson sits only at the assembly point to illustrate resolution errors; a typical plain Java project can simply call constructors directly without needing this table.

## 5. Testing Failure Scenarios Without Booting a Framework

We test both **failure paths** and the **happy path**:

- Missing `AuditSink` registration must report the exact dependency.
- Registering the repository only under its concrete key does not satisfy `BookingRepository` in the illustrative registry.
- Duplicate registration for a key is rejected to avoid silently overwriting a binding.
- Proper assembly with fakes must invoke the right repository and audit sink without needing a database or console.
- Two different composition roots do not automatically share repository state.

Create the file `DiResolutionDemoTest.java` in the same directory as the main file:

```java
public class DiResolutionDemoTest {
    static final class RecordingRepository implements BookingRepository {
        Booking saved;
        int saveCount;

        @Override
        public void save(Booking booking) {
            saved = booking;
            saveCount++;
        }

        @Override
        public Booking findById(String id) {
            return saved != null && saved.id().equals(id) ? saved : null;
        }
    }

    static final class RecordingAudit implements AuditSink {
        String lastId;
        int calls;

        @Override
        public void created(String bookingId) {
            lastId = bookingId;
            calls++;
        }
    }

    public static void main(String[] args) {
        testMissingAuditBinding();
        testWrongRegistrationKey();
        testDuplicateBindingRejected();
        testCorrectGraphWithFakes();
        testIndependentCompositionRoots();
        System.out.println("DiResolutionDemoTest PASSED");
    }

    static void testMissingAuditBinding() {
        RootBindings bindings = new RootBindings()
            .register(BookingRepository.class, new RecordingRepository());
        expectMissing(() -> {
            CompositionRoot.assemble(bindings);
        }, "AuditSink");
    }

    static void testWrongRegistrationKey() {
        RootBindings bindings = new RootBindings()
            .register(InMemoryBookingRepository.class,
                new InMemoryBookingRepository())
            .register(AuditSink.class, new RecordingAudit());
        expectMissing(() -> {
            CompositionRoot.assemble(bindings);
        }, "BookingRepository");
    }

    static void testDuplicateBindingRejected() {
        RootBindings bindings = new RootBindings()
            .register(AuditSink.class, new RecordingAudit());
        boolean rejected = false;
        try {
            bindings.register(AuditSink.class, new RecordingAudit());
        } catch (IllegalStateException expected) {
            rejected = true;
        }
        check(rejected, "Phai tu choi binding trung key");
    }

    static void testCorrectGraphWithFakes() {
        RecordingRepository repository = new RecordingRepository();
        RecordingAudit audit = new RecordingAudit();
        RootBindings bindings = new RootBindings()
            .register(BookingRepository.class, repository)
            .register(AuditSink.class, audit);

        BookingEndpoint endpoint = CompositionRoot.assemble(bindings);
        Booking result = endpoint.handleCreate("BK-TEST");

        check(repository.saved == result, "Sai booking duoc luu");
        check(repository.saveCount == 1, "Phai save dung mot lan");
        check("BK-TEST".equals(audit.lastId), "Sai booking audit");
        check(audit.calls == 1, "Phai audit dung mot lan");
    }

    static void testIndependentCompositionRoots() {
        InMemoryBookingRepository first = new InMemoryBookingRepository();
        InMemoryBookingRepository second = new InMemoryBookingRepository();

        BookingEndpoint firstEndpoint = CompositionRoot.assemble(
            new RootBindings()
                .register(BookingRepository.class, first)
                .register(AuditSink.class, new RecordingAudit()));
        BookingEndpoint secondEndpoint = CompositionRoot.assemble(
            new RootBindings()
                .register(BookingRepository.class, second)
                .register(AuditSink.class, new RecordingAudit()));

        firstEndpoint.handleCreate("BK-SAME");
        check(second.findById("BK-SAME") == null,
            "Hai composition root khong duoc chia se Map");
        secondEndpoint.handleCreate("BK-SAME");
        check(first.findById("BK-SAME") != second.findById("BK-SAME"),
            "Moi root phai co Booking rieng");
    }

    static void expectMissing(Runnable action, String contractName) {
        boolean correctError = false;
        try {
            action.run();
        } catch (MissingBindingException expected) {
            correctError = expected.getMessage().contains(contractName);
        }
        check(correctError,
            "Can MissingBindingException cho " + contractName);
    }

    static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }
}
```

Compile and run:

```bash
javac DiResolutionDemo.java DiResolutionDemoTest.java
java DiResolutionDemoTest
```

Expected output:

```text
DiResolutionDemoTest PASSED
```

In each test, `RootBindings` and the stateful fakes are **freshly created**, preventing interference between tests. These tests verify the mechanism of the illustrative registry and the wiring path in plain Java. They do not prove how Spring, Jakarta CDI, or Guice will resolve a similar binding; **wiring tests using the actual container** are needed if the application relies on framework mechanisms.

## 6. "Contract Mismatch" Has at Least Four Forms

### 6.1. Registering a Different Type from the Requested Type

`BookingService` requires `AuditSink`. A `ConsoleLogger` might have a `log(...)` method that looks very similar to `AuditSink.created(...)`, yet **does not implement `AuditSink`**. Java has no mechanism that automatically treats two different interfaces as compatible just because they have similar operations.

```java
// Illustrating a compile error:
// bindings.register(AuditSink.class, new InMemoryBookingRepository());
// InMemoryBookingRepository is not an AuditSink.
```

If a legacy API performs the necessary behavior without implementing the application's contract, you can create a **strongly typed adapter**:

```java
// Standalone snippet illustrating an adapter; not part of DiResolutionDemo.java.
interface LegacyLogger {
    void write(String line);
}

final class LegacyAuditAdapter implements AuditSink {
    private final LegacyLogger logger;

    LegacyAuditAdapter(LegacyLogger logger) {
        this.logger = java.util.Objects.requireNonNull(logger, "logger");
    }

    @Override
    public void created(String bookingId) {
        logger.write("Booking created: " + bookingId);
    }
}
```

The composition root creates `LegacyLogger`, wraps it with `LegacyAuditAdapter`, and registers it as `AuditSink`. There is no need to modify `BookingService` to know about a legacy logging API.

### 6.2. Registering Concrete Class, Requesting Interface

In a registry that only performs exact-key lookup, `register(InMemoryBookingRepository.class, ...)` **does not** implicitly create a binding for `BookingRepository.class`. In a real framework, check whether the component is registered under the interface, which bean types are exposed, and whether resolution rules support supertype lookup.

Do not fix this by changing the service constructor to `BookingService(InMemoryBookingRepository repo)` just to match the registration. Doing so can couple business logic to infrastructure; fixing the binding configuration usually preserves better boundaries.

### 6.3. Same Interface but Different Qualifier or Role

Suppose there are two repositories that both implement `BookingRepository`: one for primary data, one for history. If the service requires the repository tagged with the **primary** role, a binding that only has the **archive** role will not satisfy that requirement, even though the Java type is identical.

```text
Injection point: BookingRepository + qualifier "primary"
Registered:      BookingRepository + qualifier "archive"
Result:          no candidate matching the "primary" requirement
```

If neither candidate has its role distinguished, the error can shift to **ambiguity** instead of a missing binding. Use a qualifier/binding name or a domain-specialized contract, and verify the selection with a wiring test. Do not assume Java variable names automatically act as qualifiers in every container.

### 6.4. Generic Type Mismatch

`Store<Booking>` and `Store<Customer>` differ at their generic declaration sites in Java:

```java
interface Store<T> {
    void save(T value);
}

// A consumer needs Store<Booking>, not Store<Customer>.
final class BookingWriter {
    BookingWriter(Store<Booking> store) {
        // ...
    }
}
```

Some containers can use the generic signature of the injection point to filter beans/bindings, while some registration mechanisms operate only at the raw-type level or require additional metadata. **Type erasure** means `Store<Booking>` and `Store<Customer>` do not automatically become two distinct runtime classes. Furthermore, a simple `Class<T>` cannot fully represent nested generics. With two `Store<Booking>` instances of the same type serving different roles, generic metadata alone is still insufficient; a qualifier or role contract is needed.

The examples in this section are **design illustration snippets**, not part of a single Java file compiled together with the program in section 4.

## 7. Missing Registration May Be Due to Configuration Conditions, Not a Missing Class

The existence of a source file in the repository does not guarantee the corresponding bean was created or loaded into the running container.

| Checkpoints | Mechanism That Can Cause Missing Candidate | Evidence to Look For |
| --- | --- | --- |
| **Component scanning/discovery** | Package containing implementation is outside scan scope; bean archive not recognized | Scanning configuration, bootstrapped modules, actual bean list |
| **Environment conditions** | Binding only exists in `LOCAL` profile while app runs in `PRODUCTION` | Active profile/conditions, final resolved configuration |
| **Binding module** | Module declaring the repository was not installed into the injector | List of modules/bindings loaded at startup |
| **Factory/producer method** | Creation method not registered, condition unsatisfied, or returns different type | Method signature, registration declaration, init messages |
| **Qualifier** | Consumer requests a qualifier that does not exist | Qualifier name/annotation on both ends |
| **Generic type** | Bean declared as raw type or mismatched generic arguments | Full types at injection point and binding |
| **Initialization ordering conditions** | A dependency is requested too early or only provided after another bootstrap step | Startup path and actual resolution timing |

A helpful diagnostic technique is comparing the **intended configuration** with the **configuration actually active**. For instance, a `PRODUCTION` deployment uses different secrets/configs than `LOCAL`; if a condition excludes the JDBC binding while still creating the service, the result can be a missing dependency.

If a bean exists in **another** context or **another** injector, "seeing the class registered somewhere" does not prove the injection point is handled by that exact container. You must check context/module boundaries and visibility rules according to the framework.

## 8. Differences Between Manual DI and a Container

| Criterion | Plain Java / Manual DI | DI Container |
| --- | --- | --- |
| **Where dependencies are provided** | Composition root calls constructors or factories | Container relies on registrations, bindings, and metadata |
| **Missing dependency** | Seen when developer omits an argument, or null is passed | May fail resolution at startup or when resolving |
| **Type mismatch** | Compiler catches many errors when using typed APIs | Depends on registration/binding and runtime metadata; many errors caught when building container |
| **Implementation discovery** | Usually explicit `new`/factory calls | May use scanning, modules, producers, conditions |
| **Multiple implementations** | Caller picks a specific variable | Qualifiers, binding names, profiles, framework priorities |
| **Scope/lifecycle** | Caller decides sharing and resource closing | Container can manage according to configured scope/callbacks |
| **Testing wiring** | Instantiate objects and verify directly | Spin up test context/injector to verify actual bindings |

**Framework mechanism names are not completely synonymous.** Spring Framework has configuration styles such as `@Component` and `@Bean`; Jakarta CDI has bean discovery, `@Inject`, qualifiers, and producers; Guice typically uses modules/bindings. Exact rules for constructor selection, registration, scope, and dependency error detection depend on the version and configuration. When diagnosing a real application, inspect the mechanisms of **the exact container running** rather than inferring from an example of another framework.

In some frameworks, a missing dependency error may be wrapped by higher-level exceptions. For example, an error creating `BookingEndpoint` can wrap an error creating `BookingService`, with the failure to find `BookingRepository` underneath. Always read the **cause chain** rather than looking only at the outermost exception.

## 9. How to Read Error Messages: Trace Back to the First Missing Dependency

Suppose the console displays an illustrative diagnostic message:

```text
Cannot create BookingEndpoint
  caused by: Cannot create BookingService
    caused by: No bean/binding for BookingRepository
      required at BookingService(BookingRepository, AuditSink)
```

This is an **example message format**, not verbatim output from a specific framework. When encountering a real exception:

1. Record the first failing **injection point**: constructor, field, bean factory method, or provider.
2. Follow the **caused by** lines to find the **unsatisfied contract**, including generics and qualifiers if any.
3. Check the **actually registered candidates**, not just classes present on the classpath.
4. Cross-check **environment/profile/module/scan** conditions to see why the candidate is absent.
5. Re-run the startup test after fixing **at the configuration layer**, without altering business logic just to dodge the exception.

If the message states that **two or more candidates** match, do not register another implementation because the issue is not a missing candidate. Clarify the role using a qualifier or clearer abstraction boundary.

If the message indicates a **constructor threw an exception** due to null configuration or an invalid URL, inspect instance creation and config validation. Not every error at startup is a resolution error.

## 10. Prefer Early Detection via Validation at the Composition Root

Binding errors should generally be detected **before the application starts serving requests**. In the plain Java example, `CompositionRoot.assemble(...)` calls `require(...)` for all required dependencies before returning the endpoint; missing bindings are detected immediately during assembly.

If some dependencies are created lazily through a supplier/provider, errors may only surface on the first call:

```java
// Sketch: provider only knows how to obtain the dependency when used.
java.util.function.Supplier<BookingRepository> repositoryProvider = ...;

// If the provider is misconfigured, the error may surface upon get().
BookingRepository repository = repositoryProvider.get();
```

Providers or lazy injection **do not fix a missing binding by themselves**. They change the timing of resolution and sometimes scope/identity. When choosing lazy creation for initialization cost, ensure there is an appropriate startup check or test so configuration errors do not surface only under live traffic.

A fail-fast policy must balance operational requirements: a truly optional dependency can be modeled as optional with explicit behavior; a mandatory dependency like a data repository **should not be silently replaced with null/no-op** just to succeed at startup.

## 11. Distinguishing Missing Dependency from Scope and Resource Issues

A container may locate the right bean yet still fail to use it because the scope is inactive or the resource is already closed.

For example:

```text
Binding: BookingRepository -> JdbcBookingRepository        [resolved]
Runtime: DB connection fails during repository.save(...)   [infrastructure error]

Binding: RequestContext -> request-scoped instance         [binding exists]
Runtime: accessing context outside an active request       [scope error]
```

This is no longer simply "forgot to register `BookingRepository`". When inspecting, distinguish:

- **Binding existence:** does the container know how to provide that role?
- **Instance scope:** is a request-scoped component being retrieved within a valid request?
- **Resource ownership:** who creates and closes the connection pool used by the repository?
- **Resource health:** are the DB, network, and files available?
- **Correct business semantics:** was the primary repository chosen or accidentally the archive repository?

Two implementations of the same interface can allow wiring to succeed while being **right type, wrong role**. This case does not always throw an exception; selection tests and verification of actual state/side effects are required.

## 12. Effective Troubleshooting Workflow in Order

```mermaid
flowchart TD
    A["Cannot create service"] --> B["Identify failing injection point"]
    B --> C["Read type, generics, qualifier, role"]
    C --> D{"Matching candidate?"}
    D -->|"No"| E["Check registration, scan, module, profile"]
    D -->|"Multiple"| F["Define qualifier/precedence binding"]
    D -->|"One"| G["Inspect instance creation and scope"]
    E --> H["Fix at composition root/container config"]
    F --> H
    G --> I["Distinguish constructor, lifecycle, resource error"]
    H --> J["Test wiring and startup"]
    I --> J
    J --> K["Unit tests and integration tests where appropriate"]
```

### Quick Diagnostic Checklist

1. **Read the full error chain:** is the root message missing, ambiguous, constructor failure, or unavailable resource?
2. **Identify the exact injection point:** which class requires the dependency, and which constructor?
3. **Record the full contract:** interface/class, generics, qualifier, name, or business role.
4. **Locate the registration site:** composition root, binding module, configuration/producer, or component scanning.
5. **Check registration conditions:** profile, environment, loaded modules/contexts, component presence conditions.
6. **Compare declared type vs. exposed type:** a class implementing an interface is not guaranteed to be registered by the container in the needed way.
7. **Do not ignore ambiguity:** if multiple candidates exist, select properly rather than adding random beans.
8. **Fix config at the right boundary:** do not sneak `new` or `container.get(...)` into business logic to bypass the error.
9. **Verify with a wiring test:** build the actual graph/context and assert the right instance, qualifier, and scope.
10. **Separate integration tests:** whether a repository resolves differs from whether a real database writes successfully.

## 13. Quick Workarounds That Often Make Things Worse

| Workaround | Why It Is Dangerous | Proper Alternative |
| --- | --- | --- |
| Change `BookingService` to call `new InMemoryBookingRepository()` itself | Hides missing binding, couples business logic to a concrete adapter | Register `BookingRepository` in the composition root |
| Inject the entire container/registry into the service | Turns DI into a service locator, hides direct dependencies | Constructor-inject each required collaborator |
| Pass `null` and skip the repository | Can report success without persisting data | Fail-fast if the repository is mandatory |
| Add duplicate bean just to silence missing error | May cause ambiguity errors or pick the wrong implementation | Identify the exact bean/binding and condition |
| Mark all dependencies optional | Hides broken configuration for essential features | Optionality must be an explicit business decision |
| Change the service interface just to match an existing concrete class | Binds business logic to infrastructure | Create an adapter or fix the binding to the right contract |
| Enable lazy on every dependency | Defers errors until the first request | Add startup/validation tests and use lazy deliberately |
| Ignore qualifier errors because "same interface is fine" | May use the wrong repository, tenant, or gateway | Test actual role and selection |

## 14. Practice Exercises

**Exercise 1 — Missing binding.** In `DiResolutionDemo`, register only `BookingRepository` and assemble `BookingEndpoint`. Predict the exception, explain why `BookingService` should not instantiate `ConsoleAuditSink` itself, and add the missing binding in the composition root.

**Exercise 2 — Wrong-key registration.** Register `InMemoryBookingRepository.class` as in the example, then request `BookingRepository.class`. Rewrite the assembly properly. Why might behavior differ from this exact-key registry in a container with component scanning?

**Exercise 3 — Contract mismatch.** A `LegacyBookingStorage` has `write(Booking)` but does not implement `BookingRepository`. Create an adapter implementing `BookingRepository`, forward `save(...)` to legacy storage, and state how to handle `findById(...)` if the legacy API provides no read operation. Do not assume the full contract can be implemented if semantics cannot be satisfied.

**Exercise 4 — Qualifier.** Two `BookingRepository` instances are registered for `primary` and `archive`. The service asks for `primary` but configuration only supplies `archive`. Describe why resolution fails and how to fix it in configuration without turning the primary repository into archive.

**Exercise 5 — Generics.** A service needs `Store<Booking>`, but only a `Store<Customer>` binding exists. Explain why the compiler/container may need to distinguish these two contracts. If two `Store<Booking>` bindings exist, are generics enough?

**Exercise 6 — Detection timing.** Replace direct `BookingRepository` with a provider that retrieves the repository on call. Determine when a missing registration error can be detected and how to write a test so the error does not appear only when the first production request runs.

**Exercise 7 — Test layering.** A test with `RecordingRepository` confirms the service calls `save` exactly once. Does this test prove `JdbcBookingRepository` connects to the DB successfully? *Answer:* no; an integration test of the adapter against a test DB/schema is needed.

**Exercise 8 — Reading the root cause.** A log describes `BookingEndpoint → BookingService → BookingRepository` and reports no binding for the repository. Identify the root injection point, where to check the binding, and why modifying only the controller does not solve the cause.

**Conclusion:** when DI fails to resolve a dependency, check **the exact requested contract**, **the actually registered candidates**, **selection rules**, and **active configuration conditions**. Constructor injection makes needs explicit; the composition root or DI container decides how instances are supplied. Diagnosing at the right boundary fixes errors at the assembly layer, catches broken configuration early, and keeps business logic independent of infrastructure.
