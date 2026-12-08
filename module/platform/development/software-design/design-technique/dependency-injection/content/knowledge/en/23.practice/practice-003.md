# Drawing and Reconciling Object Graphs with Wiring Code

In the **Practice** chapter of the **Dependency Injection (DI)** module, you will move back and forth between two ways of describing the same system:

1. **Wiring code** at the *composition root*: statements that instantiate objects, choose implementations, pass dependencies into constructors, and decide lifecycles.
2. **The runtime object graph**: **concrete instances** and the actual references connecting them.

The goal of **Dependency Injection** and **Inversion of Control (IoC)** is not merely replacing `new` with a container, but separating **using dependencies** from **creating and wiring dependencies**. An accurate object graph drawing helps you catch bugs that source code alone makes hard to see: the same repository instantiated twice, a short-lived resource held by a singleton, or multiple consumers accidentally sharing unsafe state.

This lesson uses **constructor injection, plain Java, and a manual composition root** to practice before scaling to a DI container. You can compile the examples with JDK 17 or later, with no external libraries.

After this lesson, you will be able to:

- Distinguish a **type/class dependency graph** from an **actual instance graph**.
- Read a composition root, identify which object each `new` creates, and identify which reference edge each constructor parameter creates.
- Correctly mark **shared instances** and **distinct instances**, even when they share the same class.
- Reconcile diagrams with code and assertions that verify **object identity** using `==`.
- Identify application/request/job boundaries, resource creation sites, and closing responsibilities.
- Redraw the graph after switching from direct instantiation to a factory/provider or DI container.

## 1. Three Things Easily Confused as the Same Graph

### 1.1. Type Dependency Graph

This models relationships at the **class/interface** level. For example:

```java
final class BookingService {
    BookingService(
            BookingStore store,
            PricingPolicy pricing,
            BookingNotifier notifier) {
        // ...
    }
}
```

From the constructor, we know `BookingService` needs the `BookingStore`, `PricingPolicy`, and `BookingNotifier` contracts. However, we **do not yet know**:

- Whether `BookingStore` is an in-memory or JDBC adapter.
- How many `BookingStore` instances will be created.
- Whether two services use the **same** repository.
- Whether objects are created at startup or per request.

A type graph can be drawn as:

```mermaid
flowchart LR
    BookingType["BookingService"] --> StoreType["BookingStore (interface)"]
    BookingType --> PolicyType["PricingPolicy"]
    BookingType --> NotifyType["BookingNotifier (interface)"]
    ReportType["BookingReportService"] --> StoreType
```

This graph describes **dependency contracts**, not whether there is one or two repository instances. Two edges pointing to the `BookingStore` box in the diagram **do not prove** that the two services share one object.

### 1.2. Runtime Instance Graph

At runtime, each node is **a concrete object**, not just a class. For example:

```text
bookingService#1 --store--> inMemoryStore#1
reportService#1  --store--> inMemoryStore#1
```

Both edges above point to `inMemoryStore#1`: that is **sharing one instance**. If the report service is wired with `inMemoryStore#2`, the two repository objects are **different** even though both are `InMemoryBookingStore`.

Names like `#1` and `#2` are **labels used when drawing diagrams**, not IDs assigned by the JVM. In Java, you can check whether two references point to the **exact same object** with `a == b`. Do not use `equals()` to determine object identity: two distinct objects can still be defined as *equal by value*.

### 1.3. Creation and Lifecycle Management Graph

A composition root typically:

1. Creates low-level dependencies.
2. Creates services by passing those dependencies.
3. Returns or registers one or more entry points serving the application.
4. Manages resources it **owns** when the application stops.

**Initialization order** is a timeline, whereas the **object graph** is the state of references after creation. They are related, not identical. In particular, a factory/provider can create additional instances **after bootstrap**.

| Perspective | What Are Nodes? | What Are Edges? | What Question Does It Answer? |
| --- | --- | --- | --- |
| Type dependencies | Classes or interfaces | "This type needs that type" | Which dependencies does a consumer declare? |
| Object graph | Instances with distinct identities | References between instances | Who is using which exact object? Is anything shared? |
| Wiring process | Creation/resolution steps | Before–after sequence and argument passing | What does the root create first and inject later? |
| Ownership/lifecycle | Owners and resources | Ownership, borrowing, and release relations | Who closes the resource, and when? |

When drawing, **label edge meanings**: `uses`, `owns`, `creates`, or `calls`. Do not use a single arrow style for every relationship and then infer ownership from method calls.

## 2. Reading Constructors to Find Dependency Edges

Suppose we have a service:

```java
final class BookingReportService {
    private final BookingStore store;

    BookingReportService(BookingStore store) {
        this.store = java.util.Objects.requireNonNull(store);
    }
}
```

If at the composition root:

```java
BookingStore store = new InMemoryBookingStore();
BookingReportService reportService =
        new BookingReportService(store);
```

we perform two actions:

- `new InMemoryBookingStore()` creates one instance; label it `store#1`.
- `new BookingReportService(store)` creates `reportService#1` and passes a **reference** to `store#1`, adding the edge `reportService#1 -> store#1`.

The code above is structural; the full type definitions appear in Section 5. Constructor injection **does not copy the dependency object**. Java passes *the value of the reference*, so two variables can point to the same object.

If you write:

```java
BookingService bookingService = new BookingService(
        new InMemoryBookingStore(), pricing, notifier);
BookingReportService reportService =
        new BookingReportService(new InMemoryBookingStore());
```

then there are **two `new InMemoryBookingStore()` calls**, so there are two distinct instances. The diagram must show `store#1` and `store#2`, even though both places write the same class name. This is a very common wiring bug when a service writes data into one in-memory repository while a reporting service reads from another empty repository.

**Note:** Not every `new` statement means the object must live until the application shuts down. A factory can call `new` every time it is invoked. Therefore, a drawing is always tied to a **point in time** and a chosen **scope**.

## 3. Exercise: Reading Code and Predicting the Graph Before Running

Examine this wiring snippet:

```java
InMemoryBookingStore store = new InMemoryBookingStore();
PricingPolicy pricing = new PricingPolicy(150_000L);
RecordingNotifier notifier = new RecordingNotifier();

BookingService bookings =
        new BookingService(store, pricing, notifier);
BookingReportService reports =
        new BookingReportService(store);
```

Without looking at the diagram, answer for yourself:

1. How many instances are directly created in this snippet?
2. Which services use `store`?
3. Do `bookings` and `reports` hold the same store or two stores?
4. How many `PricingPolicy` instances exist?
5. Does each service need to accept concrete adapters in its constructor, or can it only know interfaces?

<details>
<summary>Self-check hint</summary>

The code contains **5 `new` calls**, creating the repository, policy, notifier, booking service, and report service in sequence. Both services receive the **same `store` variable**, so they reference the same repository. `BookingService` only needs to know the `BookingStore` and `BookingNotifier` ports; only the composition root needs to choose concrete adapters.

</details>

The corresponding object graph diagram:

```mermaid
flowchart TD
    Booking["bookings#1 : BookingService"]
    Reports["reports#1 : BookingReportService"]
    Store["store#1 : InMemoryBookingStore"]
    Price["pricing#1 : PricingPolicy"]
    Notify["notifier#1 : RecordingNotifier"]
    Booking -->|"store"| Store
    Booking -->|"pricing"| Price
    Booking -->|"notifier"| Notify
    Reports -->|"store (same reference)"| Store
```

This is an **instance graph**, not just a class diagram. Paths from both `bookings#1` and `reports#1` converge on **one node**, `store#1`.

## 4. What Does Adding the Composition Root to the Drawing Mean?

A readable way to organize wiring is placing it all at a single boundary:

```text
ApplicationGraph.assemble()
    ├── new InMemoryBookingStore()         -> store#1
    ├── new PricingPolicy(150_000L)       -> pricing#1
    ├── new RecordingNotifier()          -> notifier#1
    ├── new BookingService(store#1, pricing#1, notifier#1)
    │                                    -> bookings#1
    └── new BookingReportService(store#1) -> reports#1
```

The application can keep all objects in an `ApplicationGraph`, but two kinds of edges must be distinguished:

- `ApplicationGraph` **holds references and may own the lifecycle** of the resources it creates.
- `BookingService` and `BookingReportService` **use** the injected dependencies; they do not implicitly own closing them.

```mermaid
flowchart TB
    Root["graph#1 : ApplicationGraph"]
    Bookings["bookings#1"]
    Reports["reports#1"]
    Store["store#1"]
    Pricing["pricing#1"]
    Notifier["notifier#1"]
    Root -.->|"holds/references"| Bookings
    Root -.->|"holds/references"| Reports
    Root -.->|"holds/references"| Store
    Root -.->|"holds/references"| Pricing
    Root -.->|"holds/references"| Notifier
    Bookings -->|"uses"| Store
    Bookings -->|"uses"| Pricing
    Bookings -->|"uses"| Notifier
    Reports -->|"uses"| Store
```

Dashed edges from the root represent **references held by the root to the instances**. Solid edges from services represent **dependencies used by the service**. The diagram does not by itself tell you which resources actually need `close()`; that is determined by owner and lifecycle contracts.

## 5. Complete Java 17 Example: Draw First, Then Verify by Identity

The following code simulates recording a booking and checking the count of saved bookings. `BookingService` needs a repository, a pricing policy, and a confirmation port. `BookingReportService` only needs the repository. The root injects the **same** repository into both services.

File `ObjectGraphPracticeDemo.java`:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public class ObjectGraphPracticeDemo {
    record Booking(String id, int days, long totalVnd) { }

    interface BookingStore {
        void save(Booking booking);
        int count();
    }

    interface BookingNotifier {
        void confirmed(Booking booking);
    }

    static final class InMemoryBookingStore implements BookingStore {
        private final List<Booking> bookings = new ArrayList<>();

        @Override
        public void save(Booking booking) {
            bookings.add(Objects.requireNonNull(booking));
        }

        @Override
        public int count() {
            return bookings.size();
        }

        List<Booking> snapshot() {
            return List.copyOf(bookings);
        }
    }

    static final class RecordingNotifier implements BookingNotifier {
        private final List<String> sent = new ArrayList<>();

        @Override
        public void confirmed(Booking booking) {
            sent.add(booking.id());
        }

        List<String> sentIds() {
            return List.copyOf(sent);
        }
    }

    static final class PricingPolicy {
        private final long dailyRateVnd;

        PricingPolicy(long dailyRateVnd) {
            if (dailyRateVnd <= 0) {
                throw new IllegalArgumentException("Invalid daily rate");
            }
            this.dailyRateVnd = dailyRateVnd;
        }

        long totalFor(int days) {
            if (days < 1 || days > 30) {
                throw new IllegalArgumentException("Days must be 1..30");
            }
            return Math.multiplyExact(dailyRateVnd, days);
        }
    }

    static final class BookingService {
        private final BookingStore store;
        private final PricingPolicy pricing;
        private final BookingNotifier notifier;

        BookingService(
                BookingStore store,
                PricingPolicy pricing,
                BookingNotifier notifier) {
            this.store = Objects.requireNonNull(store, "store");
            this.pricing = Objects.requireNonNull(pricing, "pricing");
            this.notifier = Objects.requireNonNull(notifier, "notifier");
        }

        Booking book(String id, int days) {
            if (id == null || id.isBlank()) {
                throw new IllegalArgumentException("Missing booking ID");
            }
            Booking booking = new Booking(id, days, pricing.totalFor(days));
            store.save(booking);
            notifier.confirmed(booking);
            return booking;
        }
    }

    static final class BookingReportService {
        private final BookingStore store;

        BookingReportService(BookingStore store) {
            this.store = Objects.requireNonNull(store, "store");
        }

        int count() {
            return store.count();
        }
    }

    // Composition root of the plain Java application.
    static final class ApplicationGraph {
        final InMemoryBookingStore store;
        final PricingPolicy pricing;
        final RecordingNotifier notifier;
        final BookingService bookings;
        final BookingReportService reports;

        private ApplicationGraph(
                InMemoryBookingStore store,
                PricingPolicy pricing,
                RecordingNotifier notifier,
                BookingService bookings,
                BookingReportService reports) {
            this.store = store;
            this.pricing = pricing;
            this.notifier = notifier;
            this.bookings = bookings;
            this.reports = reports;
        }

        static ApplicationGraph assemble() {
            // Create each shared dependency exactly once.
            InMemoryBookingStore store = new InMemoryBookingStore();
            PricingPolicy pricing = new PricingPolicy(150_000L);
            RecordingNotifier notifier = new RecordingNotifier();

            // Pass REFERENCES into the constructors.
            BookingService bookings =
                    new BookingService(store, pricing, notifier);
            BookingReportService reports =
                    new BookingReportService(store);

            return new ApplicationGraph(
                    store, pricing, notifier, bookings, reports);
        }
    }

    static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    // Test 1: verify identity and outcomes of the correct graph.
    static void testOneSharedStore() {
        ApplicationGraph graph = ApplicationGraph.assemble();

        // == measures identity, not value equality.
        check(graph.bookings.store == graph.reports.store,
                "Two services must share one store");
        check(graph.bookings.store == graph.store,
                "Root must point to the injected store");
        check(graph.bookings.pricing == graph.pricing,
                "Root and service must share the pricing policy");
        check(graph.bookings.notifier == graph.notifier,
                "Root and service must share the notifier");

        Booking result = graph.bookings.book("B-01", 3);
        check(result.equals(new Booking("B-01", 3, 450_000L)),
                "Wrong booking result");
        check(graph.reports.count() == 1,
                "Report service cannot see the saved booking");
        check(graph.store.snapshot().equals(List.of(result)),
                "Unexpected stored data");
        check(graph.notifier.sentIds().equals(List.of("B-01")),
                "Expected one confirmation");
    }

    // Test 2: two composition roots create two independent graphs.
    static void testTwoIndependentGraphs() {
        ApplicationGraph left = ApplicationGraph.assemble();
        ApplicationGraph right = ApplicationGraph.assemble();

        check(left != right, "Graphs must be different objects");
        check(left.store != right.store,
                "Stores from different graphs must not be shared");

        left.bookings.book("LEFT", 1);
        check(left.reports.count() == 1,
                "Left report must see the booking");
        check(right.reports.count() == 0,
                "Right graph must not see left graph data");
    }

    // Test 3: direct unit test of SUT, without a container.
    static void testManualConstructorInjection() {
        InMemoryBookingStore fakeStore = new InMemoryBookingStore();
        List<String> notifications = new ArrayList<>();

        BookingService sut = new BookingService(
                fakeStore,
                new PricingPolicy(10_000L),
                booking -> notifications.add(booking.id()));

        Booking booking = sut.book("B-TEST", 2);
        check(booking.totalVnd() == 20_000L,
                "Wrong price in isolated test");
        check(fakeStore.count() == 1,
                "Fake repository did not receive booking");
        check(notifications.equals(List.of("B-TEST")),
                "Notifier fake did not receive booking");
    }

    // Test 4: reproduce wiring bug with two repository instances.
    static void testDuplicateStoreIsObservable() {
        InMemoryBookingStore writeStore = new InMemoryBookingStore();
        InMemoryBookingStore readStore = new InMemoryBookingStore();

        BookingService bookings = new BookingService(
                writeStore, new PricingPolicy(150_000L),
                booking -> { });
        BookingReportService reports = new BookingReportService(readStore);

        bookings.book("WRONG-WIRING", 1);

        // Symptom: writer has 1 booking, reader sees 0.
        check(writeStore != readStore, "Expected separate stores here");
        check(writeStore.count() == 1 && reports.count() == 0,
                "The duplicate-store problem was not reproduced");
    }

    public static void main(String[] args) {
        testOneSharedStore();
        testTwoIndependentGraphs();
        testManualConstructorInjection();
        testDuplicateStoreIsObservable();
        System.out.println("PASS: 4 object graph checks");
    }
}
```

Compile and run:

```bash
javac ObjectGraphPracticeDemo.java
java ObjectGraphPracticeDemo
```

Expected output:

```text
PASS: 4 object graph checks
```

**How verification works:** The program runs four checks using plain Java assertions, without needing JUnit or a DI container. If an assertion fails, the program throws `AssertionError` and does not print `PASS`.

### Why does Test 4 intentionally create a broken graph?

To **see the exact cause of a wiring bug**. `testDuplicateStoreIsObservable` creates **two different repositories**, then verifies that one repository holds data while the other does not. This test **does not claim that such wiring is right**; it reproduces the symptom you need to spot when comparing a diagram with code. In a valid application graph, both the write service and read service must be injected with the **same instance** if their in-memory data must be shared.

### What Can Be Verified Directly From the Code

| Evidence | Conclusion |
| --- | --- |
| One `new InMemoryBookingStore()` in `assemble()` | Root creates one repository instance per assemble call |
| Same `store` variable passed to both constructors | `BookingService` and `BookingReportService` share the repository |
| `graph.bookings.store == graph.reports.store` | Verified by identity, matching the diagram |
| Calling `assemble()` a second time | Creates a new graph with a new repository |
| `left.store != right.store` | Two separately created graphs do not share repositories in the example |
| `new BookingService(fakeStore, ...)` in unit test | SUT can be instantiated directly in plain Java |
| Two `new InMemoryBookingStore()` calls in the broken test | Causes two nodes `store#1` and `store#2` in the object graph |

## 6. Mapping Each Line of Code to Each Node and Edge

Returning to `ApplicationGraph.assemble()`. The drawing rule is **reading top-to-bottom**:

| Wiring Line | New Node | New Edges After Creation | Is an Instance Shared? |
| --- | --- | --- | --- |
| `new InMemoryBookingStore()` | `store#1` | No service edges yet | Undetermined, no consumer yet |
| `new PricingPolicy(150_000L)` | `pricing#1` | No service edges yet | Not yet |
| `new RecordingNotifier()` | `notifier#1` | No service edges yet | Not yet |
| `new BookingService(store, pricing, notifier)` | `bookings#1` | `bookings#1 -> store#1 / pricing#1 / notifier#1` | Receives already-created instances |
| `new BookingReportService(store)` | `reports#1` | `reports#1 -> store#1` | **Same `store#1`** as bookings |
| `new ApplicationGraph(...)` | `graph#1` | Root holds references to the five objects | Root does not copy dependencies |

Each `new` call in the table creates one object of the invoked type; a constructor could also create other objects inside its body, though this example **does not**. When applying this to real code, inspect factories, constructors, and init steps in case they create additional dependencies.

**Count:** `assemble()` creates **six direct instances** including `ApplicationGraph`: store, pricing, notifier, booking service, report service, and graph. When `book(...)` runs, a new `Booking` instance is created; this is **per-call data**, not a container-supplied component.

This explains why an object graph drawing **can change over time**: at T0 before receiving a booking, `Booking("B-01", ...)` does not exist; at T1 after saving, the repository holds a reference to that booking object in its list.

## 7. Drawing the Graph Accurately at Different Points in Time

Pick explicit timestamps:

<text>
**T0 — Right after bootstrap:** There are `graph#1`, `bookings#1`, `reports#1`, `store#1`, `pricing#1`, and `notifier#1`. The repository holds no bookings yet.
</text>

<text>
**T1 — After `book("B-01", 3)`:** There is an additional `Booking#1` object with ID `B-01` and price 450,000 VND. The repository holds it in its list; the notifier holds the ID string in its list. Both services still use the same store.
</text>

<text>
**T2 — Calling `ApplicationGraph.assemble()` again:** There is a new graph `graph#2` with instances `store#2`, `pricing#2`, `notifier#2`, `bookings#2`, and `reports#2`. It **does not automatically share** data with `graph#1`.
</text>

In Java, many "small" objects such as `String` may be interned or shared by their own mechanisms; in this practice exercise, we only track **instances relevant to wiring** and explicitly created objects. You do not need to depict every temporary object, internal array, or call-stack frame to analyze DI.

## 8. Reconciling the Graph When a Factory/Provider Exists

A composition root does not always construct every instance at startup. Consider a factory that creates a session per job:

```java
interface ExportSession extends AutoCloseable {
    void write(String line);
    @Override void close();
}

interface ExportSessionFactory {
    // Contract: each open() returns a session the caller must close.
    ExportSession open();
}

final class ExportJobRunner {
    private final ExportSessionFactory sessions;

    ExportJobRunner(ExportSessionFactory sessions) {
        this.sessions = java.util.Objects.requireNonNull(sessions);
    }

    void run(String line) {
        try (ExportSession session = sessions.open()) {
            session.write(line);
        }
    }
}
```

At **T0 after bootstrap**:

```text
runner#1 -> sessionFactory#1
```

At **T1 when job A calls `open()`**:

```text
runner#1 -> sessionFactory#1
run(A)    -> session#A (owned by caller, currently open)
```

At **T2 after job A finishes**:

```text
runner#1 -> sessionFactory#1
session#A closed per contract
```

A job B can receive a new `session#B` if the factory fulfills that contract. Do not draw `runner#1` holding onto `session#A` long-term just because the runner has a field containing the **factory**.

Note: names like `Factory`, `Supplier`, or `Provider` **do not automatically guarantee** a fresh instance on every call. You must know the implementation's actual contract: whether it returns an independent instance, a singleton, a scoped proxy, or a pool lease. If a factory returns a pooled connection, `close()` on the lease usually means **returning the lease**, not necessarily destroying the physical connection.

## 9. Marking Scope and Ownership Directly on the Diagram

In this exercise, use edge labels or an accompanying table to distinguish:

| Component | Suggested Scope in Example | Has Mutable State? | Owner and Cleanup |
| --- | --- | --- | --- |
| `PricingPolicy` | Application | No, only `final long` | Created by root; no close needed |
| `BookingService` | Shareable if dependencies are thread-safe | Stores no request state in fields | Root/container manages reference |
| `BookingReportService` | Shareable | Stores no request state in fields | Root/container manages reference |
| `InMemoryBookingStore` | Application in demo | **Has mutable `ArrayList`** | Created by root; demo has no external resource needing close |
| `RecordingNotifier` | Application in demo | **Has mutable `ArrayList`** | Created by root; demo needs no close |
| `Booking` value | Per `book` call | Record with immutable values in example | Repository holds reference after saving |
| `ExportSession` | Per job in factory example | Depends on implementation | Caller of `open()` closes per contract |

**Important:** A `final` field does not make the referenced object immutable or thread-safe. `InMemoryBookingStore` uses `ArrayList`, so the example only runs sequentially. If a real graph shares a repository across concurrent HTTP requests, it needs an appropriate infrastructure adapter or synchronization mechanism.

Do not infer **ownership** from a **usage edge**: `BookingService` receiving a `BookingStore` does not mean it is allowed to close the underlying connection pool. For real resources, the root/container may own the pool, while the repository borrows from the pool and acquires connections per transaction.

### Extending to Request Scope

If you have a `RequestContext` holding a request ID or current user, choose one of two approaches:

- **Pass as method data** if the service only needs a few values while processing.
- **Create a per-request scope** or inject an appropriately scoped provider if multiple collaborators truly need to share a single context with an explicit lifecycle.

Do not inject a `RequestContext` created for the first request into a singleton service and reuse it forever. The diagram may be drawable, but runtime will leak state or use stale data.

## 10. Detecting Wiring Bugs From Diagrams

### 10.1. Accidentally Duplicating an Intended Singleton

```java
BookingService bookings = new BookingService(
        new InMemoryBookingStore(), pricing, notifier);
BookingReportService reports =
        new BookingReportService(new InMemoryBookingStore());
```

On the diagram, there must be `store#1` and `store#2`. If the requirement is that both services read/write the same in-memory store, this is a wiring bug. The fix is creating the repository **once at the root** and passing the same variable to both constructors.

### 10.2. Accidentally Sharing Short-Lived State

```text
singletonBookingService#1 -> requestContext#1
request#2 -> singletonBookingService#1 -> requestContext#1 (stale)
```

This is a sign of *captive dependency / scope mismatch*. Do not draw `requestContext#1` as a long-lived shared candidate just because the container can inject it at startup. Adjust the scope boundary, pass request data via parameters, or use a factory/provider with the right contract.

### 10.3. Dependency Cycle

```text
A#1 -> B#1 -> A#1
```

A cycle between two instances can be constructed via setters/lazy wrappers, but that does not prove responsibilities were cleanly separated. If both constructors require complete instances of each other, a plain Java composition root cannot construct them directly. Check whether data can be passed as parameters, a shared collaborator extracted, or an orchestrator introduced to break the cycle.

### 10.4. Using a Service Locator

```java
final class BadBookingService {
    void book() {
        BookingStore store =
                GlobalContainer.get(BookingStore.class);
        // ...
    }
}
```

The constructor does not expose `BookingStore`, so a **type graph built only by reading constructors is missing an edge**. You have to inspect runtime lookups as well—or better, refactor to constructor injection so dependencies are visible. `GlobalContainer` above is purely an illustrative anti-pattern.

### 10.5. Lifecycle and Resource-Closing Bugs

If `ApplicationGraph` holds an HTTP client and two services share it, annotate:

```text
graph#1 --owns--> httpClient#1
serviceA#1 --borrows--> httpClient#1
serviceB#1 --borrows--> httpClient#1
```

Only the **owner** closes the client when no requests/jobs remain. If both services call `close()`, the graph can suffer from use-after-close or double-close errors. **A reference graph** does not automatically decide who closes; ownership contracts must be represented explicitly.

## 11. Practice Workflow for a Real Module

You can follow this sequence without reading DI container internals yet:

1. **Pick an entry point**, such as `main`, a CLI command, or an HTTP handler; identify the use case to assemble.
2. **List constructor dependencies** of the involved classes, without jumping to conclusions about instance sharing.
3. **Locate the composition root** — the code that actually calls `new`, factories, or container registrations; trace the path from root to entry point.
4. **Label instances per creation site**: `repository#1`, `client#1`, `bookingService#1`. Never merge two nodes just because they share a class.
5. **Connect edges by constructor parameters and reference-holding fields**; distinguish runtime call edges from retained reference edges.
6. **Mark sharing**: where two parameters receive the same variable or a singleton binding.
7. **Mark scope/lifecycle/owner** of resources, especially request/job connections, pools, executors, and sessions.
8. **Run plain-Java verification**: test identity with `==`, behavior with fakes/spies, and ensure data does not leak across graphs.
9. **Reconcile with the diagram**: if the code creates additional instances or factories resolve lazily, update the graph for the corresponding point in time.
10. **Only then move to a container** if needed; binding/scope mappings must produce the object graph required by the design.

A good diagram is not merely "pretty"; it must **answer practical questions**: "Are these two services sharing one database pool or using two pools?", "Does each job get its own session?", "Who closes the connection?", "Why did a write succeed while a query sees no data?".

## 12. Checks When Moving From Plain Java to a DI Container

A DI container performs registration and graph resolution in place of some manual `new` code. However, **the target diagram must not change inadvertently**.

| Manual Composition Root | Equivalent Container Idea | What Must Be Verified |
| --- | --- | --- |
| `new InMemoryBookingStore()` once and shared | Register store with shared scope | Both consumers resolve the same instance in the intended scope |
| `new BookingService(store, ...)` | Service binding and constructor injection | Container selects the right port implementation |
| `new BookingReportService(store)` | Report service binding | Report receives the **same** store if required |
| `new PricingPolicy(150_000L)` | Bean/config value | Config value is accurate and validated |
| `new RequestHandler(...)` per request | Request scope or framework-created handler | Context does not leak between requests |
| `factory.open()` when job starts | Factory/provider bean | Instance is acquired and closed per contract |
| Root manages resources itself | Container lifecycle callbacks (if any) | No double-close or orphaned resources outside the container |

**Do not assume every binding is a singleton.** Containers can have different default scopes; a prototype/transient binding may create a new instance on each resolution. Likewise, **injecting a prototype once into a singleton constructor does not automatically create a fresh prototype on every method call**.

If the container uses proxies, lazy injection, or scoped lookups, the diagram should separate the **proxy instance** from the **scoped target instance** when those details affect outcomes. The fact that a container starts successfully does not prove the application has the right object identities or lifecycles.

## 13. Extension Exercises

### Exercise 1 — Draw Backwards From Code

Without looking at the diagram in Section 3, read `ApplicationGraph.assemble()` and draw all **6 direct instances**. Label `bookings#1 -> store#1`, `reports#1 -> store#1`, and all remaining edges accurately. Distinguish root reference edges from service usage edges.

**Pass criterion:** There is a single repository in the graph and both services connect to it.

### Exercise 2 — Introduce an Intentional Bug

Modify `ApplicationGraph.assemble()` so `BookingReportService` receives a separate `new InMemoryBookingStore()`. Predict which assertion in `testOneSharedStore()` will fail first. Run it, observe the symptom, then restore the correct wiring.

**Pass criterion:** Explain it in terms of **two different instances**, not a vague claim that "the repository isn't working."

### Exercise 3 — Draw Two Composition Roots

Call `ApplicationGraph.assemble()` twice. Draw `graph#1` and `graph#2`, each containing its own services and store. Use `==` / `!=` to verify there is no sharing across the two graphs, while store sharing holds within each graph.

**Pass criterion:** Explain why `left.store != right.store` does not contradict `left.bookings.store == left.reports.store`.

### Exercise 4 — Add Another Consumer

Create `BookingAuditService` accepting `BookingStore` via its constructor to report the total booking count. Wire it into the root with the **existing store**, without creating a new store. Draw the new edge and add an assertion verifying the count matches the report service.

**Pass criterion:** Adding a consumer does **not increase the number of repository instances**.

### Exercise 5 — Factory and Per-Job Sessions

Draw diagrams at T0, T1, and T2 when `ExportJobRunner` uses `ExportSessionFactory`. Run two jobs sequentially, assuming `open()` creates independent sessions. State clearly who owns each session, who calls `close()`, and why the runner does not keep a session in a field.

**Pass criterion:** Distinguish a long-lived factory from a short-lived session; do not assume `Supplier/Factory` always creates a fresh instance without checking the contract.

### Exercise 6 — Detect a Scope Mismatch

Suppose `BookingService` is shared application-wide, yet is injected with a `RequestContext` created for the first request. Draw the graph across two requests, point to the node causing data leakage, and propose a fix using a method parameter or an appropriately scoped factory/provider.

**Pass criterion:** Do not turn every dependency into a singleton just to make the root easy to wire.

### Exercise 7 — Compare Type Graph and Instance Graph

For two services that both need `BookingStore`, draw:

- A class/interface graph.
- A **correct** object graph when the repository is shared.
- A **broken** object graph when two repositories are created separately.

**Pass criterion:** Explain why **one type graph** can correspond to multiple **runtime object graphs**.

### Exercise 8 — Moving Toward a Container

Assume you replace `ApplicationGraph.assemble()` with container configuration. Design the bindings and scopes required so `BookingService` and `BookingReportService` share one repository at application scope. Describe the integration tests needed to verify identity and cleanup.

**Pass criterion:** Do not just say "register as singleton"; demonstrate that consumers actually receive the intended binding's instance.

## 14. Self-Check Questions

1. Why can't a class diagram definitively show how many repository instances exist?
2. What is the difference between `a == b` and `a.equals(b)` when drawing object graphs?
3. Does `new BookingService(store, ...)` copy the repository or only pass a reference?
4. How many direct `new` calls occur in `ApplicationGraph.assemble()`, including the root?
5. Why can two services using two in-memory repositories of the same class observe different data?
6. After `book` runs, what value instance exists that did not exist at bootstrap?
7. Why is it necessary to distinguish a `uses` edge from an `owns` edge?
8. If a factory is injected into a singleton, do the sessions it creates automatically become singletons?
9. Does a DI container starting successfully prove correct instance sharing and resource cleanup?
10. What plain-Java test confirms the graph is correct without starting a web server?

**Conclusion:** Drawing an accurate object graph means tracking **concrete instances, concrete references, creation timing, and concrete scopes** — not just drawing arrows between class names. Read the composition root, label every object creation, draw edges according to passed arguments, verify sharing via identity, and observe behavior with fakes. Once fluent in plain Java, you can evaluate a DI container by the most important question: **does it wire the exact object graph the design requires?**
