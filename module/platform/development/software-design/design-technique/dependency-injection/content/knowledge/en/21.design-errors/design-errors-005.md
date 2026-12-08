# Circular dependencies hidden by lazy or setter injection without resolving the design

In the **Design Errors** chapter of the **Dependency Injection (DI)** module, there is a situation that easily misleads developers: two components need references to each other; the application cannot build the object graph with constructor injection, so the author switches one edge to a **lazy provider** or **setter injection**. The program may start up again, yet the circular dependency may not actually be gone.

**Dependency Injection** and **Inversion of Control (IoC)** separate *using dependencies* from *creating, selecting, and wiring dependencies*. A major benefit of **constructor injection** is exposing required dependencies right in the constructor signature. When a graph cannot be built due to a circular dependency, it can be a **signal about responsibility boundaries**, not merely an obstacle to bypass so the container starts.

This lesson analyzes why **lazy/provider and setter injection sometimes only postpone resolving a circular dependency**, how to distinguish initialization errors from runtime call loops, and how to refactor into a clean directed graph. Examples use **plain Java** to observe behavior before considering DI container features.

After this lesson, you will be able to:

- Draw and distinguish **component-level dependency cycles**, **object-graph cycles**, and **runtime method-call loops**.
- Explain why two constructors mutually requiring each other cannot be satisfied via ordinary instantiation.
- Recognize that lazy providers, scoped proxies, or setters can eliminate startup errors without removing the underlying design coupling.
- Analyze risks of *partially initialized objects*, resolution-time errors, recursion, testability, scope mismatches, and shutdown issues.
- Apply cycle-breaking techniques: passing data via parameters, extracting a shared collaborator, lifting orchestration order to an orchestrator, or using ports/events when genuinely appropriate.
- Write plain Java tests to protect behavior during redesign rather than checking only that "the container creates beans."

## 1. Identify the circular dependency before changing injection style

Suppose a booking application has:

- `BookingService`: creates and manages bookings.
- `ConfirmationService`: sends booking confirmations.

Initial design:

```java
final class BookingService {
    private final ConfirmationService confirmation;

    BookingService(ConfirmationService confirmation) {
        this.confirmation = confirmation;
    }
}

final class ConfirmationService {
    private final BookingService bookings;

    ConfirmationService(BookingService bookings) {
        this.bookings = bookings;
    }
}
```

The constructor relationship is:

```mermaid
flowchart LR
    A["BookingService"] -->|"needed in constructor"| B["ConfirmationService"]
    B -->|"needed in constructor"| A
```

These two objects cannot be constructed with two ordinary `new` calls where each constructor receives a **complete instance** of the other:

```java
// ConfirmationService is needed to create BookingService.
// Yet BookingService is needed to create ConfirmationService.
// This is not a solution:
// new BookingService(new ConfirmationService(???));
```

A DI container must handle the exact same constraint. A container may **detect the cycle and throw an error**, or some containers/frameworks offer early references, proxies, lazy resolution, or setters to construct objects in multiple phases. Yet **succeeding at construction does not prove the division of responsibilities is sound**.

### Three kinds of "cycles" that must not be conflated

| Cycle type | Example | Key concern |
| --- | --- | --- |
| **Source/component dependency cycle** | A calls B's API, and B knows and needs A's API | Two components couple responsibilities; hard to change and test independently |
| **Object construction cycle** | Constructor A needs a complete B, and constructor B needs a complete A | Cannot be built directly with pure constructor injection |
| **Runtime call loop** | `A.run() -> B.run() -> A.run() -> ...` | Can cause infinite recursion, `StackOverflowError`, or buggy reentrant behavior |

A cycle **between components** does not necessarily cause infinite recursion. For example, B calls a pure lookup method on A and stops. Still, even without stack overflow, an A–B–A structure can hide overlapping responsibilities and complicate scope/lifecycle management.

Conversely, two classes with no constructor cycle can still call each other recursively via callbacks, listeners, or messages. Thus, **eliminating a startup cycle error** and **resolving a responsibility cycle** are two different goals.

## 2. What did lazy/provider injection actually change?

A common "patch" is turning a required dependency into a **supplier**:

```java
import java.util.function.Supplier;

final class ConfirmationService {
    private final Supplier<BookingService> bookings;

    ConfirmationService(Supplier<BookingService> bookings) {
        this.bookings = bookings;
    }

    void send(String bookingId) {
        BookingService service = bookings.get();
        // Use service to look up booking details.
    }
}
```

When constructing `ConfirmationService`, we only need to pass a `Supplier<BookingService>`, without having `BookingService` yet. Consequently, the **direct object-construction cycle** error can be deferred or avoided at initialization.

However, when `send` is invoked, `ConfirmationService` **still requires `BookingService`**. The dependency edge in the design has not been removed; it has merely been **routed through an indirection layer**.

```mermaid
flowchart LR
    A["BookingService"] --> B["ConfirmationService"]
    B --> C["Supplier / Provider"]
    C -.->|"resolved when calling send()"| A
```

Key observations:

1. **Lazy only shifts resolution timing.** Missing registration or scope errors can move from startup to the first live request or job.
2. **A provider does not guarantee creating a new instance.** `get()` may return a singleton, proxy, request-scoped instance, or a fresh object each time—depending on contract and configuration.
3. **Nothing forces a provider to return a valid instance.** Resolving too early or outside the required scope can fail at runtime.
4. **Cross-dependency remains.** If B must reach back into A to fulfill B's responsibility, ask whether B holds too much responsibility or lacks input data.
5. **Lazy does not prevent method-call recursion.** If A calls B and B calls back into the same operation on A, successfully resolving the instance simply lets the dangerous call path run.

Lazy injection has **valid uses**—such as deferring an expensive resource, resolving optional dependencies on demand, or obtaining a properly scoped dependency at time of use. However, **using lazy solely to hide a cycle without reviewing the design** is the anti-pattern of this lesson.

## 3. Setter injection can create an incomplete state

Another approach creates objects first and then **wires references via setters**:

```java
final class BookingService {
    private ConfirmationService confirmation;

    void setConfirmation(ConfirmationService confirmation) {
        this.confirmation = confirmation;
    }

    void book(String id) {
        confirmation.send(id); // If setter was not called yet: NullPointerException.
    }
}

final class ConfirmationService {
    private BookingService bookings;

    void setBookings(BookingService bookings) {
        this.bookings = bookings;
    }

    void send(String id) {
        // May call back into bookings.
    }
}

// Two phases:
BookingService bookings = new BookingService();
ConfirmationService confirmations = new ConfirmationService();
bookings.setConfirmation(confirmations);
confirmations.setBookings(bookings);
```

This is structural code illustrating a design error, not a recommended pattern. It can create two mutually linked instances, yet simultaneously introduces a **dangerous window** between constructor completion and all setters being invoked.

If a constructor, initialization callback, event listener, or another thread uses the object during this window, a required dependency can still be `null`. Even with `Objects.requireNonNull` inside the setter, **the state before the setter runs remains incomplete**.

| Injection style | What it can improve | What it does not fix automatically |
| --- | --- | --- |
| **Constructor injection** | Required dependencies are explicit, fields can be `final`, easy to pass fakes in tests | Constructor cycles are exposed rather than vanishing |
| **Setter injection** | Configurable after creation; fits genuinely optional dependencies | Object may be used before configuration finishes; responsibility cycle remains |
| **Lazy/provider** | Defers acquiring dependencies until use; avoids eager creation | Can fail at runtime, hides back-edges, and risks scope mismatches |
| **Container proxy** | Can defer/forward calls by scope | Does not change the fact that two services know or call each other |

Some containers support resolving certain cycles via setters or proxies, while some configurations forbid them. Do not assume **every container** or **every framework version** accepts a given cycle shape. Even when supported, multi-phase initialization, concurrent calls, lifecycle callbacks, and testing still demand careful review.

## 4. Why "it runs" does not prove the design is sound

Masking a cycle with setters or lazy providers often produces one or more consequences:

**Dependencies become hard to see:** B's constructor signature no longer states directly that B needs A to do its job. Readers see `Supplier<BookingService>` or setters called elsewhere, obscuring the true design relationship.

**Failures shift in time:** previously the app reported a circular dependency at startup. After adding lazy, errors from missing scope, missing configuration, or self-resolution can surface in a rare request under production load.

**Harder to test in isolation:** testing B may force creating A; creating A forces creating B. Tests with fakes may end up needing `AtomicReference` tricks, mutable holders, or multi-phase setters mirroring production instead of instantiating each component with clear dependencies.

**Risk of runtime call loops:** a listener, callback, or "quick lookup" can call back into the originating method, causing unbounded recursion. Across a network or queue, the loop can trigger an event storm instead of a stack overflow.

**Unclear scope/lifecycle:** a singleton may hold a provider pointing to a request-scoped dependency. Resolving the provider outside a request context can fail; accidentally caching a short-lived instance can leak data to another request. Determining resource closing order is also difficult when components mutually own one another.

**Harder to evolve the system:** two teams modifying two services must understand and coordinate bidirectional callbacks. Refactoring one side easily breaks the other's logic even while interfaces still compile.

Therefore, the refactoring criterion should not merely be **"the container starts green"** but **"dependencies flow in a clear direction, scopes are explicit, and tests are more independent."**

## 5. Java 17 example: a lazy cycle that works yet remains fragile

The following example simulates this scenario:

- `LegacyBookingService` manages bookings and calls `LegacyConfirmationService`.
- `LegacyConfirmationService` wants the booking's email, so it **calls back** into `LegacyBookingService` via a `Supplier`.
- The composition root must use an `AtomicReference` as a "placeholder slot" and wire the two services in a special order.

Note: this example **does not** throw `StackOverflowError` when run properly, because the `find` lookup does not call notification back. That is precisely what misleads people: **a design dependency cycle can exist without infinite recursion**.

### 5.1. A better version: pass the required data instead of calling back

After refactoring, `BookingService` creates `Booking` and passes **that value object** to `ConfirmationSender`. The sender no longer needs to know all of `BookingService`. The dependencies become:

```mermaid
flowchart TD
    Root["Composition root"]
    Service["BookingService"]
    Store["BookingStore port"]
    Sender["ConfirmationSender port"]
    Data["Booking value"]
    Root -->|"news and injects"| Service
    Service --> Store
    Service --> Sender
    Service -->|"passes per call"| Data
    Data -.->|"parameter"| Sender
```

This is a **graph with no backward edge**: each dependency serves one responsibility, while per-booking data travels via parameters rather than being stored in a singleton or resolved from another service.

### 5.2. Demonstration program and plain Java tests

Save the following as `CircularDependencyDesignDemo.java` (Java 17 or later):

```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicReference;
import java.util.function.Supplier;

public class CircularDependencyDesignDemo {
    record Booking(String id, String email) {
        Booking {
            if (id == null || id.isBlank()
                    || email == null || email.isBlank()) {
                throw new IllegalArgumentException(
                        "id and email must not be blank");
            }
        }
    }

    static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    // -------- BEFORE: dependency cycle masked via Supplier --------

    static final class LegacyBookingService {
        private final LegacyConfirmationService confirmations;
        private final Map<String, Booking> bookings = new HashMap<>();
        private final List<String> events;

        LegacyBookingService(
                LegacyConfirmationService confirmations,
                List<String> events) {
            this.confirmations =
                    Objects.requireNonNull(confirmations, "confirmations");
            this.events = Objects.requireNonNull(events, "events");
        }

        Booking book(String id, String email) {
            Booking booking = new Booking(id, email);
            bookings.put(id, booking);
            events.add("save:" + id);
            confirmations.send(id);
            return booking;
        }

        Booking find(String id) {
            return bookings.get(id);
        }
    }

    static final class LegacyConfirmationService {
        private final Supplier<LegacyBookingService> bookingProvider;
        private final List<String> events;

        LegacyConfirmationService(
                Supplier<LegacyBookingService> bookingProvider,
                List<String> events) {
            this.bookingProvider = Objects.requireNonNull(
                    bookingProvider, "bookingProvider");
            this.events = Objects.requireNonNull(events, "events");
        }

        void send(String id) {
            // Only at runtime is BookingService retrieved again.
            LegacyBookingService bookingService =
                    Objects.requireNonNull(
                            bookingProvider.get(),
                            "BookingService not wired");
            Booking booking = bookingService.find(id);
            if (booking == null) {
                throw new IllegalArgumentException(
                        "Unknown booking: " + id);
            }
            events.add("notify:" + id + ":" + booking.email());
        }
    }

    // -------- AFTER: unidirectional ports + data via parameters --------

    @FunctionalInterface
    interface BookingStore {
        void save(Booking booking);
    }

    @FunctionalInterface
    interface ConfirmationSender {
        void send(Booking booking);
    }

    static final class BookingService {
        private final BookingStore store;
        private final ConfirmationSender confirmations;

        BookingService(
                BookingStore store,
                ConfirmationSender confirmations) {
            this.store = Objects.requireNonNull(store, "store");
            this.confirmations = Objects.requireNonNull(
                    confirmations, "confirmations");
        }

        Booking book(String id, String email) {
            Booking booking = new Booking(id, email);
            store.save(booking);
            confirmations.send(booking);
            return booking;
        }
    }

    static void testLazyCycleAndInitializationHazard() {
        List<String> legacyEvents = new ArrayList<>();
        AtomicReference<LegacyBookingService> slot =
                new AtomicReference<>();

        LegacyConfirmationService confirmations =
                new LegacyConfirmationService(() -> {
                    LegacyBookingService service = slot.get();
                    if (service == null) {
                        throw new IllegalStateException(
                                "BookingService not wired");
                    }
                    return service;
                }, legacyEvents);

        // Provider was supplied, yet the graph is NOT ready.
        boolean earlyFailure = false;
        try {
            confirmations.send("B-01");
        } catch (IllegalStateException expected) {
            earlyFailure = "BookingService not wired".equals(
                    expected.getMessage());
        }
        check(earlyFailure && legacyEvents.isEmpty(),
                "Early resolution should reveal incomplete wiring");

        LegacyBookingService bookings =
                new LegacyBookingService(confirmations, legacyEvents);
        slot.set(bookings); // Manually complete wiring the cyclic graph.

        Booking result = bookings.book(
                "B-01", "alice@example.invalid");
        check(result.equals(
                new Booking("B-01", "alice@example.invalid")),
                "Unexpected legacy result");
        check(legacyEvents.equals(List.of(
                "save:B-01", "notify:B-01:alice@example.invalid")),
                "Wrong legacy events");
    }

    static void testRefactorPreservesBehavior() {
        List<String> events = new ArrayList<>();
        List<Booking> stored = new ArrayList<>();

        // Test/composition root creates two fake ports and injects them directly.
        BookingStore store = booking -> {
            stored.add(booking);
            events.add("save:" + booking.id());
        };
        ConfirmationSender sender = booking -> events.add(
                "notify:" + booking.id() + ":" + booking.email());
        BookingService service = new BookingService(store, sender);

        Booking result = service.book(
                "B-01", "alice@example.invalid");

        check(stored.equals(List.of(result)),
                "Expected one stored booking");
        check(events.equals(List.of(
                "save:B-01", "notify:B-01:alice@example.invalid")),
                "The refactor changed observable event order");
    }

    static void testFailedStoreDoesNotSend() {
        List<String> events = new ArrayList<>();
        BookingService service = new BookingService(
                booking -> {
                    events.add("save");
                    throw new IllegalStateException("Storage failed");
                },
                booking -> events.add("notify"));

        boolean failed = false;
        try {
            service.book("B-02", "bob@example.invalid");
        } catch (IllegalStateException expected) {
            failed = "Storage failed".equals(expected.getMessage());
        }
        check(failed, "Storage exception should propagate");
        check(events.equals(List.of("save")),
                "Notification must not run after storage failure");
    }

    static void testInvalidInputDoesNotCallDependencies() {
        List<String> events = new ArrayList<>();
        BookingService service = new BookingService(
                booking -> events.add("save"),
                booking -> events.add("notify"));

        boolean rejected = false;
        try {
            service.book(" ", "carol@example.invalid");
        } catch (IllegalArgumentException expected) {
            rejected = true;
        }
        check(rejected && events.isEmpty(),
                "Input validation must run before dependencies");
    }

    public static void main(String[] args) {
        testLazyCycleAndInitializationHazard();
        testRefactorPreservesBehavior();
        testFailedStoreDoesNotSend();
        testInvalidInputDoesNotCallDependencies();
        System.out.println("PASS: 4 circular-dependency design checks");
    }
}
```

Compile and run:

```bash
javac CircularDependencyDesignDemo.java
java CircularDependencyDesignDemo
```

Expected output:

```text
PASS: 4 circular-dependency design checks
```

**Points to observe:**

1. `LegacyConfirmationService` only accepts `Supplier<LegacyBookingService>`, so it can be constructed before `LegacyBookingService` exists. Yet calling `send` too early still fails. Lazy **postponed** the dependency requirement rather than removing it.
2. `AtomicReference` in the initialization code is purely an **educational placeholder trick**. It adds no architectural value to the use case and imposes a mandatory graph-assembly order.
3. The old version calls `LegacyBookingService -> LegacyConfirmationService -> LegacyBookingService.find`. The cycle stops because `find` does not call back into `send`. If a future change makes `find` trigger notification, the situation can turn into a runtime call loop.
4. The new version constructs `Booking` once and passes it to `ConfirmationSender`, giving the sender no reason to call back into the service. Tests guard **outputs, save-before-send ordering, error handling, and validation**.
5. The new version uses application-defined ports and constructor injection. Tests can create `BookingService` with two lambdas; no cyclic provider, multi-phase setters, or DI container is required.

**Example limitations:** both versions simulate writing/sending with lists and do not communicate with a real database or email system. A successful save followed by a failed send still carries risk that must be handled with transaction/outbox or proper workflows; **removing a circular dependency does not automatically create atomicity**. `ArrayList`, `HashMap`, and the fakes are only used sequentially in this demo.

## 6. Cycle-breaking technique 1: pass data instead of passing the whole service

This is usually the simplest approach when B only calls A to **retrieve data A already holds**:

**Before:**

```java
final class ConfirmationService {
    private final Supplier<BookingService> bookings;

    void send(String id) {
        Booking booking = bookings.get().find(id);
        // Use booking.email() to send.
    }
}
```

**After:**

```java
interface ConfirmationSender {
    void send(Booking booking);
}

// Inside BookingService:
Booking booking = new Booking(id, email);
store.save(booking);
sender.send(booking);
```

These two snippets are **illustrative structural code**, with `Booking` defined in the complete program in Section 5. The key point is that `ConfirmationSender` does not need to re-read state from `BookingService` when the caller itself already holds that data.

Advantages: **reduces dependency edges**, simplifies tests, avoids extra lookups, and keeps the sender from needing the service's API. However, **do not pass shared mutable objects** if the sender could retain or mutate them outside safe boundaries. In the example, `Booking` is a record containing only `String`s, making it safe to share as a value snapshot.

## 7. Cycle-breaking technique 2: lift orchestration order to an orchestrator

If A needs B for step two while B needs A to request step one, both may be trying to play the orchestration role.

Suppose:

```text
BookingService -> PaymentService
PaymentService -> BookingService
```

Instead of having two services call each other, introduce an application-layer orchestrator:

```mermaid
flowchart TB
    Coordinator["BookingWorkflow"]
    Reservation["ReservationService"]
    Payment["PaymentService"]
    Store["BookingRepository port"]
    Gateway["PaymentGateway port"]
    Coordinator --> Reservation
    Coordinator --> Payment
    Reservation --> Store
    Payment --> Gateway
```

`BookingWorkflow` controls the sequence:

```java
// Pseudocode: contracts are assumed to exist.
final class BookingWorkflow {
    private final ReservationService reservations;
    private final PaymentService payments;

    BookingWorkflow(
            ReservationService reservations, PaymentService payments) {
        this.reservations = reservations;
        this.payments = payments;
    }

    Receipt handle(BookingCommand command) {
        Reservation reservation = reservations.reserve(command);
        PaymentResult payment = payments.charge(
                reservation.id(), command.paymentDetails());
        return reservations.confirm(reservation, payment);
    }
}
```

This example is explanatory structure and does not define domain types `ReservationService`, `PaymentService`, or `Receipt`. In practice, booking and payment workflows must also handle cancellation, refunds, idempotency, partial failures, and transactions. **Adding an orchestrator does not automatically guarantee safe distributed transactions**, but it clarifies where workflow ownership lives.

A good sign: the two sub-services no longer know or resolve each other. The composition root creates the repository/gateway, creates both sub-services, and injects them into the coordinator.

## 8. Cycle-breaking technique 3: extract a shared dependency

Sometimes A needs B and B needs A because both use an **unextracted data source or shared policy**.

For example:

```text
BookingService -> NotificationService
NotificationService -> BookingService (to fetch Booking)
```

You can replace the `NotificationService -> BookingService` edge by injecting an independent `BookingReader` implemented by the repository:

```mermaid
flowchart TB
    Booking["BookingService"] --> Notify["NotificationService"]
    Booking --> Store["BookingStore"]
    Notify --> Reader["BookingReader"]
    Reader --> Repo["BookingRepository adapter"]
    Store --> Repo
```

`BookingReader` is a **read-only port** supplying only the data notification actually needs, rather than a facade exposing `BookingService`'s full API. Note that one repository adapter may implement both read and write ports while still being managed by **a single owner** if shared.

Still, consider consistency: right after a write, an eventually consistent read store might not yet see the booking. If the caller already holds the needed data, **passing the value via parameter** (technique 1) can be simpler with fewer dependencies.

Another variant is extracting a **shared policy** into an immutable service/object `C` used by both A and B:

```text
Before: A <-> B
After:  A -> C <- B
```

Verify that C represents a genuinely meaningful responsibility rather than a "god service" merely hiding the cycle.

## 9. Cycle-breaking technique 4: events and asynchronous processing — not a silver bullet

A component can **publish an event** instead of calling another component directly:

```text
BookingService --(BookingConfirmed event)--> EventPublisher
                                              |
                                              v
                                   NotificationHandler
```

This model is useful when:

- Booking does not need to know how many consumers handle the event.
- Sending notifications does not need to block completing the booking action, per the business contract.
- Durable event storage, retries, and idempotency mechanisms are properly in place.

However, events **do not automatically eliminate system-level cycles**: handler A can emit event B, and handler B emits event A, forming an **event loop**. New questions arise: are events delivered at-least-once or exactly-once per contract, what is the ordering, can retries create duplicates, and who owns handling dead-letter failures?

If publishing the event must occur **in the same transaction** as saving the booking, a pattern like transactional outbox may be needed. That is a **separate architectural decision**, not something where replacing a direct call with an event automatically makes data consistent.

**Do not choose events merely to stop the container from reporting a circular dependency.** Choose them when asynchrony, loose coupling, and consistency semantics genuinely fit the requirements.

## 10. When are lazy/setter options still reasonable?

Not every use of `Supplier<T>` or setters is a mistake.

| Case | Can be reasonable if... | Warning sign to review |
| --- | --- | --- |
| **Lazy initialization** | Resource is expensive and rarely used; no backward dependency; clear error policy | Lazy was added only after the container reported A–B–A |
| **Factory/provider** | New instance needed per job/request; explicit creation and closing contracts | A singleton holds a provider just to call back into itself |
| **Optional setter** | Dependency is genuinely optional and the object behaves validly before setting | Dependency is always required for every method to work |
| **Callback/listener** | Event relationship is clear with non-reentrancy/retry rules and ownership | Callback calls back into event-publishing operations, causing loops |
| **Framework proxy** | Lazy/scoped dispatch is needed per framework docs and lifecycle is tested | Proxy is used to silence a design warning without analysis |
| **Specialized two-phase init** | A technical protocol strictly requires it with a controlled "not ready" state | Object is published to other threads before wiring completes |

If a cycle must temporarily remain during transition, **document why**, the resolution point, scope, initialization order, and **the plan to remove the cycle**. Add tests to detect early calls, runtime call loops, and improper resource closing. Never describe a workaround as a finished solution.

## 11. Connection to scope, lifecycle, and ownership

Circular dependencies are especially hazardous when an edge crosses a short-lived scope:

```text
Singleton A -> Provider<RequestScoped B>
RequestScoped B -> Singleton A
```

If A calls `provider.get()` **outside a request context**, the container may have no valid B instance to supply. If A accidentally **caches B** in a field, one request's instance may be reused across requests or after its lifetime expires.

Similarly, two `AutoCloseable` objects holding references to each other and closing one another can cause double-close bugs, shutdown errors, or closing resources still in use. Using setters to form a cycle obscures **who is the ultimate owner**.

When analyzing a cycle involving resources, ask:

1. In which **scope** are A and B created? Are they shared across threads?
2. How is each dependency resolved: constructor, lazy provider, proxy, or setter?
3. Who has authority to call `close()`? Do two owners close the same resource?
4. Who stops accepting new requests/jobs before resources are closed?
5. If initialization fails after only part of the graph is constructed, who cleans up?
6. Can a callback during `close()` call back into an already-closed component?

A good **composition root** instantiates dependencies in clear order, supplies them via constructors, and closes resources it owns according to lifecycle. An acyclic graph generally makes these decisions far easier to reason about. A DI container can assist with lifecycle, but it cannot infer business ownership on its own.

## 12. Testing to prove the design is truly resolved

**Checking only "the container starts OK" is insufficient.** You should have:

| Test level | What it proves | Technique |
| --- | --- | --- |
| **Unit test of A** | A does not need a real B and runs with fake ports | `new A(fakeDependency)` |
| **Unit test of B** | B does not need to create or resolve A to fulfill its responsibility | `new B(fakeDataOrPort)` |
| **Behavior parity** | Refactor did not change outputs, validation, or meaningful side-effect ordering | Recording fakes, independent expected values |
| **Validation** | No execution path calls dependencies on invalid input | Fake throws `AssertionError` if invoked |
| **Failure path** | If persistence fails, no notification is sent per contract | Failing store and spy sender |
| **Composition test** | Bindings/constructors still build the intended object graph | Manual bootstrap or DI container |
| **Lifecycle test** | Resources are closed by exactly one owner after in-flight work completes | Fake `AutoCloseable`, integration tests |
| **Concurrency/reentrancy test** | No state leakage and no call loops under concurrency/callbacks | Controlled scenarios, timeouts, and event observation |

In `CircularDependencyDesignDemo.java`, `testLazyCycleAndInitializationHazard` **demonstrates the unready state in the workaround**; the other three tests verify the post-refactor code, including save-before-send ordering and not sending when persistence fails.

When testing real codebases, also **inspect the static dependency graph or wiring configuration** to detect cycles. A DFS over the directed graph can find back-edges to nodes currently on the stack; some containers/build tools also provide built-in validation. Even so, graph inspection does not replace behavioral tests when a program involves callbacks, events, or runtime proxies.

## 13. Process for refactoring a circular dependency

Use the following process to avoid changing too many things at once:

1. **Draw the current graph:** note A, B, constructors, setters, providers, callbacks, and reverse calls. Do not omit an edge just because it hides behind `Supplier.get()`.
2. **Record the reason for each edge:** does A need data, a policy, a side effect, or orchestration? Ask the same for B.
3. **Protect active behavior:** test success paths, failures, interaction ordering, and side effects. Distinguish behavior to preserve from bugs to fix separately.
4. **Pick the smallest cycle breaker:** typically passing data, extracting a read port, extracting a shared policy, or lifting workflow to a coordinator.
5. **Convert to constructor injection:** make required dependencies explicit. Move implementation selection to the composition root.
6. **Remove lazy/setters used solely to patch the cycle:** verify no back-edges remain via container lookups, callbacks, or providers.
7. **Review scope and lifecycle:** do not accidentally share mutable state, capture request resources in singletons, or double-close.
8. **Re-run tests and observe:** if behavior changes, determine whether it is a regression or an approved change.

```mermaid
flowchart TD
    Start["Detect A -> B -> A"]
    Map["Draw all edges, including lazy/setter/callback"]
    Contract["Record behavior to protect"]
    Reason{"Why does B need A?"}
    Data["Only needs data:<br/>pass snapshot/parameter"]
    Common["Needs shared operation:<br/>extract port/collaborator C"]
    Flow["Needs to call for orchestration:<br/>introduce orchestrator"]
    Verify["Constructor injection + acyclic graph"]
    Test["Unit / integration / lifecycle tests"]
    Start --> Map --> Contract --> Reason
    Reason -->|Read data| Data
    Reason -->|Use shared policy/function| Common
    Reason -->|Coordinate workflow| Flow
    Data --> Verify
    Common --> Verify
    Flow --> Verify
    Verify --> Test
```

You do not need the most complex pattern from the start. If a notification only lacks a `Booking` parameter, passing `Booking` directly can **remove the backward edge** with far fewer changes than an event bus or framework proxy.

## 14. Common misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "Adding `@Lazy` and getting the app running fixed the cycle." | It may only defer resolution; the back-edge between responsibilities can remain intact. |
| "Setter injection is flexible, so it fits every circular dependency." | Setters can leave objects missing required dependencies; use only when optionality or two-phase init genuinely fits. |
| "Dependency cycles always cause `StackOverflowError`." | A graph cycle does not mean infinite call recursion; design and lifecycle risks still remain. |
| "No constructor cycle means no cycles remain." | Providers, callbacks, proxies, events, and service locators can create indirect edges. |
| "Providers always return a new object." | Depends on scope and contract; may return the same singleton or a scoped proxy. |
| "Putting A and B behind interfaces removes the cycle." | Switching concrete types to interfaces does not remove `A→B→A` if both still depend on each other. |
| "An event bus always breaks coupling." | It can reduce direct coupling while introducing event cycles, retry problems, and new consistency issues. |
| "The DI container handles every valid cycle automatically." | Cycle/proxy support varies by framework, version, configuration, and injection style. |
| "If objects can be constructed, concurrency and shutdown are safe." | Scope, thread safety, and ownership must be checked separately. |

## 15. Practice exercises

### Exercise 1 — Draw lazy edges too

Given `ReportService -> AuditService` and `AuditService -> Supplier<ReportService>`, draw both the **design dependency graph** and **object construction order** separately. Explain why the edge through `Supplier.get()` cannot be treated as "gone."

### Exercise 2 — Compare constructor and setter injection

Design two classes `A` and `B` with mutual setters. Try calling a method requiring the dependency right after instantiating `A` but before calling the setter. Identify the potential error, then propose constructor injection after removing the responsibility cycle.

### Exercise 3 — Protect behavior when breaking a cycle

Run `CircularDependencyDesignDemo.java`, then add a test checking a different email and booking ID. Ensure the refactored version produces the exact same `save` then `notify` sequence without needing reverse access into `BookingService`.

### Exercise 4 — Distinguish runtime recursion from graph cycles

In the legacy design, `LegacyConfirmationService.send` calls `LegacyBookingService.find` and ends. Explain why there is no infinite recursion. Then describe what happens if `find` calls `confirmations.send` before returning.

### Exercise 5 — Extract an orchestrator

A `PaymentService` needs `OrderService` to check order status; `OrderService` needs `PaymentService` to charge payment. Propose a `CheckoutWorkflow` accepting independent ports. Draw before/after graphs and specify which tests should protect operation order and error cases.

### Exercise 6 — Scope and requests

Suppose A is a singleton while B is request-scoped and acquired by A via a provider. If A invokes the provider from a background worker lacking an HTTP request context, what can happen? If A caches B in a field, why does state leakage occur? Propose how to pass context or initialize an appropriate job scope.

### Exercise 7 — When are events genuinely needed?

Replace direct `ConfirmationSender.send` with a `BookingCreated` event. Describe constraints on ordering, retries, duplicate delivery, saving the event in the same transaction, and preventing event loops. Compare with simply passing `Booking` to the sender and explain when the simpler solution suffices.

## 16. Self-check questions

1. Why are `A(B)` and `B(A)` a problem for constructor injection of two ordinary instances?
2. What does `Supplier<B>` defer, and what does it **fail** to solve?
3. Why can two-phase setters produce objects in an unready state?
4. Does a dependency cycle in the object graph necessarily cause infinite recursion?
5. When B only needs data that A already created, what is usually the simplest way to break the cycle?
6. When both A and B try to orchestrate a workflow, what component should be considered?
7. Does creating interfaces for A/B automatically eliminate a bidirectional relationship?
8. If events are used, what kind of call loops can turn into event loops?
9. Why must scope, ownership, and shutdown be checked even when the container constructs the graph successfully?
10. Which kind of test shows the new design genuinely makes the SUT easy to construct in plain Java?

**Conclusion:** Lazy/providers and setters can be useful tools in specific circumstances, yet they are **not the default answer to circular dependencies**. When used solely to silence a circular dependency error, we may trade a **startup** failure for a **runtime** failure while keeping hard-to-manage design coupling intact. The durable fix is finding the true reason behind each dependency edge, **splitting responsibilities or passing the right data/ports**, moving orchestration to an appropriate component, and using constructor injection with a composition root to build a clear graph. Verifying in plain Java first uncovers problems that a container reporting "startup succeeded" cannot prove away.
