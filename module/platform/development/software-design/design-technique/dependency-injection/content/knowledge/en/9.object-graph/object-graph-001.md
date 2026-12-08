# Nodes, Edges, Roots, and Instance Identity in an Object Graph

## 1. Why Learn Object Graphs Before Using a DI Container?

In **Dependency Injection (DI)**, an object needs collaborators to function. Those collaborators may, in turn, need other objects. When wired together, the application forms an **object graph**: the set of living **instances** together with the **references** connecting them.

For example, a controller calls a service that confirms bookings; the service uses a store and a notification sender. Another service reads booking status from **that very same store**. To explain why both services observe the same state, we need to look at **instance identity** and **reference paths**—looking only at class names is not enough.

In the **DEPENDENCY_INJECTION** module, we learn **Dependency Injection** and **Inversion of Control (IoC)** to separate *using dependencies* from *creating and wiring objects*. The object graph is the model for understanding what **constructor injection** and the **composition root** are doing, how **scopes/lifecycles** affect data sharing, and how to build small graphs in plain Java when testing before adopting a DI container.

Three core concepts:

| Concept | In an object graph | How to recognize in Java |
| --- | --- | --- |
| **Node** | A concrete instance created at runtime, such as a `BookingService` object. | The result of object creation via `new` (or from a factory/container), distinguished by object identity. |
| **Edge** | A reference from one instance to another. | A `store` or `sender` field, or a data structure holding a reference. |
| **Root** | A top-level entry object from which we trace edges to inspect a portion of the application graph. | For example, an `Application` instance holding two controllers. |

Alongside these three concepts, we must distinguish **instance identity**: two variables both typed as `BookingStore` can point to **the same** object or **two different** objects. This difference directly affects shared state, testing, and lifecycle management.

## 2. An Instance Is a Node, Not a Class

A **class** is a source-code blueprint; an **instance** is a concrete object created at runtime. Separate instantiations normally produce separate instances, even of the same class.

```java
Object a = new Object();
Object b = new Object();
Object sameAsA = a;

System.out.println(a == b);        // false: two instances.
System.out.println(a == sameAsA);  // true: the same instance.
```

In the graph:

- `a` and `sameAsA` are **two variables referencing the same node**.
- `b` points to **a different node** even though it also has type `Object`.
- Do not count variables, classes, or constructors as the number of nodes in the graph.

### Type and Identity Answer Two Different Questions

| Question | How to answer |
| --- | --- |
| "What kind of object is this?" | The declared type or runtime class, such as `BookingStore` and `InMemoryBookingStore`. |
| "Is this the exact same object as that one?" | Reference comparison with `==` or `!=` on objects. |
| "Are the contents of two objects considered equal?" | `equals(...)` according to the class contract. |
| "Do the objects share the same business identifier?" | Checking a business attribute, such as `bookingId`; that does not prove the same instance. |

For example, consider two strings with the same content:

```java
String first = new String("B-101");
String second = new String("B-101");

System.out.println(first.equals(second)); // true: same content.
System.out.println(first == second);       // false: two separately created Strings.
```

`equals(...)` can be overridden according to class rules; it is **not** a measure of identity. By contrast, `==` on two object references checks whether they point to the same instance. When analyzing a dependency graph, **reference identity** matters more than whether two objects "have the same data."

**Note on model scope:** a complete heap graph also includes `String`s, collections, internal objects, and library objects. In DI documentation, we typically **simplify** to draw only the significant collaborator instances; not every primitive value or string needs a node in the diagram.

## 3. Edges Represent References and Are Directed

Consider constructor injection:

```java
final class BookingService {
    private final BookingStore store;
    private final ConfirmationSender sender;

    BookingService(BookingStore store, ConfirmationSender sender) {
        this.store = java.util.Objects.requireNonNull(store, "store");
        this.sender = java.util.Objects.requireNonNull(sender, "sender");
    }
}
```

This is an **illustrative snippet**; the interfaces and full runnable program are in section 6.

When the constructor stores the parameters in fields, the `BookingService` object has **two outgoing edges**:

```mermaid
flowchart LR
    SERVICE["BookingService #1"]
    STORE["BookingStore implementation #1"]
    SENDER["ConfirmationSender implementation #1"]
    SERVICE -->|"field: store"| STORE
    SERVICE -->|"field: sender"| SENDER
```

Edges are drawn in the **direction of the reference**: the service holds references to the store/sender. It does **not** mean the store also holds a reference back to the service. Nor is there necessarily a persistent edge from the service to every object it passes through a temporary method parameter.

Three things to distinguish:

1. **Reference edge:** a relationship between objects at a given point in time, typically through fields. It can change if a field or collection allows mutating references.
2. **Call edge:** represents one method invoking another. This belongs to a *call graph*, which is not identical to an object graph.
3. **Source-code dependency edge:** represents one class referencing another class's type/interface in order to compile. An interface in code does not necessarily correspond to a separate object at runtime.

For example, `BookingService` has a field of type `BookingStore`, but that field points to a concrete `InMemoryBookingStore` instance. **An interface is a type contract**, not an extra object created just because of an `implements` declaration.

## 4. Graph Root and Composition Root Are Two Distinct Concepts

Both terms contain the word *root*, but they express two different roles:

- **Root object in an application diagram:** a top-level entry instance such as `Application`, `Server`, or `BookingController`. From it, we can follow references to inspect the relevant portion of the graph.
- **Composition root:** the *code location* responsible for creating, selecting implementations, and wiring objects together, typically in `Main.main()` or bootstrap code. It does not have to be a specific object inside the graph.

For example:

```java
BookingStore store = new InMemoryBookingStore();
ConfirmationSender sender = new ConsoleConfirmationSender();
BookingService service = new BookingService(store, sender);
BookingController controller = new BookingController(service);
Application app = new Application(controller);
```

Here, `main()` is the **composition root**, while `app` points to the **root instance** that the program keeps to run. The local variables `store`, `sender`, and `service` are still references in `main`'s scope. While those variables remain in scope, they can also form reference paths from the stack to those objects.

**Do not equate a DI diagram root with a JVM GC root.** In memory management, a **GC root** is a JVM concept used to determine reachable objects, such as certain stack references or static fields. `Application` is a "root" **only in how we choose to draw the architecture**; it does not automatically become a special GC root simply because of its class name.

An application can also have **multiple entry-point objects** and multiple subgraphs. A "root" in a diagram is a tool for explaining paths, not a constraint that every object on the JVM must have a single root.

## 5. A Diagram with Shared Instances

Suppose the application has two flows:

- `BookingController` calls `BookingService` to confirm a booking.
- `StatusController` calls `BookingStatusService` to read confirmation status.

Both services use **the same instance** of `InMemoryBookingStore`, created once and passed to both constructors.

```mermaid
flowchart TD
    ROOT["Application #1<br/>application graph root"]
    BC["BookingController #1"]
    SC["StatusController #1"]
    BS["BookingService #1"]
    SS["BookingStatusService #1"]
    STORE["InMemoryBookingStore #1<br/>shared instance"]
    SENDER["ConsoleConfirmationSender #1"]

    ROOT -->|"bookingController"| BC
    ROOT -->|"statusController"| SC
    BC -->|"bookingService"| BS
    SC -->|"statusService"| SS
    BS -->|"store"| STORE
    SS -->|"store"| STORE
    BS -->|"sender"| SENDER
```

The key observation is that **two edges point to the same `InMemoryBookingStore #1` node**. The diagram has converging branches, not two independent paths:

- `BookingService` writes state into `Store #1`.
- `BookingStatusService` reads state from **that same `Store #1`**, so it can observe the value just written.
- If each service receives **two independent store instances**, the in-memory state of the two stores will not automatically synchronize.

The number of nodes and edges in a diagram should be based on **existing instances and actual references**. Two services both depending on type `BookingStore` **does not guarantee** they use the same object. The composition root decides that by either reusing a reference or creating a new object.

## 6. Complete Plain Java Example: Drawing the Graph from Code

Save the entire following example to **`Main.java`**. The program uses JDK 11 or later and requires no framework or DI container.

```java
import java.util.HashSet;
import java.util.Objects;
import java.util.Set;

public class Main {
    // Contract used by services without imposing a storage technology.
    interface BookingStore {
        void markConfirmed(String bookingId);
        boolean isConfirmed(String bookingId);
    }

    interface ConfirmationSender {
        void send(String bookingId, String email);
    }

    static final class InMemoryBookingStore implements BookingStore {
        private final Set<String> confirmed = new HashSet<>();

        @Override
        public void markConfirmed(String bookingId) {
            confirmed.add(bookingId);
        }

        @Override
        public boolean isConfirmed(String bookingId) {
            return confirmed.contains(bookingId);
        }
    }

    static final class ConsoleConfirmationSender
            implements ConfirmationSender {
        @Override
        public void send(String bookingId, String email) {
            System.out.println("Sending confirmation " + bookingId + " to " + email);
        }
    }

    static final class BookingService {
        private final BookingStore store;
        private final ConfirmationSender sender;

        BookingService(BookingStore store, ConfirmationSender sender) {
            this.store = Objects.requireNonNull(store, "store");
            this.sender = Objects.requireNonNull(sender, "sender");
        }

        void confirm(String bookingId, String email) {
            if (bookingId == null || bookingId.isBlank()) {
                throw new IllegalArgumentException("Invalid bookingId");
            }
            if (email == null || email.isBlank()) {
                throw new IllegalArgumentException("Invalid email");
            }

            store.markConfirmed(bookingId);
            sender.send(bookingId, email);
        }
    }

    static final class BookingStatusService {
        private final BookingStore store;

        BookingStatusService(BookingStore store) {
            this.store = Objects.requireNonNull(store, "store");
        }

        boolean isConfirmed(String bookingId) {
            return store.isConfirmed(bookingId);
        }
    }

    static final class BookingController {
        private final BookingService service;

        BookingController(BookingService service) {
            this.service = Objects.requireNonNull(service, "service");
        }

        void confirm(String bookingId, String email) {
            service.confirm(bookingId, email);
        }
    }

    static final class StatusController {
        private final BookingStatusService service;

        StatusController(BookingStatusService service) {
            this.service = Objects.requireNonNull(service, "service");
        }

        boolean isConfirmed(String bookingId) {
            return service.isConfirmed(bookingId);
        }
    }

    // Root (top-level object) of the graph in this example.
    static final class Application {
        private final BookingController bookingController;
        private final StatusController statusController;

        Application(BookingController bookingController,
                    StatusController statusController) {
            this.bookingController =
                    Objects.requireNonNull(bookingController, "bookingController");
            this.statusController =
                    Objects.requireNonNull(statusController, "statusController");
        }

        void runDemo() {
            bookingController.confirm("B-101", "customer@example.com");
            System.out.println("Confirmed? "
                    + statusController.isConfirmed("B-101"));
        }
    }

    public static void main(String[] args) {
        // COMPOSITION ROOT: create nodes and wire via constructor injection.
        BookingStore sharedStore = new InMemoryBookingStore();
        ConfirmationSender sender = new ConsoleConfirmationSender();

        BookingService bookingService =
                new BookingService(sharedStore, sender);
        BookingStatusService statusService =
                new BookingStatusService(sharedStore);

        BookingController bookingController =
                new BookingController(bookingService);
        StatusController statusController =
                new StatusController(statusService);

        Application app = new Application(
                bookingController, statusController);

        app.runDemo();

        // Two variables of the same type can point to the same object.
        BookingStore firstReference = sharedStore;
        BookingStore secondReference = sharedStore;
        BookingStore anotherStore = new InMemoryBookingStore();

        System.out.println("Same instance? "
                + (firstReference == secondReference));
        System.out.println("Different instance? "
                + (firstReference != anotherStore));
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 Main.java
java Main
```

Expected output:

```text
Sending confirmation B-101 to customer@example.com
Confirmed? true
Same instance? true
Different instance? true
```

### Tracing the Corresponding Nodes and Edges

| Expression in `main()` | Role in the graph |
| --- | --- |
| First `new InMemoryBookingStore()` | Creates node `Store #1`; variable `sharedStore` points to this node. |
| `new ConsoleConfirmationSender()` | Creates node `Sender #1`. |
| `new BookingService(sharedStore, sender)` | Creates `BookingService #1` with edges to `Store #1` and `Sender #1`. |
| `new BookingStatusService(sharedStore)` | Creates `StatusService #1` with an edge to **the same `Store #1`**. |
| `new BookingController(bookingService)` | Creates a controller with an edge to `BookingService #1`. |
| `new StatusController(statusService)` | Creates a controller with an edge to `StatusService #1`. |
| `new Application(...)` | Creates the diagram's root node with two edges to the two controllers. |
| Last `new InMemoryBookingStore()` | Creates an independent **`Store #2`**; it does not participate in `app.runDemo()`. |

**Note:** the statement creating `Store #2` is only for identity comparison. It has no edge from `Application` and does not participate in the business flow; it is still referenced by the local variable `anotherStore` while in scope.

You do not need a class named `ObjectGraph` or a container to have an object graph. **Every constructor that accepts and stores collaborators is contributing to forming the graph.**

## 7. Aliasing: Multiple Paths to the Same Instance

**Aliasing** occurs when multiple references point to the same object. In the example, `BookingService.store`, `BookingStatusService.store`, and the variable `sharedStore` all reference the same `Store #1`.

Aliasing is beneficial when:

- Two business flows **need the same source of state**;
- An expensive client or stateless object can be **shared in a controlled way**;
- Two consumers need to coordinate through the same collaborator managed by the composition root.

However, aliasing also carries risks:

- One consumer mutates state in the store, and another consumer observes that change unexpectedly;
- A shared non-thread-safe object causes bugs under concurrent requests;
- One consumer closes a resource that another consumer is still using;
- An object with per-request state is mistakenly placed in a shared scope.

### Distinguishing Sharing a *Reference* from Sharing *Data*

Two different repository adapters can still share **the same database** or the same data backend; in that case, `repositoryA != repositoryB` does not mean they read independent datasets. Conversely, two `InMemoryBookingStore` instances in the example have two separate `HashSet`s, so they do not share booking data.

Therefore, we must ask **two questions**:

1. **Identity:** "Are the two consumers receiving the same *repository instance*?"
2. **Storage:** "Are the two repository instances accessing the same *data source*?"

The `==` check only answers the first question. Data consistency across a database, cache, or distributed system requires analyzing the second question as well.

## 8. Creating the Wrong Node: Two Services Receive Two Separate Repositories

This is a very common wiring mistake when using manual DI:

```java
// Illustrating a wiring bug; all classes are already in Main.java from section 6.
Main.BookingService writer = new Main.BookingService(
        new Main.InMemoryBookingStore(),
        new Main.ConsoleConfirmationSender());

Main.BookingStatusService reader = new Main.BookingStatusService(
        new Main.InMemoryBookingStore());
```

Each `new InMemoryBookingStore()` creates a different node. `writer` writes to one `HashSet`, while `reader` reads from the other `HashSet`. The diagram is now:

```mermaid
flowchart LR
    WRITER["BookingService #1"] --> S1["InMemoryBookingStore #1"]
    READER["BookingStatusService #1"] --> S2["InMemoryBookingStore #2"]
```

There is no converging branch at the store. Even though both constructor parameters have type `BookingStore` and both classes are identical, **object identity is not the same**.

The fix in the composition root is to **create once, keep the reference, and pass that same reference to all consumers that need to share it**:

```java
Main.InMemoryBookingStore shared = new Main.InMemoryBookingStore();

Main.BookingService writer = new Main.BookingService(
        shared, new Main.ConsoleConfirmationSender());

Main.BookingStatusService reader =
        new Main.BookingStatusService(shared);
```

Not *every* dependency should be shared. Choosing between sharing and creating a new instance must be based on the state, business scope, concurrency characteristics, and lifecycle of each kind of object.

## 9. Testing the Graph: Proving Instance Sharing and Non-Sharing

A unit test can verify the wiring result through **observable behavior**, without needing reflection or reading private fields.

Add the following class **outside the `Main` class** but in the same `Main.java` file from section 6:

```java
class ObjectGraphTest {
    static final class RecordingSender implements Main.ConfirmationSender {
        int calls;
        String lastId;

        @Override
        public void send(String bookingId, String email) {
            calls++;
            lastId = bookingId;
        }
    }

    public static void main(String[] args) {
        Main.InMemoryBookingStore shared = new Main.InMemoryBookingStore();
        RecordingSender sender = new RecordingSender();

        Main.BookingService writer = new Main.BookingService(shared, sender);
        Main.BookingStatusService reader =
                new Main.BookingStatusService(shared);

        writer.confirm("B-202", "test@example.com");

        if (!reader.isConfirmed("B-202")) {
            throw new AssertionError(
                    "Reader did not observe shared store data");
        }
        if (sender.calls != 1 || !"B-202".equals(sender.lastId)) {
            throw new AssertionError("Sender did not receive expected data");
        }

        // Swap only one dependency of the reader: state does not auto-sync.
        Main.InMemoryBookingStore separate =
                new Main.InMemoryBookingStore();
        Main.BookingStatusService isolatedReader =
                new Main.BookingStatusService(separate);

        if (isolatedReader.isConfirmed("B-202")) {
            throw new AssertionError("Two independent stores shared data");
        }
        if (shared == separate) {
            throw new AssertionError("new must create a distinct store instance");
        }

        System.out.println("PASS: shared and separate graphs match expectations");
    }
}
```

Compile and run the test with plain Java:

```bash
javac -encoding UTF-8 Main.java
java ObjectGraphTest
```

Expected output:

```text
PASS: shared and separate graphs match expectations
```

**What the test proves:** in the in-memory storage example, two services receiving the same repository can coordinate through state; a different repository does not automatically see that state. The test also proves that each separate `new` call creates a distinct instance.

**What the test does not prove:** that the program is thread-safe under concurrency, that a real database is consistent, or that external notifications always succeed. Those are separate requirements needing additional design and testing.

## 10. The Graph Over Time: Scope and Lifecycle

An object graph diagram is typically a **snapshot at a point in time**, not an immutable structure for the entire lifetime of the application. Instances can be newly created, replaced, placed into collections, or lose all reference paths when a request ends.

Common scopes:

| Wiring style | Effect on nodes/edges | Examples and notes |
| --- | --- | --- |
| **Application-level sharing** | Create one instance and connect many edges to it. | A shared `BookingStore`; must consider thread safety and resource closing ownership. |
| **Per-request** | Each request gets its own set of instances, which may reference valid shared dependencies. | Objects holding per-request session data; avoid letting a singleton hold a long-lived reference to a request-scoped object. |
| **Per-request creation** (*transient*) | Creates new nodes each time a dependency is wired. | Suitable for lightweight objects or when independent state is needed; avoid unnecessarily recreating expensive resources. |

In **manual DI**, the developer decides scope by where `new` is placed and which references are passed around. A **DI container** can automatically manage multiple scopes, though a container's term `singleton` usually means "one instance within the corresponding container scope," not necessarily a single object across the entire JVM.

### Why `final` Does Not Guarantee Safe Sharing

`BookingService` stores `store` as `private final`. That prevents reassigning the **reference** after construction, yet `InMemoryBookingStore` in the example still contains a mutable `HashSet`. If multiple threads call `confirm` or `isConfirmed` concurrently, `HashSet` does not provide appropriate thread-safety guarantees.

To run a multithreaded application, you need thread-safe data structures or adapters, transaction design, or appropriate scope boundaries. **Creating a single instance** is not enough to make that instance safe for all consumers.

### Lifecycle Cannot Be Inferred from Arrows Alone

An edge `BookingService -> BookingStore` tells us the service **references** the store; it **does not prove** the service owns the right to close the store. If the store wraps a shared connection pool, the composition root (or a lifecycle-managing component) is usually responsible for closing it after all consumers are done using it.

Similarly, an object no longer reachable from GC roots is eligible for JVM garbage collection; **being garbage collected does not mean automatically closing files, sockets, or transactions**. Resources need `close()` or an appropriate lifecycle mechanism such as `try-with-resources` at the ownership boundary.

## 11. Cyclic Graphs, Object Graphs, and Dependency Graphs

An **object graph** can contain reference cycles. The following example illustrates two objects holding references to each other:

```mermaid
flowchart LR
    A["Object A"] -->|"field b"| B["Object B"]
    B -->|"field a"| A
```

This is a **runtime reference cycle**; the JVM can still reclaim cyclic objects if the entire cluster becomes unreachable from GC roots. However, a cycle of **required constructor dependencies** usually causes problems during wiring:

```java
// Signature illustration only, not an example that can be directly instantiated.
class A {
    A(B b) { /* ... */ }
}
class B {
    B(A a) { /* ... */ }
}
```

To create `A`, `B` is needed; to create `B`, `A` is needed. With these two required constructors, the graph cannot be constructed directly using a normal `new` sequence without changing the design or using a special initialization mechanism. Some containers will report a circular dependency error.

**Do not default to setters or a service locator to "work around" a cycle.** First check whether two responsibilities are mixed together, whether a small interface can be extracted, whether coordination behavior can move to a third party, or whether the call direction can be inverted via appropriate events/callbacks.

Three related but distinct models:

| Model | Nodes | Edges |
| --- | --- | --- |
| **Object graph** | Living instances at runtime | References between instances. |
| **Class/module dependency graph** | Classes, interfaces, packages, or modules | Type/import/compile-time dependencies. |
| **Call graph** | Functions/methods or call sites | Call relationships in execution flow or static analysis. |

A class may appear **once** in a dependency graph yet have **multiple instances** in an object graph. A method may call through an interface to different adapters depending on which instance was injected. Understanding these distinctions helps when reading DI container diagrams and avoids confusion during debugging.

## 12. Visual Checklist for Analyzing an Object Graph

When inspecting bootstrap code or a DI bug, you can follow these steps:

1. **Pick a starting point:** which object holds the entry controllers/services? Which code acts as the **composition root**?
2. **List the nodes:** which **instance** does each `new`, factory, or container provide? Label `#1`, `#2` to avoid confusing instances of the same class.
3. **Draw the edges:** which constructor passes which object into which field? Is any object passed to multiple consumers?
4. **Find aliases:** which edges converge on the same instance? Is that sharing intentional or a misconfiguration?
5. **Check paths to data:** do two services share the same instance or just the same repository type? If different instances, do they share a real backend?
6. **Inspect scopes:** which objects live per application, per request, or are transient? Are there references from long-lived objects to short-lived objects?
7. **Inspect resource lifecycles:** who creates and who closes clients, pools, files, or threads? Who might still be using a resource when it is closed?
8. **Evaluate cycles:** are there circular constructor dependencies? If so, revisit responsibility boundaries.
9. **Verify with tests:** build a small graph with fakes, swap a single dependency, and compare observable behavior.

### Exercise 1 — Count Instances

Given:

```java
BookingStore store1 = new InMemoryBookingStore();
BookingStore store2 = store1;
BookingStore store3 = new InMemoryBookingStore();
```

How many `InMemoryBookingStore` instances are there? What are the results of `store1 == store2` and `store1 == store3`? Why don't variable names determine the number of nodes?

### Exercise 2 — Redraw the Graph

In the example from section 6, replace:

```java
BookingStatusService statusService =
        new BookingStatusService(new InMemoryBookingStore());
```

Draw the two store nodes and the two edges from the services to the stores. Predict what value the "Confirmed?" line prints after `app.runDemo()`, and explain why.

### Exercise 3 — Scope and Sharing

An application serves multiple concurrent requests. A singleton `BookingService` receives a shared repository; a `RequestContext` holds a session ID specific to each request. Should `RequestContext` be stored in a field of the singleton, or passed per call / via an appropriate scope? Explain the risk of holding a request reference longer than the request.

### Exercise 4 — Structure or Behavior?

`BookingService` holds a `BookingStore` reference but calls `store.markConfirmed(...)` only when the user confirms. Does the object graph edge appear only after `confirm` is called? What changes if the service does not hold a field and only receives the store as a method parameter?

### Reference Answers

- **Exercise 1:** there are **two** instances: `store1` and `store2` point to the first instance; `store3` points to the second instance. `store1 == store2` is `true`; `store1 == store3` is `false`.
- **Exercise 2:** `BookingService` writes to `Store #1` and `BookingStatusService` reads `Store #2`, so "Confirmed? false" in the in-memory simulation; two independent stores do not share a `HashSet`.
- **Exercise 3:** do not keep per-request `RequestContext` inside a singleton; use a method parameter or a properly lifecycle-managed request-scoped object. Keeping the reference can leak data across requests or retain objects longer than intended.
- **Exercise 4:** the edge from `BookingService` to the store exists when the constructor assigns the field, without waiting for the method to be called. If only passed as a method parameter and not stored, the temporary call creates a usage relationship, not a persistent field edge in the simplified object graph.

**Takeaway:** nodes are **instances**, edges are **directed references**, and root objects help trace part of the **runtime graph**; the composition root is the **code that wires** those instances together. Understanding identity with `==`, aliasing, scopes, and resource ownership enables you to use constructor injection deliberately in plain Java, test object graphs, and spot misconfigurations before scaling up to a DI container.
