# Distinguishing Passing an Object from Passing the Capability to Create One

In **Dependency Injection (DI)**, a class can receive a ready-made object to use:

```java
OrderService(OrderRepository repository)
```

Sometimes, however, the class needs the capability to **obtain or create an object when work arises**:

```java
OrderService(Supplier<OrderSession> sessions)
```

Both constructors look quite similar, yet they carry different meanings. The first supplies **an already chosen instance** at wiring time; the second supplies **an operation that can return an instance when invoked**. That operation may create a new object, reuse one, draw from a pool, or look up the instance for the current scope. Without clearly specifying how it behaves, merely seeing `Supplier<T>` or `Provider<T>` is not enough to conclude that a new object will appear.

This lesson is part of the **Factory and Provider** chapter of the **DEPENDENCY_INJECTION** module. Its goal is to distinguish passing an object from passing the capability to create/retrieve an object, understand how that choice affects **Inversion of Control (IoC)**, **constructor injection**, the **composition root**, scope, and lifecycle, and verify everything in **plain Java** before learning how a DI container implements similar mechanisms.

## 1. The Core Question: Does the Consumer Receive an Instance or a Way to Get an Instance?

Suppose `BookingService` needs a client to send notifications. There are two designs:

**A. Passing the object directly**

```java
final class BookingService {
    private final MessageSink sink;

    BookingService(MessageSink sink) {
        this.sink = java.util.Objects.requireNonNull(sink);
    }

    void confirm(String bookingId) {
        sink.send("confirmed:" + bookingId);
    }
}
```

The constructor accepts `MessageSink`. When creating the service, the composition root must **already have a reference** to the sink. Calls to `confirm(...)` use that exact reference, unless the sink itself delegates to other resources.

**B. Passing the capability to create or retrieve an object**

```java
final class BookingServiceWithSupplier {
    private final java.util.function.Supplier<MessageSink> sinks;

    BookingServiceWithSupplier(
            java.util.function.Supplier<MessageSink> sinks) {
        this.sinks = java.util.Objects.requireNonNull(sinks);
    }

    void confirm(String bookingId) {
        MessageSink sink = java.util.Objects.requireNonNull(sinks.get());
        sink.send("confirmed:" + bookingId);
    }
}
```

The constructor receives only **a function returning `MessageSink`**. The service does not yet need a sink at wiring time. Each time `confirm(...)` runs, it calls `get()` and uses the returned result.

The two snippets above only illustrate structure; `MessageSink` is a contract that will be fully defined in the practical section. **Key takeaway:** `get()` means *retrieving an object according to the supplier's rules*, not necessarily `new`.

### 1.1. Comparison Table

| Aspect | Passing an object `T` | Passing the capability to get/create `Supplier<T>` or a factory |
| --- | --- | --- |
| Value received by constructor | Reference to an instance | An object/function with an operation returning an instance |
| When consumer has `T` | When the service is constructed | When calling `get()` or a factory method |
| Stability of the reference consumer uses | Usually holds the same reference in a `final` field | Depends on the result of each factory call |
| On-demand fresh creation | Consumer does not create new ones through the `T` reference | Yes, **if** the factory is designed that way |
| Laziness | Consumer already received `T`, though `T` may lazily initialize internal resources | Can defer retrieving/creating `T` until needed |
| Scope | Decided by the composition root/container when provisioning `T` | Also decided by the composition root/container and the factory contract |
| Closing rights | Must follow `T`'s ownership contract | Must clearly specify the owner of **each returned instance** |
| Complexity | Usually simple, graph is easy to see | Adds decisions about timing and how often instances are obtained |

Therefore, **prefer passing an object directly if a stable instance is sufficient**. Pass a factory/provider only when the consumer genuinely needs control over **creation timing, creation context, creation count, or a separate per-operation lifecycle**.

## 2. `Supplier`, Factory, and Provider: Similarities and Differences

In plain Java, `java.util.function.Supplier<T>` is a functional interface with the method `T get()`. It represents an action **taking no arguments and returning a value**.

```java
java.util.function.Supplier<StringBuilder> newBuilder =
    StringBuilder::new;
StringBuilder a = newBuilder.get();
StringBuilder b = newBuilder.get();
System.out.println(a == b); // false, because this function creates a new one each call.
```

Yet with the exact same `Supplier<StringBuilder>` type, we can return the same instance:

```java
StringBuilder shared = new StringBuilder();
java.util.function.Supplier<StringBuilder> sameBuilder = () -> shared;
System.out.println(sameBuilder.get() == sameBuilder.get()); // true
```

The results differ because of **the lambda's behavior**, not because of the type name `Supplier`. A supplier can also cache after first creation, return the current object from a request scope, or return a proxy.

### A Factory Is a Creation/Retrieval Contract with Specific Semantics

A **Factory** is typically an interface or class whose method carries clearer meaning than `get()`, sometimes taking parameters to build an object suited to the context:

```java
interface ReportSessionFactory {
    ReportSession openFor(String tenantId);
}
```

This example only illustrates the contract; `ReportSession` is a hypothetical type. The name `openFor(...)` states that calling it involves opening a session for the specified tenant. If the session is a closeable resource, the contract must also specify **who is responsible for closing it** after opening.

**Provider** is a common name in DI frameworks for an object that allows retrieving a dependency when needed. For instance, APIs like `Provider<T>.get()` or `ObjectProvider<T>` can interact with scopes and the container. Those APIs have framework-specific rules; you cannot conclude from the method name alone whether a provider always creates a new instance or returns a singleton.

| Tool | Strength | What needs clarification |
| --- | --- | --- |
| `Supplier<T>` (JDK) | Small, easy to use with lambdas or method references | Is the result fresh? Who owns the result? |
| Custom factory | Clear action name, can accept parameters and declare errors | Does the factory create new ones, draw from a pool, or share? |
| DI container provider | Retrieves objects according to container configuration and scope | Scope, dependency resolution behavior, cleanup rules |
| Direct passing of `T` | Simple consumer API, easy to test | Within what scope is the instance shared? |

**Receiving a factory/provider through the constructor is still DI.** The business object does not decide which concrete implementation class to use; the composition root decides *which factory* to supply and how that factory provisions resources. However, if the service calls a global registry/service locator on its own to get a factory, dependencies can become hidden again.

## 3. Distinguishing Three Strategies Commonly Lumped Together as "Lazy"

The ability to fetch an object on demand is **not synonymous** with creating a new object on every call.

```mermaid
flowchart TD
    Consumer["Consumer calls get() / open()"]
    Consumer --> Shared["Returns existing instance"]
    Consumer --> Fresh["Creates new instance"]
    Consumer --> Cache["Initializes lazily then caches"]
    Consumer --> Pool["Borrows instance from pool or scope"]
    Shared --> A["Reuses state"]
    Fresh --> B["Has a separate lifecycle per creation"]
    Cache --> C["Created on first call; reused afterward"]
    Pool --> D["Follows pool/scope contract"]
```

- **Returning an existing instance:** `() -> sharedClient`. Even if the consumer calls it repeatedly, it may still receive the exact same reference.
- **Creating a new one each time:** `Client::new` or a factory explicitly calling `new`. Easy to establish an independent lifecycle per task, but incurs creation and cleanup costs.
- **Lazy + cache:** created only when first needed, then keeps the same instance. If multiple threads call it concurrently, synchronization/caching must be designed explicitly.
- **Pool/scope:** each call retrieves an instance according to an external policy, which may be the same or different; "borrowing" and "returning" must follow the contract.

If the application needs **one session per task**, express that as an explicit contract—such as `SessionFactory.open()` returning a new session that the caller is responsible for closing. If you only use an ambiguous `Supplier<Session>`, readers can hardly tell whether closing the result affects other consumers.

## 4. Complete Java Example: Using a Provided Sink vs. Creating a Session Per Operation

We simulate a booking notification channel. There are two usage models:

1. **`BorrowedSender` receives a `MessageSink` directly**. It uses the provided sink and **does not close** it. The external owner decides when to close.
2. **`PerOperationSender` receives a `SessionFactory`**. On each send, it asks the factory to open **a new session**, uses it, and closes the session with `try-with-resources`.

In this example, **the factory's contract explicitly commits to opening a new session**. That is an application choice, not an automatic property of every provider.

```mermaid
flowchart LR
    subgraph Direct["Passing an object"]
        Root1["Composition root"] --> Sink["Shared RecordingSink"]
        Root1 --> Borrow["BorrowedSender"]
        Borrow -->|"same instance"| Sink
    end
    subgraph Create["Passing creation capability"]
        Root2["Composition root"] --> Factory["SessionFactory"]
        Root2 --> Per["PerOperationSender"]
        Per -->|"open() on each send"| Factory
        Factory --> S1["Session #1"]
        Factory --> S2["Session #2"]
    end
```

Save all of the following code into `FactoryVsInstanceExample.java` (JDK 11 or later):

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class FactoryVsInstanceExample {
    private FactoryVsInstanceExample() {}

    // Notification consumer only needs send() capability.
    public interface MessageSink {
        void send(String message);
    }

    // Session is a resource opened for one send; caller must close.
    public interface MessageSession extends MessageSink, AutoCloseable {
        @Override
        void close();
    }

    // Factory contract in this example: each open() returns a NEW session.
    public interface SessionFactory {
        MessageSession open();
    }

    private static String confirmation(String bookingId) {
        if (bookingId == null || bookingId.trim().isEmpty()) {
            throw new IllegalArgumentException("bookingId must not be blank");
        }
        return "confirmed:" + bookingId;
    }

    public static final class BorrowedSender {
        private final MessageSink sink;

        public BorrowedSender(MessageSink sink) {
            this.sink = Objects.requireNonNull(sink, "sink");
        }

        public void send(String bookingId) {
            sink.send(confirmation(bookingId));
            // Do not call close(): the sink is managed by the provider.
        }
    }

    public static final class PerOperationSender {
        private final SessionFactory factory;

        public PerOperationSender(SessionFactory factory) {
            this.factory = Objects.requireNonNull(factory, "factory");
        }

        public void send(String bookingId) {
            // Validate before allocating a session to avoid wasted creation.
            String message = confirmation(bookingId);
            MessageSession opened =
                Objects.requireNonNull(factory.open(), "factory.open()");

            // By contract, caller owns the session returned from open().
            try (MessageSession session = opened) {
                session.send(message);
            }
        }
    }

    // Sink owned by the composition root, reusable across multiple calls.
    public static final class RecordingSink
            implements MessageSink, AutoCloseable {
        private final List<String> messages = new ArrayList<>();
        private boolean closed;
        private int closeCount;

        @Override
        public void send(String message) {
            if (closed) {
                throw new IllegalStateException("Sink is closed");
            }
            messages.add(Objects.requireNonNull(message, "message"));
        }

        public List<String> messages() {
            return List.copyOf(messages);
        }

        public boolean isClosed() {
            return closed;
        }

        public int closeCount() {
            return closeCount;
        }

        @Override
        public void close() {
            if (!closed) {
                closed = true;
                closeCount++;
            }
        }
    }

    // Each session has its own identity and closed state.
    public static final class RecordingSession implements MessageSession {
        private final int id;
        private final List<String> events;
        private boolean closed;

        private RecordingSession(int id, List<String> events) {
            this.id = id;
            this.events = events;
        }

        @Override
        public void send(String message) {
            if (closed) {
                throw new IllegalStateException("Session is closed");
            }
            events.add("send:" + id + ":" + message);
        }

        public boolean isClosed() {
            return closed;
        }

        @Override
        public void close() {
            if (!closed) {
                closed = true;
                events.add("close:" + id);
            }
        }
    }

    // Factory in this example intentionally creates a new session per open().
    public static final class RecordingSessionFactory
            implements SessionFactory {
        private final List<String> events = new ArrayList<>();
        private final List<RecordingSession> sessions = new ArrayList<>();

        @Override
        public MessageSession open() {
            int nextId = sessions.size() + 1;
            RecordingSession session =
                new RecordingSession(nextId, events);
            sessions.add(session);
            events.add("open:" + nextId);
            return session;
        }

        public int createdCount() {
            return sessions.size();
        }

        public boolean allClosed() {
            return sessions.stream().allMatch(RecordingSession::isClosed);
        }

        public List<String> events() {
            return List.copyOf(events);
        }
    }

    public static void main(String[] args) {
        // Composition root: supply an existing object.
        try (RecordingSink shared = new RecordingSink()) {
            BorrowedSender sender = new BorrowedSender(shared);
            sender.send("BK-1");
            sender.send("BK-2");
            System.out.println("Direct: " + shared.messages());
        } // Owner closes shared when the scope ends.

        // Composition root: supply capability to open a new session.
        RecordingSessionFactory sessions = new RecordingSessionFactory();
        PerOperationSender sender = new PerOperationSender(sessions);
        sender.send("BK-3");
        sender.send("BK-4");
        System.out.println("Created: " + sessions.createdCount());
        System.out.println("Events: " + sessions.events());
    }
}
```

Compile and run:

```bash
javac FactoryVsInstanceExample.java
java FactoryVsInstanceExample
```

Output:

```text
Direct: [confirmed:BK-1, confirmed:BK-2]
Created: 2
Events: [open:1, send:1:confirmed:BK-3, close:1, open:2, send:2:confirmed:BK-4, close:2]
```

When creating `BorrowedSender`, the composition root passed a concrete sink. Even though `send(...)` was called twice, **there is no command creating a new sink** inside the service. In the second model, when creating `PerOperationSender`, the composition root only passed the factory. `RecordingSessionFactory.open()` **was not called yet**; only after two sends did two distinct sessions appear, each closed at the end of its corresponding operation.

Note that `RecordingSessionFactory` stores a list of sessions solely for illustration/testing. A real factory may not keep references to every created session, instead handing over closing responsibility to the caller. The `ArrayList` and `boolean` flags in the example are used sequentially; they **are not designed to be safe for concurrent multi-threaded access**.

## 5. Verifying in Plain Java: Creation, Reuse, and Closing

To demonstrate the difference, checks must observe **creation count**, **creation timing**, **instance identity**, and **who closes**. These cannot be fully inferred merely from the constructor accepting `Supplier<T>` or `SessionFactory`.

Create `FactoryVsInstanceCheck.java` in the same directory:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.function.Supplier;

public final class FactoryVsInstanceCheck {
    public static void main(String[] args) {
        directInjectionUsesBorrowedInstance();
        factoryCreatesOnlyWhenCalledAndClosesEachSession();
        invalidInputDoesNotOpenSession();
        failureInsideSessionStillClosesIt();
        supplierDoesNotPromiseNewInstance();
        invalidDependenciesFailClearly();
        System.out.println("PASS: 6 factory/provider checks");
    }

    private static void directInjectionUsesBorrowedInstance() {
        FactoryVsInstanceExample.RecordingSink shared =
            new FactoryVsInstanceExample.RecordingSink();
        try {
            FactoryVsInstanceExample.BorrowedSender first =
                new FactoryVsInstanceExample.BorrowedSender(shared);
            FactoryVsInstanceExample.BorrowedSender second =
                new FactoryVsInstanceExample.BorrowedSender(shared);

            first.send("BK-A");
            second.send("BK-B");

            check(shared.messages().equals(
                Arrays.asList("confirmed:BK-A", "confirmed:BK-B")),
                "Both consumers must use the supplied sink");
            check(!shared.isClosed() && shared.closeCount() == 0,
                "Borrowers must not close an externally owned sink");
        } finally {
            shared.close(); // The test owns shared, so the test closes it.
        }
        check(shared.isClosed() && shared.closeCount() == 1,
            "Owner must close the shared sink once");
    }

    private static void factoryCreatesOnlyWhenCalledAndClosesEachSession() {
        FactoryVsInstanceExample.RecordingSessionFactory factory =
            new FactoryVsInstanceExample.RecordingSessionFactory();
        FactoryVsInstanceExample.PerOperationSender sender =
            new FactoryVsInstanceExample.PerOperationSender(factory);

        check(factory.createdCount() == 0,
            "Constructing sender should not open a session");
        sender.send("BK-C");
        sender.send("BK-D");

        check(factory.createdCount() == 2,
            "The defined factory contract opens one session per operation");
        check(factory.allClosed(), "Every created session must be closed");
        check(factory.events().equals(Arrays.asList(
            "open:1", "send:1:confirmed:BK-C", "close:1",
            "open:2", "send:2:confirmed:BK-D", "close:2")),
            "Wrong creation/use/cleanup sequence");
    }

    private static void invalidInputDoesNotOpenSession() {
        FactoryVsInstanceExample.RecordingSessionFactory factory =
            new FactoryVsInstanceExample.RecordingSessionFactory();
        FactoryVsInstanceExample.PerOperationSender sender =
            new FactoryVsInstanceExample.PerOperationSender(factory);
        boolean rejected = false;
        try {
            sender.send(" ");
        } catch (IllegalArgumentException expected) {
            rejected = true;
        }
        check(rejected && factory.createdCount() == 0,
            "Validation should happen before resource creation");
    }

    private static void failureInsideSessionStillClosesIt() {
        List<String> events = new ArrayList<>();
        FactoryVsInstanceExample.SessionFactory failingFactory = () ->
            new FactoryVsInstanceExample.MessageSession() {
                @Override
                public void send(String message) {
                    events.add("send");
                    throw new IllegalStateException("send failed");
                }

                @Override
                public void close() {
                    events.add("close");
                }
            };

        FactoryVsInstanceExample.PerOperationSender sender =
            new FactoryVsInstanceExample.PerOperationSender(failingFactory);
        boolean failed = false;
        try {
            sender.send("BK-FAIL");
        } catch (IllegalStateException expected) {
            failed = "send failed".equals(expected.getMessage());
        }
        check(failed && events.equals(Arrays.asList("send", "close")),
            "try-with-resources must close session after send fails");
    }

    private static void supplierDoesNotPromiseNewInstance() {
        Object shared = new Object();
        Supplier<Object> reused = () -> shared;
        Supplier<Object> fresh = Object::new;

        check(reused.get() == reused.get(),
            "This supplier intentionally reuses one instance");
        check(fresh.get() != fresh.get(),
            "This supplier intentionally creates a new instance");
    }

    private static void invalidDependenciesFailClearly() {
        boolean missingFactory = false;
        try {
            new FactoryVsInstanceExample.PerOperationSender(null);
        } catch (NullPointerException expected) {
            missingFactory = "factory".equals(expected.getMessage());
        }

        FactoryVsInstanceExample.PerOperationSender returnsNull =
            new FactoryVsInstanceExample.PerOperationSender(() -> null);
        boolean nullSession = false;
        try {
            returnsNull.send("BK-NULL");
        } catch (NullPointerException expected) {
            nullSession = "factory.open()".equals(expected.getMessage());
        }
        check(missingFactory && nullSession,
            "Missing dependency or invalid factory result must fail clearly");
    }

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }
}
```

Run:

```bash
javac FactoryVsInstanceExample.java FactoryVsInstanceCheck.java
java FactoryVsInstanceCheck
```

When all checks pass:

```text
PASS: 6 factory/provider checks
```

| Check | What it proves | Limitation |
| --- | --- | --- |
| `directInjectionUsesBorrowedInstance` | Two consumers use the supplied sink; only the owner closes | Does not test a real network client |
| `factoryCreatesOnlyWhenCalledAndClosesEachSession` | Factory does not open during service creation, opens per call, closes each session properly | Represents the factory policy **in the example** |
| `invalidInputDoesNotOpenSession` | Bad data is rejected before allocating resources | Does not test all validation rules |
| `failureInsideSessionStillClosesIt` | `try-with-resources` runs cleanup when `send` throws an error | Does not illustrate an error thrown inside `close` |
| `supplierDoesNotPromiseNewInstance` | Two suppliers of the same type have different reuse policies | Does not cover framework cache/pool/scope behavior |
| `invalidDependenciesFailClearly` | Constructor and resource acquisition detect `null` clearly | Does not validate internal adapter configuration |

The checks use `AssertionError` via `check(...)`, so they do not depend on the `-ea` flag. They verify **consumer and factory conventions**. A real adapter still needs integration tests for connection setup time, timeouts, close failures, transactions, pool limits, and thread safety.

## 6. Who Owns the Object Returned by a Factory?

This is the most important question when a factory returns something with `close()`:

- With **the direct dependency `MessageSink`**, `BorrowedSender` is granted only `send(...)` access. `RecordingSink` is created by the composition root and closed when the scope ends.
- With **the example's `SessionFactory.open()`**, the contract states that each open returns a new session that the caller must close. Thus `PerOperationSender` uses `try-with-resources` for each send.
- With **a pool or container-managed provider**, `get()` may return a resource **managed elsewhere**. You must not blindly call `close()` on the result if the contract does not assign that responsibility to the consumer.

Distinguish **the right to retrieve an instance** from **ownership of the instance**. The fact that a consumer calls `factory.open()` does not always mean the consumer owns the result; it is the **factory contract** that decides this. In section 4's code, we deliberately designed a contract transferring closing responsibility.

### 6.1. Using a Connection Pool

A `DataSource` object can be a shared dependency and injected directly:

```java
final class SqlOrderRepository {
    private final javax.sql.DataSource dataSource;

    SqlOrderRepository(javax.sql.DataSource dataSource) {
        this.dataSource = java.util.Objects.requireNonNull(dataSource);
    }

    void performWork() throws java.sql.SQLException {
        try (java.sql.Connection connection = dataSource.getConnection()) {
            // Perform SQL operations fitting the transaction here.
        }
    }
}
```

In typical `DataSource` usage, the repository **borrows the DataSource** and is responsible for calling `close()` on the acquired connection if it owns that connection's usage scope. With a pool, `connection.close()` usually returns the logical connection to the pool per the pool's contract, not necessarily closing the physical socket. The shared `DataSource` has its own lifecycle decided by the application/container owner.

**Important exception:** if the repository participates in an externally managed transaction, the connection borrow/return strategy must obey the transaction manager. Do not blindly add `getConnection()/close()` in every repository when a framework is managing another transaction scope.

### 6.2. Scope Does Not Transform Automatically When Passing a Provider

For instance, an application-lived service receives a `Supplier<RequestContext>`. If the supplier knows how to fetch the active `RequestContext`, the service can access the right context at call time. However, the supplier could also capture the first request's context and return it forever.

In both cases, **the field's data type** is still just `Supplier<RequestContext>`. You must define the scoping mechanism at the composition root/provider/container and the valid lifetime of the context. Do not use a provider to mask a dependency on a request context without designing retrieval and cleanup.

## 7. Practical Benefits and Costs

### 7.1. When Passing an Object Directly Is Appropriate

Direct passing is usually good when:

- The dependency is stable across the consumer's lifetime, such as `Clock`, an immutable formatter, or a policy holding no per-request state.
- The shared client is already designed to be concurrency-safe and has an owner managing its lifecycle.
- The consumer does not need to pick variants by input or create separate sessions.
- You want critical configuration errors to surface early at the composition root, rather than in a late execution flow.

Explicit constructor injection keeps the object graph readable: to create the service, you must provide everything it needs.

### 7.2. When Passing the Capability to Create/Retrieve Is Appropriate

A factory/provider is useful when:

- Each task needs a **new stateful object**, such as a processing session or independent unit of work.
- Dependency creation is expensive and only certain execution branches need it (**lazy**).
- Creation-time parameters are needed, such as tenant, transaction settings, or task type.
- An instance must be retrieved **according to the current scope**, rather than holding one instance forever in a long-lived service.
- The caller needs to decide precisely when to open and close a resource along an operation boundary.

These benefits carry costs: more execution paths can cause late resource creation failures, duplicate resource allocation, harder scope control, or obscured reuse policies. Therefore, do not automatically replace every `T` with `Supplier<T>` just because it seems more flexible.

## 8. Common Misconceptions and Counterexamples

### 8.1. "Calling `get()` always gives a new object"

False. `Supplier<T>` only specifies that a `get()` method exists. In plain Java, `() -> existing` returns an existing object, `Type::new` creates a new one, and a caching function can create on the first call and reuse afterward. In a DI container, scope and provider configuration determine the result.

### 8.2. "Passing an object cannot be lazy"

Inaccurate. A directly injected object can **lazily initialize its internal resources** or act as a proxy that connects only when needed. Conversely, a factory could pre-create objects and return them later. When analyzing laziness, ask **what is being deferred**: creating the reference, constructing the instance, opening the connection, or running an expensive business operation?

### 8.3. "A provider solves every scope problem"

A provider merely carries a way to retrieve an object. It does not guarantee that the returned instance matches the current request, is thread-safe, gets closed on time, or avoids leaking state across tenants. Those guarantees belong to **the actual provider and scope design**.

### 8.4. "A factory must always live inside the business service"

If the service does not need to decide **creation timing or context**, accepting a factory only lengthens the API. The composition root can call the factory to create the dependency once and inject the ready object into the service. Use a factory inside a consumer only when the consumer itself must control retrieval/instantiation per operation.

### 8.5. "Using `new` inside a factory violates DI"

No. Calling `new` in the **composition root or an appropriate factory** is precisely how manual DI wires dependencies. The problem arises when business logic directly selects concrete infrastructure implementations, because dependency creation gets mixed with business responsibilities.

### 8.6. "Closing the result of `get()` is always safe"

No. If a provider returns the same singleton to multiple consumers, the first consumer closing the singleton will break the others. If a factory returns an exclusively owned object whose contract requires the caller to close it, failing to close it causes a leak. You must know **ownership** before deciding on cleanup.

### 8.7. "A factory can hide constructor dependency cycles"

Passing a provider to defer obtaining an object can avoid a circular creation error at startup, but it does not necessarily fix an `A → B → A` design lacking clear responsibility boundaries. If two services still call back and forth in hard-to-control ways, consider separating responsibilities, reorganizing control flow, or using events where appropriate. A provider does not automatically turn a business cycle into a sound design.

## 9. Process for Choosing Injection Strategy in a Project

1. **Identify the capability the consumer actually needs.** For example, sending one notification or opening a sending session per task?
2. **Ask whether a new instance is needed.** If the same stable instance suffices, inject `T` directly.
3. **If on-demand retrieval is needed, specify the result of `get()/open()`.** Does it create new instances, use a cache, draw from a pool, or look up the current scope? How many instances per call?
4. **Pick the simplest contract.** Use `Supplier<T>` for parameterless retrieval when semantics are clear; use a named/parameterized factory when creation requires specific policies.
5. **State lifecycle responsibilities clearly.** Is the returned object borrowed or owned? Who calls `close()`? How long must the resource live?
6. **Place implementation creation in the composition root or appropriate factory.** The consumer knows only the interface/capability it needs.
7. **Test at two levels.** Test the consumer with a fake factory recording calls; test the real factory or adapter with test resources and verify cleanup.
8. **Check scope and concurrency.** Do not share mutable state unintentionally; do not use closed resources; distinguish per-request factories from factories held inside a singleton.

### Self-Check Scenario

An order processing application has an application-lived `OrderService` and a `UnitOfWork` representing a transaction. Each `placeOrder(...)` call needs to open a new `UnitOfWork`, execute multiple steps within the same transaction, and then commit/rollback and close.

Answer for yourself:

1. Should you pass **a fixed `UnitOfWork`** or **a `UnitOfWorkFactory`** into the service? Why?
2. Which semantics should the factory method have: generic `get()`, `open()`, or `beginTransaction()`?
3. Who is responsible for closing the transaction if business logic throws an exception?
4. If the actual factory returned the same `UnitOfWork` across multiple requests, what could go wrong?
5. What events should a plain Java unit test record to prove `open → work → commit/rollback → close` follows the business policy?

Suggested direction: a factory with an `open()` contract creates **a separate unit of work per operation**, which the consumer uses and closes within the right scope. The transaction manager must clearly specify when to commit, rollback, and dispose. Use an event-recording fake to verify order and error branches; use integration tests to verify real transactions. If transactions are managed by a framework, follow the framework's lifecycle contract before manually creating or closing resources.

**Remember:** **Injecting an object** supplies an already chosen instance; **injecting the capability to create/retrieve an object** supplies a way to access an instance when needed. The capability to obtain an object does not inherently promise fresh creation, laziness, singleton sharing, or automatic cleanup. It is the **factory/provider contract, composition root, scope, and ownership** that determine those behaviors. Understanding this distinction clearly is the foundation for using manual DI properly and transitioning to a DI container while keeping graphs, resources, and tests under control.
