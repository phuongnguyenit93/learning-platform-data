# Avoiding Double Close or Using an Already-Closed Resource

## 1. The Problem: Reference Remains, Yet the Resource Is No Longer Usable

In Java, a variable can continue holding a reference to an object after that object has closed a file, socket, connection, or another resource. The object still exists in memory, yet operations on it may fail.

Two errors to distinguish are:

1. **Double close:** multiple places call `close()` on one resource, or the same place closes an already-closed resource again.
2. **Use after close:** a component continues reading, writing, or calling a resource's API after its valid lifecycle has ended.

For example, `OrderService` and `ReportService` both receive a logger. If `OrderService` closes the logger itself after recording an order, `ReportService` may fail when writing a report, even though it still holds a valid Java reference to that very logger.

This is the **Resource Ownership** topic in the **Dependency Injection (DI)** module. When learning **Dependency Injection** and **Inversion of Control (IoC)**, moving object creation and wiring out to the **composition root** helps answer who owns a dependency and when it may be closed. This lesson practices plain Java, constructor injection, scopes, lifecycles, and testing before examining DI containers.

After this lesson, you will be able to assign resource closing responsibilities in an object graph, avoid double close and use-after-close, choose the right `try-with-resources` scope, organize lifecycle-based shutdown, and test these rules using test doubles.

## 2. Owning, Borrowing, and Sharing Are Three Relationships to Keep Separate

Passing a reference such as `new OrderService(log)` **does not copy** `log` and **does not automatically transfer ownership**. Constructor injection only makes the dependency explicit. Closing responsibility must be established by contract and wiring.

| Relationship | Meaning | Rule for `close()` |
| --- | --- | --- |
| **Owner** | Component responsible for managing the resource's lifecycle | Closes at the exact end of the ownership boundary |
| **Borrower** | Component receiving a reference to operate within permitted bounds | Does not close the provider's resource itself, unless the contract grants authority |
| **Sharing** | Two or more components pointing to the same instance | Only shares usage rights; closing authority still requires one clear responsible party |
| **Ownership transfer** | API stipulates the recipient takes over closing | Recipient closes; sender stops using or closing it per that contract |

With a shared logger, the responsibility diagram should look like this:

```mermaid
flowchart TB
    Root["Composition root: owner"]
    Log["FileAuditLog: shared resource"]
    Orders["OrderService: borrower"]
    Reports["ReportService: borrower"]

    Root -->|"creates and closes when application ends"| Log
    Root -->|"constructor injection"| Orders
    Root -->|"constructor injection"| Reports
    Orders -.->|"record(...), no close"| Log
    Reports -.->|"record(...), no close"| Log
```

**Useful working rule:** an injected dependency is normally treated as a **borrowed resource**, unless a public contract specifies that the recipient owns it. This is a **design convention**, not a mechanism checked automatically by the Java compiler.

### 2.1. GC Does Not Replace Closing Mechanisms

The garbage collector handles memory reclamation for unreachable objects. It does not guarantee that releasing file descriptors, locks, connections, or transactions happens when the program needs it. Therefore, for closeable resources, establish the lifecycle endpoint and call `close()` per contract, typically with `try-with-resources`.

### 2.2. Not Every `close()` Has the Same Contract

Java distinguishes two important interfaces:

- `AutoCloseable` defines `close()` and enables `try-with-resources`. This interface **does not guarantee** that every implementation can have `close()` called repeatedly without side effects, even though idempotent design is often encouraged.
- `java.io.Closeable` extends `AutoCloseable` and specifies that calling `close()` on an already-closed stream has no effect. However, just because a particular implementation permits repeated closing does not mean multiple components should manage its lifecycle together.

Libraries outside the JDK may use `close()` to return a connection to a pool, finalize a session, or update state. A duplicate close may be ignored, rejected, or cause side effects depending on the contract. **Do not rely on the assumption that "closing a second time is always safe."**

## 3. Common Paths Leading to Double Close and Use-After-Close

### 3.1. Consumer Closes an Injected Dependency Itself

```java
// WRONG example: service receives a shared resource and closes it itself.
final class BadOrderService {
    private final FileAuditLog auditLog;

    BadOrderService(FileAuditLog auditLog) {
        this.auditLog = auditLog;
    }

    void place(String orderId) throws java.io.IOException {
        try (FileAuditLog borrowed = auditLog) {
            borrowed.record("ORDER " + orderId);
        } // Closes logger as soon as place() finishes.
    }
}
```

If the composition root also injects the same `FileAuditLog` into another service and plans to close it at shutdown, this code creates two parties performing `close()`. Another service calling `record` later will use a closed resource. The flaw lies in the **ownership boundary**, not in `try-with-resources` itself.

**Fix:** the service only receives the operational interface `AuditLog`; the root keeps the `FileAuditLog` object with `close()` and manages its entire lifecycle.

### 3.2. Using `try-with-resources` at the Wrong Scope

`try-with-resources` always closes the declared resource upon leaving the block, even if the body throws an exception. Thus, the following lines can be **wrong** if `sharedConnection` is borrowed and still used elsewhere:

```java
// Wrong when sharedConnection is not owned by this method.
try (java.sql.Connection connection = sharedConnection) {
    // work ...
}
// Connection has had close() called, even though the owner's scope has not ended.
```

Conversely, `try-with-resources` is the right choice when the method **creates** or **receives transferred ownership of** a short-lived resource. You cannot decide solely from whether the reference was passed via a parameter or a field.

### 3.3. Owner Closes Before All Consumers Finish

Suppose the root closes the logger before an asynchronous task writes its final log entry. The task may hold a valid reference yet hit a closed resource:

```text
T0: Root creates logger and injects into Worker
T1: Worker starts asynchronous work
T2: Root calls logger.close()
T3: Worker calls logger.record(...)  -> use after close
```

The solution belongs to **lifecycle**: stop accepting new work, wait for or cancel work currently using the resource per contract, and only then close the shared dependency. A simple `closed` flag only helps detect the bug; it does not resolve the race between `record()` and `close()` across different threads.

### 3.4. Two Wrappers Closing the Same Underlying Resource

For example, `BufferedReader` can wrap `InputStreamReader`, which wraps an `InputStream`. Closing the outer wrapper usually closes the resource it wraps as well:

```java
// Redundant closing responsibility for the same stream:
try (java.io.InputStream stream = java.nio.file.Files.newInputStream(path);
     java.io.BufferedReader reader = new java.io.BufferedReader(
         new java.io.InputStreamReader(
             stream, java.nio.charset.StandardCharsets.UTF_8))) {
    System.out.println(reader.readLine());
}
// First reader.close() closes stream too; then stream.close() is called again.
```

With standard `Closeable` classes, the second close usually causes no error, yet registering both a **delegate-owning wrapper** and the **delegate** still duplicates responsibility. A simpler approach when only reading text:

```java
try (java.io.BufferedReader reader = java.nio.file.Files.newBufferedReader(
        path, java.nio.charset.StandardCharsets.UTF_8)) {
    System.out.println(reader.readLine());
}
```

When designing your own wrapper, document clearly whether the wrapper's `close()` closes the delegate. Do not guess that all wrappers and libraries share the same policy.

## 4. Complete Example: Composition Root Owns the Shared Resource

The next example builds a plain Java application:

- `FileAuditLog` manages a `BufferedWriter` and implements `AutoCloseable`.
- `OrderService` and `ReportService` receive the **usage contract** `AuditLog` via constructor.
- `App.main` creates one logger instance, injects it into both services, and closes the logger after both services finish.

Create **`App.java`** (JDK 11 or higher):

```java
import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.Objects;

// Contract needed by services: write only, no lifecycle management.
interface AuditLog {
    void record(String event) throws IOException;
}

// Infrastructure implementation: owns the internal BufferedWriter.
final class FileAuditLog implements AuditLog, AutoCloseable {
    private final BufferedWriter writer;
    private boolean closed;

    FileAuditLog(Path path) throws IOException {
        writer = Files.newBufferedWriter(
            path,
            StandardCharsets.UTF_8,
            StandardOpenOption.CREATE,
            StandardOpenOption.APPEND
        );
    }

    @Override
    public void record(String event) throws IOException {
        if (closed) {
            throw new IllegalStateException("Audit log is closed");
        }
        writer.write(event);
        writer.newLine();
    }

    @Override
    public void close() throws IOException {
        if (closed) {
            return; // Specific decision of this implementation.
        }
        closed = true;
        writer.close();
    }
}

final class OrderService {
    private final AuditLog auditLog;

    OrderService(AuditLog auditLog) {
        this.auditLog = Objects.requireNonNull(auditLog, "auditLog");
    }

    void place(String orderId) throws IOException {
        auditLog.record("ORDER " + orderId);
    }
}

final class ReportService {
    private final AuditLog auditLog;

    ReportService(AuditLog auditLog) {
        this.auditLog = Objects.requireNonNull(auditLog, "auditLog");
    }

    void export(String reportId) throws IOException {
        auditLog.record("REPORT " + reportId);
    }
}

public final class App {
    public static void main(String[] args) throws IOException {
        // Composition root: owner of the shared logger.
        try (FileAuditLog ownedLog = new FileAuditLog(Path.of("audit.log"))) {
            OrderService orders = new OrderService(ownedLog);
            ReportService reports = new ReportService(ownedLog);

            orders.place("O-17");
            reports.export("R-09");
        } // Root calls close() after the final usage.
    }
}
```

Compile and run:

```bash
javac App.java
java App
```

`audit.log` will have two lines appended:

```text
ORDER O-17
REPORT R-09
```

Note `StandardOpenOption.APPEND`, so subsequent runs **append** without erasing previous contents. The goal of the lesson is controlling lifetime, not building a production audit system. This example runs sequentially; `BufferedWriter` and the `closed` flag are not protected for concurrent `record` and `close` calls. If multiple threads use the same instance, you need synchronization, a queue, or a logger with an appropriate thread-safe contract.

### 4.1. Why Does the Example Avoid Both Bugs?

1. Only `App` holds responsibility for closing `ownedLog`. Both services receive `AuditLog`, which has no `close()` method on the injected contract.
2. `try-with-resources` spans the entire usage of both services; the owner does not close prematurely.
3. If `orders.place(...)` or `reports.export(...)` throws an exception, the root still calls `close()` upon leaving the block.
4. `FileAuditLog.close()` in the example **ignores a second close when run sequentially**. This is only a defensive measure in the implementation; proper design still means **one owner**, rather than relying on repeated `close()` calls.
5. `record` rejects calls after closing with `IllegalStateException`. This flag helps catch lifecycle misuse, yet **does not automatically invalidate old references**.

This also illustrates **IoC**: services do not decide the logger implementation, how the file is opened, or when it closes; those decisions move outside to the composition root. A DI container can assist with wiring later, yet establishing ownership remains essential.

## 5. Safe Closing When Exceptions Occur

For a resource owned by the block itself, prefer:

```java
try (java.io.InputStream input = java.nio.file.Files.newInputStream(path)) {
    // Read input. If the operation throws, input is still closed.
    input.read();
}
```

Avoid repeating close calls in `finally` if the resource is already managed by `try-with-resources`:

```java
java.io.InputStream input = java.nio.file.Files.newInputStream(path);
try (java.io.InputStream owner = input) {
    input.read();
} finally {
    // DO NOT call input.close() again: try-with-resources already handled it.
}
```

### 5.1. Multiple Resources: Closed in Reverse Declaration Order

`try-with-resources` closes resources **in the reverse order** of declaration. This matters when one resource depends on an underlying resource:

```java
try (FirstResource first = openFirst();
     SecondResource second = openSecond(first)) {
    // Use both.
}
// Closes second first, then first.
```

The snippet above is illustrative code because `FirstResource` and `SecondResource` are not yet defined. In real applications, arrange closing order so the dependent component stops working **before** the component it needs. If `second.close()` already closes `first`, do not put both in the same resource header by default.

### 5.2. Body Errors and Close Errors

`close()` can throw an exception. When the `try` body has thrown an exception and `close()` also throws, Java keeps the body's exception as the primary exception and attaches close errors to the **suppressed exceptions** list, accessible via `Throwable.getSuppressed()`. When the body has no error but `close()` fails, the close error is thrown as declared.

When investigating incidents, inspect both the primary exception and suppressed exceptions. Do not write `catch (Exception ignored)` around `close()` to "avoid shutdown errors," because you can lose information about failed resource releases.

## 6. Factory Creating Short-Lived Resources: Who Closes?

Not every dependency lives for the entire application. Input streams are usually valid for **a single operation**. You can inject a factory, after which the using method **owns the newly created stream** by contract:

```java
interface InputFactory {
    // Contract: each open() returns a new stream;
    // the caller owns and is responsible for closing the stream.
    java.io.InputStream open() throws java.io.IOException;
}

final class ImportService {
    private final InputFactory inputFactory;

    ImportService(InputFactory inputFactory) {
        this.inputFactory = java.util.Objects.requireNonNull(inputFactory);
    }

    long countBytes() throws java.io.IOException {
        try (java.io.InputStream owned = inputFactory.open()) {
            long count = 0;
            while (owned.read() != -1) {
                count++;
            }
            return count;
        }
    }
}

// Composition root selects the factory implementation:
InputFactory factory = () -> java.nio.file.Files.newInputStream(path);
ImportService importer = new ImportService(factory);
```

Here `ImportService` borrows the injected **factory**, while `countBytes` receives **ownership of each stream** returned by the factory. The two objects have different scopes. If the factory returned the same already-used stream, the "new stream each time" contract would be violated, potentially causing missing reads or use-after-close.

In another API, a factory might return a resource borrowed from a pool with its own `close()` rule. Therefore, read and document the contract clearly: **who closes, when it closes, and what closing does**; method names `get`, `open`, or `create` alone are not enough to determine ownership.

## 7. Testing Close Counts and Use-After-Close in Plain Java

A test double helps verify lifecycle behavior without opening real files or needing a DI container. We create `CountingAuditLog` implementing `AuditLog` and `AutoCloseable`:

- Each close increments `closeCalls`; closing twice throws an exception to expose the bug.
- Once closed, `record` rejects usage.
- The test creates two services from the same instance, invokes them within scope, and leaves closing ownership to the root/test.

Create **`AppTest.java`** next to `App.java`:

```java
import java.io.IOException;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

final class CountingAuditLog implements AuditLog, AutoCloseable {
    final List<String> events = new ArrayList<>();
    int closeCalls;
    boolean closed;

    @Override
    public void record(String event) {
        if (closed) {
            throw new IllegalStateException("use after close");
        }
        events.add(event);
    }

    @Override
    public void close() {
        closeCalls++;
        if (closed) {
            throw new IllegalStateException("double close");
        }
        closed = true;
    }
}

public final class AppTest {
    public static void main(String[] args) throws IOException {
        CountingAuditLog log = new CountingAuditLog();
        OrderService orders = new OrderService(log);
        ReportService reports = new ReportService(log);

        try (CountingAuditLog owner = log) {
            orders.place("O-1");
            reports.export("R-1");
        }

        check(log.closeCalls == 1, "resource must close exactly once");
        check(log.closed, "resource must be closed");
        check(log.events.equals(Arrays.asList("ORDER O-1", "REPORT R-1")),
              "unexpected events: " + log.events);

        // Prove the service keeps the reference but is no longer allowed to use it.
        boolean rejected = false;
        try {
            orders.place("O-2");
        } catch (IllegalStateException expected) {
            rejected = true;
        }
        check(rejected, "use after close must be rejected");
        check(log.closeCalls == 1, "service must not close borrowed log");

        // Exception in the body does not skip the close step.
        CountingAuditLog onFailure = new CountingAuditLog();
        try (CountingAuditLog owner = onFailure) {
            throw new IllegalArgumentException("simulated failure");
        } catch (IllegalArgumentException expected) {
            // Body ends with an error as expected.
        }
        check(onFailure.closeCalls == 1, "close on failure");

        System.out.println("PASS");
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
javac App.java AppTest.java
java AppTest
```

The expected output is `PASS`. This test confirms that **the root performs exactly one close**, services share without closing themselves, and calls after lifecycle termination are caught.

In the test, having the fake throw on double close is meant to **surface design errors**; it does not claim that every real `AutoCloseable` must throw on subsequent closes. Nor do you need to turn every test into a `closeCalls` check: add lifecycle checks only when lifecycle is an important behavior of that resource type.

## 8. Designing Resources with Safe `close()`

### 8.1. Avoid Treating Idempotent Close as a Substitute for Ownership

An implementation may intentionally make `close()` **idempotent**: calling it twice sequentially has the same effect as calling it once. In `FileAuditLog` in section 4, this is done with the `closed` flag. That is good defense when a resource might be closed across layered shutdowns, yet it should not be used to legitimize multiple consumers closing the same dependency themselves.

The reason: even if the second close is a no-op, **the first close can still happen too early**. Another consumer may suffer a use-after-close error. Sound design still requires a single owner and a clear close point.

### 8.2. When Closing Fails, Define the Resulting State

Suppose a resource's `close()` throws an `IOException` while releasing. Do not assume that calling `close()` again will fix the problem. The contract must state whether retrying is allowed, whether the resource remains valid, and how errors are reported. Depending on the API, the resource may be considered to have entered a terminal state even if part of cleanup failed.

In the `FileAuditLog` example, the flag is set to `closed = true` **before** `writer.close()`, so subsequent `record` calls cannot keep using the resource once closing has begun. That is a choice for sequential illustration; real libraries may need richer state machines.

### 8.3. Concurrency Issues Require Lifecycle Coordination, Not Just a Flag

Across multiple threads, two actions can interleave:

```text
Thread A: checks closed == false
Thread B: calls close(), releases writer
Thread A: calls write() on the closed writer
```

Marking the flag `volatile` only helps visibility of state changes; it **does not turn checking and using together into an atomic unit**. If concurrent sharing across threads is permitted, you need a synchronization contract for `record`/`close`, controlled lease/reference counting, or shutdown coordination so all work finishes before closing. Which approach you choose depends on load and application semantics.

For asynchronous tasks, do not pass a request-scoped dependency to a callback allowed to run after the request ends. You can snapshot the necessary data or create a resource whose lifetime spans the callback; this boundary must be decided by the scope manager.

## 9. Analyzing Lifecycle by Scope

| Scope | Example Resource | Appropriate Owner | Close Point |
| --- | --- | --- | --- |
| Application-wide | HTTP client, logger, connection pool | Application composition root | After stopping consumers and background tasks |
| Per-request | Request context holding resources, unit of work | Request management component | When request processing truly finishes |
| Per-transaction | Checked-out transaction/connection | Transaction/unit-of-work manager | On commit/rollback or returning connection per contract |
| Per-operation | File stream, temporary writer | Method or object receiving ownership | Immediately after the operation finishes |
| Per-test | Fake `AutoCloseable`, DB fixture | Test setup/fixture | When the test or fixture scope ends |

**Scope and ownership are related, yet not identical.** Scope tells you in which context the resource exists; ownership determines who manages its termination. A DI container can create scopes and close resources it manages, yet resources opened via a factory inside a method still need their own responsible owner.

### 9.1. Closing in Dependency Order

If `WorkerService` needs `MessageClient` to finish work, and `MessageClient` needs `ConnectionPool`, a sound shutdown sequence is:

1. Stop accepting additional work at `WorkerService`.
2. Wait for/cancel in-flight tasks using the client per contract.
3. Close `MessageClient` if it has cleanup responsibilities.
4. Then close `ConnectionPool`, once no consumers need it.

Do not assume that **creation order** and **closing order** are the same; typically closing follows the reverse of the ownership/dependency chain. With `try-with-resources`, Java already performs reverse closing order for resources declared in the same block.

## 10. Common Mistakes and How to Handle Them

| Symptom | Potential Issue | Remedy |
| --- | --- | --- |
| Service has an injected dependency field and calls `close()` itself | Usurping ownership, prematurely closing a shared resource | Consumers only borrow; root or explicit owner closes |
| Two `try-with-resources` blocks manage aliases to the same instance | Possible repeated closing, one alias's scope ends early | Only one scope owns the instance; other aliases do not close |
| Resource is closed while background job still uses it | Use-after-close, timing-dependent intermittent errors | Wait for/cancel jobs before closing; track lifecycles |
| Both wrapper and delegate are registered for closing | Duplicate closing responsibility for underlying resource | Clarify which wrapper owns the delegate |
| Calling `close()` in `finally` after already using `try-with-resources` | Unintended repeated closing | Let a single closing mechanism handle it |
| Ignoring exceptions when `close()` fails | Losing information about failed resource release | Report errors and inspect suppressed exceptions |
| Treating `final` or a live reference as proof the resource is valid | `final` only prevents reassigning the reference | Verify lifecycle, ownership, and state |
| Closing a factory's resource right after injecting it into a singleton | Consumer holds an expired dependency | Ensure dependency lifetime spans the consumer |
| Sharing a mutable object across threads with only a `closed` flag | Race between use and close | Synchronize or coordinate shutdown per contract |
| Relying on idempotent close so two services can both close | May not throw double-close error, yet still closes early | Designate one owner; remaining services borrow |

## 11. Self-Check Exercises

**Exercise 1 — Two services, one HTTP client.** The composition root creates one HTTP client and injects it into `UserService` and `InvoiceService`. `UserService` calls `close()` after finishing a single request. Identify the bug and rewrite the closing point.

*Hint:* the client belongs to application scope and is managed by the root; both services merely borrow it. Close after stopping all tasks needing the client.

**Exercise 2 — Two aliases to the same stream.** The caller creates an `InputStream` and passes it to two consumers. The first consumer wraps the received reference in `try-with-resources` right away; the second consumer continues reading. What error can happen?

*Hint:* the first consumer closed the owner's stream. If independent reading is required, open two separate streams or agree on a single reading flow that distributes data appropriately.

**Exercise 3 — Error inside `close()`.** A `try-with-resources` block throws `IllegalStateException` in its body, then `close()` throws `IOException`. Which exception is primary, and how do you access the other exception?

*Hint:* the exception from the block body is primary; the exception from `close()` is attached to `getSuppressed()`.

**Exercise 4 — Late-running callback.** An async task holds an injected `RequestScopedConnection`, yet the request closes the connection before the callback runs. Propose how to organize the lifecycle.

*Hint:* transfer the needed data into immutable values, or create a resource whose scope spans the entire operation; wait for the task to finish before closing the owner if the contract permits.

**Exercise 5 — Write an ownership test.** Add a fake with `closeCalls` and `closed` fields. Verify that two services can use it while the resource is open, only the owner calls `close()`, and subsequent usage is rejected.

*Hint:* use constructor injection and a plain Java test double as in section 7; no DI container or real files needed.

## 12. Checklist Before Adding a Resource to the Object Graph

1. **Who creates the resource?** Composition root, factory, or business method?
2. **Who owns closing authority?** Is the reference-receiving contract a borrow or a transfer?
3. **Are there multiple aliases?** Do consumers share the instance while someone accidentally calls `close()`?
4. **Is the `try-with-resources` scope right?** Does the scope span all valid uses?
5. **Does the dependency live long enough?** Could any callback or worker use it after shutdown?
6. **Can close throw errors?** Who logs, handles, and reports failures?
7. **Does the wrapper close its delegate?** Are two mechanisms closing the same underlying resource?
8. **Has concurrency been examined?** Can close and use events execute concurrently?
9. **Are essential lifecycle tests in place?** Check close counts and post-close behavior with fakes.

## 13. Key Takeaways

**Prevent double close by designating one clear owner; prevent use-after-close by ensuring the resource stays alive until all consumers finish.** Constructor injection supplies dependencies without transferring ownership by default. The composition root usually manages long-lived shared resources; short-lived resources can be transferred in ownership per operation via a factory.

`try-with-resources` is a reliable resource-closing tool **when placed on the right owner and scope**. Idempotent close is only a defensive measure; you must still control closing timing, shutdown order, exceptions, and concurrent tasks. These principles help you learn and test Dependency Injection in plain Java before using a DI container to manage more complex scopes and lifecycles.
