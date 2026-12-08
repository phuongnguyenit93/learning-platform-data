# Pushing annotations and container APIs too deep into business logic

## 1. The design error lies at the boundary, not in the `@` sign

When migrating a Java application to Dependency Injection (DI), it is easy to start by adding annotations such as `@Component`, `@Service`, `@Autowired`, `@Transactional`, or passing `ApplicationContext` into business classes. The application may run and the container may supply all dependencies, yet that **does not prove the boundary between business logic and the framework is appropriate**.

For instance, a service needs to persist a booking confirmation. Well-organized code lets us state: "The service needs a `BookingStore` contract capable of confirming a booking." Hard-to-maintain code forces the service to state: "The service must fetch the bean named `jdbcBookingStore` from Spring, or call `BeanFactory` directly to obtain the repository." In the second approach, **infrastructure decisions and wiring mechanics have flowed backward into business consumption code**.

This lesson belongs to the **Design Errors** chapter of the **DEPENDENCY_INJECTION** module. The module's goal is learning **Dependency Injection and Inversion of Control (IoC)** to separate *using dependencies* from *creating and wiring objects*, practicing **constructor injection, composition roots, scope/lifecycle management, and plain Java testing** before moving to a DI container.

> **Core principle:** Application/domain layers should define the behaviors and contracts they need. The framework and container are responsible for *finding, creating, selecting, wrapping, injecting, and managing the lifecycle* of components per configuration. Do not turn container APIs into an arbitrary dependency lookup tool inside every business method.

This **does not mean every annotation in an application is wrong**. Distinguish annotations that register a class from **code that actively depends on the container**, and weigh boundaries against the system's scale.

## 2. Four kinds of dependencies easily mixed together

| Kind | Examples | Where it should be decided |
| --- | --- | --- |
| **Business contract** | `BookingStore.markConfirmed(id)`, `NotificationPort.send(...)` | Domain/application driven by consumer needs. |
| **Infrastructure details** | JDBC, SMTP, queue client, payment SDK | Infrastructure adapters implementing contracts. |
| **DI/container mechanics** | `ApplicationContext.getBean(...)`, `BeanFactory`, component scan scope | Bootstrap/composition root, configuration, or integration adapters. |
| **Application policy** | When to confirm, handling duplicate errors, who receives notifications | Domain/application; enforcement mechanics may need infrastructure support. |

**Business contracts** and **how implementations are located** are two separate concerns. A DI container can answer "which bean gets passed to the constructor?"; it **cannot design** the `BookingStore` interface around use-case needs on its own.

A source-dependency diagram with clear intent:

```mermaid
flowchart TD
    DOMAIN["Domain: rules and values"]
    APP["Application: BookingService + outbound ports"]
    ADAPTER["Infrastructure: JDBC / HTTP adapters"]
    WIRING["Bootstrap: DI configuration / composition root"]
    CONTAINER["Framework DI container"]

    APP --> DOMAIN
    ADAPTER -->|"implements ports"| APP
    WIRING --> APP
    WIRING --> ADAPTER
    WIRING --> CONTAINER
```

Arrows here represent **source-code / type-knowledge dependencies** in the proposed architecture; runtime calls still flow from `BookingService` through ports to adapters. The framework can manage the object graph while **business code does not need to import any specific container API**.

In small systems, classes may live in the same Java module. Even then, keeping **responsibility and import boundaries** clean helps prevent unnecessary coupling.

## 3. Heavy anti-pattern: services fetching beans from the container themselves

A common pattern in Spring:

```java
// Counter-example, illustrative only: requires Spring Framework to compile.
@org.springframework.stereotype.Service
class BookingService {
    private final org.springframework.context.ApplicationContext context;

    BookingService(
            org.springframework.context.ApplicationContext context) {
        this.context = context;
    }

    void confirm(String bookingId, String recipient, String channel) {
        BookingStore store = context.getBean(
                "jdbcBookingStore", BookingStore.class);
        NotificationPort sender = context.getBean(
                channel + "NotificationPort", NotificationPort.class);
        store.markConfirmed(bookingId);
        sender.sendConfirmed(
                bookingId, recipient, java.time.Instant.now());
    }
}
```

This mistake is commonly called the **Service Locator anti-pattern** when a consumer actively looks up arbitrary collaborators from a global registry/container.

### Where are the hidden dependencies?

The constructor signature says the class needs only `ApplicationContext`, while in reality it also requires:

- A `BookingStore` bean with the right name and contract;
- `NotificationPort` beans corresponding to each `channel` value;
- A mapping rule from input strings to bean names;
- Proper scope and lifecycle for the retrieved beans.

Those needs **are not expressed as concrete constructor parameters**. Renaming a bean or changing DI frameworks can force edits to the business class. Isolated unit tests struggle to supply fakes if they must instantiate or simulate container mechanics.

### Operational failures prone to occur

1. **Late failures:** a misspelled bean name surfaces only when a rare business branch executes.
2. **Hard-to-control scopes:** each `getBean` call may return the same object or a new one depending on registration; consumers easily make wrong assumptions.
3. **Scattered implementation selection:** other business classes assemble bean name strings in their own ad-hoc ways.
4. **Framework coupling:** use-case signatures and logic depend directly on `ApplicationContext`.
5. **Untrusted input affecting wiring:** if `channel` comes from a request, never treat it as an arbitrary bean name. Validate, authorize, and map with explicit types.

**Note:** `ApplicationContext` has legitimate roles in configuration, bootstrap, or integration adapters. The error here is letting a **use case** decide which beans exist and pull them from the container itself.

## 4. Passive annotations and active container calls differ

Do not conclude that these two snippets carry the same degree of coupling:

```java
// Relatively light coupling: annotation marks registration role.
@org.springframework.stereotype.Service
class BookingService {
    private final BookingStore store;

    BookingService(BookingStore store) {
        this.store = store;
    }
}
```

versus:

```java
// Stronger coupling: business logic calls container API at runtime.
class BookingService {
    private final org.springframework.beans.factory.BeanFactory factory;

    BookingService(org.springframework.beans.factory.BeanFactory factory) {
        this.factory = factory;
    }

    void confirm(String bookingId) {
        BookingStore store = factory.getBean(BookingStore.class);
        store.markConfirmed(bookingId);
    }
}
```

Both snippets are **Spring illustrations**, not code usable with plain `javac`.

In the first snippet, the annotation introduces a compile-time dependency on the Spring library, yet **business behavior can still be tested directly** via `new BookingService(fakeStore)` since the constructor is clear. In the second snippet, **execution logic** is bound to container mechanics: without `BeanFactory`, the service does not even know which collaborator to obtain.

| Usage | Compile-time framework dependency? | Business behavior needs container at runtime? | Assessment |
| --- | --- | --- | --- |
| `@Service` on a class with a clear constructor | Yes | Usually no when instantiated directly | Acceptable in many apps; weigh framework-neutrality needs. |
| `@Autowired` on a strongly typed constructor | Yes | Not necessarily when constructing manually | Container metadata; often omitted on single-constructor beans in Spring. |
| `@Autowired` on private fields with no dependency constructor | Yes | Requires another injection mechanism for full init | Hard to ensure object validity outside container; consider constructor injection. |
| `ApplicationContext.getBean(...)` inside a use case | Yes | Yes, on lookup paths | Strong signal of service locator / wiring coupling. |
| `@Bean`/`@Configuration` in bootstrap module | Yes | Container performs wiring | Appropriate location for registration details. |
| `@Transactional` at application service boundary | Yes | Needs transaction advice/framework to take effect | Practical trade-off; understand semantics and test proxy paths. |

**There is no rule that "all annotations in the application layer are forbidden."** Some teams prefer framework-neutral business classes for reuse and standalone unit testing; others use select annotations to reduce configuration boilerplate. What to assess is **whether framework mechanics dictate business policy and intrude into use-case APIs**.

## 5. Second error: contracts carrying infrastructure APIs into the core

Even **without** passing the container into a service, you can still design the wrong abstraction:

```java
// Counter-example: framework and storage technology leak into the port.
interface BookingStore {
    java.sql.ResultSet executeQuery(String sql) throws java.sql.SQLException;
}
```

`BookingService` using this interface must know SQL, `ResultSet`, how to close statements/results, and JDBC exception details. Creating multiple implementations to inject does not eliminate that coupling.

Replace it with **a contract carrying business semantics**:

```java
interface BookingStore {
    boolean markConfirmed(String bookingId);
}
```

Example semantics: `true` only when the ID is confirmed for the first time; `false` if already confirmed. `JdbcBookingStore`, `InMemoryBookingStore`, or another adapter translates the call into its underlying mechanism.

A real contract must also specify input preconditions, nonexistent IDs, transactions, error ordering, and consistency requirements if consumers depend on them. The key is **not forcing consumers to import a library merely because an adapter uses it**.

### Abstraction ownership

If a use case needs confirmation capability, let **the appropriate application/domain layer own the port**, and let external adapters `implement` that port. Do not force use cases to import `infrastructure.persistence.JdbcRepository` merely because a technology already ships an interface.

Still, **there is no need to wrap every standard Java API**. For example, `java.time.Clock` is already an appropriate abstraction to inject as a time source; inventing `MyApplicationClock` solely for "zero external imports" adds complexity without adding a useful boundary.

## 6. Complete plain Java 11 example: business logic without container imports

This section uses **plain Java**, requiring neither Spring nor any DI container. It maintains three clean layers of responsibility:

- **Application:** `BookingService` receives `BookingStore` and `NotificationPort` via constructor. `BookingCommand` carries per-call data.
- **Adapter:** `InMemoryBookingStore` and `ConsoleNotificationAdapter` implement the contracts. No annotations dictate business logic.
- **Composition root:** `Main.main()` instantiates adapters, passes them to the service, and drives object usage.

The program uses a concurrent set solely to illustrate the "confirm for the first time" rule within **a single JVM instance**. It is neither a production database nor an exactly-once notification guarantee.

Save all of the following into **`Main.java`**:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Objects;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;

public class Main {
    // Per-call data, not a singleton dependency.
    static final class BookingCommand {
        final String bookingId;
        final String recipient;

        BookingCommand(String bookingId, String recipient) {
            if (bookingId == null || bookingId.isBlank()) {
                throw new IllegalArgumentException("bookingId không hợp lệ");
            }
            if (recipient == null || recipient.isBlank()) {
                throw new IllegalArgumentException("recipient không hợp lệ");
            }
            this.bookingId = bookingId;
            this.recipient = recipient;
        }
    }

    // Application-owned ports: no container or JDBC APIs.
    interface BookingStore {
        boolean markConfirmed(String bookingId);
    }

    interface NotificationPort {
        void sendConfirmed(
                String bookingId, String recipient, Instant confirmedAt);
    }

    // Use case: keeps only contracts and Clock in constructor.
    static final class BookingService {
        private final BookingStore store;
        private final NotificationPort notifier;
        private final Clock clock;

        BookingService(
                BookingStore store, NotificationPort notifier, Clock clock) {
            this.store = Objects.requireNonNull(store, "store");
            this.notifier = Objects.requireNonNull(notifier, "notifier");
            this.clock = Objects.requireNonNull(clock, "clock");
        }

        boolean confirm(BookingCommand command) {
            Objects.requireNonNull(command, "command");

            boolean changed = store.markConfirmed(command.bookingId);
            if (changed) {
                notifier.sendConfirmed(
                        command.bookingId,
                        command.recipient,
                        Instant.now(clock));
            }
            return changed;
        }
    }

    // Sample adapter, not a production storage system.
    static final class InMemoryBookingStore implements BookingStore {
        private final Set<String> confirmed =
                ConcurrentHashMap.newKeySet();

        @Override
        public boolean markConfirmed(String bookingId) {
            return confirmed.add(bookingId);
        }

        boolean isConfirmed(String bookingId) {
            return confirmed.contains(bookingId);
        }
    }

    static final class ConsoleNotificationAdapter
            implements NotificationPort {
        @Override
        public void sendConfirmed(
                String bookingId, String recipient, Instant confirmedAt) {
            System.out.println(
                    "Thông báo " + bookingId
                    + " tới " + recipient
                    + " lúc " + confirmedAt);
        }
    }

    public static void main(String[] args) {
        // COMPOSITION ROOT: knows implementations; sits outside the service.
        InMemoryBookingStore store = new InMemoryBookingStore();
        NotificationPort notifier = new ConsoleNotificationAdapter();
        Clock clock = Clock.fixed(
                Instant.parse("2026-01-02T03:04:05Z"), ZoneOffset.UTC);

        BookingService service =
                new BookingService(store, notifier, clock);

        boolean first = service.confirm(new BookingCommand(
                "B-101", "a@example.com"));
        boolean repeated = service.confirm(new BookingCommand(
                "B-101", "a@example.com"));

        System.out.println("Xác nhận lần đầu? " + first);
        System.out.println("Xác nhận lặp? " + repeated);
        System.out.println("Store có B-101? " + store.isConfirmed("B-101"));
    }
}
```

Compile and run with JDK 11 or later:

```bash
javac -encoding UTF-8 Main.java
java Main
```

**Expected** output:

```text
Thông báo B-101 tới a@example.com lúc 2026-01-02T03:04:05Z
Xác nhận lần đầu? true
Xác nhận lặp? false
Store có B-101? true
```

There is no `@Component`, `@Autowired`, `ApplicationContext`, or `BeanFactory` inside `BookingService`. **Business preconditions and contracts do not depend on how objects are instantiated.** When adopting a framework, you only swap the bootstrap/wiring configuration as needed.

### Why is `Clock` injected too?

`Clock` is a stable time source for the service. `Instant.now(clock)` is read **per invocation**, rather than stored as a "current request time" in a shared field. Tests can pass `Clock.fixed(...)` for deterministic outputs; production can use `Clock.systemUTC()`.

### Limitations to state clearly

`InMemoryBookingStore` tracks only confirmed IDs; it does not check whether the booking exists, lacks durable storage, and does not manage notifications after errors. If the repository confirms successfully yet the notification adapter fails, data may already be modified. **DI does not turn multiple side effects into a single transaction**; real systems need appropriate retry, idempotency, outbox, or transaction/orchestration policies.

## 7. Fake tests: testing the use case without booting a context

A good test for `BookingService` does not need to know which package Spring scans or what the `BookingStore` bean is named. Append the following class **outside class `Main`** at the end of `Main.java` from Section 6:

```java
class BookingServiceTest {
    static final class RecordingStore implements Main.BookingStore {
        final java.util.Set<String> ids = new java.util.HashSet<>();
        final java.util.List<String> calls = new java.util.ArrayList<>();

        @Override
        public boolean markConfirmed(String bookingId) {
            calls.add(bookingId);
            return ids.add(bookingId);
        }
    }

    static final class RecordingNotifier implements Main.NotificationPort {
        final java.util.List<String> calls = new java.util.ArrayList<>();

        @Override
        public void sendConfirmed(
                String bookingId, String recipient,
                java.time.Instant confirmedAt) {
            calls.add(bookingId + "|" + recipient + "|" + confirmedAt);
        }
    }

    private static void require(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        RecordingStore store = new RecordingStore();
        RecordingNotifier notifier = new RecordingNotifier();
        java.time.Instant instant =
                java.time.Instant.parse("2026-01-02T03:04:05Z");

        Main.BookingService service = new Main.BookingService(
                store, notifier,
                java.time.Clock.fixed(
                        instant, java.time.ZoneOffset.UTC));

        require(service.confirm(new Main.BookingCommand(
                "B-201", "a@example.com")), "Lần đầu phải đổi trạng thái");
        require(service.confirm(new Main.BookingCommand(
                "B-202", "b@example.com")), "ID mới phải thành công");
        require(!service.confirm(new Main.BookingCommand(
                "B-201", "a@example.com")), "Lần lặp phải trả false");

        require(store.calls.equals(java.util.List.of(
                "B-201", "B-202", "B-201")), "Store nhận sai ID");
        require(notifier.calls.equals(java.util.List.of(
                "B-201|a@example.com|" + instant,
                "B-202|b@example.com|" + instant)),
                "Notification bị gửi lặp hoặc trộn dữ liệu");

        boolean invalidRejected = false;
        try {
            new Main.BookingCommand("", "a@example.com");
        } catch (IllegalArgumentException expected) {
            invalidRejected = true;
        }
        require(invalidRejected, "Dữ liệu không hợp lệ phải bị từ chối");

        boolean dependencyRejected = false;
        try {
            new Main.BookingService(
                    null, notifier, java.time.Clock.systemUTC());
        } catch (NullPointerException expected) {
            dependencyRejected = true;
        }
        require(dependencyRejected, "Dependency bắt buộc không được null");

        System.out.println("PASS: nghiệp vụ độc lập API container");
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
PASS: nghiệp vụ độc lập API container
```

The test proves the service uses its contracts properly in the scenarios listed, **not** that real JDBC/SMTP adapters work or that container registration/lifecycle is configured accurately. Those require separate tests at the integration/wiring boundary.

**Fakes** and **constructor injection** allow testing business policies without starting a container. Avoid turning every unit test into an `ApplicationContext` test merely because business classes call `getBean` themselves.

## 8. Moving the DI container back to its right boundary: the composition root

When moving the program to Spring, you can keep the service and ports in plain Java and declare wiring in configuration:

```java
// SPRING ILLUSTRATIVE TEMPLATE, do not paste into Section 6's plain Main.java.
// BookingService, BookingStore, NotificationPort, and adapters
// are appropriately visible public/package classes in a real Spring project.
@org.springframework.context.annotation.Configuration
public class BookingConfiguration {

    @org.springframework.context.annotation.Bean
    BookingStore bookingStore() {
        return new InMemoryBookingStore();
    }

    @org.springframework.context.annotation.Bean
    NotificationPort notificationPort() {
        return new ConsoleNotificationAdapter();
    }

    @org.springframework.context.annotation.Bean
    java.time.Clock clock() {
        return java.time.Clock.systemUTC();
    }

    @org.springframework.context.annotation.Bean
    BookingService bookingService(
            BookingStore store,
            NotificationPort notifier,
            java.time.Clock clock) {
        return new BookingService(store, notifier, clock);
    }
}
```

This is a **Spring-project file template**, not a standalone `Main.java` to compile with raw JDK. Notice that `BookingService` and the ports **do not call** `ApplicationContext` or know how the framework discovers beans.

Using component scanning and marking adapters with `@Component` can also work. Avoid **unintentionally registering the same implementation twice**, which creates multiple matching beans or unexpected lifecycles. This is a **configuration decision** that should be tested separately.

### Does "framework at the boundary" forbid every `@Service`?

No. In small-to-medium Spring applications, placing `@Service` on application services can be a pragmatic choice. It creates a **compile-time dependency** on the Spring annotation, yet the service remains **behaviorally independent** as long as it only receives ports via constructor and never calls the container.

When a system has strong framework-neutrality requirements, multiple technology adapters, or shared core modules, you can move all registration annotations into `@Bean` configuration. That is a **trade-off between independence and configuration boilerplate**, not a strict "right vs. wrong" divide.

## 9. Hard case: selecting implementations from request data

A common excuse to justify `getBean(...)` inside business code is: "Each request can pick email or SMS, so I need dynamic bean lookup."

That is unnecessary. You can inject a **narrow-contract selector/factory**:

```java
// Plain Java sketch, not meant to merge into Main.java in Section 6.
enum Channel {
    EMAIL, SMS
}

interface NotificationStrategy {
    void send(String bookingId, String recipient);
}

interface NotificationStrategySelector {
    NotificationStrategy forChannel(Channel channel);
}

final class MultiChannelBookingService {
    private final NotificationStrategySelector selector;

    MultiChannelBookingService(NotificationStrategySelector selector) {
        this.selector = java.util.Objects.requireNonNull(selector);
    }

    void notifyOne(Channel channel, String id, String recipient) {
        NotificationStrategy strategy = selector.forChannel(channel);
        strategy.send(id, recipient);
    }
}
```

At bootstrap, the selector can receive a `Map<Channel, NotificationStrategy>` populated with preconfigured adapters. Each request passes only a **`Channel` value**, never building bean names itself. If the DI container wires the strategy list or creates per-request prototypes, those details live inside **the selector adapter/factory implementation** or configuration, rather than scattered across all use cases.

Things to verify:

- Unsupported channels must have **explicit error semantics**, never silently falling back to another channel without customer consent.
- A registered channel **does not mean the user is authorized to use it**. Authorization/policy must be checked before side effects.
- If each selection creates a new resource, the factory needs a contract defining **who closes the resource**.
- The selector should be a **purpose-built abstraction**, not a "mini-container" like `Object get(String type)` giving any consumer access to every bean.

## 10. Transactions, security, and validation: boundaries assessed by responsibility

Some framework annotations **affect runtime semantics**, not merely component registration—for example `@Transactional`, method security annotations, and validation annotations. Do not mechanically enforce "no annotations on business classes" if doing so breaks transaction correctness or access control.

### 10.1. `@Transactional` at the application service

When a use case needs multiple persistence steps inside one transaction, placing the transaction boundary at the application service layer is common. A Spring annotation can be one way to express that boundary.

However, understand:

1. **The policy** of "which operations must be atomic" belongs to application requirements.
2. **The mechanism**—transaction manager, proxies/interceptors, and database—belongs to framework/infrastructure integration.
3. Unit tests calling `new Service(fake)` **do not run Spring's transaction interceptor**.
4. With proxy-based AOP, self-calls via `this.otherMethod()` may **bypass the proxy**, so annotations on `otherMethod` may not take effect.
5. Calls outside the thread/transaction scope or across async boundaries do not automatically inherit the active transaction.

If keeping the core framework-neutral is required, transactions can sit behind an **application-facing unit-of-work abstraction**, a decorator, or an outer coordinating adapter. Yet not every project needs that extra indirection; weigh the complexity and integration testing.

### 10.2. Security and authorization checks

Security annotations on controllers/methods can act as an **additional guard**, yet critical access-control invariants should not rely solely on calls passing through a proxy. Unit tests invoking methods directly can bypass advice. If authorization is a core business rule, express and test it via an explicit policy/port, alongside HTTP/container boundary enforcement tests.

Do not turn `SecurityContextHolder` into an implicit global dependency inside the domain just to fetch a user ID. At the authenticated boundary, extract and pass the appropriate identity/context and enforce permissions per the application contract.

### 10.3. Validation

Validation annotations on DTOs at the HTTP boundary can make sense. However, do not assume **every caller** of a use case passes through the same controller validation layer. When an invariant must hold across all entry paths, guard it inside commands/value objects or services, or through a clear shared validation mechanism tested outside the framework.

**Distinguish clearly:** checking "input string must not be blank" can be enforced in plain Java inside `BookingCommand`; a web-specific annotation is not the sole source of truth for the whole application.

## 11. Container APIs sneaking into the core via scope, providers, and lifecycle

Beyond `ApplicationContext`, other points often pull the framework into the wrong layer:

| Sign | Risk | Recommendation |
| --- | --- | --- |
| `ObjectProvider<T>` in a domain service to instantiate on demand | Use case depends on Spring provider and lookup mechanics. | If business logic needs conditional creation of one type, define a typed factory/port; adapter uses the provider outside when needed. |
| `BeanFactory` passed across multiple layers | Hidden dependencies; multiple classes decide wiring themselves. | Keep wiring in root/configuration. |
| Service calls `context.close()` itself | Shuts down the whole container during a request, breaking other consumers. | Application owner manages shutdown. |
| Use case receives a request-scoped proxy directly in background work | No active scope or wrong context used. | Pass dedicated data command to the task and manage lifetime explicitly. |
| Domain uses `@PostConstruct` for heavy business/IO logic | Conflates object construction with business side effects; failures occur at startup. | Place startup orchestration in bootstrap/lifecycle with explicit policies. |
| Domain uses `@PreDestroy` to close a shared pool | Unclear who owns the pool; risks premature or double close. | Let the scope owner or owning adapter close it. |
| Use case requires ORM types like `EntityManager`/`Session` | Forces business policy to know persistence technology. | Define application-meaningful ports; adapters translate. |

### Constructor injection and lazy/scoped proxies

A container can inject a correctly typed **proxy** into a constructor while the real target is instantiated lazily or resolved per request scope. **A non-null reference does not prove the target is initialized, a transaction context exists, or the backend is healthy.** When designing error handling and readiness, distinguish:

- Container located the bean / supplied a proxy.
- Target has been initialized within a valid scope.
- External resource is connected / checked ready.
- A real business operation succeeded.

Injecting `ObjectProvider` into every use case does not resolve those distinctions. When lazy initialization or request scoping is needed, design explicit contracts/lifecycles and test under the real configuration.

## 12. Do not confuse DI scope with resource ownership

A `BookingService` may be created by the container as a singleton and receive a shared `NotificationClient`. **A consumer is not the owner merely because it holds a field pointing to the client.**

A common mistake:

```java
// Counter-example: service closes a client shared across other services.
void confirm(BookingCommand command) {
    try {
        client.send(command.bookingId);
    } finally {
        client.close();
    }
}
```

If the client has application scope, closing it during one request can break all subsequent requests. Conversely, if a per-request factory opens a new resource and returns it, a contract must clarify **whether the caller or the factory** is responsible for closing it.

When graph construction fails mid-way, the composition root/container can only clean up resources already handed over or lifecycle-registered. A constructor or factory that opens a file or socket and then throws an exception **before returning the object** must still clean up its own partial allocations. Do not assume adding `@Component` guarantees cleanup in every failure case.

Correct scopes, ownership, and resource closing order matter whether a DI container is present or not. For background work, executors/queue clients must also shut down once no longer in use, following the application's shutdown policy.

## 13. Incremental refactoring strategy without dropping the framework

If existing code already contains many annotations and container APIs, you do not need to "strip out" the framework all at once. A practical roadmap:

1. **Lock down current behavior.** Use characterization tests covering success paths, failures, and side effects before restructuring architecture.
2. **Inventory all container API calls from use cases.** Search for `getBean`, `ApplicationContext`, `BeanFactory`, provider lookups, and hard-coded bean names.
3. **Make true dependencies explicit.** Does the consumer need persistence, notifications, authorization, or time? Define narrow, meaningful ports for those needs.
4. **Replace dynamic lookups with typed dependencies.** With one repository, pass `BookingStore` directly via constructor. With per-request strategies, pass a strongly typed `NotificationStrategySelector`.
5. **Separate per-call data from dependencies.** Move `bookingId`, `recipient`, and `tenantId` into commands/methods instead of mutable fields or container lookups.
6. **Keep implementation selection at bootstrap.** Use Java config, `@Bean`, controlled component scanning, or factory adapters.
7. **Preserve required cross-cutting mechanics.** With transaction/security advice, confirm new boundaries and test real proxy paths; do not accidentally drop guarantees.
8. **Audit scopes/lifecycles.** Are shared dependencies thread-safe? Which owner closes each resource? Are lazy targets initialized at the right moment?
9. **Verify swappability.** Use fakes for use-case tests, contract tests for adapters, and wiring tests for framework configuration.
10. **Remove passive annotations only when beneficial.** If `@Service` in the application layer causes no practical issues and migration cost is high, keeping it initially is fine.

The goal is not counting `@` signs remaining in the codebase. The goal is **understanding contracts needed by business classes, isolating infrastructure decisions, and testing application policies without a container**.

### Starting-point selection table

| If you observe | Priority refactor | Appropriate verification |
| --- | --- | --- |
| `context.getBean(...)` inside `confirm(...)` | Constructor injection / typed selector. | Use-case unit tests without context. |
| `@Autowired` on fields with default constructor | Constructor declaring required dependencies. | Instantiate service via `new(...fake...)`. |
| `@Qualifier("jdbc...")` scattered across services | Choose adapter in configuration. | Swap implementations without editing services. |
| `@Transactional` stops working after refactor | Inspect proxy call paths and transaction boundaries. | Integration test with real transaction manager. |
| Request-scoped context used after async hop | Pass validated data command; manage lifetime. | Test delayed task execution and out-of-scope errors. |
| Service closes an injected client itself | Clarify resource ownership. | Lifecycle/shutdown tests. |

## 14. How unit tests differ from wiring/integration tests

The plain Java unit test in Section 7 verifies **business policy and port interactions**. It does not exercise bean scanning, profiles, transaction proxies, or container scopes.

| Question | Appropriate test |
| --- | --- |
| Does `BookingService` call `markConfirmed` with the right ID and avoid duplicates? | Unit test using fakes/recording dependencies. |
| Does the JDBC adapter handle semantics, errors, and transactions properly? | Contract/integration test against a controlled database. |
| Does Spring scan the right packages and register the expected beans? | Context/wiring test. |
| Do `@Qualifier`/`@Primary`/profiles select the intended implementation? | Wiring/configuration test. |
| Do transaction/security advice apply on real calls? | Integration test going through real proxies/interceptors. |
| Are bean/adapter resources closed in the right scope at shutdown? | Lifecycle/integration test. |
| Does request data stay isolated across concurrent tasks? | Concurrency tests and reviewing contracts of shared dependencies. |

A refactor is safe only when tests do not **silently lose guarantees the framework previously provided**. For example, removing `@Transactional` in favor of a plain Java service does not preserve transactions; if you drop the annotation, provide an explicit transaction mechanism or document an intentional change in behavior.

Conversely, there is no need to boot the entire application context just to test a duplicate-confirmation branch when the service can accept fakes directly. **Separating tests clarifies whether a failure belongs to business logic, adapters, or wiring**, instead of every failure turning into "Spring test failed."

## 15. Mistakes when trying to "reduce framework coupling"

Sometimes pursuing a pure-Java core produces unnecessary complexity.

| Extreme approach | Why it can hurt | Reasonable balance |
| --- | --- | --- |
| Requiring a separate interface for every object. | Multiplies files, blurs real boundaries, hurts navigation. | Create abstractions only when meaningful to consumers or needed for substitution. |
| Forbidding all annotations even at framework boundaries. | May force reimplementing transactions, validation, or lifecycle manually. | Allow framework usage in adapters/bootstrap and place annotations where responsibilities fit. |
| Writing a "homegrown DI framework" to avoid Spring. | Custom locators/registries still hide dependencies and must manage scopes themselves. | Prefer an explicit composition root or an established container. |
| Wrapping `Clock`, `List`, `Optional`, and every JDK API in custom ports. | Adds complexity with no proportional benefit. | Use standard JDK abstractions where appropriate. |
| Building a selector returning `Object` by string bean name. | Merely renames service locator while losing type safety. | Use typed factories/selectors matching needs. |
| Stripping `@Transactional` without designing a transaction boundary. | Loses prior atomicity guarantees. | Define and re-test transaction semantics explicitly. |
| Hiding all infrastructure errors under one generic `RuntimeException`. | Consumers cannot distinguish business errors from transient faults; hard to handle. | Define intentional error contracts and adapter mappings. |

**Framework independence has value when it protects boundaries of change**, not when it forces maintaining endless wrappers just to lower an import count.

## 16. Practice exercises

### Exercise 1 — Classify coupling levels

Given three services:

```java
// A: carries annotation, yet dependencies are explicit.
@Service
class A {
    A(BookingStore store) { /* ... */ }
}

// B: no @Service, yet looks up beans at runtime.
class B {
    B(ApplicationContext ctx) { /* ... */ }
    void run() {
        // ctx.getBean(...)
    }
}

// C: container-unaware, uses Java ports.
class C {
    C(BookingStore store) { /* ... */ }
}
```

These are sketches whose annotations and types assume Spring context. Rank their degree of coupling to container mechanics, explain why **A is not necessarily worse than C for logic testing**, and why B easily hides real dependencies.

### Exercise 2 — Remove a service locator from a use case

A `PaymentService` currently calls `applicationContext.getBean("stripeGateway")` to charge payments. Propose an application-owned `PaymentGateway`, an infrastructure `StripePaymentAdapter`, and configuration selecting the adapter. If the system needs multiple providers per transaction, how would you adapt the design while still avoiding a generic service locator?

### Exercise 3 — Where should a framework annotation live?

Consider these annotations: `@Component` on an adapter, `@Service` on an application service, `@Transactional` on a multi-step use case, `@Entity` on a domain model, and `@RestController` on an HTTP adapter. Which clearly belong at the boundary? Which represent framework-coupling trade-offs? When is accepting that trade-off reasonable?

### Exercise 4 — Separate unit tests from integration tests

From `BookingServiceTest` in Section 7, list two things it proves and three things it **does not** prove. Then propose separate tests to catch a production profile mistakenly injecting `InMemoryBookingStore` or transaction advice failing to fire due to self-invocation.

### Exercise 5 — Request scope and background tasks

A singleton service injects a `RequestContext` proxy and then submits a task to an executor to send an email after the HTTP request finishes. What can happen when the task invokes the proxy? Propose a command carrying needed data, boundary authorization checks, and an owner managing the executor/notification client.

### Exercise 6 — Valid constructor yet flawed business design

A service has an explicit constructor:

```java
BookingService(BookingStore store, NotificationPort port)
```

yet `BookingStore` returns a `ResultSet` or `NotificationPort` requires passing an `SmtpSession` into its method. Why is the architecture still coupled? How should the port signatures change so the consumer only requests business-meaningful behavior?

### Exercise 7 — Resource ownership

A shared `NotificationClient` is managed by Spring. The service calls `client.close()` after every send. Identify the ownership bug, state who should own shutdown, and explain what must be checked if a factory opens a socket and throws before returning an instance.

### Self-check hints

- **Exercise 1:** B strongly depends on runtime container behavior; A has compile-time annotation coupling yet preserves an explicit constructor; C is the purest plain Java among the three.
- **Exercise 2:** `PaymentService` accepts `PaymentGateway` or a typed `PaymentGatewaySelector`; adapters know Stripe; bootstrap/container selects implementations. Never let requests pass arbitrary bean names.
- **Exercise 3:** HTTP adapters and infrastructure fit integration annotations; `@Service`, `@Transactional`, and `@Entity` involve architectural trade-offs with differing costs. There is no single mandatory rule for every project.
- **Exercise 4:** Unit tests check port calls and input/data handling; they do not verify component scanning, real adapters, or transaction proxies. Wiring tests and integration tests through the transaction manager/proxy are needed.
- **Exercise 5:** There may no longer be an active request scope; the task needs an immutable command already validated/authorized as required and long-lived resources, never holding an expired request object.
- **Exercise 6:** The interfaces only hide concrete implementation classes while still leaking technical APIs; replace with methods like `markConfirmed(id)` and `sendConfirmed(id, recipient, instant)` with meaningful errors.
- **Exercise 7:** The service is a consumer, not owner, of the shared client; the lifecycle manager/container or owning adapter closes it at shutdown; a factory must clean up internal unhanded resources if initialization fails.

**Takeaway:** A DI framework can register, construct, select, and manage object lifecycles, yet it does not replace the responsibility of **designing contracts and business boundaries**. Component-marking annotations do not automatically ruin an architecture; the far more serious problem is letting `ApplicationContext`, `BeanFactory`, bean names, scope APIs, or infrastructure details spill into use-case logic. Keep dependencies clear in constructors, per-call data in methods/commands, implementation selection in the composition root, and tests separated across business logic, wiring, proxies, and lifecycle.
