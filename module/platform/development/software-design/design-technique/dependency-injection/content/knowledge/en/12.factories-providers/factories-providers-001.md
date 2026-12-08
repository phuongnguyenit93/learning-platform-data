# When to Defer or Repeat Dependency Creation

## 1. When Is Regular Constructor Injection Appropriate?

In **Dependency Injection (DI)**, a consuming class receives its dependencies from the outside; the wiring layer selects implementations, creates objects, and manages their lifecycles. In plain Java, a common approach is to create all dependencies up front at the **composition root** and pass them via the constructor:

~~~java
PaymentGateway gateway = new BankPaymentGateway(config);
OrderService orders = new OrderService(gateway);
~~~

This snippet is illustrative: the types are hypothetical application components. This design is easy to understand when `OrderService` always needs the gateway, the gateway is shared throughout the service's lifetime, and creating objects at startup is appropriate.

However, there are other requirements:

- A report is exported only when a user requests it; there is no need to open a file or prepare an export session right at startup.
- Each report export must use **a separate session**, and that session must be closed afterward.
- A search index is expensive to build and is only used by a small subset of features; it can **wait until first use** and then retain the result.
- A task needs an object created using data known only when the task starts, such as `reportId`, tenant, or file name.
- A long-lived service needs to obtain an object valid in the **current scope**; holding onto an instance from a past request directly would violate its lifecycle.

In such cases, instead of immediately injecting **an already created product**, we can inject a **factory** or **provider** to obtain the product at the appropriate time. This is still DI: the business class is provided with a mechanism to create/obtain dependencies from the outside, while construction details remain elsewhere.

Two important reasons should be distinguished:

1. **Defer:** do not create immediately; create only when actually needed.
2. **Repeat:** create a new instance for each call, request, or task, in order to isolate state and lifecycle.

Both reasons can appear together, but they are not synonymous: a lazily created dependency may be created **only once**, whereas a factory may create **each time**.

## 2. How Do Factory, Provider, Supplier, and Lazy Initialization Differ?

The name does not determine the behavior. Each API's contract tells you whether `get()` or `create()` returns the same instance or a new instance.

| Mechanism | Typical meaning | Example | What must be specified |
| --- | --- | --- | --- |
| **Direct constructor injection** | Receives an already created dependency | `new OrderService(gateway)` | Who creates/closes the gateway, usage scope |
| **Factory** | Requests object creation with parameters when needed | `factory.open(reportId)` | Whether a new one is created each time, who owns the product |
| **Provider** | Requests a currently appropriate object | `provider.get()` | Whether it caches, which scope the instance belongs to, whether it can return `null` |
| **JDK's `Supplier<T>`** | Zero-argument function contract returning `T` | `supplier.get()` | The JDK **does not promise** fresh creation, laziness, or memoization |
| **Lazy initialization** | Defers creation until first need | `lazyIndex.get()` | Whether subsequent calls reuse it, thread safety, and error handling |
| **Object pool** | Borrows and returns managed resources | `pool.acquire()` | Must be released on time; do not confuse with a factory creating new objects |

`Supplier<T>` is a simple Java functional interface that can be used to **represent** a factory, provider, or lazy access. The `Supplier<T>` type itself says nothing about how many times or when creation occurs. For example:

~~~java
Supplier<Worker> alwaysNew = Worker::new;  // Each get() creates a Worker.
Worker one = new Worker();
Supplier<Worker> alwaysSame = () -> one;   // Each get() returns the same reference.
~~~

These are two illustrative expressions, assuming the `Worker` type is defined and `java.util.function.Supplier` is imported. The same `get()` signature, yet completely different scoping behavior.

**A design rule:** when there are lifecycle requirements or runtime parameters, a dedicated interface like `ExportSessionFactory.open(reportId)` usually expresses intent more accurately than `Supplier<ExportSession>`, because the signature itself states **the data needed to create the product**.

## 3. Signs You Should Defer Dependency Creation

Deferral is useful when all or several of the following are true:

- **Object creation is expensive:** it requires reading large configurations, building an index, preparing a processing engine, or setting up resources.
- **Not every execution path uses it:** the feature is called only occasionally; eager creation increases startup cost without delivering immediate value.
- **Parameters are known only at runtime:** tenant, file, export format, language, or task details are not yet available at the composition root.
- **It must wait for a scope to exist:** a per-request dependency cannot be validly resolved at startup.
- **You want to isolate failable parts from startup:** an optional feature can report an error when the user actually invokes it, rather than preventing the entire application from starting.

However, deferral is not always better. It can **shift configuration errors** from startup to the first request, increase first-request latency, and make failures appear less predictable. If a dependency is mandatory for the application to serve traffic, initializing and validating it at startup is usually easier to operate.

Do not use laziness just to replace every `new` call with `Supplier`. When a dependency is cheap, always used, and shares the same lifecycle as the service, direct constructor injection is usually clearer.

## 4. Signs You Should Recreate a Dependency Per Operation

Repeating object creation is especially necessary when each task has **independent state**:

| Case | Why not keep the same instance? | Appropriate provisioning approach |
| --- | --- | --- |
| File/report export session | Target file and write state differ; session must close after each export | Factory `open(reportId)`, caller closes session |
| Transaction/unit of work | Transaction belongs to exactly one task and must not be reused after commit/rollback | Factory or request scope |
| Decoder with its own mutable buffer | Data processed by one task could affect another task | New instance per task |
| Per-request authentication context | Context expires when the request ends | Method parameter, request factory, or scoped provider |
| Generator needing configuration that varies per call | Parameters are available only at runtime | Factory accepting runtime parameters |

If the input data is just a number or a simple value object, there is no need to create a new dependency: it can be passed **directly as a method parameter**. A factory is appropriate when creating an **object with its own behavior/lifecycle** needs to be abstracted.

## 5. Runnable Example: A Factory Creating a New Report Export Session Each Time

Suppose `ReportService` is responsible for report export rules, while `ExportSession` represents a closeable export session. One session serves **one report**. `ReportService` may live for the lifetime of the application, but it does not store an open `ExportSession` in a field.

Design:

~~~mermaid
flowchart TD
    Root["Composition root: App.main()"] -->|"injected once"| Service["Long-lived ReportService"]
    Root -->|"creates"| Factory["ExportSessionFactory"]
    Service -->|"holds reference"| Factory
    Service -->|"export A: open(A)"| A["ExportSession A"]
    Service -->|"export B: open(B)"| B["ExportSession B"]
    Factory -.->|"creates separately"| A
    Factory -.->|"creates separately"| B
    A -->|"write / close"| EndA["End of task A"]
    B -->|"write / close"| EndB["End of task B"]
~~~

Save the following program as **`FactoryProviderDemo.java`** (Java 11 or later):

~~~java
import java.util.Objects;

public final class FactoryProviderDemo {

    // Product with a single-export lifecycle.
    public interface ExportSession extends AutoCloseable {
        void writeLine(String line);

        @Override
        void close();
    }

    // Contract for creating a new session using data known only at runtime.
    @FunctionalInterface
    public interface ExportSessionFactory {
        ExportSession open(String reportId);
    }

    public static final class ConsoleExportSession implements ExportSession {
        private final String reportId;
        private boolean closed;

        public ConsoleExportSession(String reportId) {
            this.reportId = Objects.requireNonNull(reportId, "reportId");
            System.out.println("OPEN " + reportId);
        }

        @Override
        public void writeLine(String line) {
            if (closed) {
                throw new IllegalStateException("Session already closed");
            }
            System.out.println("WRITE " + reportId + ": " + line);
        }

        @Override
        public void close() {
            if (!closed) {
                closed = true;
                System.out.println("CLOSE " + reportId);
            }
        }
    }

    public static final class ReportService {
        private final ExportSessionFactory sessions;

        public ReportService(ExportSessionFactory sessions) {
            this.sessions = Objects.requireNonNull(sessions, "sessions");
        }

        public void export(String reportId, String line) {
            // Validate before creating the product and performing side effects.
            if (reportId == null || !reportId.matches("[A-Z0-9-]+")) {
                throw new IllegalArgumentException("Invalid reportId");
            }
            if (line == null || line.isBlank()) {
                throw new IllegalArgumentException("Invalid report line");
            }

            // Each export() opens a separate session and closes it within scope.
            try (ExportSession session = Objects.requireNonNull(
                    sessions.open(reportId), "factory returned null")) {
                session.writeLine(line);
            }
        }
    }

    public static void main(String[] args) {
        // Composition root chooses how sessions are created.
        ExportSessionFactory factory = ConsoleExportSession::new;
        ReportService reports = new ReportService(factory);

        reports.export("R-001", "Revenue: 100");
        reports.export("R-002", "Revenue: 200");
    }
}
~~~

Run in the directory containing the file:

~~~bash
javac FactoryProviderDemo.java
java FactoryProviderDemo
~~~

Output:

~~~text
OPEN R-001
WRITE R-001: Revenue: 100
CLOSE R-001
OPEN R-002
WRITE R-002: Revenue: 200
CLOSE R-002
~~~

**What changed compared to injecting the product directly?** `ReportService`'s constructor accepts **a long-lived factory**, rather than an already open export session. On each `export()`, the service asks the factory to open a new session with the current task's `reportId`. `try-with-resources` guarantees `close()` is called on block exit, even if writing fails.

In the example, `ConsoleExportSession` only prints to the console and uses `close()` for illustration. When replaced with a real file-writing adapter, `writeLine` and `close` may declare `throws IOException`; in that case the service must propagate or handle the exception according to the business contract. The key point is **who provides the session, who uses it, and who is responsible for closing it**.

### What Does the Factory Own?

The factory **decides how to create** the session, but under the example's contract, the service **owns the returned session** until the end of the call and must close it. The factory itself may use shared resources such as configuration or a connection pool; those resources may be owned by the composition root.

If opening a session takes multiple steps and an intermediate step fails, **the factory must clean up the resources it already opened before failing to hand off**. The caller can only close the product after the factory has actually returned it.

## 6. Testing a Factory: Created on Time, Created Separately, and Always Closed

DI enables testing without opening files or using a mocking framework. We replace the factory with a fake that records each opened session. The test should prove:

1. `ReportService`'s constructor does not create a session.
2. Invalid input is rejected before calling the factory.
3. Two valid exports create **two distinct sessions** and close each one.
4. If writing throws an exception, the corresponding session **is still closed**.

Save the following as **`FactoryProviderDemoTest.java`** next to the main file:

~~~java
import java.util.ArrayList;
import java.util.List;

public final class FactoryProviderDemoTest {

    static final class RecordingFactory
            implements FactoryProviderDemo.ExportSessionFactory {
        final List<RecordingSession> created = new ArrayList<>();
        boolean nextWriteFails;

        @Override
        public FactoryProviderDemo.ExportSession open(String reportId) {
            RecordingSession session =
                    new RecordingSession(reportId, nextWriteFails);
            nextWriteFails = false;
            created.add(session);
            return session;
        }
    }

    static final class RecordingSession
            implements FactoryProviderDemo.ExportSession {
        final String reportId;
        final boolean failOnWrite;
        boolean closed;
        int writes;

        RecordingSession(String reportId, boolean failOnWrite) {
            this.reportId = reportId;
            this.failOnWrite = failOnWrite;
        }

        @Override
        public void writeLine(String line) {
            if (failOnWrite) {
                throw new IllegalStateException("Simulated write failure");
            }
            writes++;
        }

        @Override
        public void close() {
            closed = true;
        }
    }

    static void check(boolean actual, String message) {
        if (!actual) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        RecordingFactory factory = new RecordingFactory();
        FactoryProviderDemo.ReportService service =
                new FactoryProviderDemo.ReportService(factory);

        check(factory.created.isEmpty(), "Constructor must not open a session");

        try {
            service.export("bad id", "Data line");
            throw new AssertionError("Should reject reportId");
        } catch (IllegalArgumentException expected) {
            check(factory.created.isEmpty(),
                    "Invalid input must not call factory");
        }

        service.export("R-001", "First line");
        service.export("R-002", "Second line");

        check(factory.created.size() == 2, "Must open two sessions");
        RecordingSession first = factory.created.get(0);
        RecordingSession second = factory.created.get(1);
        check(first != second, "Two exports must use two separate sessions");
        check(first.closed && second.closed, "Each session must be closed");
        check(first.writes == 1 && second.writes == 1,
                "Each session must write one line");
        check("R-001".equals(first.reportId), "Wrong parameter for first session");
        check("R-002".equals(second.reportId), "Wrong parameter for second session");

        factory.nextWriteFails = true;
        try {
            service.export("R-003", "Line that will fail");
            throw new AssertionError("Should report write error");
        } catch (IllegalStateException expected) {
            check(factory.created.size() == 3, "Must create third session");
            check(factory.created.get(2).closed,
                    "Failed session must still be closed");
        }

        System.out.println("All tests passed.");
    }
}
~~~

Run:

~~~bash
javac FactoryProviderDemo.java FactoryProviderDemoTest.java
java FactoryProviderDemoTest
~~~

The test fake has no operating system resources, so it can record creation counts, behavior, and closing timing without depending on network connections or per-OS file locking behavior. In a real project, you should also test the I/O adapter and the case where **the factory throws an error before returning the product** to verify internal factory cleanup rules.

## 7. Lazy Initialization: Create Late, but Only Once

The need for "do not create immediately" **does not necessarily mean "create a new one every time"**. A large search index can be built upon receiving the first query, and then **the same instance can be reused** for subsequent queries.

The plain Java code below uses `Supplier<T>`, a memoizing wrapper class, and a consuming service. Save as **`LazyCatalogDemo.java`**:

~~~java
import java.util.List;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Supplier;

public final class LazyCatalogDemo {

    public static final class CatalogIndex {
        private final List<String> entries;

        CatalogIndex(List<String> entries) {
            // Make a copy so data cannot be mutated through the original reference.
            this.entries = List.copyOf(entries);
        }

        String find(String keyword) {
            return entries.stream()
                    .filter(item -> item.contains(keyword))
                    .findFirst()
                    .orElse("Not found");
        }
    }

    // Memoization: lazily create once and cache the result.
    public static final class LazyCatalogProvider
            implements Supplier<CatalogIndex> {
        private final Supplier<CatalogIndex> initializer;
        private CatalogIndex cached;

        LazyCatalogProvider(Supplier<CatalogIndex> initializer) {
            this.initializer =
                    Objects.requireNonNull(initializer, "initializer");
        }

        @Override
        public synchronized CatalogIndex get() {
            if (cached == null) {
                cached = Objects.requireNonNull(
                        initializer.get(), "initializer returned null");
            }
            return cached;
        }
    }

    public static final class SearchService {
        private final Supplier<CatalogIndex> index;

        SearchService(Supplier<CatalogIndex> index) {
            this.index = Objects.requireNonNull(index, "index");
            // Do not call index.get() in the constructor.
        }

        String search(String keyword) {
            if (keyword == null || keyword.isBlank()) {
                throw new IllegalArgumentException("Invalid keyword");
            }
            return index.get().find(keyword);
        }
    }

    public static void main(String[] args) {
        AtomicInteger buildCount = new AtomicInteger();
        Supplier<CatalogIndex> lazyIndex = new LazyCatalogProvider(() -> {
            buildCount.incrementAndGet();
            return new CatalogIndex(List.of(
                    "Dependency Injection", "Composition Root", "Scope"));
        });

        SearchService search = new SearchService(lazyIndex);
        System.out.println("Before search: " + buildCount.get());
        System.out.println(search.search("Dependency"));
        System.out.println(search.search("Scope"));
        System.out.println("After two searches: " + buildCount.get());
    }
}
~~~

Run:

~~~bash
javac LazyCatalogDemo.java
java LazyCatalogDemo
~~~

Output:

~~~text
Before search: 0
Dependency Injection
Scope
After two searches: 1
~~~

Notice the exact distinction:

- `SearchService` is created before `CatalogIndex` exists.
- `index.get()` is called only when handling a query.
- `LazyCatalogProvider` caches the index once created, so **two `get()` calls return the same instance**.
- This implementation synchronizes `get()` to prevent two threads from initializing the index concurrently, but the shared instance itself must still be safe for concurrent calls. For example, `CatalogIndex` is immutable, so it fits this usage.
- If `initializer.get()` throws an error, `cached` remains `null` and the next `get()` will **retry**; this is a failure policy that must be decided explicitly, not the universal behavior of every lazy provider.

For `AutoCloseable` objects, memoization alone is not enough: the owner of the provider must track whether the object has been initialized and close it when its lifecycle ends, with corresponding synchronization. Never assume the garbage collector will close resources in time.

### Do Not Automatically Call `get()` in the Constructor

If you write:

~~~java
SearchService(Supplier<CatalogIndex> index) {
    this.index = Objects.requireNonNull(index, "index");
    CatalogIndex eager = index.get(); // Defeats the goal of lazy creation.
}
~~~

then even though the constructor accepts a provider, the product is still created immediately. Whether creation is deferred depends on **when the create/get method is called**, not on the data type's name.

## 8. Scoped Provider: Obtaining the Right Object at Usage Time

A provider might neither create a new instance nor hold a single unique instance. In a system with a request scope, the meaning of `get()` can be: **return the object belonging to the active request**.

Suppose an application-lived service wants to access the current request's context. If it stores an actual `RequestContext` in a field at startup or during the first request, the service holds short-lived state for too long (captive dependency). A scoped provider can handle **resolving at the right moment** in an ecosystem that supports it.

~~~java
// Contract sketch; types are defined by the application.
interface CurrentRequestProvider {
    RequestContext current();
}

final class AuditService {
    private final CurrentRequestProvider requestProvider;

    AuditService(CurrentRequestProvider requestProvider) {
        this.requestProvider = requestProvider;
    }

    void recordAction(String action) {
        RequestContext request = requestProvider.current();
        audit(request.actorId(), action);
        // Do not store request in a field.
    }

    private void audit(String actorId, String action) {
        // Record the event.
    }
}
~~~

This is a code sketch to explain the API, not a standalone program: `RequestContext` and the corresponding scope resolution environment must be defined.

**Mandatory condition:** an active scope must exist when calling `current()`, and the result must not be retained after the scope ends. If the service is invoked in asynchronous work on another thread, it must follow the application's context propagation mechanism; the provider does not automatically keep an old request alive.

When request data can be passed directly into a method, **method injection** is often clearer:

~~~java
void recordAction(RequestContext request, String action) {
    audit(request.actorId(), action);
}
~~~

Do not create a provider just to hide a parameter that could simply be passed through the API. A provider is valuable when dependency resolution genuinely needs to be deferred or depends on a managed scope.

## 9. Ownership: Creating, Borrowing, Using, and Closing Are Different

A factory/provider makes **when a dependency is created or retrieved** flexible, but it does not automatically decide **ownership**. The contract must specify whether the returned object needs to be closed and who closes it.

| Contract | Who usually closes the product? | Example |
| --- | --- | --- |
| `factory.open(reportId)` creates a separate session each time | Caller receives the session and closes it after the task | `try (ExportSession s = factory.open(id))` |
| `provider.get()` returns an application-managed singleton | Composition root/container owns the singleton | Service only borrows it for use |
| Scoped provider returns the context of the current request | Request boundary or scope manager | Service must not close the context arbitrarily |
| Factory returns a pure object holding no resources | No close operation | New calculator for each configuration |
| Pool returns a resource for a borrowing session | Caller releases back to pool; pool is closed at app shutdown | JDBC connection from a pool |

Two points to remember:

**First, creating a new object does not automatically imply ownership.** For example, a pool may physically create a new connection yet return to the caller an object that must be **returned to the pool**, not destroy the pool.

**Second, a provider may hold long-lived resources.** If a provider lazily creates a client with a socket and caches that client, the provider or lifecycle manager must know to close the client when the application stops.

If a factory creates a product in multiple steps and fails before returning it, **the factory must clean up what it already created**. Once the caller has successfully received the resource, the caller closes it according to the contract. With multiple resources, preserve the primary exception and suppressed exceptions when cleanup fails, avoiding leaking other resources.

## 10. Scope, Concurrency, and Error-Prone Lifecycle Edges

Injecting a factory into a singleton is often reasonable because the factory can live with the application while the product lives for a single request. Yet a sound design still requires several conditions:

**A new product for each task.** If a factory keeps one mutable instance and returns it to all requests, naming the method `create()` does not protect against state mixing. You can write a test verifying that two `open()` calls return two different references when that is the contract.

**The product must not escape its valid scope.** If you open an `ExportSession` inside `try-with-resources` and hand it to a lambda running in the background after the block exits, the task will use a closed session. For asynchronous processing, have the task **open and close** its own resource, or pass independent data and create the session within the worker's scope.

**A shared factory may hold state.** Creating new instances does not make the factory itself thread-safe; counters, caches, or mutable collections inside the factory require control under concurrent calls.

**One-time lazy initialization needs proper synchronization.** Two concurrent requests asking for the index can cause double initialization if memoization is not thread-safe. `LazyCatalogProvider` above uses `synchronized` for illustration; in an application with high cost, evaluate contention, cancellation, retry, and shutdown.

**Shutdown order must match the dependency graph.** Stop accepting new tasks, wait for in-flight tasks using products to finish, close any remaining owned sessions, and then close shared resources. A factory should not create new products once the system has transitioned to stopping state if the contract forbids it.

~~~mermaid
sequenceDiagram
    participant R as Request
    participant S as Long-lived ReportService
    participant F as ExportSessionFactory
    participant E as Separate ExportSession
    R->>S: export(reportId, data)
    S->>S: validate data
    S->>F: open(reportId)
    F-->>S: session E
    S->>E: writeLine(data)
    S->>E: close()
    S-->>R: complete or report error
    Note over S,F: Factory and service continue living for the next request
~~~

## 11. Common Mistakes

| Practice | Problem | Fix |
| --- | --- | --- |
| Pre-injecting an `ExportSession` into a singleton `ReportService` | One session gets reused across tasks or after closing | Inject a factory, create/close per export |
| Declaring `Supplier<T>` but calling `get()` immediately in the constructor | Effectively still eager | Resolve only when actually needed |
| Assuming a provider always creates a new object | Some providers cache or return scoped objects | Clarify and test the `get()` contract |
| Assuming a factory is always "lazy once" | A factory may create a new object every time | Name clearly (`createNew`, `open`) or use a memoizing provider |
| Injecting the entire DI container to call `getBean(...)` everywhere | Dependencies become hidden; business logic knows the container | Inject specialized, strongly typed factories/providers |
| Returning a generic `Object create(String type)` interface | Loses static contract, prone to casting and runtime errors | Use a factory expressing concrete product and parameter types |
| Factory opens a resource then fails without cleanup | Resource leak on partial initialization | Factory is responsible for rolling back partial creation |
| Singleton caches a request-scoped product | Captive dependency, stale request data | Resolve within scope and use short-lived, or use method injection |
| Creating a new connection pool per request | Expensive, can exhaust resources | One app-scoped pool; connections borrowed per request |
| Creating a new instance of every stateless helper | Unnecessary complexity and allocation | Use a shared instance or inject directly |
| Using a provider to patch over a dependency cycle | Hides cyclic relationship; errors may surface at runtime | Redesign responsibilities, coordinator, or abstraction |
| Not specifying whether the caller closes the product | Closed too early or never closed | Explicitly document ownership in the factory contract |

A factory is an **intentional design boundary**, not a mechanism to replace every constructor across the whole system. An unusually large number of factories can also signal a service doing too much or using providers like a service locator.

## 12. From Plain Java to a DI Container

In plain Java, we can already:

- Inject a factory via the constructor.
- Pass runtime parameters when invoking the factory.
- Create new instances per task.
- Use `try-with-resources` to close resources.
- Build a lazy provider with caching and synchronization rules.
- Test creation, usage, and closing with fakes without needing a framework.

A DI container may support declaring factory methods, providers, scopes, lazy beans, or proxies. However, **annotation names and dependency resolution behavior are not uniform across containers**. You must clarify: whether `get()` returns a singleton, a request-scoped object, or a new instance; who decides closing; and whether errors appear at startup or on first use.

When moving to a container, the most important part remains **design policy**: which lifecycle is valid for the product, how long the factory/provider lives, when creation must occur, who reclaims resources on error, and in what order they are released at shutdown. The container helps enforce those policies; it does not infer them from every constructor.

## 13. Self-Assessment Questions and Exercises

**Exercise 1 — Identify why a factory is needed.** Consider `EmailService`, which always shares a single HTTP client, but each email must have its own mutable `MessageBuilder`. Which component should be injected directly, and which needs a factory? Sketch the constructor, the `send` method, and the wiring point in `main`.

**Exercise 2 — Verify exact lazy behavior.** Modify `LazyCatalogProvider` so that the first initialization throws an exception. Determine what the next `get()` call will do with the current implementation. Then discuss an alternative policy: caching the failure and not retrying. Which policy makes more sense if the error comes from a fixed configuration issue? What if it comes from a transient network error?

**Exercise 3 — Resource lifecycle.** Replace `ConsoleExportSession` with a real file-writing session using `BufferedWriter`. Design a contract that throws `IOException`, ensuring the session is closed even if writing fails; simulate the factory failing after already opening a first resource.

**Exercise 4 — Scoped provider.** A singleton `AuditService` needs the actor of the current request. Compare passing `RequestContext` as a method parameter with injecting `CurrentRequestProvider`. Identify where the scope closes and what conditions prevent the provider from resolving, such as a task running outside a request.

**Exercise 5 — Trace the graph.** Draw the object graph for `ReportService → ExportSessionFactory → ExportSession` and `ReportService → Supplier<CatalogIndex> → CatalogIndex`. Note the creation order, the number of instances after three tasks, who owns each node, and who closes each node.

You can choose a design with three questions: **Does the dependency need to exist immediately? Does each usage need the same instance or an independent one? Who manages the scope and closes the provisioned resource?** If those three answers are clear, choosing between constructor injection, factory, provider, or lazy initialization becomes a reasoned decision in Dependency Injection, well before needing a DI container.
