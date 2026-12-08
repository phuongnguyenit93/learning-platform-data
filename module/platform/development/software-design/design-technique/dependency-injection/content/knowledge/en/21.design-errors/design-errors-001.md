# Field injection prevents required dependencies from showing in the initialization API

In the **Design Errors** chapter of the **Dependency Injection (DI)** module, a common mistake is using **field injection** for collaborators that an object **must have to function properly**. A service may declare a no-argument constructor, while critical dependencies appear only as fields populated by the framework after instance creation. Readers of the initialization API cannot tell that the service cannot be used safely until all dependencies have been injected.

**Field injection is still a form of dependency injection.** The issue is not that putting an annotation on a field makes IoC disappear, nor that a DI container always leaves a field uninjected. A properly configured container usually has mechanisms to detect missing required dependencies before publishing a bean. The design problem is that **the class's initialization contract does not explicitly state what it needs**, allowing an instance to be created in plain Java in an unready state, making it harder to preserve invariants and harder to test in isolation.

For required dependencies, prefer **constructor injection**: the class receives all necessary collaborators at creation time, stores them in appropriate fields (typically `private final`), validates the inputs, and can be used immediately once the constructor completes. The **composition root**—hand-written in plain Java or expressed through DI container configuration—is responsible for supplying those dependencies.

After this lesson, you will be able to:

- Look at a constructor and tell whether required dependencies are expressed by the initialization API.
- Distinguish field, constructor, and setter/method injection by **when invariants are established**.
- Demonstrate why field injection forces unit tests to rely on a container, reflection, or manual field assignment.
- Recognize errors such as partial initialization, hidden dependencies, circular dependencies, and scope mismatches.
- Refactor step by step to constructor injection without changing business behavior.
- Run a **plain Java 11** example: simulated field injection fails late after side effects; constructor injection reports a missing dependency early; testing with fakes requires no framework.
- Understand when field/method injection can be a deliberate decision rather than applying a rigid rule.

## 1. The initialization API is part of the object's contract

Suppose a car rental system has a `BookingService` with three required dependencies:

1. `PricingPolicy` to calculate the price.
2. `BookingRepository` to persist the booking.
3. `BookingNotifier` to send a confirmation after saving.

If any of the three is missing, the service cannot fulfill the use case according to its contract. A design using field injection might look like this:

```java
// Spring illustration; requires corresponding dependencies/imports in a real application.
@Service
public class BookingService {
    @Autowired
    private PricingPolicy pricing;

    @Autowired
    private BookingRepository repository;

    @Autowired
    private BookingNotifier notifier;

    public Booking book(String id, int days) {
        long total = pricing.quote(days);
        Booking booking = new Booking(id, days, total);
        repository.save(booking);
        notifier.confirmed(booking);
        return booking;
    }
}
```

From a plain Java perspective, this class can be instantiated with `new BookingService()` if no other constructor is declared. Yet calling `book(...)` depends on an external mechanism **having already populated all three fields**. The `BookingService()` signature does not express that.

A version using constructor injection states its requirements upfront:

```java
// Structural example; collaborator types are defined in the application.
public final class BookingService {
    private final PricingPolicy pricing;
    private final BookingRepository repository;
    private final BookingNotifier notifier;

    public BookingService(
            PricingPolicy pricing,
            BookingRepository repository,
            BookingNotifier notifier) {
        this.pricing = Objects.requireNonNull(pricing, "pricing");
        this.repository = Objects.requireNonNull(repository, "repository");
        this.notifier = Objects.requireNonNull(notifier, "notifier");
    }

    // The book(...) method does not need to know who creates the dependencies.
}
```

These are two **alternative designs**, not two classes with the same name meant to live in the same file. Section 5 provides a self-contained Java 11 program with distinct names and verifies the behavior.

From the new signature, the IDE, compiler, callers, and tests can all see that **creating `BookingService` requires passing three arguments**. `Objects.requireNonNull` also catches `null` values right at construction time, rather than when a business flow happens to touch that field.

### 1.1. Comparing what a user of the class can see

| Criterion | Field injection | Constructor injection |
| --- | --- | --- |
| Where do required dependencies live? | Fields and annotations or injection configuration | Constructor parameter list |
| Can the constructor be called without providing dependencies? | Usually yes, when the class has a default constructor | No, if only the constructor requiring all parameters is provided |
| When is the instance ready? | After the container/injection mechanism finishes | Immediately after a valid constructor completes |
| Ability to use `private final` for dependencies | Standard field injection is inconvenient for `final` fields | Natural, assigned once in the constructor |
| Plain Java testing with `new` | Must assign fields, use reflection, or run a container | Supply fakes/stubs directly in the constructor |
| Identifying dependencies in code review | Must inspect fields, annotations, and configuration | Simply start from the constructor signature |
| Coupling to framework mechanism for complete initialization | Usually high if the class only declares field injection | Low for the business logic |
| Dependencies changing while the object is alive | Structurally reassignable if fields are mutable | References can be kept stable via `final` |

**Do not infer that constructor injection eliminates all bugs.** A caller can still pass the wrong implementation, create the wrong scope, or supply a buggy adapter. The constructor only makes explicit and checks **the object's input preconditions**, while the composition root/tests must ensure a correct **wiring graph** and business behavior.

## 2. How does field injection hide required preconditions?

### 2.1. An object can be created while not yet valid

With field injection, the initialization process typically takes this conceptual form:

```text
Create instance via constructor
      -> dependency fields are not yet set
      -> framework locates and assigns dependencies
      -> run related initialization/lifecycle steps
      -> publish ready bean to consumers
```

A properly configured framework can ensure consumers only receive the bean after the required steps. However, **the class's constructor does not guarantee this on its own**. In plain Java, `new BookingService()` creates an object missing three dependencies. In unit tests or code outside the container, this risk surfaces immediately.

With constructor injection:

```text
Composition root has PricingPolicy, BookingRepository, BookingNotifier
      -> new BookingService(pricing, repository, notifier)
      -> constructor validates and assigns fields
      -> object finishes initialization
      -> consumer uses object
```

If a required dependency is missing, the point of failure is **close to the cause**: the constructor call site. The class cannot exist as a normally constructed object missing dependencies simply because an injection step was forgotten.

### 2.2. Failure can occur after a side effect has already happened

Suppose the `pricing` and `repository` fields have been assigned, while `notifier` is still `null`. When `book(...)` is called:

1. Price calculation succeeds.
2. Saving the booking succeeds.
3. Calling `notifier.confirmed(...)` throws a `NullPointerException`.

This is a form of **late error detection**: data has already been persisted as a side effect, yet the request does not complete. This does not mean constructor injection automatically solves distributed transactions or rollback; it simply helps **prevent a service missing required dependencies from entering a ready state in the first place**.

In production, Spring may refuse to create a bean when a required `@Autowired` dependency has no candidate. The scenario above is particularly useful for seeing the problem with **the plain Java API and incomplete initialization/injection**, rather than claiming this is the inevitable outcome in every container.

### 2.3. Hidden dependencies make changes harder to see

When adding an `AuditSink` requirement to a field-injected service, the constructor still appears unchanged:

```java
// Illustrates only the obscured API change:
@Autowired
private AuditSink auditSink;
```

Places that manually call `new BookingService()` still compile as before, yet may start failing when hitting the audit branch. With constructor injection, adding an `AuditSink auditSink` parameter forces call sites that instantiate the service to be reviewed and updated. **The compiler helps pinpoint the scope of the change** as soon as the code is compiled.

In a framework, adding a required dependency can also cause context checks to fail at startup. However, plain Java tests only gain the equivalent benefit if dependencies are expressed via the constructor.

## 3. This is a Dependency Injection issue, not just an annotation issue

Field injection may use Spring's `@Autowired`, Jakarta's `@Inject`, or a custom mechanism. The common thread is **code outside the constructor assigning a dependency into a field**.

**Constructor injection** expresses a strong rule: "*Without these collaborators, a usable instance cannot be created*". This is a way to protect the object's **invariants**. An invariant is a condition that must always hold whenever the object is permitted to be used—for example, required dependencies must not be `null`.

Several points should be distinguished:

- **IoC** states that orchestration of creation and invocation is handed over to outside the object; both field injection and constructor injection can participate in IoC.
- **DI** states that dependencies are provided from the outside rather than letting the consumer look them up or create them arbitrarily.
- **Composition root** is where dependencies are configured and wired together. In plain Java, it calls constructors; with a container, it may be expressed via bean definitions and registration mechanisms.
- **DIP** (Dependency Inversion Principle) concerns the direction of dependencies between abstractions and implementations. A service that uses a constructor to receive a concrete JDBC class can still be tightly coupled to infrastructure; a service using field injection via interfaces can still follow DIP. **Injection style** and **dependency direction** are two related but distinct decisions.
- **Reference immutability** via `final` differs from **immutability of the referenced object**. `private final BookingRepository repository` does not prove that the repository is thread-safe or holds no mutable state.

Therefore, the goal is not to mechanically swap annotations, but to **accurately express the initialization contract and wiring responsibilities**.

## 4. Diagram: from hidden dependencies to a graph visible right at the constructor

```mermaid
flowchart TB
    subgraph Hidden["Field injection: required preconditions lie outside the constructor"]
        Legacy["BookingService()"]
        Injector["Framework / reflective injector"]
        P1["PricingPolicy"]
        R1["BookingRepository"]
        N1["BookingNotifier"]
        Injector -->|"assigns fields after creation"| Legacy
        Injector -.-> P1
        Injector -.-> R1
        Injector -.-> N1
    end
    subgraph Explicit["Constructor injection: initialization API expresses dependencies"]
        Root["Composition root / container"]
        P2["PricingPolicy"]
        R2["BookingRepository"]
        N2["BookingNotifier"]
        Service["BookingService(pricing, repository, notifier)"]
        Root --> Service
        P2 -->|"constructor parameter"| Service
        R2 -->|"constructor parameter"| Service
        N2 -->|"constructor parameter"| Service
    end
```

This is a diagram of **initialization contract observability**, not a conclusion that field injection is necessarily wrong in every situation. A framework can build and validate a field-injection graph, but **plain Java callers of the constructor do not get the equivalent guarantee**.

## 5. Plain Java 11 example: late failure vs. early failure

The example uses **a single file `FieldInjectionPitfallDemo.java`**, compiles and runs with Java 11 or later, and **requires no Spring, CDI, JUnit, or external libraries**.

The program simulates the core issue of field injection by leaving fields in a state where they can be assigned after initialization. This is a **simulation for teaching**, not a DI container. In a real container, the framework uses metadata and its own injection mechanism; the example needs no reflection to expose the risk in the initialization API.

```bash
javac FieldInjectionPitfallDemo.java
java FieldInjectionPitfallDemo
```

```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public final class FieldInjectionPitfallDemo {
    // 1. Data and business contracts.
    static final class Booking {
        final String id;
        final int days;
        final long total;

        Booking(String id, int days, long total) {
            if (id == null || id.isBlank() || days < 1 || total <= 0) {
                throw new IllegalArgumentException("Invalid booking");
            }
            this.id = id;
            this.days = days;
            this.total = total;
        }
    }

    interface PricingPolicy {
        long quote(int days);
    }

    static final class WeeklyPricing implements PricingPolicy {
        private final long dailyRate;

        WeeklyPricing(long dailyRate) {
            if (dailyRate <= 0) {
                throw new IllegalArgumentException("Invalid daily rate");
            }
            this.dailyRate = dailyRate;
        }

        @Override
        public long quote(int days) {
            if (days < 1) {
                throw new IllegalArgumentException("Invalid days");
            }
            long gross = Math.multiplyExact(dailyRate, days);
            return days >= 7 ? gross - gross / 10 : gross;
        }
    }

    interface BookingRepository {
        void save(Booking booking);
        Booking find(String bookingId);
        int count();
    }

    static final class InMemoryBookingRepository
            implements BookingRepository {
        private final Map<String, Booking> bookings = new HashMap<>();

        @Override
        public void save(Booking booking) {
            Objects.requireNonNull(booking);
            if (bookings.putIfAbsent(booking.id, booking) != null) {
                throw new IllegalArgumentException("Duplicate booking ID");
            }
        }

        @Override
        public Booking find(String bookingId) {
            return bookings.get(bookingId);
        }

        @Override
        public int count() {
            return bookings.size();
        }
    }

    @FunctionalInterface
    interface BookingNotifier {
        void confirmed(Booking booking);
    }

    // 2. Anti-pattern: required dependencies do not appear in the constructor.
    // Fields are left package-private solely to simulate incomplete injection.
    // In real field-injected applications, they are typically private + annotated.
    static final class FieldInjectedBookingService {
        PricingPolicy pricing;
        BookingRepository repository;
        BookingNotifier notifier;

        // Java automatically provides a no-argument constructor.
        Booking book(String id, int days) {
            if (id == null || id.isBlank() || days < 1) {
                throw new IllegalArgumentException("Invalid request");
            }
            Booking booking = new Booking(id, days, pricing.quote(days));
            repository.save(booking);
            notifier.confirmed(booking);
            return booking;
        }
    }

    // 3. Better design: required dependencies are validated at initialization.
    static final class ConstructorInjectedBookingService {
        private final PricingPolicy pricing;
        private final BookingRepository repository;
        private final BookingNotifier notifier;

        ConstructorInjectedBookingService(
                PricingPolicy pricing,
                BookingRepository repository,
                BookingNotifier notifier) {
            this.pricing = Objects.requireNonNull(pricing, "pricing");
            this.repository =
                    Objects.requireNonNull(repository, "repository");
            this.notifier = Objects.requireNonNull(notifier, "notifier");
        }

        Booking book(String id, int days) {
            if (id == null || id.isBlank() || days < 1) {
                throw new IllegalArgumentException("Invalid request");
            }
            Booking booking = new Booking(id, days, pricing.quote(days));
            repository.save(booking);
            notifier.confirmed(booking);
            return booking;
        }
    }

    // 4. Composition root creates and wires the required instances.
    static final class AppGraph {
        final ConstructorInjectedBookingService bookings;
        final InMemoryBookingRepository repository;

        AppGraph(ConstructorInjectedBookingService bookings,
                 InMemoryBookingRepository repository) {
            this.bookings = Objects.requireNonNull(bookings);
            this.repository = Objects.requireNonNull(repository);
        }
    }

    static AppGraph compose() {
        PricingPolicy pricing = new WeeklyPricing(200_000L);
        InMemoryBookingRepository repository =
                new InMemoryBookingRepository();
        BookingNotifier notifier =
                booking -> System.out.println("Da xac nhan: " + booking.id);
        ConstructorInjectedBookingService bookings =
                new ConstructorInjectedBookingService(
                        pricing, repository, notifier);
        return new AppGraph(bookings, repository);
    }

    // 5. Demonstrating the problem: an object missing notifier can still be created.
    static void demonstratePartialFieldInjection() {
        InMemoryBookingRepository repository =
                new InMemoryBookingRepository();
        FieldInjectedBookingService legacy =
                new FieldInjectedBookingService();
        legacy.pricing = new WeeklyPricing(100_000L);
        legacy.repository = repository;
        // legacy.notifier is forgotten: remains null.

        try {
            legacy.book("LEG-001", 2);
            throw new AssertionError("Expected missing notifier failure");
        } catch (NullPointerException expected) {
            // Data was already written before the missing notifier failure was detected.
            if (repository.count() != 1
                    || repository.find("LEG-001") == null) {
                throw new AssertionError("Unexpected partial side effect");
            }
        }
        System.out.println("Field injection: loi muon sau khi luu");
    }

    // 6. With a constructor, the error is detected before calling the use case.
    static void demonstrateConstructorFailFast() {
        InMemoryBookingRepository repository =
                new InMemoryBookingRepository();
        try {
            new ConstructorInjectedBookingService(
                    new WeeklyPricing(100_000L), repository, null);
            throw new AssertionError("Expected constructor failure");
        } catch (NullPointerException expected) {
            if (!"notifier".equals(expected.getMessage())
                    || repository.count() != 0) {
                throw new AssertionError("Wrong failure point");
            }
        }
        System.out.println("Constructor injection: loi ngay khi tao");
    }

    // 7. Testing the real service via its constructor, faking only at the notification boundary.
    static void testWithoutContainer() {
        InMemoryBookingRepository repository =
                new InMemoryBookingRepository();
        List<Booking> notifications = new ArrayList<>();
        BookingNotifier fakeNotifier = notifications::add;
        PricingPolicy policy = new WeeklyPricing(100_000L);
        ConstructorInjectedBookingService service =
                new ConstructorInjectedBookingService(
                        policy, repository, fakeNotifier);

        Booking booking = service.book("TEST-01", 2);
        if (booking.total != 200_000L
                || repository.find("TEST-01") != booking
                || notifications.size() != 1
                || notifications.get(0) != booking) {
            throw new AssertionError("Unexpected booking flow");
        }

        try {
            service.book("BAD-DAYS", 0);
            throw new AssertionError("Expected invalid request");
        } catch (IllegalArgumentException expected) {
            // Invalid input must not be saved or notified.
        }
        if (repository.count() != 1 || notifications.size() != 1) {
            throw new AssertionError("Invalid request caused a side effect");
        }
        System.out.println("Kiem thu Java thuan: PASS");
    }

    public static void main(String[] args) {
        demonstratePartialFieldInjection();
        demonstrateConstructorFailFast();

        AppGraph graph = compose();
        Booking booking = graph.bookings.book("BK-001", 7);
        if (booking.total != 1_260_000L
                || graph.repository.find("BK-001") != booking) {
            throw new AssertionError("Wrong production wiring");
        }
        System.out.println("Tong tien: " + booking.total + " VND");
        testWithoutContainer();
    }
}
```

Expected output:

```text
Field injection: loi muon sau khi luu
Constructor injection: loi ngay khi tao
Da xac nhan: BK-001
Tong tien: 1260000 VND
Kiem thu Java thuan: PASS
```

At a rate of `200_000` VND/day, 7 days has a gross price of `1_400_000` VND; a 10% discount leaves **1_260_000 VND**. In the separate test, 2 days at `100_000` VND/day yields **200_000 VND**.

### 5.1. What results are actually proven?

| Check | Observation | Conclusion |
| --- | --- | --- |
| `new FieldInjectedBookingService()` with a field omitted | Instance is created; error appears only when calling notifier | The constructor does not express all usage preconditions |
| `new ConstructorInjectedBookingService(..., null)` | `Objects.requireNonNull` throws immediately | Required preconditions are validated at the initialization boundary |
| `compose()` | Creates policy, repository, notifier, then passes them to the constructor | The composition root is responsible for wiring components |
| `testWithoutContainer()` | Uses an in-memory repository and fake notifier | The consumer can be tested in isolation without starting a framework |
| Input `days = 0` | Failure occurs before saving or notifying | Business validation still belongs inside the use case |

**Limitations of the example:** the field-injection snippet in plain Java only **simulates incomplete field assignment**; it does not claim Spring always allows a bean with a missing required `@Autowired` dependency to run normally. The example also **does not verify atomicity between the database and notification**. A real notifier can fail after saving even when all dependencies are supplied; transaction/outbox/retry/idempotency mechanisms are needed according to business requirements.

### 5.2. What not to fix by adding `new` inside the service

If you encounter a missing-dependency error, do not do the following:

```java
// Anti-pattern: consumer decides the infrastructure technology itself.
// private final BookingRepository repository =
//         new JdbcBookingRepository(...);
```

The goal of DI is to **separate usage from creation**. Constructor injection does not ask the service to locate an implementation on its own. The caller or container selects the repository appropriate for the environment.

## 6. When moving to Spring or CDI

In Spring, a single constructor on a managed bean can typically be used for constructor injection **without placing `@Autowired` on the constructor**. The following example is an **illustrative configuration**; it requires Spring dependencies and corresponding top-level types in the project, and is **not** part of `FieldInjectionPitfallDemo.java` in Section 5:

```java
@Service
public final class BookingService {
    private final PricingPolicy pricing;
    private final BookingRepository repository;
    private final BookingNotifier notifier;

    public BookingService(
            PricingPolicy pricing,
            BookingRepository repository,
            BookingNotifier notifier) {
        this.pricing = Objects.requireNonNull(pricing);
        this.repository = Objects.requireNonNull(repository);
        this.notifier = Objects.requireNonNull(notifier);
    }
}
```

For Spring to create this bean, the composition root/framework configuration must have matching beans for `PricingPolicy`, `BookingRepository`, and `BookingNotifier`. Simply converting fields into a constructor **does not automatically register** implementations.

If there are multiple `PricingPolicy` implementations, you must choose the candidate using a qualifier, configuration, or an appropriate selector. If the bean is instantiated outside Spring, the constructor still requires full dependencies—an advantage for plain Java tests.

With CDI/Jakarta, place `@Inject` on the constructor according to that container's rules. Syntax, constructor requirements, bean discovery, and lifecycle differ from Spring; do not assume autowiring capabilities solely from annotations. The principle that **required dependencies appear in the initialization API** still applies.

### 6.1. Containers can catch field-injection errors, so why still prefer constructors?

A properly configured container can:

- Detect missing bindings for required field injections when initializing beans.
- Check certain circular dependencies or scopes according to framework rules.
- Populate fields before handing the completed bean to consumers.

However, those guarantees belong to **the container's initialization process**, not to **the class's constructor contract**. Unit tests using `new`, command-line programs, or another module may not go through the container. Constructor injection enforces required preconditions in both **framework and non-framework environments**.

### 6.2. Do not replace field injection with a service locator

This approach does not solve the right problem:

```java
// Illustrative anti-pattern:
// class BookingService {
//     private final BookingRepository repository =
//             GlobalContainer.get(BookingRepository.class);
// }
```

Moving dependency lookup inside the consumer merely converts hidden dependencies from field injection into a **service locator**. The constructor signature still fails to declare which repository is needed, tests require a registry or mocking global state, and business code becomes coupled to how the container is organized. Let the **composition root** supply dependencies via the constructor.

## 7. Does constructor injection replace every injection style?

No. Choose the injection style based on the semantics of the dependency:

| Style | When appropriate | Risks to control |
| --- | --- | --- |
| **Constructor injection** | **Required** dependencies, stable for the object's lifetime | Too many constructor parameters can signal the class has too many responsibilities |
| **Setter/method injection** | Genuinely optional dependency changeable after creation, or a configuration phase with a clear contract | "Created but unconfigured" state; call timing and thread safety must be specified |
| **Field injection** | Certain integration/legacy/framework-controlled cases with specific constraints | Initialization API hides dependencies; hard to test in isolation and prevents `final` |
| **Factory/provider injection** | Consumer genuinely needs to create instances per request, transaction, or runtime parameter | Do not let factories spread everywhere or turn into a service locator |
| **Method parameter** | Data needed for **a single call**, not a fixed dependency of the object | Avoid storing request state in singleton fields |

A dependency is **truly optional** when the class can operate meaningfully without it, with well-defined default behavior. Do not simply switch an annotation to `required = false` or add `@Nullable` just to make the application start, and then assume a required dependency has become optional.

### 7.1. Optionality should be expressed deliberately

Suppose auditing can be disabled in the local environment. One option is to use a **Null Object** for `AuditSink`:

```java
interface AuditSink {
    void record(String action);
}

final class NoOpAuditSink implements AuditSink {
    @Override
    public void record(String action) {
        // Does nothing; deliberately chosen at the composition root.
    }
}
```

Then `BookingService` still receives `AuditSink` via its constructor. This avoids sprinkling `audit != null` checks throughout the service. However, if auditing is a legal/business requirement, **never use a NoOp** just to mask a configuration error.

Another option is `Optional<AuditSink>` or an appropriate configuration flag when absence is an explicit business state. Do not conflate "missing dependency due to misconfiguration" with "feature deliberately turned off".

### 7.2. An overly long constructor is a signal to analyze, not a reason to revert to field injection

A constructor with fifteen parameters is hard to read. However, turning all parameters into field injection only **hides** the complexity. Ask:

- Is the service carrying multiple use cases or multiple distinct responsibilities?
- Should a coordinator and sub-business components be separated?
- Are some parameters not true dependencies, but per-request data that belong in method parameters?
- Can values that **share the same business meaning** be grouped into a sensible immutable configuration type?

Do not create a `GlobalDependencies` holding every service just to shorten the parameter list: it can turn into a **typed service locator** and destroy observability of real dependencies.

## 8. Circular dependencies and uninitialized state

Field/setter injection is sometimes used to "resolve" a constructor cycle:

```text
BookingService  -> PaymentService
PaymentService  -> BookingService
```

If both constructors require each other, direct wiring with `new` has no valid creation order. A container may support lazy wiring, proxies, or allow circular references in some cases, but **that does not mean the responsibility cycle is sound**.

What needs analysis is who **owns the workflow**. For example:

```mermaid
flowchart TD
    Root["Composition root"]
    Checkout["CheckoutCoordinator"]
    Booking["BookingService"]
    Payment["PaymentService"]
    Repo["BookingRepository"]
    Gateway["PaymentGateway"]
    Root --> Checkout
    Checkout --> Booking
    Checkout --> Payment
    Booking --> Repo
    Payment --> Gateway
```

A `CheckoutCoordinator` orchestrates the booking creation and payment steps, while `BookingService` and `PaymentService` each keep their own responsibilities. Constructor injection makes cycles more visible in the graph; the right solution is to **revisit dependency direction**, not necessarily switch injection styles.

### 8.1. Field injection and objects published before they are ready

In multi-threaded systems or initialization callbacks, **publishing `this` too early** can expose incomplete state to other code. This is a general risk when designing mutable objects with initialization phases; **do not attribute improper publication to every field-injected bean**, since a container can enforce initialization ordering.

Constructor injection and `final` help build more stable objects, but you still must avoid leaking `this` from a constructor, registering listeners too early, or starting threads before invariants are established. The Java Memory Model and framework lifecycle are separate concerns from merely having annotations on fields.

## 9. Scope and ownership do not automatically become right just by switching to constructors

In practice, a `BookingService` may be a singleton while a session/transaction lives only for a single request. If the singleton's constructor accepts **a specific transaction-scoped instance** and holds it in a `final` field, the service still risks using the session after the request ends or across multiple requests.

| Component | Suggested scope | Wiring approach to consider |
| --- | --- | --- |
| Immutable `PricingPolicy` | Can be shared | Inject directly via constructor |
| `BookingService` holding no request data | Can be shared | Its dependencies must also be safe for the corresponding scope |
| `BookingRepository` using a connection pool | Application runtime if the adapter is thread-safe | Inject long-lived adapter; borrow connection per transaction |
| `JobSession`/transaction | Per request or task | Worker/use case opens and closes within the right scope |
| `JobSessionFactory` | Can be shared | Inject factory into the component that needs to open sessions |
| `ExecutorService` | Runtime | Composition root/runtime owns shutdown |
| `HttpClient`/connection pool | Runtime or owning module | Do not let consumers close it after a single request |

**`final` only stabilizes the reference**; it does not protect mutable data inside the adapter or guarantee thread safety. You must distinguish the **consumer's lifetime** from the **dependency's lifetime**. When a request ends while background work is still running, do not pass an already-opened request-scoped object to the background task; the worker needs a factory to create its own scope.

### 9.1. Who has the right to close resources?

With manual DI, the composition root typically owns connection pools, executors, and network clients. Consumers receiving a dependency to use do not necessarily have the right to call `close()`. If a container manages resources, destroy hooks and scopes must be configured according to the framework contract.

Switching from field injection to constructor injection **does not automatically manage resources**. When refactoring, preserve or improve startup/shutdown paths and check places that previously assumed a dependency was always a singleton.

## 10. Controlled refactoring from field injection to constructor injection

You do not have to change the entire project in a single commit. A practical process:

1. **Identify truly required dependencies.** Read fields, annotations, method usages, and configuration conditions. Classify fixed dependencies, optional ones, and per-call data.
2. **Preserve the business contract.** Do not change the database, pricing formula, or email mechanism at the same time if the goal is changing injection style.
3. **Add a constructor accepting the required dependencies.** Check `null`/invariants appropriately and store them in `private final` fields when lifetimes are stable.
4. **Remove field injection on converted fields.** Do not use both constructor injection and an annotation reassigning the same field unless there is a technical reason.
5. **Update the composition root/container configuration.** Ensure all beans/instances are present with the right qualifiers, scopes, and ownership. In Spring, a single constructor in a managed bean is usually enough for autowiring.
6. **Fix places instantiating the service in plain Java.** The compiler will flag call sites missing arguments; use appropriate fakes or adapters instead of a global registry.
7. **Verify before/after behavior.** Use the same success cases, invalid inputs, and I/O failures. Add container startup checks for the real configuration.
8. **Review circular dependencies and lifecycles.** If switching from fields to constructors exposes a cycle, redistribute responsibilities rather than enabling lazy/setters just to silence the error.

### 10.1. A concrete transformation

Before:

```java
// Spring illustration; requires real imports and classes.
@Service
class ReservationService {
    @Autowired
    private ReservationRepository repository;

    @Autowired
    private ReservationNotifier notifier;

    void reserve(Reservation reservation) {
        repository.save(reservation);
        notifier.created(reservation);
    }
}
```

After:

```java
@Service
class ReservationService {
    private final ReservationRepository repository;
    private final ReservationNotifier notifier;

    ReservationService(
            ReservationRepository repository,
            ReservationNotifier notifier) {
        this.repository = Objects.requireNonNull(repository);
        this.notifier = Objects.requireNonNull(notifier);
    }

    void reserve(Reservation reservation) {
        repository.save(reservation);
        notifier.created(reservation);
    }
}
```

**The behavior of `reserve(...)` is unchanged**. The change lies in **the initialization contract**. When using Spring, beans for `ReservationRepository` and `ReservationNotifier` still need to be registered. In plain Java, tests can instantiate the service with a fake repository and fake notifier right at the constructor.

Note that the before/after class names are two alternative versions; do not place both with the same name in a single file. The snippet does not automatically guarantee that the database and notification share a single transaction; that is a separate topic about I/O consistency.

## 11. Container-independent testing: benefits and limits

With constructor injection, a test can focus on the use case:

```java
// Conceptual sketch: use the interfaces in the real project.
List<Booking> notified = new ArrayList<>();
BookingRepository repository = new InMemoryBookingRepository();
BookingNotifier notifier = notified::add;
BookingService service =
        new BookingService(new WeeklyPricing(...), repository, notifier);

// Call the service and check the result, saved state, and notifications.
```

In the self-contained file in Section 5, `testWithoutContainer()` did the equivalent for this kind of test. There is no need to mock every class: pure pricing policies can use the real class; fakes are usually needed at the I/O boundary or where failures must be controlled.

With field injection, a plain test typically has to:

- Assign fields if visibility permits—easy to forget or forces exposing fields that should not be public.
- Use reflection/test utilities to set private fields—coupling the test to field names and implementation details.
- Boot a Spring/CDI context just to inject a few dependencies—turning the test into a configuration/lifecycle check, usually slower and harder to isolate.

**Testing with a container is not bad.** We still need context/integration tests to verify beans are registered properly, qualifiers are unambiguous, scopes match, and real lifecycles work. Just avoid forcing a simple algorithm test to boot the entire framework when constructor injection allows plain testing.

### 11.1. What must be tested after refactoring

| Test level | Expectation |
| --- | --- |
| Constructor test | Passing `null` for a required dependency is rejected early |
| Use case unit test | Valid inputs yield correct results; invalid inputs cause no side effects |
| Failure-path test | Repository/notifier errors are handled according to contract |
| Wiring test | Composition root or DI container supplies all dependencies and selects the right implementations |
| Scope/lifecycle test | Shared services do not hold request sessions by mistake; resources are closed by the right owner |
| Integration test | Database/client works with real transactions, retries, and timeouts |

A "constructor rejects null" test **does not replace** business behavior tests. A "context starts successfully" test **does not prove** bookings are saved and notified accurately. Keep the scope of what each test type asserts clear.

## 12. Common objections

### "Field injection takes less code."

It shortens the constructor but shifts the cost to hidden configuration, test setup, and lifecycle management. For a class with a few required dependencies, an explicit constructor usually offers much higher readability and control. You can use your IDE's constructor generation or appropriate build tools, but **do not let tools hide the real contract**.

### "The framework injects them anyway, so why need a constructor?"

Because a class's requirements should hold **regardless of who creates the object**. A business class may be used in unit tests, a CLI, a batch job, or wired by another container. Constructor injection reduces dependence on reflection/annotation-based initialization details.

### "I need to mock dependencies, and field injection can do that too."

True—reflection or a test framework can populate fields. Being possible, however, does not make it a good API. A constructor lets you pass fakes using normal Java mechanisms, without special access privileges and without coupling tests to field names.

### "Must every dependency have an interface?"

No. If `PriceCalculator` is a pure, stable class with no need to swap implementations, you can inject that class directly. Ports/interfaces are useful at infrastructure boundaries or where meaningful polymorphism is needed. **DI does not mean creating an interface for every class**.

### "Too many constructor parameters is a flaw of constructor injection."

Usually it is a signal to inspect for **too many responsibilities or dependencies**. Field injection hides the dependency count rather than simplifying the class. Evaluate how to split use cases, policies, coordinators, and modules.

### "Switching to constructors will cause circular dependencies that fail to build."

That is an opportunity to spot cycles that were previously hidden. Revisit responsibility boundaries, introduce an appropriate coordinator, or extract a shared component. Do not automatically switch to providers/lazy just to work around a container error message.

### "Field injection is always unsafe or always null in Spring."

Inaccurate. A properly configured container can inject and validate fields before a bean is used. The reason to prefer constructors is **a transparent initialization contract, easier invariant preservation, and independent testability**, not a false claim that every framework always fails with field injection.

## 13. Self-assessment exercises

**Exercise 1 — Initialization API.** Class `PaymentService` has `@Autowired private PaymentGateway gateway` and declares no constructor. Can you tell that this class requires `PaymentGateway` just by looking at `new PaymentService()`?

*Hint:* No. The default constructor does not reveal the gateway; you must inspect fields/annotations and rely on a container or another injection mechanism.

**Exercise 2 — Late failure.** `BookingService` has three injected fields. Two are populated, while the notifier field remains `null`. The service saves the booking and then calls the notifier. What can happen?

*Hint:* Saving may succeed before throwing a `NullPointerException`. Constructor injection with validation prevents creating a service without a notifier; however, I/O errors and consistency still need separate handling.

**Exercise 3 — Converting to a constructor.** Write a constructor for `EmailService` requiring `EmailClient` and `RetryPolicy`. How should the fields be declared?

*Hint:* `private final EmailClient client` and `private final RetryPolicy retryPolicy`, assigned using `Objects.requireNonNull` in the constructor. The composition root provides appropriate implementations.

**Exercise 4 — When a dependency is optional.** `AuditSink` may be absent per business requirements. Should you change a required field to `@Autowired(required=false)` to stop the error?

*Hint:* First define the behavior when auditing is absent. You might choose `NoOpAuditSink` at the composition root or express optionality explicitly. Do not mask a missing required audit with an annotation.

**Exercise 5 — Circular dependencies.** `OrderService` needs `PaymentService`, while `PaymentService` also needs `OrderService`. Is using field injection on one side the best way to resolve responsibilities?

*Hint:* Not necessarily. Check whether both services are orchestrating checkout; extract a coordinator or shared component if appropriate.

**Exercise 6 — Scope.** A singleton has a constructor taking a `RequestSession` created on the first request. Since all fields are `final`, can that instance be used safely across subsequent requests?

*Hint:* You must not conclude that. The session has a short scope and may no longer be valid. An appropriate factory/scoped provider is needed; do not share expired sessions.

**Exercise 7 — Testing.** You want to unit test the fee calculation algorithm of `BookingService`, but the service has `@Autowired` private fields. Why is constructor injection advantageous?

*Hint:* The test can `new` the service with the real policy and fake repository/notifier without reflection or starting a Spring context.

**Exercise 8 — Real configuration error.** After refactoring, Spring reports two beans of type `PricingPolicy`. Did constructor injection create that problem?

*Hint:* No. That is an implementation selection/qualifier issue in the registration graph. A deliberate choice or business selector is needed; field injection would face the same ambiguity.

**Exercise 9 — Right to close.** A constructor-injected repository uses a shared connection pool. Should the repository call `pool.close()` after each `save`?

*Hint:* Not if it only borrows from the pool; the runtime/container owns the pool. The repository may close the per-operation logical connection/lease to return it to the pool, per the API contract.

## 14. Checklist when reviewing field injection

- Which fields are **required dependencies** for the class to work properly?
- Can the object be created via a default constructor **without sufficient dependencies**?
- Are required dependencies expressed in a **strongly typed constructor**?
- Does the constructor check `null`/appropriate invariants and store them in `private final` fields when lifetimes match?
- Does business code avoid calling a container/service locator or calling `new` on infrastructure adapters directly?
- Does a long constructor reveal a class with too many responsibilities that should be split?
- Which dependencies are genuinely optional, and is their behavior when absent clearly designed?
- Do any constructor cycles indicate poorly drawn boundaries between services?
- Do scopes of singletons, request/session objects, and long-lived resources match their consumers?
- Does the composition root or container configuration register all required dependencies and handle qualifiers and ownership?
- Can unit tests instantiate the service **in plain Java** with appropriate fakes/adapters without reflection?
- Do startup/container tests and integration tests verify real wiring, scopes, and lifecycles?

**Field injection obscures required dependencies from the initialization API, even when a framework can support it properly.** Whenever a collaborator is a precondition for an object to exist validly, express it via **constructor injection** and validate it at creation time. The **composition root** still selects implementations and manages lifecycles; the service simply uses the dependencies provided. This organization clarifies **DI and IoC**, enables plain Java testing, and catches wiring mistakes earlier before scaling up to a DI container.
