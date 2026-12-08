# Object Ownership, Sharing, and Reference Passing Relationships

## 1. Why Distinguish These Relationships?

In **Dependency Injection (DI)**, an object receives its collaborators (dependencies) from outside, typically via constructor, instead of calling `new` on them itself. Passing dependencies seems simple, yet it leads to several important design questions:

- Who decides when to create a dependency, configure it, and end its lifecycle?
- To what extent may the object receiving the dependency **use** it? Is it allowed to close it or mutate its state?
- Can two objects hold references to the same instance, or do they need two independent instances?
- When a reference is passed via constructor, method parameter, or return value, does **management responsibility** transfer along with it?

This is the core of the **dependency model**: separating the relationship of *knowing and using an object* from the relationship of *owning and managing the object's lifecycle*. In plain Java, this distinction relies on design contracts and program structure; Java has no static ownership system like some other languages.

After this lesson, you will be able to identify the owner of a dependency, explain when sharing an instance makes sense, distinguish passing a reference from transferring ownership, build a lifecycle-managing **composition root**, and test those relationships without needing a DI container yet.

## 2. From Objects and References to Ownership Responsibility

### 2.1. A Reference Is Not the Object Itself

Consider the Java snippet:

```java
List<String> first = new ArrayList<>();
List<String> second = first;
second.add("A");

System.out.println(first);          // [A]
System.out.println(first == second); // true
```

Both `first` and `second` hold references to **the same `ArrayList` object**. The assignment `second = first` copies the *reference value*, without creating another list. Likewise, `new OrderService(auditLog)` passes a reference to `auditLog`; the act of passing alone does not determine who must close it or who is permitted to mutate it.

In this lesson, **ownership** is a design concept: which component is responsible for creating or taking charge of a resource, defining its valid usage scope, and performing lifecycle termination when needed. It is **not** a claim that only the owner holds a reference, nor is it a rule the Java compiler automatically enforces.

### 2.2. Four Common Relationships

| Relationship | Meaning | Example in DI | Lifecycle termination responsibility |
| --- | --- | --- | --- |
| **Ownership** | One component manages the lifecycle of an object/resource | Composition root creates `FileAuditLog` | Root closes the logger when the application stops using it |
| **Borrowing to use** (*borrow*) | Holding or receiving a reference to call APIs per contract | `OrderService` receives `AuditLog` via constructor | The service does not close the supplied logger itself |
| **Sharing** (*share*) | Multiple components point to the same instance | `OrderService` and `ReportService` both receive the same logger | The designated owner still bears responsibility for closing |
| **Ownership transfer** (*transfer*) | Explicitly transferring management responsibility to the receiver | A method receives an `InputStream` and commits to closing it | Receiver closes it; caller stops using it per contract |

**Sharing** and **borrowing** can occur together: two services both borrow a dependency owned by the root. **Reference passing** is the operation of passing a reference value; **ownership transfer** occurs only when the API contract specifies that responsibility transfers too.

### 2.3. Ownership, Lifetime, and Garbage Collection Are Three Different Concerns

- **Ownership** answers: *who is responsible for managing the resource?*
- **Lifetime** answers: *over what interval is the object still valid to use?*
- **Garbage collection (GC)** concerns reclaiming memory of objects that are no longer reachable. GC does not guarantee closing files, sockets, transactions, or connections at the business-required moment.

A purely computational dependency holding no off-heap resources may not need a `close()` operation. Conversely, an `InputStream`, `Connection`, or `AutoCloseable` object usually requires explicit closing rules, even if it will eventually become unreachable.

## 3. Constructor Injection: Services Use Without Implicitly Owning

The example below uses an event-recording logger. Two services know only the **usage contract** `AuditLog`. The composition root creates, wires, and closes the `FileAuditLog` implementation.

```java
// File: App.java — Plain Java, no DI container
import java.io.BufferedWriter;
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

interface AuditLog {
    void append(String event);
}

final class FileAuditLog implements AuditLog, AutoCloseable {
    private final BufferedWriter writer;

    FileAuditLog(Path path) throws IOException {
        this.writer = Files.newBufferedWriter(
            path,
            StandardOpenOption.CREATE,
            StandardOpenOption.APPEND
        );
    }

    @Override
    public void append(String event) {
        try {
            writer.write(event);
            writer.newLine();
        } catch (IOException error) {
            throw new UncheckedIOException(error);
        }
    }

    @Override
    public void close() throws IOException {
        writer.close();
    }
}

final class OrderService {
    private final AuditLog auditLog;

    OrderService(AuditLog auditLog) {
        this.auditLog = java.util.Objects.requireNonNull(auditLog);
    }

    void place(String orderId) {
        auditLog.append("ORDER:" + orderId);
    }
}

final class ReportService {
    private final AuditLog auditLog;

    ReportService(AuditLog auditLog) {
        this.auditLog = java.util.Objects.requireNonNull(auditLog);
    }

    void exported(String reportId) {
        auditLog.append("REPORT:" + reportId);
    }
}

public class App {
    public static void main(String[] args) throws IOException {
        // Composition root: creates and owns the closeable resource.
        try (FileAuditLog log = new FileAuditLog(Path.of("audit.log"))) {
            // Both services borrow the same instance via constructor.
            OrderService orders = new OrderService(log);
            ReportService reports = new ReportService(log);

            orders.place("O-17");
            reports.exported("R-07");
        } // Root closes log after both services finish using it.
    }
}
```

Run the example with `javac App.java` and `java App`. The file `audit.log` receives two event lines; `try-with-resources` guarantees the root calls `close()` when exiting the block, even if an exception occurs inside the block.

```mermaid
flowchart TB
    Root[Composition root / App]
    Log[(One FileAuditLog)]
    Order[OrderService]
    Report[ReportService]

    Root -->|Creates, configures, closes| Log
    Root -->|Instantiates and injects| Order
    Root -->|Instantiates and injects| Report
    Order -.->|Borrows AuditLog| Log
    Report -.->|Borrows AuditLog| Log
```

Points to observe:

1. `OrderService` **depends on the `AuditLog` contract**, never calls `new FileAuditLog(...)`, and does not know how files are opened.
2. `FileAuditLog` implements `AutoCloseable`, while the `AuditLog` interface exposes only `append`. The services are not handed a `close()` API through the dependency contract.
3. Both services hold references to the same instance; there are not two file writers, and neither service assumes closing responsibility.
4. The root manages the sequence: create resource → wire → use → close. This is an example of **Inversion of Control (IoC)**: choosing the implementation and managing lifecycle are moved out of the business services.

The example above runs **sequentially**. `BufferedWriter` inside `FileAuditLog` is not designed here for concurrent `append` calls across threads; if sharing the logger across multiple threads, synchronization or a concurrency-safe implementation must be added. *Shareable by reference* is not synonymous with *thread-safe under concurrent execution*.

## 4. Passing a Reference Does Not Automatically Transfer Ownership

### 4.1. Constructor Receives and Stores a Reference

With constructor injection:

```java
AuditLog log = /* object prepared by the composition root */;
OrderService service = new OrderService(log);
```

After the call, both `log` at the root and the `service.auditLog` field (internal to the service) still point to **the same instance**. This is passing a reference for use, not an automatic *move* operation. Java does not invalidate the root's `log` variable after the constructor runs.

Therefore, you cannot deduce that "because it was injected, the service must close the dependency", or "because the service holds a `final` field, it is the owner". `final` only prevents reassigning the reference field after initialization; if the referenced object is mutable, its state can still be modified.

### 4.2. Borrowing a Reference: Caller Retains Ownership

```java
final class FileHeaderReader {
    // Borrows the stream; does not close the caller's resource.
    int readFirstByte(java.io.InputStream source) throws java.io.IOException {
        return source.read();
    }
}

// Caller owns the stream, even when passing it into the method.
try (java.io.InputStream input = java.nio.file.Files.newInputStream(path)) {
    int first = new FileHeaderReader().readFirstByte(input);
    // input remains usable within the try block if not yet at EOF/closed.
}
```

`readFirstByte`'s contract is **borrow**: it receives read permission during the call without deciding when the stream's lifecycle ends. The caller keeps control over `close()`.

### 4.3. Ownership Transfer: Must Be Clearly Stated in the Contract

```java
final class InputConsumer {
    /**
     * Takes ownership of source. Closes source before returning,
     * even if reading or processing data fails.
     * The caller must not continue using source after passing it in.
     */
    byte[] consumeAndClose(java.io.InputStream source)
            throws java.io.IOException {
        try (java.io.InputStream owned =
                 java.util.Objects.requireNonNull(source)) {
            return owned.readAllBytes();
        }
    }
}
```

The `try-with-resources` block expresses **closing responsibility accepted by the receiver**. However, Java does not prevent the caller from keeping another alias or continuing to use `source`. For this contract to hold, the caller must actively stop using old references, and all parties must agree on who closes. Avoid ownership-taking APIs like this when the same stream is shared among other consumers.

Names like `consumeAndClose`, Javadoc on ownership, and suitable API types help prevent misunderstandings. Merely naming a method `getX()` or `createX()` is not enough to establish ownership; documented contract semantics are the basis.

### 4.4. Reference Passing vs. Object Copying

When state isolation is needed, defensive copying can be used:

```java
final class RuleEngine {
    private final java.util.List<String> rules;

    RuleEngine(java.util.List<String> configuredRules) {
        this.rules = java.util.List.copyOf(configuredRules);
    }
}
```

`List.copyOf` ensures `RuleEngine` holds a list that cannot be modified via its API and is unaffected by additions/removals in the original list. However, this is a **shallow copy**: if elements are mutable objects, both lists can still point to the same individual elements. Copying also does not automatically resolve resource ownership inside each element.

## 5. Sharing a Dependency: When Does It Make Sense?

Suppose `A` and `B` both need `Dependency d`:

```java
Dependency d = createDependency();
A a = new A(d);
B b = new B(d);
```

Conceptually, we have the graph `A → d ← B`. Each edge is a usage relationship; only one place is assigned lifecycle management responsibility for `d`. This sharing pattern makes sense when the dependency has a sufficiently long lifecycle, a stable usage contract, and shared usage causes no state conflicts.

Easily shareable examples include **stateless** data converters, immutable configuration, or immutable calculation-only services. For objects holding mutable state, caches, buffers, transactions, or connections, you must review synchronization, transaction boundaries, and resource disposal rules before sharing across consumers.

| Dependency | Shareable? | Key condition |
| --- | --- | --- |
| Stateless `PriceCalculator` | Usually yes | Does not write shared state across calls |
| Immutable configuration | Usually yes | Values do not change within the expected scope |
| `FileAuditLog` | Possible | Root manages closing; if multithreaded, write safety must be handled |
| Mutable `List` used for temporary results | Requires care | Parties can observe/modify each other's state |
| Per-operation `Connection`/transaction | Usually not shared across operations | Tied to one unit of work and a deterministic end time |

**Sharing an instance is not sharing ownership.** If two services both call `close()` on an injected resource, the other service may end up holding a reference to a closed resource; many APIs will fail on subsequent use. A clearer rule is for the root to own shared resources while consumers perform only business operations.

## 6. Ownership Goes Hand in Hand With Scope and Lifecycle

In DI practice, **scope** describes the duration or context over which an instance is reused. The **owner** is the party responsible for ending the lifecycle appropriately for that scope.

| Illustrative scope | Example instances | Appropriate owner | Constraints |
| --- | --- | --- | --- |
| Application-wide (*application*) | Logger, immutable configuration | Application composition root | Close only after all consumers have stopped |
| Per request/session | Request context, transaction | Mechanism that creates and ends the request/session | Do not let the object outlive the request |
| Per operation (*operation*) | Input stream, unit of work | Method that creates/receives ownership | Close as soon as the operation finishes |
| Per consumer (*transient*) | Stateless helper or private object | Component creating/wiring per contract | If it holds resources, still determine who closes |

Note: the labels above are **lifecycle models**, not special Java syntax. A DI container can help enforce scopes later, yet scope does not automatically answer every ownership question—especially when an `AutoCloseable` dependency is created by a factory or handed out beyond the container's boundary.

### 6.1. Avoiding Short-Lived Dependencies Retained by Long-Lived Objects

Consider a `ReportScheduler` that lives for the entire application runtime yet directly stores a `RequestContext` created for a specific request:

```java
// INCORRECT lifecycle example if the scheduler outlives the request.
final class ReportScheduler {
    private final RequestContext request;

    ReportScheduler(RequestContext request) {
        this.request = request;
    }
}
```

After the request ends, the scheduler still holds the reference; the context may contain stale data or already-closed resources. This issue is commonly called a **captive dependency**: a long-lived object capturing a dependency from a shorter-lived scope.

The fix is to adjust creation and usage boundaries: pass the context into each invocation while it is valid, or inject a *factory/provider* with clear scope opening and closing contracts. Do not store a request-scoped instance directly inside an application singleton.

### 6.2. Using a Factory Does Not Negate Dependency Injection

Not every dependency must be created once at startup. For operation-scoped resources, you can inject a **factory** instead of injecting the resource directly:

```java
interface SourceFactory {
    java.io.InputStream open() throws java.io.IOException;
}

final class ImportService {
    private final SourceFactory sourceFactory;

    ImportService(SourceFactory sourceFactory) {
        this.sourceFactory = sourceFactory;
    }

    int countBytes() throws java.io.IOException {
        // Service owns the stream supplied by the factory on each call.
        try (java.io.InputStream source = sourceFactory.open()) {
            int count = 0;
            while (source.read() != -1) {
                count++;
            }
            return count;
        }
    }
}
```

The composition root chooses the `SourceFactory` implementation; `ImportService` knows only the contract for opening a stream. **The factory transfers ownership of the new stream** to `countBytes()`, while `SourceFactory` itself remains an injected dependency. This illustrates that the owner of a short-lived resource can be an operation, not necessarily the root.

## 7. Designing APIs So Ownership Is Easy to Recognize

When designing a dependency boundary, answer these questions clearly:

1. **Who creates the instance?** Root, factory, consumer, or an external API?
2. **Who uses it and until when?** Can any consumer remain active after the resource ends?
3. **Can it be shared?** Does the dependency have mutable state, request/transaction limits, or synchronization requirements?
4. **Who closes or releases it?** Bind that action to a scope with a well-defined endpoint.
5. **When passed across an API, is the receiver borrowing or taking ownership?** Document the contract explicitly, especially for `AutoCloseable`.

Concrete implementation guidelines:

- Inject a **minimal operational interface** into consumers, such as `AuditLog` with `append`; keep lifecycle-management APIs at the owner, such as `FileAuditLog.close()` at the root.
- Use `try-with-resources` wherever closing an `AutoCloseable` is owned. If ownership is transferred, document it clearly in the method specification and structure code to avoid double-closing.
- Keep required dependencies in the constructor and use `Objects.requireNonNull` if `null` is invalid; dependency relationships become explicit upon service creation.
- Avoid letting services fetch dependencies from global variables, static singletons, or a service locator: those hide the assembler and obscure who manages lifecycles.
- Do not treat `final`, `private`, or multiple aliases as proof of ownership; they only govern accessibility or reference reassignment.

For closeable dependencies, a simple convention worth adopting is: **"An injected dependency is a borrowed resource unless the contract explicitly states the receiver assumes ownership."** This is a system convention, not a rule enforced automatically by Java or DI.

## 8. Testing Dependency Relationships in Plain Java

You do not need to open a real file to test `OrderService`: create a test double implementing the same `AuditLog` contract, pass it through the constructor, and verify observable behavior.

```java
// File: AppTest.java — compile alongside App.java
import java.util.ArrayList;
import java.util.List;

final class RecordingAuditLog implements AuditLog {
    final List<String> events = new ArrayList<>();

    @Override
    public void append(String event) {
        events.add(event);
    }
}

public class AppTest {
    public static void main(String[] args) {
        RecordingAuditLog fake = new RecordingAuditLog();
        OrderService service = new OrderService(fake);

        service.place("O-18");

        if (!fake.events.equals(List.of("ORDER:O-18"))) {
            throw new AssertionError("Sự kiện ghi không đúng: " + fake.events);
        }
        System.out.println("PASS");
    }
}
```

Run `javac App.java AppTest.java` and `java AppTest`. This test proves the service needs only **the injected contract** and does not instantiate `FileAuditLog`, open files, or release resources itself. When verifying ownership of an `AutoCloseable`, you can build a fake that counts `close()` calls and verify the *root/factory/operation* closes at the right time; do not impose closing expectations on a service that is merely borrowing.

## 9. Common Design Mistakes

| Symptom | Consequence | Fix |
| --- | --- | --- |
| Service calls `new FileAuditLog(...)` directly inside constructor | Duplicate resource creation, hard to swap in tests, hard to unify lifecycle | Move creation/wiring to the composition root |
| Two consumers both assume they own the same stream | One closes early, causing the other to fail; possible double close | Designate one closer; all other parties borrow |
| Consumer retains a dependency already closed by the root | Holds a reference, yet the object is no longer valid to use | Align usage scope within the owner's lifetime |
| Passing a request context into an application singleton | Retains stale state or resources whose scope already ended | Pass per call or use a properly scoped provider |
| Sharing a mutable object across multiple threads | Race conditions, inconsistent data | Use immutable objects, isolate by scope, or synchronize appropriately |
| Assuming `final`/copying a reference creates a clone | Consumers unintentionally affect one another | Distinguish aliasing from defensive/deep copies |
| Relying on GC instead of `close()` | Off-heap resources may be held too long | Use explicit contracts and deterministic close points, typically `try-with-resources` |

## 10. Self-Check Exercises

**Scenario A.** `Application` creates one `MetricsClient` and injects it into three services. One service calls `close()` on the client after finishing a request, while the other two services are still using it.

Identify the ownership flaw and how to adjust it. **Suggested answer:** all three services share one instance; if the root owns the client, services only borrow it and must not close it themselves. The root closes the client after all three finish using it. If you want a per-request client, change the creation scope instead of letting services arbitrarily close a shared instance.

**Scenario B.** `DataImporter` receives an `InputStream` via its constructor. The caller keeps the stream in a `try-with-resources`; `DataImporter` also closes the stream when done.

Where is the ambiguity? **Suggested answer:** two places claim closing responsibility for the same resource. Choose and clearly document one contract: either the importer borrows and lets the caller close, or the importer takes ownership, in which case the caller stops using it and organizes closing consistently. Do not rely on a specific `close()` implementation happening to be idempotent as an excuse to skip the agreement.

**Scenario C.** An application worker needs to process independent files, each with its own stream. Should a single shared stream be pre-injected into the worker?

**Suggested answer:** usually no. Inject a `SourceFactory`, open a stream per operation, and close it within the same scope. This gives each file its own lifecycle while keeping data-source selection decoupled from processing logic.

## 11. Takeaways

DI and IoC **separate using a dependency from creating and wiring it**. Constructor injection passes a reference and makes the dependency relationship explicit; it does not automatically transfer ownership. The composition root is the right place to manage shared application-lifetime dependencies, while short-lived resources can be created via factories and owned per operation.

When inspecting any edge in an object graph, always determine three separate things: **who uses it**, **who owns it**, and **until when the object remains valid**. When these three are clear, scaling from plain Java to DI containers, scope management, and testing becomes much easier to control.
