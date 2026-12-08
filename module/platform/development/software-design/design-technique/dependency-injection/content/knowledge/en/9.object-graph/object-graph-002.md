# Dependency Construction Order and Initialization Completion Conditions

## 1. What Is an Object Graph and Why Does Construction Order Matter?

In **Dependency Injection (DI)**, an object receives its dependencies through its constructor or methods, while object creation and wiring are organized outside the object. The set of objects and the dependency relationships between them is called an **object graph**.

Consider an order intake flow:

- `OrderController` accepts the incoming request.
- `OrderService` executes business rules.
- `OrderPolicy` validates order conditions.
- `OrderStore` persists data.
- `AuditLog` records events.

`OrderController` cannot be constructed according to its contract without `OrderService`; `OrderService` in turn needs `OrderPolicy`, `OrderStore`, and `AuditLog`. Therefore, **wiring order must follow the dependency relationships**: build the required objects before passing them to the object that uses them.

This lesson belongs to the **Object Graph** chapter of the **DEPENDENCY_INJECTION** module. The goal is to build the graph in plain Java, know when initialization is considered complete, handle mid-construction failures, and identify the point where the application is ready to hand over to callers, before considering automation with a DI container.

**A fundamental rule:** if `A` receives `B` via its constructor, `B` must be available before calling `A`'s constructor. However, the fact that a dependency has finished being created **does not mean** it is guaranteed to keep working properly when used later; those are two different guarantees.

## 2. Reading a Dependency Graph: Nodes, Edges, Arrow Direction

In the model used in this lesson:

- A **node** is an object or component that needs to be initialized.
- An **edge `A → B`** means *A depends on B*, i.e., A needs B in order to be constructed or perform its behavior.
- A **dependency path** represents the layers that must be prepared before the upper object can be built.

For example:

~~~mermaid
flowchart TB
    Controller["OrderController"] --> Service["OrderService"]
    Service --> Policy["OrderPolicy"]
    Service --> Store["FileOrderStore"]
    Service --> Audit["FileAuditLog"]
    Store --> WriterA["BufferedWriter: orders.csv"]
    Audit --> WriterB["BufferedWriter: events.log"]
~~~

The graph uses the **"consumer → dependency" direction**. Accordingly, when interpreting **construction order**, we walk from the nodes at the end of the dependency path upward: open writers, build adapters, create policy, create service, and finally create controller.

Note that not every pair of nodes has an ordering relationship. For instance, `OrderPolicy` and `FileOrderStore` are independent of each other and can be created in either order, as long as both exist before `OrderService` is created.

Do not confuse a **type-level dependency graph** with **live instances**: the same `OrderStore` interface can be implemented by multiple adapters, and the same instance can be shared across multiple services. The runtime graph must accurately reflect which objects are **created, shared, and lifecycle-owned**.

## 3. A Valid Order Is a Topological Order, Not Necessarily One Fixed List

When a directed graph **contains no cycles** (Directed Acyclic Graph – DAG), it can be constructed in **topological order**: every direct dependency must be created before the component that uses it.

For the diagram above, one valid order is:

1. Validate input configuration and create `OrderPolicy`.
2. Open the writer for `orders.csv` and create `FileOrderStore`.
3. Open the writer for `events.log` and create `FileAuditLog`.
4. Create `OrderService` by passing the three ready dependencies.
5. Create `OrderController` by passing `OrderService`.
6. Return a complete `ApplicationGraph` to the application startup code.

If steps 2 and 3 are swapped, the order remains valid because the two branches are independent. What matters is preserving the condition **"a dependency is already available before calling a constructor that needs it."**

~~~mermaid
flowchart LR
    Config["Valid configuration"] --> Policy["Policy"]
    Config --> Resources["I/O resources"]
    Resources --> Adapters["Store + Audit"]
    Policy --> Service["OrderService"]
    Adapters --> Service
    Service --> Controller["OrderController"]
    Controller --> Graph["Published ApplicationGraph"]
~~~

Topological sorting algorithms commonly appear in build tools, schedulers, or DI containers. In **manual wiring**, you do not need to write an algorithm yourself: the sequence of `new` statements at the composition root already represents the construction order. As the system grows, diagrams and factory method structure help readers verify this order.

### Two Bugs That Appear When Ignoring the Graph

**Missing dependency:** a constructor receives `null` or an invalid reference just to get past a compile error. The real failure gets deferred from startup to request handling time.

**Duplicating a shared component:** two branches each instantiate their own client or pool even though the configuration requires a single shared instance. The graph still builds, but it wastes resources, causes cache drift, or fragments state.

Thus, topological order is a **necessary condition for wiring**, while choosing the right instance and scope is an additional design decision.

## 4. When Are an Object, a Graph, and an Application Considered "Initialized"?

Three levels of "completion" should be distinguished:

| Level | Completion condition | What is **not** yet guaranteed |
| --- | --- | --- |
| **A single object** | Constructor or factory returns normally; internal invariants are validated | That external systems will not fail in the future |
| **Object graph** | All required dependencies are supplied; entry points are created; graph-owned resources have a cleanup plan; no half-built object is published | That the system is definitely fit to serve live traffic |
| **Application ready to serve** | In addition to a complete graph, required startup conditions are met (e.g., configuration, schema, required resource reachability) | That every subsequent request will succeed |

At the object level, constructors should **fail fast** if a required dependency is missing:

~~~java
this.store = java.util.Objects.requireNonNull(store, "store");
this.policy = java.util.Objects.requireNonNull(policy, "policy");
~~~

At the graph level, a factory should **return a result only after all required branches have been wired successfully**. Never let another module grab half a graph and continue configuring it arbitrarily with setters. If a resource was opened and a later step fails, the graph is incomplete and previously opened resources must be closed.

At the application level, "object graph initialized" and **readiness** are two separate concepts. For example, finishing the creation of an HTTP client does not prove the remote endpoint will still be alive on the next request. A startup connectivity check can be useful if the application **truly must refuse to start when an external dependency is unavailable**, but network health can still change after the check. Avoid putting heavy I/O and complex retry loops inside every constructor.

### Avoid Publishing Partially Constructed Objects

Do not call methods on other classes that might retain a reference to `this` from inside a constructor before invariants are established, do not register callbacks that run immediately, and do not start threads holding `this` prematurely. Doing so can expose incomplete state to other code.

A static factory is a good tool when building an object graph takes multiple steps:

~~~java
ApplicationGraph graph = ApplicationGraph.start(config);
// Only here does the caller receive a fully wired graph.
~~~

Protecting complete publication also relates to multithreading: if a graph is shared across threads, the application must still use appropriate **safe publication**. `final` fields and proper constructors protect initialization state, but they do not make all mutable state or resource closing thread-safe.

## 5. Complete Example: Building the Graph in Plain Java

This example uses **Java 11 or later** and requires no Spring or container. Two adapters write to files; `OrderPolicy` validates data; `OrderService` implements business logic; `OrderController` is the external entry point. `ApplicationGraph` acts as the composition root and manages resource lifecycles.

Save the entire following snippet as `ObjectGraphDemo.java`:

~~~java
import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.nio.file.StandardOpenOption;
import java.util.Objects;

public final class ObjectGraphDemo {
    public interface OrderStore {
        void save(String orderId, long amountVnd) throws IOException;
    }

    public interface AuditLog {
        void record(String event) throws IOException;
    }

    // Independent node: pure and immutable policy.
    public static final class OrderPolicy {
        private final long minimumVnd;

        public OrderPolicy(long minimumVnd) {
            if (minimumVnd <= 0) {
                throw new IllegalArgumentException("minimumVnd must be positive");
            }
            this.minimumVnd = minimumVnd;
        }

        public void validate(String orderId, long amountVnd) {
            if (orderId == null || !orderId.matches("[A-Z0-9-]+")) {
                throw new IllegalArgumentException("Invalid order ID");
            }
            if (amountVnd < minimumVnd) {
                throw new IllegalArgumentException("Amount below minimum");
            }
        }
    }

    // Adapter owns BufferedWriter and implements OrderStore.
    public static final class FileOrderStore
            implements OrderStore, AutoCloseable {
        private final BufferedWriter writer;

        public FileOrderStore(Path file) throws IOException {
            writer = Files.newBufferedWriter(
                    Objects.requireNonNull(file, "file"),
                    StandardCharsets.UTF_8,
                    StandardOpenOption.CREATE,
                    StandardOpenOption.APPEND);
        }

        @Override
        public void save(String orderId, long amountVnd) throws IOException {
            writer.write(orderId + "," + amountVnd);
            writer.newLine();
            writer.flush();
        }

        @Override
        public void close() throws IOException {
            writer.close();
        }
    }

    public static final class FileAuditLog
            implements AuditLog, AutoCloseable {
        private final BufferedWriter writer;

        public FileAuditLog(Path file) throws IOException {
            writer = Files.newBufferedWriter(
                    Objects.requireNonNull(file, "file"),
                    StandardCharsets.UTF_8,
                    StandardOpenOption.CREATE,
                    StandardOpenOption.APPEND);
        }

        @Override
        public void record(String event) throws IOException {
            writer.write(event);
            writer.newLine();
            writer.flush();
        }

        @Override
        public void close() throws IOException {
            writer.close();
        }
    }

    public static final class OrderService {
        private final OrderPolicy policy;
        private final OrderStore store;
        private final AuditLog audit;

        public OrderService(OrderPolicy policy, OrderStore store, AuditLog audit) {
            this.policy = Objects.requireNonNull(policy, "policy");
            this.store = Objects.requireNonNull(store, "store");
            this.audit = Objects.requireNonNull(audit, "audit");
        }

        public void placeOrder(String orderId, long amountVnd)
                throws IOException {
            policy.validate(orderId, amountVnd);
            store.save(orderId, amountVnd);
            audit.record("ORDER_SAVED:" + orderId);
        }
    }

    public static final class OrderController {
        private final OrderService service;

        public OrderController(OrderService service) {
            this.service = Objects.requireNonNull(service, "service");
        }

        public void submit(String orderId, long amountVnd) throws IOException {
            service.placeOrder(orderId, amountVnd);
        }
    }

    // Composition root and owner of application-level resources.
    public static final class ApplicationGraph implements AutoCloseable {
        private final FileOrderStore store;
        private final FileAuditLog audit;
        private final OrderController controller;
        private boolean closed;

        private ApplicationGraph(
                FileOrderStore store,
                FileAuditLog audit,
                OrderController controller) {
            this.store = store;
            this.audit = audit;
            this.controller = controller;
        }

        public static ApplicationGraph start(Path directory, long minimumVnd)
                throws IOException {
            Objects.requireNonNull(directory, "directory");

            // 1. Validate configuration rules before opening resources.
            OrderPolicy policy = new OrderPolicy(minimumVnd);
            Files.createDirectories(directory);

            FileOrderStore store = null;
            FileAuditLog audit = null;

            try {
                // 2. Create two independent I/O branches of the object graph.
                store = new FileOrderStore(directory.resolve("orders.csv"));
                audit = new FileAuditLog(directory.resolve("events.log"));

                // 3. Wire upper nodes from completed dependencies.
                OrderService service = new OrderService(policy, store, audit);
                OrderController controller = new OrderController(service);

                // 4. Publish the graph only when all required steps succeed.
                return new ApplicationGraph(store, audit, controller);
            } catch (IOException | RuntimeException failure) {
                // If partial initialization fails, clean up opened resources.
                closeAfterFailure(audit, failure);
                closeAfterFailure(store, failure);
                throw failure;
            }
        }

        private static void closeAfterFailure(
                AutoCloseable resource, Exception originalFailure) {
            if (resource == null) {
                return;
            }
            try {
                resource.close();
            } catch (Exception closeFailure) {
                originalFailure.addSuppressed(closeFailure);
            }
        }

        public OrderController controller() {
            if (closed) {
                throw new IllegalStateException("Graph is closed");
            }
            return controller;
        }

        @Override
        public void close() throws IOException {
            if (closed) {
                return;
            }
            closed = true;

            IOException firstFailure = null;

            // Close in reverse order of opening.
            try {
                audit.close();
            } catch (IOException failure) {
                firstFailure = failure;
            }

            try {
                store.close();
            } catch (IOException failure) {
                if (firstFailure == null) {
                    firstFailure = failure;
                } else {
                    firstFailure.addSuppressed(failure);
                }
            }

            if (firstFailure != null) {
                throw firstFailure;
            }
        }
    }

    public static void main(String[] args) throws IOException {
        Path directory = Paths.get("object-graph-output");

        // Startup site receives only a complete graph.
        try (ApplicationGraph graph = ApplicationGraph.start(directory, 1_000)) {
            graph.controller().submit("ORDER-001", 15_000);
            graph.controller().submit("ORDER-002", 20_000);
        }
    }
}
~~~

Run:

~~~bash
javac ObjectGraphDemo.java
java ObjectGraphDemo
~~~

After successful execution:

~~~text
object-graph-output/
├── orders.csv
└── events.log
~~~

`orders.csv` gets two new lines:

~~~text
ORDER-001,15000
ORDER-002,20000
~~~

`events.log` gets:

~~~text
ORDER_SAVED:ORDER-001
ORDER_SAVED:ORDER-002
~~~

Because the example uses `APPEND` mode, running it again will **append** two lines to each file. The data and filenames only illustrate the object graph and lifecycle; writing two files **does not form an atomic transaction**. If saving the order succeeds while recording the audit fails, business consistency must be handled by an appropriate mechanism (such as a transaction on the same database engine, retry, or outbox).

### Tracing the Exact Construction Order in Code

| Step | Node / node group | Prerequisite condition |
| --- | --- | --- |
| 1 | `OrderPolicy` | Valid `minimumVnd` configuration |
| 2 | `FileOrderStore` | Output directory exists, writer opened successfully |
| 3 | `FileAuditLog` | Output directory exists, writer opened successfully |
| 4 | `OrderService` | Policy, store, and audit created |
| 5 | `OrderController` | Service created |
| 6 | `ApplicationGraph` | All required nodes and owned resources available |
| 7 | `main` calls controller | Graph returned successfully |

The lines `new OrderService(...)` and `new OrderController(...)` are constructor injection. `ApplicationGraph.start(...)` decides how to create and wire objects: **Inversion of Control at the initialization boundary**, without a framework.

## 6. Partial Initialization Success Is Not a Complete Graph

Compare two paths:

**Success path:** valid policy → open store → open audit → create service → create controller → return graph → process orders → close graph.

**Failure path:** valid policy → open store → fail to open audit → close store → throw exception → do not return graph.

When a node's constructor or factory throws an exception, previously created nodes **do not vanish in the sense of releasing resources**. The garbage collector can reclaim memory once references are gone, but it is not a reliable mechanism for closing files, sockets, or pools on time.

~~~mermaid
flowchart TD
    Start["Start building graph"] --> Validate{"Valid configuration?"}
    Validate -->|No| Fail["Throw error, do not create graph"]
    Validate -->|Yes| OpenA["Open store"]
    OpenA --> OpenB{"Audit opened successfully?"}
    OpenB -->|No| Cleanup["Close store, preserve original error"]
    Cleanup --> Fail
    OpenB -->|Yes| Service["Create service and controller"]
    Service --> Publish["Return complete ApplicationGraph"]
    Publish --> Run["Serve workload"]
    Run --> Stop["Stop using and close graph"]
~~~

In Java, `try-with-resources` in `main` closes a **successfully created graph**; it cannot close a graph that was never returned. Therefore, the `start(...)` factory must also have a cleanup branch for resources already opened when a later step fails.

In the example:

- `catch (IOException | RuntimeException failure)` preserves the original failure.
- `closeAfterFailure(...)` attempts to close created resources in reverse order.
- If closing also fails, the close failure is attached via `addSuppressed(...)` rather than masking the initialization error.
- `ApplicationGraph.close()` likewise attempts to close both resources even if the first close throws an error.

The `catch` scope in the example handles normal I/O and runtime errors; serious JVM `Error`s are left outside this cleanup mechanism. In real production systems, match the lifecycle manager to the resource types and operational requirements.

## 7. Dependency Cycle: No Valid Constructor Initialization Order

A simple cyclic graph:

~~~mermaid
flowchart LR
    A["ServiceA"] -->|"constructor needs"| B["ServiceB"]
    B -->|"constructor needs"| A
~~~

Suppose:

~~~java
final class ServiceA {
    ServiceA(ServiceB b) { }
}
final class ServiceB {
    ServiceB(ServiceA a) { }
}
~~~

Creating `ServiceA` requires `ServiceB`; creating `ServiceB` requires `ServiceA`. There is no topological order to satisfy both required constructor dependencies with normal constructors without introducing a placeholder reference or incomplete state.

This is not a reason to blindly pass `null` and patch it with a setter later. Doing so leaves each instance in an invalid state for some period, makes testing harder, and risks exposing a partial graph.

Approaches to consider:

1. **Revisit responsibilities:** the two services may be calling back into each other because responsibilities are poorly split.
2. **Extract a shared abstraction:** move the shared contract or capability into a third component, reducing bidirectional coupling.
3. **Convert to a one-way orchestration flow:** a coordinator calls A and B instead of A and B calling in a circle.
4. **Use events or callbacks with clear lifecycles** when reverse interaction is genuinely needed without direct bidirectional references.

`Supplier<T>`, a provider, or lazy initialization can defer when a dependency is retrieved, but it **does not automatically solve the design flaw**: it only changes the timing of when an object is needed. Distinguish a genuine constructor cycle from a runtime dependency need that can be modeled differently.

## 8. Object Graph and Scope: Create Once or Multiple Times?

Construction order only determines **who needs whom first**; scope determines **how many instances are created and whom they are shared with**.

| Scope | Wiring approach | Notes |
| --- | --- | --- |
| Application-scoped | Create one graph or resource group at startup, shared across services | Must ensure thread safety and ordered shutdown |
| Request-scoped | Each request creates its own group of stateful objects | Do not retain references to expired resources after the request |
| Task-scoped | A job creates and owns resources until the job ends | Use `try-with-resources` where appropriate |
| Transient | Create a new instance each time needed | Avoid accidentally duplicating expensive pools or clients |

For example, `OrderPolicy` in the code is immutable and shareable. The two file writers are opened for the graph and live until the graph closes. If expanding the code into a concurrent server, **do not assume sharing two `BufferedWriter`s is safe**: you must synchronize, use an appropriate sequential writer mechanism, or replace them with a storage solution designed for concurrency.

A common scope bug is creating an application-scoped service while injecting a request-scoped dependency. Once the request finishes, the service still holds a reference to a closed resource. The topological order at creation time may be completely valid, yet the lifecycle is still broken.

### Why Can a Complete Graph Still Be Misused?

Right after `graph.controller()`, a caller could hold onto `OrderController` longer than the lifetime of `ApplicationGraph`. Checking `closed` in the accessor only prevents **fetching a new controller** after the graph is closed; it cannot revoke references already handed out. During shutdown, the system must stop accepting new work and wait for in-flight tasks to finish before closing resources. That is a lifecycle coordination requirement that constructors alone cannot solve.

## 9. Testing Wiring Order and Completion State Without a DI Container

Unit tests for business logic do not need to open files. We can replace `OrderStore` and `AuditLog` with in-memory objects and verify that an `OrderService` constructed from valid dependencies behaves properly.

Higher-level wiring tests should verify:

- The graph is returned when all required branches initialize successfully.
- Invalid configuration is rejected early.
- If an I/O node fails to initialize after another node, the error propagates to the caller and no graph is returned.
- Application-level resources are closed when finished.
- Independent branches are wired to the right services without redundant creation.

Create `ObjectGraphDemoTest.java` in the same directory:

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

public final class ObjectGraphDemoTest {
    static final class MemoryStore implements ObjectGraphDemo.OrderStore {
        int calls;
        String lastOrder;

        @Override
        public void save(String orderId, long amountVnd) {
            calls++;
            lastOrder = orderId;
        }
    }

    static final class MemoryAudit implements ObjectGraphDemo.AuditLog {
        int calls;

        @Override
        public void record(String event) {
            calls++;
        }
    }

    static void check(boolean valid, String message) {
        if (!valid) {
            throw new AssertionError(message);
        }
    }

    static void testServiceWithInjectedDependencies() throws IOException {
        MemoryStore store = new MemoryStore();
        MemoryAudit audit = new MemoryAudit();
        ObjectGraphDemo.OrderPolicy policy =
                new ObjectGraphDemo.OrderPolicy(1_000);
        ObjectGraphDemo.OrderService service =
                new ObjectGraphDemo.OrderService(policy, store, audit);

        service.placeOrder("ORDER-010", 3_000);
        check(store.calls == 1, "Must save exactly one order");
        check("ORDER-010".equals(store.lastOrder), "Wrong order ID");
        check(audit.calls == 1, "Must record one audit event");

        try {
            service.placeOrder("invalid format", 3_000);
            throw new AssertionError("Invalid data must be rejected");
        } catch (IllegalArgumentException expected) {
            check(store.calls == 1, "Must not save invalid order");
            check(audit.calls == 1, "Must not audit invalid order");
        }
    }

    static void testCompleteGraph() throws IOException {
        Path dir = Files.createTempDirectory("object-graph-ok-");
        try {
            try (ObjectGraphDemo.ApplicationGraph graph =
                    ObjectGraphDemo.ApplicationGraph.start(dir, 1_000)) {
                graph.controller().submit("ORDER-020", 5_000);
            }

            List<String> orders = Files.readAllLines(
                    dir.resolve("orders.csv"), StandardCharsets.UTF_8);
            List<String> audit = Files.readAllLines(
                    dir.resolve("events.log"), StandardCharsets.UTF_8);

            check(orders.size() == 1, "Must have exactly one order");
            check("ORDER-020,5000".equals(orders.get(0)), "Wrong content");
            check(audit.size() == 1, "Must have exactly one event");
        } finally {
            Files.deleteIfExists(dir.resolve("orders.csv"));
            Files.deleteIfExists(dir.resolve("events.log"));
            Files.deleteIfExists(dir);
        }
    }

    static void testFailureDuringBuild() throws IOException {
        Path dir = Files.createTempDirectory("object-graph-fail-");
        try {
            // The path intended for the audit file is already a directory.
            // Store opens first; opening audit will fail.
            Files.createDirectory(dir.resolve("events.log"));

            boolean failed = false;
            try {
                ObjectGraphDemo.ApplicationGraph.start(dir, 1_000);
            } catch (IOException expected) {
                failed = true;
            }
            check(failed, "Graph initialization must fail");

            // This test checks the failure path and cleans up the test directory.
            // Resource closing should be verified specifically using fake
            // resources with a close counter in a lifecycle test suite.
        } finally {
            Files.deleteIfExists(dir.resolve("orders.csv"));
            Files.deleteIfExists(dir.resolve("events.log"));
            Files.deleteIfExists(dir);
        }
    }

    public static void main(String[] args) throws IOException {
        testServiceWithInjectedDependencies();
        testCompleteGraph();
        testFailureDuringBuild();
        System.out.println("All tests passed.");
    }
}
~~~

Run:

~~~bash
javac ObjectGraphDemo.java ObjectGraphDemoTest.java
java ObjectGraphDemoTest
~~~

The failure path simulates opening the audit file when that path already belongs to a directory. That is an intentional I/O error to test that the factory does not return a half-built graph. This test does not directly measure how many times `close()` is called. To test **close order, calling close exactly once, and still closing remaining resources when one close throws**, inject fake resources capable of recording lifecycle events into a dedicated resource manager component rather than relying on OS-specific file locking behavior.

## 10. Common Mistakes When Building an Object Graph

| Mistake | Symptom | Solution |
| --- | --- | --- |
| Creating a service before required dependencies exist | Passing `null`, ad-hoc setters, errors appearing on the first request | Build in topological order, fail fast in constructors |
| Each service calls `new` on a shared dependency | Duplicate pools/clients/caches or conflicting configurations | Centralize wiring at the composition root |
| Running the graph while a factory is still half-configuring it | Requests observe incomplete state | Publish the graph only after all required nodes are wired |
| Constructor starts a thread and leaks `this` | Thread can observe unstable state | Separate construction from startup; publish safely after completion |
| Circular dependencies between constructors | No valid initialization order | Revisit responsibilities, use a coordinator or split components |
| Skipping cleanup if a later initialization step fails | Leaked files, sockets, or connections | Use a factory that cleans up created resources, with suppressed exceptions |
| Equating "graph built" with "all external systems healthy" | False readiness signals, network errors still occur | Define separate startup/readiness checks and handle runtime errors |
| Keeping a request resource in a singleton | Accessing closed resources or another request's data | Align scopes and ownership |
| Closing resources while requests are still in flight | Mid-task failures, partial writes | Drain/stop accepting work, wait for in-flight tasks, then close in dependency order |
| Unable to explain who creates and closes each instance | Hard to debug and swap adapters in tests | Document the object graph and lifecycle policy |

## 11. Practice and Self-Assessment Questions

**Exercise 1 — Draw the dependency graph.** Given `InvoiceController` needs `InvoiceService`. The service needs `InvoiceRepository` and `TaxCalculator`. The repository needs `DataSource`. Draw arrows using the "consumer → dependency" convention, identify two valid construction orders, and explain why `TaxCalculator`'s position can vary.

**Exercise 2 — Spot a dependency cycle.** `EmailService` receives `UserService` via its constructor; `UserService` in turn receives `EmailService`. Design a `UserRegistrationCoordinator` or an event-publishing mechanism to eliminate the bidirectional dependency. State the new construction order.

**Exercise 3 — Partial initialization failure.** Open three resources A, B, and C sequentially. Suppose C throws an error, and closing B also throws an error. Design a cleanup flow ensuring A still gets closed, preserving C's initialization exception as the primary cause and recording B's close error via `addSuppressed()`.

**Exercise 4 — Readiness differs from construction.** The graph has created an HTTP client, but the partner endpoint is currently down. Determine when the application should refuse to start at startup versus start up and use retries/circuit breakers. Clearly describe the readiness condition you want to commit to.

**Exercise 5 — Scope and shutdown.** A singleton `ReportService` receives a shared client and a request-scoped transaction. Point out what is wrong, fix the dependency relationship, and describe the order for stopping incoming requests, waiting for processing, and closing resources.

Three questions to answer when inspecting an object graph are: **(1) Which node must be built before which node? (2) When the factory returns, are all invariants and required dependencies complete? (3) If any step fails or the application terminates, who closes the created resources?** Understanding these three questions in plain Java gives you the foundation to use a DI container deliberately rather than relying on the container to hide design decisions.
