# One Shared Dependency vs. Multiple Independent Instances

When applying **Dependency Injection (DI)** in Java, declaring `BookingService(BookingStore store)` only answers **which type of dependency** the class needs. Another equally important decision remains: if two services both need a `BookingStore`, will we pass **the same object** to both, or create **two different objects**? Both choices can use the exact same Java class yet produce very different behavior, state, and lifecycles.

This is the subject of the **Object Graph** chapter in the **DEPENDENCY_INJECTION** module. The lesson moves from object identity, using **constructor injection** and a **composition root** to wire manually, to testing with plain Java. We then connect the sharing choice to **Inversion of Control (IoC)**, scope, lifecycle, and issues to address when scaling to a DI container.

## 1. One Dependency Type Does Not Mean One Object

In Java, `new InMemoryBookingStore()` creates a new object. Calling `new` twice yields two distinct objects, even if they share the same class, configuration, and `BookingStore` interface.

```java
InMemoryBookingStore first = new InMemoryBookingStore();
InMemoryBookingStore alias = first;
InMemoryBookingStore second = new InMemoryBookingStore();

System.out.println(first == alias);  // true: the same object
System.out.println(first == second); // false: two different objects
```

`InMemoryBookingStore` here is an illustrative class name that will be fully defined in section 3. The `==` operator on object references asks whether they **point to the same instance**; `equals(...)` may express data equality depending on how the class implements it, so it does not replace identity checks.

In an **object graph**, each instance is a node. Two edges pointing to the same node represent a **shared** dependency. Two edges pointing to two separate nodes represent **independent instances**.

```mermaid
flowchart LR
    subgraph Shared["One shared instance"]
        W1["BookingCommandService"] --> S1["Store #1"]
        R1["BookingQueryService"] --> S1
    end
    subgraph Separate["Two independent instances"]
        W2["BookingCommandService"] --> S2["Store #2"]
        R2["BookingQueryService"] --> S3["Store #3"]
    end
```

In the left model, both services see state stored **in the same `Store #1`**, if the store holds mutable state. In the right model, each store holds its own state. This says nothing yet about whether the stores access **the same external system**: two distinct JDBC adapter instances can still connect to the same database and see the same data. Distinguishing **Java object identity** from **external resource identity** is crucial.

### Terms to Distinguish

| Term | Meaning in this lesson |
| --- | --- |
| **Type** | An interface/class such as `BookingWriter`, `InMemoryBookingStore` |
| **Instance** | A concrete object created at runtime |
| **Reference** | The value a field or variable uses to point to an instance |
| **Shared dependency** | Two consumers receive references to the same instance |
| **Independent instances** | Consumers receive separate instances with distinct identities |
| **Scope** | The boundary within which an instance is used and reused by application convention |
| **Lifecycle** | From creation and use through the end of ownership / release of needed resources |

Having only one implementation of a class **does not** automatically make all consumers share one instance. Conversely, the same instance can be passed through multiple different interfaces it implements.

## 2. Business Example: Recording and Querying Booking Confirmations

We build a small feature with two consumers:

- `BookingCommandService` records the confirmation timestamp of a booking ID.
- `BookingQueryService` looks up whether that ID has been confirmed.

Each consumer needs a small contract matching its responsibility:

```java
interface BookingWriter {
    void save(String bookingId, java.time.Instant confirmedAt);
}

interface BookingReader {
    java.util.Optional<java.time.Instant> findConfirmedAt(String bookingId);
}
```

One `InMemoryBookingStore` implements both contracts. If command and query receive **the same store instance**, the query side reads data just saved by the command side. If they receive two different in-memory stores, a lookup on the second store will not contain data written to the first store.

That is a **property of the in-memory example**, because each `InMemoryBookingStore` owns its own `Map`. Do not generalize this into a rule that any separate adapter instances isolate data: for example, two repositories using the same database server can still share data through the database.

## 3. Plain Java: Comparing Two Wiring Approaches

Save the following code into `ObjectGraphExample.java`. It uses Java 11 or later and needs no framework or DI library.

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;

public final class ObjectGraphExample {
    private ObjectGraphExample() {}

    public interface BookingWriter {
        void save(String bookingId, Instant confirmedAt);
    }

    public interface BookingReader {
        Optional<Instant> findConfirmedAt(String bookingId);
    }

    public static final class InMemoryBookingStore
            implements BookingWriter, BookingReader {
        private final Map<String, Instant> confirmations = new HashMap<>();

        @Override
        public void save(String bookingId, Instant confirmedAt) {
            confirmations.put(bookingId, confirmedAt);
        }

        @Override
        public Optional<Instant> findConfirmedAt(String bookingId) {
            return Optional.ofNullable(confirmations.get(bookingId));
        }
    }

    public static final class BookingCommandService {
        private final BookingWriter writer;
        private final Clock clock;

        public BookingCommandService(BookingWriter writer, Clock clock) {
            this.writer = Objects.requireNonNull(writer, "writer");
            this.clock = Objects.requireNonNull(clock, "clock");
        }

        public void confirm(String bookingId) {
            if (bookingId == null || bookingId.trim().isEmpty()) {
                throw new IllegalArgumentException("bookingId must not be blank");
            }
            writer.save(bookingId, clock.instant());
        }
    }

    public static final class BookingQueryService {
        private final BookingReader reader;

        public BookingQueryService(BookingReader reader) {
            this.reader = Objects.requireNonNull(reader, "reader");
        }

        public Optional<Instant> confirmedAt(String bookingId) {
            return reader.findConfirmedAt(bookingId);
        }
    }

    // Expose only the required entry points outside the composition root.
    public static final class BookingGraph {
        public final BookingCommandService command;
        public final BookingQueryService query;

        private BookingGraph(
                BookingCommandService command, BookingQueryService query) {
            this.command = command;
            this.query = query;
        }
    }

    // Both command and query receive the SAME store instance.
    public static BookingGraph composeShared(Clock clock) {
        Objects.requireNonNull(clock, "clock");
        InMemoryBookingStore sharedStore = new InMemoryBookingStore();
        return new BookingGraph(
            new BookingCommandService(sharedStore, clock),
            new BookingQueryService(sharedStore)
        );
    }

    // Both consumers receive TWO independent store instances.
    public static BookingGraph composeSeparate(Clock clock) {
        Objects.requireNonNull(clock, "clock");
        InMemoryBookingStore writeStore = new InMemoryBookingStore();
        InMemoryBookingStore readStore = new InMemoryBookingStore();
        return new BookingGraph(
            new BookingCommandService(writeStore, clock),
            new BookingQueryService(readStore)
        );
    }

    public static void main(String[] args) {
        Clock clock = Clock.fixed(
            Instant.parse("2026-01-10T10:15:30Z"), ZoneOffset.UTC);

        BookingGraph shared = composeShared(clock);
        shared.command.confirm("BK-001");
        System.out.println("Shared query sees BK-001: "
            + shared.query.confirmedAt("BK-001").isPresent());

        BookingGraph separate = composeSeparate(clock);
        separate.command.confirm("BK-002");
        System.out.println("Separate query sees BK-002: "
            + separate.query.confirmedAt("BK-002").isPresent());

        BookingGraph another = composeShared(clock);
        System.out.println("Another graph sees BK-001: "
            + another.query.confirmedAt("BK-001").isPresent());
    }
}
```

Run with JDK 11 or later:

```bash
javac ObjectGraphExample.java
java ObjectGraphExample
```

Expected output:

```text
Shared query sees BK-001: true
Separate query sees BK-002: false
Another graph sees BK-001: false
```

These three lines reflect three different aspects:

1. `composeShared()` creates **one `InMemoryBookingStore`**, then passes its reference to both constructors. Command writes to and query reads from the same `Map`.
2. `composeSeparate()` calls `new InMemoryBookingStore()` twice. Command writes to `writeStore`; query reads from `readStore`, so it does not see command's confirmation.
3. Each call to `composeShared()` creates **a new graph with a new store**. Inside each graph, the store is shared between the two services; **between two graphs**, there is no shared store.

This is a common point of confusion: *shared within one graph* does not mean *only one instance in the entire process*. How broadly an instance is shared depends on where and how many times the graph factory is called.

### What Changes in the Services' Source Code?

**Nothing.** Both `BookingCommandService` and `BookingQueryService` only receive interfaces through their constructors. They have no idea whether `composeShared()` or `composeSeparate()` was used. The decision to supply the same or different instances lives in the **composition root**, matching Dependency Injection's goal of separating *using dependencies* from *creating and wiring objects*.

`Clock.fixed(...)` is used in `main()` so results are deterministic and easy to reason about. In a real application, the composition root typically supplies `Clock.systemUTC()` or an environment-appropriate clock. `Clock` is shared across all three graphs without causing them to share a `Map`; dependencies can have **different scopes** within the same application.

## 4. Testing the Sharing Choice in Plain Java

A good test verifies **observable behavior** and, when instance identity is the point, can compare references directly at the composition site. There is no need to boot a Spring context, a database, or use reflection to read private service fields.

Save `ObjectGraphCheck.java` in the same directory as the example above:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Objects;

public final class ObjectGraphCheck {
    private static final Instant FIXED_TIME =
        Instant.parse("2026-01-10T10:15:30Z");
    private static final Clock FIXED_CLOCK =
        Clock.fixed(FIXED_TIME, ZoneOffset.UTC);

    public static void main(String[] args) {
        sharedStoreMakesWriteVisibleToReader();
        separateStoresKeepTheirOwnState();
        twoGraphsRemainIndependent();
        aliasHasSameIdentity();
        clockIsInjected();
        constructorRejectsMissingDependency();
        System.out.println("PASS: 6 object graph checks");
    }

    private static void sharedStoreMakesWriteVisibleToReader() {
        ObjectGraphExample.BookingGraph graph =
            ObjectGraphExample.composeShared(FIXED_CLOCK);

        graph.command.confirm("BK-SHARED");
        check(graph.query.confirmedAt("BK-SHARED").equals(
                java.util.Optional.of(FIXED_TIME)),
              "Shared reader must observe the command's write");
    }

    private static void separateStoresKeepTheirOwnState() {
        ObjectGraphExample.BookingGraph graph =
            ObjectGraphExample.composeSeparate(FIXED_CLOCK);

        graph.command.confirm("BK-SEPARATE");
        check(!graph.query.confirmedAt("BK-SEPARATE").isPresent(),
              "Independent in-memory stores must stay isolated");
    }

    private static void twoGraphsRemainIndependent() {
        ObjectGraphExample.BookingGraph one =
            ObjectGraphExample.composeShared(FIXED_CLOCK);
        ObjectGraphExample.BookingGraph two =
            ObjectGraphExample.composeShared(FIXED_CLOCK);

        one.command.confirm("BK-ONLY-ONE");
        check(one.query.confirmedAt("BK-ONLY-ONE").isPresent(),
              "First graph must see its own booking");
        check(!two.query.confirmedAt("BK-ONLY-ONE").isPresent(),
              "Second graph must not inherit first graph's state");
    }

    private static void aliasHasSameIdentity() {
        ObjectGraphExample.InMemoryBookingStore first =
            new ObjectGraphExample.InMemoryBookingStore();
        ObjectGraphExample.InMemoryBookingStore second =
            new ObjectGraphExample.InMemoryBookingStore();

        ObjectGraphExample.BookingWriter writer = first;
        ObjectGraphExample.BookingReader reader = first;
        Object writerReference = writer;
        Object readerReference = reader;

        check(writerReference == readerReference,
              "Two interface views must point to the same store");
        check(writerReference != second,
              "A second new call must create a distinct store");

        writer.save("BK-ALIAS", FIXED_TIME);
        check(reader.findConfirmedAt("BK-ALIAS").isPresent(),
              "Reader alias must see writer alias's update");
        check(!second.findConfirmedAt("BK-ALIAS").isPresent(),
              "A separate store must not inherit local Map state");
    }

    private static void clockIsInjected() {
        ObjectGraphExample.InMemoryBookingStore store =
            new ObjectGraphExample.InMemoryBookingStore();
        ObjectGraphExample.BookingCommandService command =
            new ObjectGraphExample.BookingCommandService(store, FIXED_CLOCK);

        command.confirm("BK-TIME");
        check(store.findConfirmedAt("BK-TIME").equals(
                java.util.Optional.of(FIXED_TIME)),
              "Command must use injected Clock");
    }

    private static void constructorRejectsMissingDependency() {
        boolean rejected = false;
        try {
            new ObjectGraphExample.BookingQueryService(null);
        } catch (NullPointerException expected) {
            rejected = Objects.equals("reader", expected.getMessage());
        }
        check(rejected, "Missing reader should fail at composition time");
    }

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }
}
```

Compile and run:

```bash
javac ObjectGraphExample.java ObjectGraphCheck.java
java ObjectGraphCheck
```

When all conditions pass, the program prints:

```text
PASS: 6 object graph checks
```

The checks throw `AssertionError` via `check(...)`, so the `-ea` flag is not required. `Objects.requireNonNull(...)` immediately exposes a wiring mistake where a dependency is missing. Checking two independent graphs catches **accidental shared state**, and checking aliases makes it clear that one instance can be supplied through **two different interfaces**.

The test code only verifies the assumptions made for `InMemoryBookingStore`. It does not prove that a real adapter has transactions, thread safety, durability, or connectivity. Those aspects require corresponding integration tests.

## 5. When to Share and When to Create Separate Instances

The decision depends on **responsibility, state mutability, and lifetime**, not just class names.

| Dependency | Typical choice | Rationale and conditions |
| --- | --- | --- |
| `Clock.systemUTC()` | Can be shared | Holds no per-request state and is reusable |
| Immutable pricing policy | Usually shareable | If it only reads immutable config and is safe under concurrent calls |
| Shared cache | Can be shared within design bounds | Must define keys, concurrency, invalidation, and lifecycle |
| In-memory store used to share data between services | Share **if the goal is shared state** | Like `composeShared()`, while handling thread safety as needed |
| Temporary per-order / per-request data | Create separately on demand | Prevents one order's data from leaking into another |
| Transaction or unit of work | Usually scoped to a single operation/context | Do not keep a finished transaction in a long-lived service |
| DB connection | Per driver/pool rules, usually borrowed/returned per unit of work | Never blindly share one connection across multiple threads |
| HTTP client or `DataSource` designed for sharing | Usually shareable | Based on the thread-safety and lifecycle docs of the specific implementation |
| Login session / request info | Per session/request or passed as input data | Avoid attaching one user's context to a shared singleton |

There is no rule saying "everything stateful must be separate" or "everything stateless must be shared." A stateful cache may intentionally need to be shared, while a stateless object is sometimes instantiated separately to isolate configuration or lifecycle. The key criterion is **who needs to see the same state and who is allowed to see it**.

### 5.1. Sharing Saves Resources but Creates Operational Coupling

If two services share an adapter, they can reuse a cache, pool, or configuration and reduce object allocation overhead. In return, mutable state or a failure in the adapter can affect both. For instance, if a shared store is closed prematurely, every consumer holding a reference to it risks failing.

Sharing also makes tests prone to state contamination: two tests creating different services while reusing the same mutable fake can affect each other's outcomes. In unit tests, it is generally best to create a fresh fixture/store per test unless intentionally testing sharing behavior.

### 5.2. Separate Instances Help Isolation but Are Not Automatically Safe

Different instances do not imply different external resources. Two separate `JdbcBookingRepository` instances can still connect to the same DB; two different `HttpClient`s can still call the same API; two different adapters can still reference a `static Map`. Therefore, **instance independence** is only a condition for certain kinds of isolation, not proof of data, transaction, or resource isolation.

If genuine isolation between tenants/requests is required, you must explicitly define data keys, storage locations, transactions, caches, and which stateful objects may cross which boundaries. A new instance does not substitute for these guarantees.

## 6. Scope and Lifecycle: Where Does the Sharing Boundary Begin and End?

In manual DI, scope is simply the rule expressed in the wiring code. Creating an object in `main()` and passing it to multiple services lets it live with the application; creating an object inside a per-request factory gives each request a new instance; calling a factory twice creates two graphs if the factory always calls `new` for those components.

```mermaid
flowchart TD
  App["Application composition root"] --> Config["Shared immutable config"]
  App --> ScopeA["Graph / Request A"]
  App --> ScopeB["Graph / Request B"]
  ScopeA --> StoreA["Stateful store A"]
  ScopeB --> StoreB["Stateful store B"]
  ScopeA --> Config
  ScopeB --> Config
```

In the diagram, `Config` can be shared because it contains no per-request data. The stores for A and B are created separately because the requirement is isolation. If both requests need to access the same durable data, they can use a shared storage infrastructure via appropriate adapters without needing to share the same transaction or connection instance.

Common scopes encountered when moving to a DI container:

- **Singleton in a container:** a single instance reused by the container within the container's managed scope—not by default a single instance across every JVM or every distinct container.
- **Prototype/transient:** each request for creation can yield a new instance; if injected once into a singleton, it will not automatically recreate itself on each business call.
- **Request/session scope:** instances bound to a request or session by the framework's mechanism; using them outside that scope requires an appropriate strategy.
- **Custom scope:** such as a batch job, transaction, or tenant, when the system genuinely needs a distinct wiring and reclamation policy.

Specific scope names vary across containers. **Constructor injection does not create scopes by itself**: it only states which reference an object receives upon construction. The composition root or container must decide whether to instantiate anew, cache, supply a proxy/provider when needed, and release resources according to lifecycle.

### Lifecycle of Shared Resources

For an `AutoCloseable` dependency, whoever owns its creation generally needs clear responsibility for closing it. Do not let one service arbitrarily close a shared adapter while other services are still using it. In a server application, the composition root or container can close application-scoped clients/pools during shutdown. Conversely, resources tied to a transaction should end with the transaction.

`InMemoryBookingStore` in our example does not hold sockets or connections needing `close()`. However, if `composeShared()` is run with a `HashMap`-backed store across multiple threads, this example is **not thread-safe**. Merely swapping in `ConcurrentHashMap` can make individual `Map` operations safer, but multi-step rules (check-then-write, preventing duplicate writes) still require proper atomicity design.

## 7. Common Mistakes When Reading and Wiring Graphs

### 7.1. Assuming Two Variables of the Same Type Are the Same Instance

```java
InMemoryBookingStore commandStore = new InMemoryBookingStore();
InMemoryBookingStore queryStore = new InMemoryBookingStore();
```

The two lines above create two stores despite having the same class name. If the goal is sharing, create **one** store and pass that reference to both services. The constructor `BookingCommandService(BookingWriter, Clock)` does not decide on its own whether to reuse or create anew.

### 7.2. Assuming `@Singleton` or "singleton" Means Process-Wide

A container may keep one instance **per container**; starting two separate contexts can create two separate singletons. With manual DI, a shared object within one graph lives only within that graph's boundary. Always inspect the **actual composition root, context, and scope** rather than relying solely on an annotation name.

### 7.3. Singleton Holding a Short-Lived Object

If `ReportService` lives for the entire application yet holds the `RequestContext` of the first request directly, subsequent requests risk seeing the wrong user's data. Pass request data per call or use a provider/proxy with proper scope semantics. Avoid using `static` mutable state to "simplify" things, as it can unintentionally widen the sharing boundary.

### 7.4. Recreating Dependencies Inside Business Execution

```java
final class IncorrectBookingQueryService {
    private final ObjectGraphExample.BookingReader reader =
        new ObjectGraphExample.InMemoryBookingStore();
}
```

If the command side is given a different store, the query side will not see what the command side writes. Moreover, calling `new` inside the consumer hides the creation decision and makes it hard to swap dependencies in tests. Instead, declare a constructor accepting `BookingReader`, and let the composition root choose the right instance.

### 7.5. Sharing an Instance Without Checking Thread Safety

Two services called sequentially and two services called concurrently are completely different contexts. A plain `HashMap` is unsafe under concurrent writes. Referencing the same object does not make it safe; inspect the implementation, synchronization guarantees, and business invariants.

### 7.6. Confusing In-Memory State with Durable Data

This example uses an in-memory store so that instance-dependent behavior is directly observable. If replaced with a DB, data can be shared through the storage system even when each service has its own adapter instance. In that case, instance differences mostly affect caches, connections, transactions, metrics, or configuration, and you cannot infer that reads will return empty solely from the number of `new` calls.

## 8. Selection and Verification Workflow in Projects

1. **Draw the graph with actual instances.** Do not just write `Service → Repository`; determine whether two services point to the exact same repository object.
2. **Identify which state needs to be shared.** For each dependency, ask whether consumers must see the same data/cache/state or must be isolated.
3. **Choose creation site and lifecycle.** Decide whether the instance belongs to the application, request, job, transaction, or a test graph; place creation at the matching composition root/factory.
4. **Supply dependencies via constructor.** Let business classes declare the contracts they need rather than creating or secretly grabbing global instances.
5. **Verify identity at the wiring site when needed.** `first == second` accurately checks whether two references point to the same instance; never substitute `equals`.
6. **Test behavior across boundaries.** Write via consumer A and read via consumer B, or use a recording fake; account for databases or external systems if present.
7. **Test isolation between scopes.** Spin up two graphs/requests/test fixtures to catch state leaks and verify sharing policies.
8. **Verify concurrency safety and resource closing.** Only share mutable adapters when appropriate guarantees hold; specify who closes and when.

This workflow remains the same when using Spring, Guice, or another DI container. A container can automate creating and reusing objects per declared scope, but the designer must still know **who is allowed to share state, who needs separate instances, and who owns the lifecycle**.

## 9. Self-Check Scenarios

**Scenario A — sharing within a graph:** `InvoiceWriter` and `InvoiceReader` receive the exact same `InMemoryInvoiceStore`. The writer saves `INV-1`. Can the reader see that data? Yes, provided the store reads/writes the same data inside one instance and no other condition blocks access.

**Scenario B — two creations:** `first = makeGraph()` and `second = makeGraph()`, where `makeGraph()` always creates a new store. All services inside each graph can share their internal store, but do the two graphs share a store? No, unless the factory references an external shared instance source.

**Scenario C — same database:** Two distinct repository instances connect to the same database. Can we conclude they isolate data because `repoA != repoB`? No. Distinct Java identity does not prove that external data sources or transactions are separate.

**Scenario D — request scope:** A process-wide service keeps one user's shopping cart state in a mutable field. Should such a service be shared across all requests? Not without designing state isolation; pass cart data as a parameter, separate state storage per user, or adjust scope.

**Scenario E — testing:** Two tests share a `static InMemoryBookingStore`. The first test saves `BK-001`; the second expects an empty store. What problem can occur? State leaks between tests, making results depend on execution order. Each test should create an independent fixture unless intentionally testing sharing.

**Takeaway:** In an object graph, **same type does not mean same instance**, and **same instance does not mean only one instance in the whole application**. Constructor injection lets consumers stay agnostic to this decision; the composition root chooses sharing or separate instantiation based on state, scope, and lifecycle. Testing in plain Java makes those choices visible before a DI container automates the wiring.
