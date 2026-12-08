# Presenting and Verifying the Actual Graph After Wiring Changes

When modifying code at the **composition root**—such as changing one shared repository into two separate repositories or swapping an infrastructure adapter for a fake—business code may **stay untouched and still compile cleanly**. However, the **actual runtime object graph** can change dramatically: the number of instances changes, reference edges point to different objects, state is no longer shared, or a dependency outlives its valid scope.

Therefore, in **Dependency Injection (DI)** and **Inversion of Control (IoC)**, we need to know how to **present the graph after wiring** and **verify that the actual graph matches the intended design**. This is an essential complement to constructor injection and the composition root: we do not merely write `new` and pass arguments of the right types, we also verify **which instance is actually passed to which consumer**.

After this lesson, you will be able to:

- Represent the **object nodes** and **reference edges** of a running Java configuration.
- Compare **before and after** a composition root change, including instance counts and sharing relationships.
- Use `==` and behavioral tests to verify whether a dependency is shared or instantiated separately.
- Verify wiring, scope, ownership, and lifecycle invariants in **plain Java**, without needing a DI container.
- Distinguish evidence gathered from a running program from an intended diagram drawn from source code.

## 1. Type Graphs Differ from Actual Object Graphs

Consider an order-management application with two features:

- `OrderService` records orders via `OrderRepository`.
- `ReportService` counts orders via the **same `OrderRepository` contract**.

In source code, both services declare a dependency on the **type** `OrderRepository`. If object creation changes, the type relationships can stay identical:

```mermaid
flowchart LR
    Order["OrderService (type)"]
    Report["ReportService (type)"]
    Port["OrderRepository (interface)"]
    Memory["MemoryOrderRepository (implementation)"]
    Order -->|"constructor parameter"| Port
    Report -->|"constructor parameter"| Port
    Memory -.->|"implements"| Port
```

At runtime, however, the exact same type diagram can yield multiple **instance graphs**.

**Configuration A — both services share one repository:**

```mermaid
flowchart TB
    App["application#1"]
    Orders["orderService#1"]
    Reports["reportService#1"]
    Repo["repository#1"]
    App -->|"orderService"| Orders
    App -->|"reportService"| Reports
    Orders -->|"repository"| Repo
    Reports -->|"repository"| Repo
```

**Configuration B — each service receives its own repository:**

```mermaid
flowchart TB
    App["application#1"]
    Orders["orderService#1"]
    Reports["reportService#1"]
    WriteRepo["repository#1"]
    ReadRepo["repository#2"]
    App -->|"orderService"| Orders
    App -->|"reportService"| Reports
    Orders -->|"repository"| WriteRepo
    Reports -->|"repository"| ReadRepo
```

The labels `#1` and `#2` indicate **object identity within each diagram**, not JVM-supplied IDs, nor do they imply that node `#1` in one diagram is the same object as node `#1` in another.

| Question | Configuration A | Configuration B |
| --- | --- | --- |
| How many repository instances exist? | 1 | 2 |
| Do both services use the same instance? | Yes | No |
| Is a state change in `OrderService`'s repository directly observed by `ReportService`? | Yes, if contract and synchronization allow | No, unless a separate state-sync mechanism exists |
| Do declared constructor types change? | No | No |
| Can this be verified solely by Java compiling successfully? | No | No |

Two independent repositories are **not automatically a flawed design**. That can be intentional, such as a separated read/write architecture with synchronization. Yet if both services need the same in-memory data and no sync mechanism exists, Configuration B produces broken behavior even though every Java type is valid.

### Key Concepts

In this lesson, the **actual object graph** is the graph observed at **a specific point in time** during one execution:

- **Nodes:** concrete instances, such as one `OrderService` and two `MemoryOrderRepository` instances.
- **Edges:** retained references or used dependency links, such as a service's `repository` field.
- **Observation root:** objects created and wired by the composition root, typically application/controller/handler.
- **Labels:** diagnostic names that do not replace true identity comparisons.

This graph **does not have to be the entire JVM heap**. It is the dependency subgraph relevant to the verification goal. An application also has `String`s, collections, temporary objects, threads, class loaders, and many internal objects that we do not need to draw.

## 2. State a Hypothesis Before Changing Wiring

A change at the composition root should carry **observable expectations**, not just a description like "changed one line."

For example: suppose we want to split write and read repositories in a test environment.

| Criterion | Before change | After change | What to verify |
| --- | --- | --- | --- |
| `OrderService` dependency | `repository#1` | `repository#1` | Service writes to the right instance |
| `ReportService` dependency | `repository#1` | `repository#2` | Service reads from the right instance |
| Repository count | 1 | 2 | No accidental sharing |
| Identity relation | `orderRepo == reportRepo` | `orderRepo != reportRepo` | Runtime `==` comparison |
| Orders observed after one write | 1 | 0 with two independent in-memory stores | Verify behavioral consequence |
| Ownership | Composition root | Composition root | Lifetime remains valid |

If the system's true requirement is for the report to read newly placed orders, switching to two independent in-memory repositories must be treated as **a change that risks violating an invariant**. This lesson uses that difference to illustrate verification.

A testable way to state expectations:

> "In the shared configuration, both repository fields must point to the same instance, and the report must observe the newly created order. In the split configuration, the two fields must point to different instances; without data synchronization, the report does not see the new order."

For a production requirement, we usually preserve the business invariant (e.g., report sees accurate data) and add a synchronization mechanism if intentionally splitting the dependency. Separate **structural expectations** from **behavioral expectations**.

## 3. Plain Java Example: Building Two Graphs and Observing Actual Edges

Create `ObjectGraphDemo.java`. All classes are nested in one file for easy execution. `GraphInspector` accesses fields of nested classes in the example to read **actual references** without needing reflection or a DI container.

```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.IdentityHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public class ObjectGraphDemo {

    interface OrderRepository {
        void save(String orderId);
        int count();
    }

    static final class MemoryOrderRepository implements OrderRepository {
        private final List<String> ids = new ArrayList<>();

        @Override
        public void save(String orderId) {
            ids.add(Objects.requireNonNull(orderId, "orderId"));
        }

        @Override
        public int count() {
            return ids.size();
        }
    }

    static final class OrderService {
        private final OrderRepository repository;

        OrderService(OrderRepository repository) {
            this.repository =
                    Objects.requireNonNull(repository, "repository");
        }

        void place(String orderId) {
            repository.save(orderId);
        }
    }

    static final class ReportService {
        private final OrderRepository repository;

        ReportService(OrderRepository repository) {
            this.repository =
                    Objects.requireNonNull(repository, "repository");
        }

        int numberOfOrders() {
            return repository.count();
        }
    }

    static final class Application {
        private final OrderService orders;
        private final ReportService reports;

        Application(OrderService orders, ReportService reports) {
            this.orders = Objects.requireNonNull(orders, "orders");
            this.reports = Objects.requireNonNull(reports, "reports");
        }

        void place(String id) {
            orders.place(id);
        }

        int reportCount() {
            return reports.numberOfOrders();
        }
    }

    // Handle retained by the composition root so wiring can be verified.
    // This is an observation tool for the example, not a business dependency.
    static final class Assembly {
        final Application application;
        final OrderService orderService;
        final ReportService reportService;
        final MemoryOrderRepository writeStore;
        final MemoryOrderRepository readStore;

        Assembly(Application application,
                 OrderService orderService,
                 ReportService reportService,
                 MemoryOrderRepository writeStore,
                 MemoryOrderRepository readStore) {
            this.application = application;
            this.orderService = orderService;
            this.reportService = reportService;
            this.writeStore = writeStore;
            this.readStore = readStore;
        }
    }

    // COMPOSITION ROOT: toggles a single instance-sharing decision.
    static Assembly assemble(boolean sharedRepository) {
        MemoryOrderRepository writeStore = new MemoryOrderRepository();

        MemoryOrderRepository readStore = sharedRepository
                ? writeStore
                : new MemoryOrderRepository();

        OrderService orders = new OrderService(writeStore);
        ReportService reports = new ReportService(readStore);
        Application application = new Application(orders, reports);

        return new Assembly(
                application, orders, reports, writeStore, readStore);
    }

    // Labels nodes by object identity to present a snapshot.
    // IdentityHashMap distinguishes instances by identity, not equals().
    static final class GraphInspector {
        private final IdentityHashMap<Object, String> labels =
                new IdentityHashMap<>();
        private final Map<String, Integer> counts = new HashMap<>();

        private String label(Object node) {
            String known = labels.get(node);
            if (known != null) {
                return known;
            }

            String type = node.getClass().getSimpleName();
            int number = counts.getOrDefault(type, 0) + 1;
            counts.put(type, number);

            String name = type + "#" + number;
            labels.put(node, name);
            return name;
        }

        private void edge(Object source, String field, Object target) {
            System.out.println(
                    label(source) + " --" + field + "--> " + label(target));
        }

        void print(Assembly graph) {
            Application app = graph.application;

            // Read actual held field references, rather than inferring from constructor types.
            edge(app, "orders", app.orders);
            edge(app, "reports", app.reports);
            edge(app.orders, "repository", app.orders.repository);
            edge(app.reports, "repository", app.reports.repository);

            System.out.println("Shared repository: "
                    + (app.orders.repository == app.reports.repository));
        }
    }

    static void verify(Assembly graph, boolean expectedShared,
                       int expectedCount) {
        // Verify actual edges match the wired objects.
        if (graph.application.orders != graph.orderService
                || graph.application.reports != graph.reportService
                || graph.orderService.repository != graph.writeStore
                || graph.reportService.repository != graph.readStore) {
            throw new AssertionError("Unexpected object graph wiring");
        }

        boolean actualShared =
                graph.orderService.repository
                        == graph.reportService.repository;
        if (actualShared != expectedShared) {
            throw new AssertionError("Wrong repository sharing");
        }

        graph.application.place("O-001");
        int observed = graph.application.reportCount();

        if (observed != expectedCount) {
            throw new AssertionError(
                    "Expected " + expectedCount + " but got " + observed);
        }
        System.out.println("After place, report sees: " + observed);
    }

    public static void main(String[] args) {
        System.out.println("== SHARED ==");
        Assembly shared = assemble(true);
        new GraphInspector().print(shared);
        verify(shared, true, 1);

        System.out.println("== SPLIT ==");
        Assembly split = assemble(false);
        new GraphInspector().print(split);
        verify(split, false, 0);
    }
}
```

The example runs on **JDK 11 or later**, with no extra libraries:

```bash
javac ObjectGraphDemo.java
java ObjectGraphDemo
```

Expected output:

```text
== SHARED ==
Application#1 --orders--> OrderService#1
Application#1 --reports--> ReportService#1
OrderService#1 --repository--> MemoryOrderRepository#1
ReportService#1 --repository--> MemoryOrderRepository#1
Shared repository: true
After place, report sees: 1
== SPLIT ==
Application#1 --orders--> OrderService#1
Application#1 --reports--> ReportService#1
OrderService#1 --repository--> MemoryOrderRepository#1
ReportService#1 --repository--> MemoryOrderRepository#2
Shared repository: false
After place, report sees: 0
```

### 3.1. Why Is This Observing the Actual Graph?

`GraphInspector` reads the fields directly:

```java
app.orders
app.reports
app.orders.repository
app.reports.repository
```

These expressions retrieve the **real objects** referenced after the composition root finishes wiring. `GraphInspector` does not fabricate an edge list by reading interface names or guessing meaning from configuration.

The `label` method uses `IdentityHashMap<Object, String>` to ensure **two objects equal under `equals()` are still labeled as two distinct nodes if they are not the same instance**. Labels `#1`, `#2` are assigned during inspection and are meaningful **only within the printed snapshot**.

In `verify`, `==` confirms **exact reference identity**. Using `Objects.equals(a, b)` here could miss the point, because `equals` can be defined by content. For example, two different empty repositories could be considered equal if an implementation overrides `equals` by data, yet they are still not the same instance.

### 3.2. Why Must Behavioral Verification Also Be Included?

Checking `orderService.repository == reportService.repository` verifies **structure**. Yet it does not prove the full system behavior after the change. `verify` also calls:

```java
graph.application.place("O-001");
int observed = graph.application.reportCount();
```

With the in-memory repositories:

- **SHARED:** the service writes an order to the single repository; the reporting service reads the same instance and sees `1`.
- **SPLIT:** the service writes to `writeStore`; the reporting service reads the other `readStore` and sees `0`.

The difference in outcomes provides **behavioral evidence** of the wiring change's consequences. If system requirements still demand that the report see newly created orders, the SPLIT configuration needs an appropriate data solution; do not treat `0` as a valid production outcome merely because it matches how the test code was written.

## 4. How to Build a Before/After Graph Report

A useful wiring-change report should document the **observation point**, **input configuration**, **relevant objects and edges**, and **verification results**.

Template for this lesson:

| Attribute | Before snapshot | After snapshot |
| --- | --- | --- |
| Observation time | Right after `assemble(true)` | Right after `assemble(false)` |
| Observed root | `Application#1` | New `Application#1` from another build |
| `Application.orders` | `OrderService#1` | New `OrderService#1` |
| `Application.reports` | `ReportService#1` | New `ReportService#1` |
| `OrderService.repository` | `MemoryOrderRepository#1` | `MemoryOrderRepository#1` |
| `ReportService.repository` | `MemoryOrderRepository#1` | `MemoryOrderRepository#2` |
| Identity invariant | Two services share: true | Two services share: false |
| Behavior after one write | Report sees 1 | Report sees 0 |

**Warning about reading labels:** `Application#1` is assigned fresh each time a `GraphInspector` is instantiated. The two snapshots do not share the same `Application` object. If you need to compare **identity across multiple snapshots within the same process**, maintain a shared identity-label registry across inspections or retain the actual references being compared. Never rely on independent `#1` numbers to conclude an object was reused.

A wiring change can also mean **swapping an implementation** without changing instance counts:

```java
// Same port, different adapter selected at the composition root:
OrderRepository repository = new MemoryOrderRepository();
// Or: OrderRepository repository = new JdbcOrderRepository(dataSource);
OrderService service = new OrderService(repository);
```

`JdbcOrderRepository` and `dataSource` in this snippet are illustrative components not declared in the standalone runnable file. When swapping implementations, the report must show the actual runtime type, required configuration, resource ownership, and preserved behavioral contracts. In plain Java, `repository.getClass().getName()` reveals the instance's runtime class, though **the right class name alone does not prove the right instance and behavior**.

## 5. Verifying via Graph Invariants

When reviewing a composition root, first state **testable invariants** rather than just checking whether constructors accept the right types.

For example:

| Invariant | How to verify | Bug it can catch |
| --- | --- | --- |
| Root holds the exact services created | Compare references with `==` | Accidentally creating a second unused service |
| Two consumers must share one store | `orders.repository == reports.repository` | Creating two repositories when only one is needed |
| Two consumers must have separate stores | `orders.repository != reports.repository` | Accidental instance reuse or wrong scope |
| Every required dependency is supplied | `Objects.requireNonNull` in constructors + bootstrap | Omitted wiring causing delayed errors |
| Service calls the right dependency | Fake recording calls and arguments | Right reference wired, yet business flow does not use it as expected |
| Adapter fulfills the contract | Contract test / integration test | Fakes pass, yet real adapter mis-translates data or fails |
| Resource closed once by rightful owner | Spy / `AutoCloseable` in lifecycle test | Premature close, forgotten close, or double close |
| Dependency outlives all consumers | Check scope and behavior across phases | Singleton holding an expired request-scoped object |

A diagram can have **the right node count** and still be wrong: two distinct repository objects passed to **the wrong consumers**, or a fake notifier wired into the production path. Therefore, verify **edge targets**, **instance roles**, and **behavior**.

### 5.1. What `==` Verifies

In Java, for reference expressions `a` and `b`:

- `a == b` is `true` if both reference the same object, or both are `null`.
- `a == b` is `false` if they reference two distinct objects.
- `a.equals(b)`, if present, asks about **equality per the type's equality contract**; it does not necessarily mean the same instance.
- `System.identityHashCode(a)` only produces an identity-based hash code, **not guaranteed unique**; do not rely on it alone to prove two objects are identical.

For non-`null` required dependencies, `==` is the clearest test for **instance sharing**. For logs or tracing tools that cannot retain references, use registered identity labels like `GraphInspector` rather than drawing conclusions from hash codes alone.

### 5.2. Do Not Let the Verifier Mutate Behavior

A graph inspection tool should prioritize **reading** references at a stable point. It should not invoke `save`, `close`, or open connections merely to draw a diagram. In our example:

- `GraphInspector.print` only reads structure.
- `verify` **intentionally mutates state** to test behavior, as a separate verification step.

Separating these two steps lets reports distinguish **structural evidence at observation time** from **results of test actions**. With real infrastructure, side-effecting checks should run in test environments or use fakes, transaction rollbacks, or disposable data per system policy.

## 6. Testing a Wiring Change Without a Container

We can write a plain Java test ensuring the production configuration still shares the repository as required. Create `ObjectGraphTest.java` in the same directory:

```java
public class ObjectGraphTest {

    public static void main(String[] args) {
        ObjectGraphDemo.Assembly graph =
                ObjectGraphDemo.assemble(true);

        // Root must supply the same instance to both write and read paths.
        if (graph.writeStore != graph.readStore) {
            throw new AssertionError("Expected shared repository");
        }

        // Helper in ObjectGraphDemo reads actual private fields,
        // verifies wiring, and places one order via Application.
        ObjectGraphDemo.verify(graph, true, 1);

        // Behavioral invariant: writing then reading across services must stay consistent.
        graph.application.place("TEST-2");
        if (graph.application.reportCount() != 2) {
            throw new AssertionError("Report did not observe both orders");
        }

        System.out.println("PASS");
    }
}
```

Run:

```bash
javac ObjectGraphDemo.java ObjectGraphTest.java
java ObjectGraphTest
```

Expected output:

```text
After place, report sees: 1
PASS
```

This is a dedicated **wiring test**: it checks a property **of the instance graph**, plus observable behavior at the application boundary.

Try changing `assemble(true)` to `assemble(false)` in the test. The shared-repository check will fail. Even if you temporarily remove the identity checks (including the corresponding check in `verify`), the count check still catches that the report does not see the written order. The two checks complement each other: structure reveals the **wiring cause**, while behavior reveals the **consequence**.

In real projects, do not widen a business service's public API just so tests can read private fields. Our example uses nested classes so the verifier can read fields. Alternatives include:

- Placing a small test at the bootstrap boundary, keeping references right where they are instantiated.
- Using fakes/spies at ports to confirm which instance receives calls.
- Querying configuration/scope details via the container's diagnostic API when using a container.
- Using reflection only for specialized inspection tools while weighing module access limits, security, and maintenance cost.

What needs testing is **behavior along with critical invariants**, not necessarily exposing every service's internals.

## 7. Swapping Adapters: Receiving the Right Object Is Not Enough to Prove the Contract

A composition root change can preserve the sharing structure while swapping a port's implementation:

```java
// Illustrative code at the composition root:
OrderRepository repository = createRepository(configuration);
OrderService orders = new OrderService(repository);
ReportService reports = new ReportService(repository);
```

Here `configuration` and `createRepository` are illustrative bootstrap elements. Even when both services receive the exact same reference, we still need to verify:

1. **Adapter kind:** is the environment-specific choice right (fake, in-memory, JDBC, HTTP)?
2. **Configuration:** does the adapter connect to the right target, parameters, and dataset?
3. **Contract:** do `save` and `count` preserve the same semantics across implementations?
4. **Errors:** are timeouts, exceptions, or access errors translated into forms consumers understand rather than disguised as "no data"?
5. **Scope/lifecycle:** does the adapter own closeable resources, and is there an appropriate owner?
6. **Concurrency:** is the shared instance safe if multiple requests call it concurrently?

**Correct identity wiring is necessary for some designs, yet insufficient to prove full functional correctness.** Unit tests with fakes verify business logic; contract tests verify adapters obey ports; integration tests verify real infrastructure connectivity and behavior.

### Configuration Mix-Up Example

```java
// Both implement the same interface:
OrderRepository dev = createInMemoryRepository();
OrderRepository production = createDatabaseRepository();

// If dev is accidentally used in production:
OrderService service = new OrderService(dev);
```

This compiles and all constructor arguments are valid. A test checking only `repository != null` will not catch the misconfiguration. The composition root should log the selected configuration safely (without exposing secrets), validate environment settings, and have appropriate connectivity/contract tests.

## 8. Observation Time Determines the Graph You See

An object graph **can change over time** even when source code never changes.

| Timing | What may be happening | Meaning when observing |
| --- | --- | --- |
| Before bootstrap | Services and adapters not yet created | Full graph cannot be inferred from the heap |
| Right after constructor injection | Fields already hold references | Suitable for checking the application's baseline graph |
| During request handling | Short-lived repositories/sessions/contexts created | Additional nodes exist only within the request |
| After request | Resources closed or dereferenced | Still holding a reference does not mean it remains valid to use |
| On config reload | A new graph may be built or some components replaced | Must also check old graphs still in use by requests |
| On shutdown | Close resources in order, stop consumers | Lifecycle invariants matter more than how many nodes remain reachable |

For example, an application singleton holding a `RequestContext` in a field points to an object valid only within request scope. The reference diagram still looks "clean," yet the scope is wrong. That is a **captive dependency**: a long-lived consumer retaining a short-lived dependency.

If dependencies are created by a factory per operation, the graph right after bootstrap **does not yet include all future instances**. In that case, verification needs additional snapshots during execution or fake factories counting creations and closes.

### A Surviving Reference Does Not Mean a Resource Is Still Usable

An `AutoCloseable` object can still be referenced by a field after `close()` has been called. Thus, checking `dependency != null` does not prove a valid lifecycle.

To verify ownership, you can write an `AutoCloseable` spy:

```java
final class CloseSpy implements AutoCloseable {
    private int closes;

    @Override
    public void close() {
        closes++;
    }

    int closeCount() {
        return closes;
    }
}

CloseSpy resource = new CloseSpy();
try (CloseSpy owned = resource) {
    // Composition root owns the resource within this scope.
}
if (resource.closeCount() != 1) {
    throw new AssertionError("Wrong close count");
}
```

This is a standalone example of **testing close events**, not the repository object in `ObjectGraphDemo`. With real resources, merely counting `close()` is not enough: you must verify closing happens **after consumers finish using it**, avoiding premature closure even when exceptions are thrown. Resource owners must be explicitly documented in the design.

## 9. Pitfalls When Drawing and Verifying Graphs

### 9.1. Drawing Diagrams Solely from Source Code

Reading `new OrderService(repository)` shows an object is passed into a constructor, yet it does not prove that object matches the one passed to `ReportService` along a different execution path. Configuration branches, factories, caches, and conditions can make the graph vary by environment.

**How to handle:** capture a snapshot after wiring and use `==` for critical edges.

### 9.2. Counting Variable Names Instead of Instances

```java
OrderRepository first = new MemoryOrderRepository();
OrderRepository second = first;
```

There are **two reference variables yet only one repository instance**. Conversely:

```java
OrderRepository first = new MemoryOrderRepository();
OrderRepository second = new MemoryOrderRepository();
```

There are **two instances** of the same type. Counting variable declarations or interface names does not accurately reflect the runtime graph.

### 9.3. Using `equals` to Claim an Object Is Shared

`equals` can define value-based equality. When you need to know whether two services share **the exact same dependency**, check `==` or use `IdentityHashMap` in labeling tools.

### 9.4. Assuming the Graph Is Always Static

Factories, lazy initialization, providers, request scopes, and config reloads can create additional instances or replace existing ones. Tie every snapshot to a timestamp and execution path. When using a DI container later, clients sometimes receive a **proxy** or wrapper rather than the direct target instance; `==` between a proxy and target may not measure the same thing. In that case, distinguish **identity of the injected dependency** from **identity of the underlying target forwarded by the proxy**, and verify according to the container's contract.

### 9.5. Comparing Only Object Counts

Two graphs can have the same number of nodes yet differ in edge targets; for example, repositories A and B swapped between two consumers. Record **consumer → field/constructor parameter → target** rather than merely noting "2 repositories exist."

### 9.6. Testing Only Wiring While Ignoring Business Behavior

A service can receive the right repository yet never call it, call it in the wrong order, or turn storage failures into fake successes. Combine checks for **reference edges**, **port interactions**, and **business outcomes**.

### 9.7. Treating In-Memory Test Results as Proof for Real Infrastructure

`MemoryOrderRepository` does not prove database transaction semantics, concurrency, latency, or durability. After swapping in a real adapter, run contract and integration tests, especially for error and concurrency behavior.

## 10. Process for Verifying Composition Root Changes

When changing a piece of wiring, you can use this workflow:

1. **State the change goal.** Sharing an instance, splitting per request, swapping an adapter, or changing scope? Note the business reason and invariants to preserve.
2. **Draw expected before/after graphs.** Label nodes by *instance*, edges by reference, and highlight changed edges; do not equate interfaces with objects.
3. **Implement at the composition root.** Keep implementation selection and constructor injection centralized; prevent business classes from looking up or creating infrastructure dependencies themselves.
4. **Observe the graph after bootstrap.** Use references retained at the root, an inspector, or valid container diagnostics; tag the snapshot with configuration and timestamp.
5. **Verify identity.** Use `==` on pairs that must be shared or separated, and check the actual target of each edge.
6. **Verify behavior.** Use fakes/spies or dedicated tests to confirm services use the right dependencies in the right order with expected outcomes.
7. **Verify scope and ownership.** Ensure dependencies live long enough, resources are closed at the right place, and no consumer uses them after closing.
8. **Record before/after results.** Document configuration, graph snapshots, verified invariants, and remaining checks needed in adapter/integration tests.

In a multi-configuration system (development, test, production), verify **each meaningful configuration**, because the same composition root code can produce different graphs depending on arguments or profiles. You do not need to draw every object on the JVM: only the dependencies, scopes, and execution paths that can alter behavior.

## 11. Practice Exercises

**Exercise 1 — Create an intentional wiring bug.** In `ObjectGraphDemo`, change `readStore = sharedRepository ? writeStore : new MemoryOrderRepository()` to always construct `new MemoryOrderRepository()`. Run `ObjectGraphTest` with `assemble(true)` and identify which invariant fails first. Then use `GraphInspector` to pinpoint the edge that differs from expectations.

**Exercise 2 — Two variables, one instance.** Add `OrderRepository alias = writeStore;` at the composition root, then pass `alias` to `ReportService`. Predict the actual number of repositories and the value of `writeStore == alias`. Verify with a snapshot.

**Exercise 3 — Two instances, identical state.** Create two new repositories and save the same ID into each. `count()` returns `1` on both. Does that prove the two services share the same instance? **Hint:** no; equal data does not imply equal object identity.

**Exercise 4 — Intentionally splitting repositories.** Keep `assemble(false)` and add a synchronization mechanism from the write store to the read store. State two separate expectations: identities are **different**, yet the report must eventually contain data matching the sync contract. Explain why "the report reads immediately" may need to become an **eventual consistency** contract if synchronization is asynchronous.

**Exercise 5 — Resources with lifecycles.** Replace the in-memory repository with a simulated `AutoCloseable` adapter. Arrange ownership at the root, build a fake counting `close()` calls, and verify no service closes the adapter while the remaining consumer still uses it. Explain why a reference snapshot alone cannot prove the resource is still open.

**Exercise 6 — Review report.** From the example's `SHARED` and `SPLIT` snapshots, build a table listing changed edges, identity invariants, behavioral results, and the risk of shipping SPLIT to production without data synchronization. This is the concise evidence format you can attach when reviewing a wiring change.

## 12. Takeaways

**The actual object graph is the set of instances and references at a runtime point**, which can differ from design diagrams or type-level dependency structures. After changing the composition root, present **before/after graphs** and verify **actual reference edges**, rather than relying solely on successful compilation.

Constructor injection and IoC move creation/wiring out of business code; the **composition root** decides adapters, instance counts, sharing boundaries, and lifecycles. In plain Java, `==`, `IdentityHashMap`, test doubles, and behavioral tests suffice to verify critical invariants. When scaling to a DI container, these principles remain unchanged; only the mechanism for constructing and observing the graph changes.
