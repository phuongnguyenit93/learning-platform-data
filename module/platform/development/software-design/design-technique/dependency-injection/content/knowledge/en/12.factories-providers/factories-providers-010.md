# Limiting the Spread of Factories Beyond Where They Are Truly Needed

In the **Factory and Provider** chapter of the **Dependency Injection (DI)** module, a factory is a useful tool when the application needs to create an object **at usage time**, instead of receiving a fixed instance at startup. However, if every service receives a factory or provider and then chooses, instantiates, and manages collaborators itself, wiring logic gradually spreads throughout the application. When that happens, **Inversion of Control (IoC)** and **constructor injection** lose much of their power to keep dependencies transparent.

The principle of this lesson is: **give object-creation authority only to components that genuinely need to decide creation timing, parameters, or scope**. If a consumer only needs to invoke behavior on a collaborator that can be prepared upfront, **inject that object/contract directly**. The **composition root** remains responsible for creating and connecting the long-lived dependency graph; small, purposeful factories handle only objects that truly must be constructed later.

After this lesson, you will be able to:

- Distinguish **injecting an instance**, **injecting a factory**, and **injecting a provider** according to consumer needs.
- Recognize when a factory is forwarded through multiple layers that do not need creation authority.
- Design narrowly contracted factories for per-request, per-session, or per-operation objects.
- Keep implementation and configuration decisions inside the composition root or an appropriate module assembler.
- Manage ownership, scope, and failures when a factory creates closeable resources.
- Test in plain Java, including cases where session creation succeeds yet commit fails.

## 1. Why Are Factories Easily Overused?

Suppose a `BookingService` needs only a pricing policy. One might write:

```java
interface PricingPolicy {
    long quote(int days);
}

final class BookingService {
    private final java.util.function.Supplier<PricingPolicy> pricingFactory;

    BookingService(java.util.function.Supplier<PricingPolicy> pricingFactory) {
        this.pricingFactory = java.util.Objects.requireNonNull(pricingFactory);
    }

    long quote(int days) {
        return pricingFactory.get().quote(days);
    }
}
```

If the pricing policy is a stateless object known at startup that can be shared, `BookingService` **has no business need to create a new policy**. Passing `Supplier<PricingPolicy>` merely introduces extra questions: does each `get()` return the same instance or a new one, can it return `null`, what exceptions can it throw, and who manages the result's lifecycle?

A better version for this case:

```java
final class BookingService {
    private final PricingPolicy pricing;

    BookingService(PricingPolicy pricing) {
        this.pricing = java.util.Objects.requireNonNull(pricing);
    }

    long quote(int days) {
        return pricing.quote(days);
    }
}

// Composition root:
PricingPolicy policy = new WeeklyPricing(/* validated configuration */);
BookingService bookings = new BookingService(policy);
```

The two snippets above illustrate **two alternative designs**, not code to place in the same file since both declare `BookingService`. The difference is that the second consumer knows only **the pricing contract**; creation and instance count are decided by the composition root.

### 1.1. Behavioral Dependency and Creation Authority Are Two Different Capabilities

| What does the consumer need? | Type to normally receive | Whose decision is it? |
| --- | --- | --- |
| Invoke calculations on a ready policy | `PricingPolicy` | Composition root creates and selects implementation |
| Persist data through a pre-wired repository | `BookingRepository` | Root/module assembler creates adapter |
| Open **a new session for each transaction** | `BookingSessionFactory` | Consumer chooses when to open/close session; root creates factory and underlying resource |
| Create a new object with parameters known only when request arrives | `DocumentFactory.create(templateId, locale)` | Consumer supplies runtime data; factory owns construction logic |
| Simply run a callback | `Runnable`, `Supplier<T>`, or a clearly named functional interface | Party supplying callback decides how it executes |

**A factory is not wrong for adding a layer of abstraction.** It goes wrong when it forces consumers to understand initialization details outside their responsibility.

## 2. Signs a Factory Has Spread Too Far

A smelly design often follows a chain:

```text
main
  -> OrderController(BookingFactory)
       -> BookingFacade(BookingFactory)
            -> CheckoutService(BookingFactory)
                 -> factory.createBookingService().book(...)
```

If `OrderController` and `BookingFacade` do not need to create booking services, they are merely forwarding the factory as middlemen. Dependency configuration drifts away from where it is used, tests must build factories just to verify a single call, and initialization logic leaks into business layers.

A cleaner arrangement when `BookingService` lives with the application:

```mermaid
flowchart TB
    Root["Composition root"]
    Repo["BookingRepository"]
    Pricing["PricingPolicy"]
    Service["BookingService"]
    Controller["OrderController"]

    Root -->|"creates / injects"| Repo
    Root -->|"creates / injects"| Pricing
    Root -->|"wires"| Service
    Repo --> Service
    Pricing --> Service
    Root -->|"injects ready service"| Controller
    Controller -->|"calls business logic"| Service
```

The diagram depicts intentional links: the controller uses the service; the root builds the components. If the controller is not supposed to decide how and when `BookingService` is created, it should simply receive an already wired service.

Signs worth checking in code review:

- Constructor receives `UserServiceFactory`, yet the first method simply calls `factory.get()` and stores the result for the rest of its lifetime.
- One factory interface contains dozens of unrelated `getX()`, `getY()`, `createZ()` methods, exposing the entire service catalog to consumers.
- A service calls `provider.get()` in multiple places even though the dependency does not vary over time or per request.
- Multiple layers pass a factory down via constructors without ever creating an object.
- Tests must mock both the factory and the objects it returns for a simple business rule.
- Consumers read environment settings, pick implementations, and open network connections via a concrete factory.

These signs are prompts for analysis, **not a rule to delete every factory automatically**. For example, passing a factory through an orchestration layer can be valid when that layer genuinely determines scope or instance creation parameters.

## 3. When Does a Consumer Genuinely Need a Factory?

A factory is appropriate when the consumer must make a **creation decision** that the composition root cannot finalize right at startup:

| Situation | Why defer creation? | Expected contract |
| --- | --- | --- |
| A new unit of work or session for each checkout | Scope is defined per operation | `BookingSessionFactory.open()`, session must close after use |
| Each request carries `tenantId`, `locale`, or document identifier | Parameters exist only at runtime | `DocumentFactory.create(tenantId, locale)` |
| A command handler holds per-task state | Mutable state must not be shared across requests | Factory returns a new instance, with clear thread-safety contract |
| Creating an expensive resource only in a rarely executed branch | Genuine timing/lazy requirement | Provider with clear error policy and lifecycle ownership |
| Selecting a strategy by request type at runtime | Composition root cannot know all context values upfront | A business policy selector/factory with clear input and output |

In these cases, the factory remains an **injected dependency**, not a global variable or a shortcut to query a container. The consumer sees only the API it needs. The root handles building the factory with configured dependencies.

Conversely, if a dependency can live across the application and needs no runtime parameters, try passing a **pre-built instance or port** before adding a factory.

## 4. Placing Factories at the Object-Creation Boundary

In a car-rental application, assume each checkout must open a **separate storage session** and close it after processing. This is a real lifecycle need; `CheckoutService` must not keep a single session in a field for all requests.

The design can be partitioned as follows:

- `PricingPolicy`: shareable pricing policy, **passed directly** into the constructor.
- `BookingNotifier`: pre-wired notification port, **passed directly** into the constructor.
- `BookingSessionFactory`: opens **a new session per checkout**; only `CheckoutService` needs this factory.
- `BookingReader`: data-reading interface for `BookingQueryService`; queries do not need to know how to open write sessions.
- `ApplicationRoot`: initializes adapters, policies, settings, and wires services together.

```mermaid
flowchart TB
    Root["ApplicationRoot<br/>composition root"]
    Database["InMemoryBookingDatabase<br/>demo adapter"]
    Factory["BookingSessionFactory<br/>open() per checkout"]
    Reader["BookingReader<br/>find(id)"]
    Pricing["PricingPolicy<br/>ready policy"]
    Notifier["BookingNotifier<br/>ready sender"]
    Checkout["CheckoutService"]
    Query["BookingQueryService"]
    Session["BookingSession<br/>per-operation instance"]

    Root --> Database
    Root --> Checkout
    Root --> Query
    Database -->|"provides creation capability"| Factory
    Database -->|"provides read capability"| Reader
    Factory --> Checkout
    Pricing --> Checkout
    Notifier --> Checkout
    Reader --> Query
    Checkout -->|"open and close per pass"| Session
```

**Do not pass `BookingSessionFactory` into `BookingQueryService` merely because queries and checkouts use the same database.** Queries need read behavior; they do not need to decide how write sessions are opened. If queries genuinely had their own transactions or scopes, you could design a suitable read factory; that must come from actual storage needs and APIs.

### 4.1. Ownership Boundaries

A factory may *create* a session, yet **the caller receiving the session is obligated to close it** if the contract says so. Meanwhile, the factory may **borrow** a long-lived pool owned by the application root. Expected sequence:

```text
ApplicationRoot creates connection pool or long-lived adapter
    -> CheckoutService opens session from factory
        -> CheckoutService uses session in try-with-resources
        -> CheckoutService commits or encounters an error
        -> session.close() returns borrowed resources
    -> When application stops: runtime closes long-lived resources
```

Do not store a long-lived session inside a singleton service, nor let a service close the entire pool after one checkout.

## 5. Plain Java 11 Example: Factories Only Where Truly Needed

The example below uses a single file `FocusedFactoryDemo.java`, runnable with **Java 11 or later**. It illustrates:

1. Policy and notifier are passed as **pre-prepared instances**.
2. Only checkout receives `BookingSessionFactory` because each operation needs a new session.
3. Query service receives `BookingReader` for reading; it does not know about the factory.
4. Simulated session has `commit()` and `close()`, allowing tests on both success and failure paths.
5. Composition root supplies all dependencies via constructors; no DI container, JDBC, or real network required.

```bash
javac FocusedFactoryDemo.java
java FocusedFactoryDemo
```

```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public final class FocusedFactoryDemo {
    // Data and configuration independent of session creation mechanism.
    static final class BookingSettings {
        final long dailyRate;
        final int maxDays;

        BookingSettings(long dailyRate, int maxDays) {
            if (dailyRate <= 0 || maxDays <= 0) {
                throw new IllegalArgumentException("Invalid settings");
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
            if (days <= 0) {
                throw new IllegalArgumentException("Invalid days");
            }
            long gross = Math.multiplyExact(dailyRate, days);
            return days >= 7 ? gross - gross / 10 : gross;
        }
    }

    interface BookingNotifier {
        void confirmed(Booking booking);
    }

    // Operation scope: caller must close the opened session.
    interface BookingSession extends AutoCloseable {
        void save(Booking booking);
        void commit();
        @Override
        void close();
    }

    @FunctionalInterface
    interface BookingSessionFactory {
        // Each call opens an independent session for the operation.
        BookingSession open();
    }

    @FunctionalInterface
    interface BookingReader {
        Booking find(String bookingId);
    }

    // Simulated adapter: uses RAM to clarify lifecycle, not JDBC.
    static final class InMemoryBookingDatabase {
        private final Map<String, Booking> committed = new HashMap<>();
        private int activeSessions;

        synchronized BookingSession openSession() {
            activeSessions++;
            return new MemorySession(this);
        }

        synchronized void persist(Booking booking) {
            if (committed.containsKey(booking.id)) {
                throw new IllegalStateException("Duplicate booking ID");
            }
            committed.put(booking.id, booking);
        }

        synchronized Booking find(String id) {
            return committed.get(id);
        }

        synchronized int count() {
            return committed.size();
        }

        synchronized int activeSessions() {
            return activeSessions;
        }

        synchronized void releaseSession() {
            if (activeSessions < 1) {
                throw new IllegalStateException("No active session");
            }
            activeSessions--;
        }
    }

    static final class MemorySession implements BookingSession {
        private final InMemoryBookingDatabase database;
        private Booking staged;
        private boolean committed;
        private boolean closed;

        MemorySession(InMemoryBookingDatabase database) {
            this.database = Objects.requireNonNull(database);
        }

        private void ensureOpen() {
            if (closed) {
                throw new IllegalStateException("Session already closed");
            }
        }

        @Override
        public void save(Booking booking) {
            ensureOpen();
            if (committed || staged != null) {
                throw new IllegalStateException("One booking per session");
            }
            staged = Objects.requireNonNull(booking);
        }

        @Override
        public void commit() {
            ensureOpen();
            if (committed || staged == null) {
                throw new IllegalStateException("Nothing to commit");
            }
            database.persist(staged);
            committed = true;
        }

        @Override
        public void close() {
            if (!closed) {
                closed = true;
                // If uncommitted, staged booking is discarded; simulates rollback.
                staged = null;
                database.releaseSession();
            }
        }
    }

    // Only this service is responsible for creating per-operation sessions.
    static final class CheckoutService {
        private final PricingPolicy pricing;
        private final BookingSessionFactory sessions;
        private final BookingNotifier notifier;
        private final BookingSettings settings;

        CheckoutService(
                PricingPolicy pricing,
                BookingSessionFactory sessions,
                BookingNotifier notifier,
                BookingSettings settings) {
            this.pricing = Objects.requireNonNull(pricing);
            this.sessions = Objects.requireNonNull(sessions);
            this.notifier = Objects.requireNonNull(notifier);
            this.settings = Objects.requireNonNull(settings);
        }

        Booking checkout(String id, int days) {
            if (id == null || id.isBlank()) {
                throw new IllegalArgumentException("Booking ID required");
            }
            if (days < 1 || days > settings.maxDays) {
                throw new IllegalArgumentException("Days out of range");
            }

            Booking booking = new Booking(id, days, pricing.quote(days));
            try (BookingSession session =
                    Objects.requireNonNull(sessions.open(), "session")) {
                session.save(booking);
                session.commit();
            }
            // Send notification after session has committed and closed.
            notifier.confirmed(booking);
            return booking;
        }
    }

    // Query only needs reading: receives no factory or write-session access.
    static final class BookingQueryService {
        private final BookingReader reader;

        BookingQueryService(BookingReader reader) {
            this.reader = Objects.requireNonNull(reader);
        }

        Booking find(String bookingId) {
            if (bookingId == null || bookingId.isBlank()) {
                throw new IllegalArgumentException("Booking ID required");
            }
            Booking result = reader.find(bookingId);
            if (result == null) {
                throw new IllegalArgumentException("Unknown booking ID");
            }
            return result;
        }
    }

    public static void main(String[] args) {
        // Composition root: chooses implementations and wires dependencies.
        BookingSettings settings = new BookingSettings(100_000L, 30);
        InMemoryBookingDatabase database = new InMemoryBookingDatabase();
        PricingPolicy pricing = new WeeklyPricing(settings.dailyRate);
        BookingSessionFactory sessionFactory = database::openSession;
        BookingReader reader = database::find;
        BookingNotifier notifier =
                booking -> System.out.println("Confirmed " + booking.id);

        CheckoutService checkout = new CheckoutService(
                pricing, sessionFactory, notifier, settings);
        BookingQueryService query = new BookingQueryService(reader);

        Booking created = checkout.checkout("BK-001", 7);
        if (created.totalPrice != 630_000L
                || query.find("BK-001") != created
                || database.count() != 1
                || database.activeSessions() != 0) {
            throw new AssertionError("Unexpected booking state");
        }
        System.out.println("Total price: " + created.totalPrice + " VND");
        System.out.println("Open sessions: " + database.activeSessions());
        verifyFailureWithoutContainer();
    }

    static void verifyFailureWithoutContainer() {
        // Fake illustrating commit failure; try-with-resources must close session.
        final class FailingSession implements BookingSession {
            boolean closed;
            boolean saved;

            @Override
            public void save(Booking booking) {
                saved = true;
            }

            @Override
            public void commit() {
                throw new IllegalStateException("Commit failed");
            }

            @Override
            public void close() {
                closed = true;
            }
        }

        FailingSession failingSession = new FailingSession();
        List<Booking> notifications = new ArrayList<>();
        CheckoutService failingCheckout = new CheckoutService(
                new WeeklyPricing(100_000L),
                () -> failingSession,
                notifications::add,
                new BookingSettings(100_000L, 10));

        try {
            failingCheckout.checkout("BK-ERROR", 2);
            throw new AssertionError("Commit failure was not reported");
        } catch (IllegalStateException expected) {
            if (!"Commit failed".equals(expected.getMessage())) {
                throw expected;
            }
        }
        if (!failingSession.saved || !failingSession.closed
                || !notifications.isEmpty()) {
            throw new AssertionError("Failed session was not cleaned up");
        }
        System.out.println("Plain Java check: PASS");
    }
}
```

Expected output:

```text
Confirmed BK-001
Total price: 630000 VND
Open sessions: 0
Plain Java check: PASS
```

For a 7-day rental at `100_000` VND/day, a 10% discount leaves **630_000 VND**. After checkout, `activeSessions() == 0` confirms the session was returned. The failure check shows `try-with-resources` still calls `close()` when `commit()` throws an exception and does not send a confirmation notification.

### Why Does the Example Keep the Factory Scope Contained?

| Component | Injected dependencies | Needs to create an instance per call? |
| --- | --- | --- |
| `CheckoutService` | `PricingPolicy`, `BookingSessionFactory`, `BookingNotifier`, `BookingSettings` | **Yes**, but only for `BookingSession` |
| `BookingQueryService` | `BookingReader` | **No**; needs only reading capability |
| `WeeklyPricing` | Daily rate validated in constructor | No; reusable |
| `InMemoryBookingDatabase` | None in the example | Underlying adapter created at the root |
| `ApplicationRoot` (in `main`) | Knows concrete implementations | Decides which factory, reader, and service are supplied |

The consumer can call `sessions.open()` because it **owns the transaction boundary**. No other consumer is forced to see this factory. Another use case that only looks up data can accept the provided `BookingReader` and be tested independently.

**Illustration limits:** the in-memory session stores only one booking per pass and does not fully model ACID, locking, database rollback, or real concurrent transactions. If the notifier fails **after commit**, the booking already exists; a real system needs retry policies, idempotency, or a transactional outbox depending on requirements. Factories and DI do not automatically guarantee atomicity between a database and the network.

## 6. Where Do Factory, Provider, and Supplier Differ?

In documentation and frameworks, these three terms are sometimes used close together. Distinguish them by **actual contract**, not solely by name:

| Concept | Typical API | Intended usage |
| --- | --- | --- |
| **Domain-named factory** | `BookingSessionFactory.open()`, `ReportFactory.create(locale)` | Clarifies what is created, parameters, responsibilities, and ownership |
| **Provider** | `Provider<T>.get()` (API/container dependent) | An object supplying `T` on demand; scope, caching, and errors depend on contract/container |
| **Java's `Supplier<T>`** | `Supplier<T>.get()` | General functional interface returning `T`; **does not promise** a fresh or existing instance |
| **Pre-built instance** | `PricingPolicy` or `BookingRepository` | Consumer only invokes behavior; has no creation decision authority |

`Supplier<T>` is convenient when needs are simple and default contracts suffice. Yet `supplier.get()` does not say whether it always creates new instances, caches, is thread-safe, holds closeable resources, or can return `null`. When those details matter, a **named factory with clear JavaDoc/contract** is usually easier to use correctly.

A DI container's provider may have rules for singleton, request scope, or lazy initialization. **Do not assume calling `get()` will always construct a new object.** Read the container documentation and explicitly state required behavior. In plain Java, you can model this with a small interface or `Supplier<T>` without needing a container.

### 6.1. Factory with Runtime Parameters

A worthwhile factory can accept data the root does not know at startup:

```java
interface ExportJobFactory {
    // A new job, isolating state by tenant and request.
    ExportJob create(String tenantId, String exportFormat);
}

// ExportJob is a business type defined in a real application.
```

This is an **illustrative signature example**, not part of `FocusedFactoryDemo.java`. The application must clarify: which formats the factory allows, how creation fails, whether the returned instance is thread-safe, and whether it must be closed. Those decisions matter far more than mechanically naming something `IExportJobFactory`.

### 6.2. Avoid Turning a Factory Into a Service Locator

An interface like:

```java
interface EverythingFactory {
    Object get(String name);
}
```

forces consumers to know a string-key system and cast manually. You cannot tell from the constructor what the consumer actually depends on. This pattern exhibits characteristics of a **service locator** and undermines the benefits of DI.

If a module genuinely needs to create multiple document types, use a specific contract such as `DocumentFactory.create(DocumentType type, Context context)`, with a clear value domain and input validation. Do not turn it into an arbitrary container-access path from all over the application.

## 7. Scope and Ownership: A Factory Must State Clearly What It Returns

Two factories can share the exact same `get()` signature yet differ completely in lifecycle:

```java
java.util.function.Supplier<PricingPolicy> shared =
        () -> existingPricingPolicy;

java.util.function.Supplier<PerRequestHandler> fresh =
        () -> new PerRequestHandler();
```

The snippet above only illustrates creating suppliers; `existingPricingPolicy` and `PerRequestHandler` are hypothetical application names. The first supplier **always returns the same object**, while the second **creates a new instance**. The name `Supplier` hides that discrepancy.

When designing a factory, document at least:

1. **Frequency:** does each call return a new object or can it reuse one?
2. **Scope:** does the instance belong to a request, transaction, background task, or the whole application?
3. **Ownership:** must the caller `close()`, `commit()`, or return the object to a pool?
4. **Errors:** what exception is thrown on creation failure; is there retry or timeout?
5. **Concurrency:** are the factory and its products safe when called by multiple threads?
6. **Parameters:** which runtime values are valid and where are they validated?

For `BookingSessionFactory.open()`, the expected contract is **each open gets a separate session, owned by the caller, which must be closed**. A factory returning the same singleton session for every checkout would violate that meaning, even though the Java code still compiles.

### 7.1. A Factory Is Not the Unlimited Owner of Its Products

If a factory uses a root-managed connection pool, it produces a short-lived **lease/session**. The caller closes the session to return the connection; the caller **does not close the pool**. When the application runtime stops, the root closes the pool once no active sessions remain. Distinguishing **owned** from **borrowed** resources prevents double close, premature closing, and connection leaks.

### 7.2. A Factory Does Not Replace Lifecycle Design

A singleton class receiving `Supplier<RequestContext>` is not automatically safe if `get()` returns an expired context or the context is used outside the request. Lazy creation also does not fix cyclic responsibility dependencies if services keep calling each other. A DI container can assist with scoped providers, yet cannot decide the semantics of contexts, resources, and transactions on your behalf.

## 8. Testing at the Right Boundaries Instead of Mocking Factories Everywhere

Choose tests based on **where creation decisions live**:

| Component | What to test | How to test in plain Java |
| --- | --- | --- |
| `WeeklyPricing` | Formula and input constraints | Call the real policy directly with varying rental days |
| `BookingQueryService` | Finds bookings, rejects invalid/nonexistent IDs | Pass a `BookingReader` lambda or fake |
| `CheckoutService` | Opens session when needed, saves, commits, closes, handles errors | Pass a fake `BookingSessionFactory` with a call-recording session |
| Real session adapter | Each open yields properly scoped session; close releases resources | Integration test with the corresponding database/pool |
| Composition root | Wires right factory/reader/policy and sharing scope | Assemble app with test config and run use cases |

There is no need to mock every injected class. A pure policy can use the real instance; fakes belong at I/O boundaries or observation points. Nor should you assert too tightly on `new` details or factory call counts unless they are part of the core contract. For example, requiring **each checkout to have its own session** is part of the contract, so checking session open and close counts makes sense.

In `verifyFailureWithoutContainer`, the fake session throws in `commit()`. Because checkout invokes the notifier only after commit, the test confirms **no success notification is emitted** and the session is still closed. That is meaningful behavioral testing. When adding a real JDBC adapter, you must test actual transactions and cleanup because fakes cannot prove driver correctness.

## 9. How to Contain a Factory That Has Spread Through a Codebase

Suppose initially controllers, facades, and use cases all receive one large factory. A controlled refactoring process:

1. **Map the factory-forwarding chain**: at each class, record which factory methods are actually called and how long products live.
2. **Classify needs**: created once at startup, per request, per transaction, or selected from runtime data.
3. **Switch behavior-only consumers to receive instances/ports**: e.g. `PricingPolicy` instead of `Supplier<PricingPolicy>` when fresh creation is unnecessary.
4. **Keep small factories only in consumers that truly open scopes**: e.g. `BookingSessionFactory` at the transaction-orchestrating use case.
5. **Move implementation selection back to the composition root**: module assemblers can instantiate internal adapters and export only needed contracts.
6. **Clarify closing rights**: short-lived sessions/leases close at the caller; long-lived pools/clients belong to the runtime.
7. **Test behavior**: core use cases still pass, sessions open/close properly, and needless factory forwarding is gone.

You do not necessarily have to remove a factory from a public library if it is a stable API that external clients depend on. You can migrate internal consumers gradually to narrow contracts while preserving a compatibility layer during an appropriate migration period.

## 10. Common Mistakes

| Design mistake | Consequence | Improvement |
| --- | --- | --- |
| Injecting `FooFactory` into every class that uses `Foo` | Leaked creation decisions, hard-to-read constructors | Inject `Foo` directly wherever creation is not needed |
| Using `Supplier<T>` while implicitly expecting a new instance every time | State shared across wrong scope | Document explicit contract or use a factory named `open/create` |
| Calling `factory.get()` on every line in a method when a consistent snapshot is needed | May get different instances/config versions | Obtain once at the needed scope and use consistently |
| Consumer receives the container or a factory returning `Object` by string name | Turns DI into a service locator | Supply only ports or typed, purposeful factories |
| Creating a session per request without closing | Connection leaks, lingering transactions | `try-with-resources` and explicit ownership rules |
| Injecting a short-lived session into a singleton service | Session reused across wrong requests, concurrency bugs | Inject a factory that creates per-operation sessions |
| Service uses a factory to initialize fixed infrastructure on every call | High cost, hard resource control | Root creates shared adapters; service receives ports |
| Factory reads scattered environment variables itself | Hard-to-control configuration | Root reads/validates config and passes it to the factory |
| Using laziness/providers to hide a dependency cycle | Cyclic responsibility still exists | Review boundaries and orchestration flow |
| Assuming factories and returned instances are always thread-safe | Race conditions on mutable state | Clarify scope, synchronization, and thread safety |

## 11. Self-Check Exercises

**Exercise 1 — Direct or factory?** `InvoiceService` needs a stateless `TaxPolicy`, and only one tax policy is chosen at startup. Will you inject `TaxPolicy` or `Supplier<TaxPolicy>`?

*Hint:* Inject `TaxPolicy` directly if there is no need to create fresh instances or re-select per request. The composition root chooses the implementation.

**Exercise 2 — Justified factory.** `ReportService` needs to create a new `ExportJob` for each distinct `tenantId` and export format. Should you inject a factory?

*Hint:* Likely yes. An `ExportJobFactory.create(tenantId, format)` contract makes runtime data explicit, and each job has isolated state. Clarify who owns the job and how to cancel it if needed.

**Exercise 3 — Forwarded factory.** `Controller` receives `BookingSessionFactory` and passes the raw factory to `Facade`, which only forwards it to `CheckoutService`. Where should it stay?

*Hint:* If the first two layers never create sessions, the composition root can inject an already wired `CheckoutService` into the facade/controller; only checkout holds the factory.

**Exercise 4 — Is every `get()` fresh?** A `Supplier<Connection>` returns the same connection for every request. Can we automatically treat this as an independent per-transaction connection source?

*Hint:* No. `Supplier.get()` does not guarantee fresh creation. If each operation needs an independent session/connection, you need an explicit contract and lifecycle management, usually via a pool.

**Exercise 5 — Failed commit.** A session was opened and `commit()` threw an exception. Who closes the session? Should a success notification be sent?

*Hint:* The consumer receiving session ownership should use `try-with-resources` to close it; do not emit a confirmation notification as if commit succeeded. Real workflows must handle ambiguous transaction states when I/O errors occur.

**Exercise 6 — Lookup without a factory.** `BookingQueryService` only reads one booking by ID, while the system has `BookingSessionFactory`. Why can injecting `BookingReader` be clearer?

*Hint:* Queries need only a read operation; they do not need to know about opening write sessions or commit/close. A narrow contract limits privileges and simplifies wiring comprehension.

**Exercise 7 — Changing policy per request.** Pricing policy changes based on customer tier at request time. When should you use a factory/policy selector?

*Hint:* When the consumer must pick a policy from runtime data and that selection belongs to the business flow. Use a `PricingPolicySelector` with a clear selection method, not a registry returning arbitrary services.

## 12. Checklist Before Adding a Factory/Provider to a Class

- Does the consumer **genuinely need to decide creation timing or parameters**?
- If it only needs behavior, can we inject **a ready instance or port** instead?
- Does the factory have a **narrow, domain-specific contract** instead of a generic lookup API?
- Does `get/open/create` return **a new instance, a cached instance, or a scoped instance**? Is that stated explicitly?
- Is the caller responsible for **committing, closing, or releasing** the product? Which root/runtime owns underlying resources?
- Are runtime parameters validated without coupling the factory to the whole request/container?
- Is the factory passed through multiple layers that never call it? Can wiring move back to the root?
- Do the factory or its products hold mutable state with a risk of cross-thread sharing?
- Can it be tested in plain Java with a fake factory right at the creation boundary, while keeping real plain classes for business rules?
- When switching to a DI container, will the consumer preserve a narrow contract and clear lifecycle?

**Limiting the spread of factories** means keeping object-creation authority strictly where **timing, parameters, and scope** must be decided. Everything else receives pre-wired collaborators via constructors. The composition root retains implementation selection and long-lived resources; factories provide only products needing deferred creation with explicit ownership. This organization keeps the DI graph readable, easy to test in plain Java, and straightforward to manage when moving to a DI container.
