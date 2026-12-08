# Testing Scope, Identity, and Resource Disposal

> **Chapter:** Testing  
> **Context:** In Dependency Injection (DI) and Inversion of Control (IoC), the composition root creates and wires dependencies; services receive objects via constructors. Beyond verifying business behavior, we must verify **which instances are shared, which are created per scope, and who is responsible for closing resources**. This lesson uses plain Java before discussing DI containers.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish three testing questions: **scope**, **instance identity**, and **lifecycle/resource disposal**.
2. Design `==`/`!=` checks for the right purpose without confusing them with `equals()` or content comparisons.
3. Write tests verifying an application-wide shared dependency alongside per-simulated-request instances.
4. Prove resources **do not close prematurely**, **close once at their owner**, and **cannot be used after closure** when the contract requires it.
5. Test failure paths with `try-with-resources` to prevent resource leaks when operations throw exceptions.
6. Distinguish plain Java tests of wiring contracts from real integration tests of scope and lifecycle in a DI container.
7. Identify limitations around concurrency, async tasks, connection pools, and destruction callbacks when writing tests.

## 2. Scope, Identity, and Lifetime Are Not the Same Concept

**Scope** describes the span over which a dependency is active and its creation/sharing policy. **Identity** concerns whether two references point to **the exact same object**. **Lifetime** spans from the moment an instance is created until it is no longer used or the resource it represents is closed.

| Question | Example | How to Observe in Tests |
| --- | --- | --- |
| **Scope** | Does each request get its own `RequestContext`? | Open two independent request scopes and compare the objects obtained. |
| **Identity** | Within one request, do consumers share the same context? | Use `==` to compare references. |
| **Creation count** | Does the factory create a new object on every `open()`? | Count instantiations or verify distinct instances. |
| **Close timing** | Does the context close when the request ends or when one service finishes? | Fake/spy tracks closed state and `close()` call count. |
| **Ownership** | May a service close the shared HTTP client? | Verify the resource stays open after a request and only the owner closes it at the end. |
| **Post-close safety** | Can a handler holding an expired context keep running? | Invoke after `close()` and check the contract-specified behavior. |

These three axes are related, yet **none implies the others**. Two distinct objects can hold identical values, two references to one object can appear in many places, and an object created by a container is not necessarily closed automatically by that container across all scopes.

### 2.1. Checking Identity Accurately

In Java:

```java
Object a = new Object();
Object b = new Object();
Object alias = a;

System.out.println(a == alias); // true: same object
System.out.println(a == b);     // false: two different objects
```

In scope testing, `a == b` answers **do two references point to the exact same instance?**. `a.equals(b)` may be overridden to compare **values**; it does not verify identity.

`System.identityHashCode(a)` is also not conclusive proof of identity: distinct objects **can collide on hash codes**. Whenever both references are available to compare, use `==`/`!=` directly.

### 2.2. Scope Names Are Not Java Language Guarantees

Common terms:

- **Application/singleton scope:** one instance is reused within a managed domain, such as an application context. It does not inherently mean “unique across the entire JVM.”
- **Request scope:** one instance is shared within a single request, while another request gets a different instance; request boundaries must be clearly defined.
- **Prototype/transient:** each request for a dependency can yield a fresh instance per contract. It does not mean a prototype injected into a singleton is re-created on **every business method call**.
- **Operation/job scope:** a resource is valid only during one specific unit of work.

Plain Java has no built-in container scopes. We **model** creation and disposal policies explicitly with factories and `try-with-resources` blocks to understand and test those commitments.

## 3. From DI Design to a Testing Matrix

Suppose an application processes events across multiple requests:

- One application-wide shared `Transport` sends events (in the example, simply prints to the console).
- Each request gets its own `RequestContext` holding a request ID and active state.
- Each request gets its own `RequestHandler`, receiving the shared `Transport` and that request's `RequestContext` via constructor injection.
- `RequestScopeFactory` builds the object graph for each request, yet **does not own `Transport`**.
- The composition root owns `Transport` and closes it after **every request using it has completed**.

```mermaid
flowchart TB
    Root["Composition root / test root"]
    Transport["Transport: application-scoped"]
    Factory["RequestScopeFactory"]
    ScopeA["RequestScope A"]
    ScopeB["RequestScope B"]
    ContextA["RequestContext A"]
    ContextB["RequestContext B"]
    HandlerA["RequestHandler A"]
    HandlerB["RequestHandler B"]

    Root -->|"creates and owns"| Transport
    Root -->|"injects Transport"| Factory
    Factory -->|"open(A)"| ScopeA
    Factory -->|"open(B)"| ScopeB
    ScopeA --> ContextA
    ScopeA --> HandlerA
    ScopeB --> ContextB
    ScopeB --> HandlerB
    HandlerA -->|"uses"| ContextA
    HandlerB -->|"uses"| ContextB
    HandlerA -->|"borrows"| Transport
    HandlerB -->|"borrows"| Transport
    Root -.->|"closes last"| Transport
```

Expected invariants:

| Rule to Verify | Desired Check |
| --- | --- |
| Two separate requests use separate contexts | `contextA != contextB` |
| Within one request, fetching the handler twice returns the same instance | `scopeA.handler() == scopeA.handler()` |
| Handlers for two requests are different instances | `handlerA != handlerB` |
| Two requests use the same root-provided transport | Calls from both requests reach **the exact fake transport** injected into the factory |
| Closing request A does not close the shared transport | `transport.closeCalls() == 0` after A closes |
| Ending scope A invalidates context A | `contextA.isClosed()`; calling an escaped handler is rejected |
| Closing scope B does not close B twice | `contextB.closeCalls() == 1` |
| Ending root finally closes the transport | `transport.closeCalls() == 1` after the owner block ends |
| An exception in the request body still cleans up the context | `closeCalls() == 1` on the error path |

Note that **the close-exactly-once rule** is a requirement of the model under test; not all Java `AutoCloseable` implementations must reject or be idempotent on repeated closes.

## 4. Plain Java: An Object Graph with Two Lifetime Levels

Create `Main.java` with the **entire** contents below. All classes reside in one file so the example compiles cleanly with the JDK without a container.

```java
import java.util.Objects;

// Minimal contract needed by handlers; does not expose close().
interface Transport {
    void deliver(String requestId, String event);
}

// Application-scoped resource; owner has authority to call close().
final class ConsoleTransport implements Transport, AutoCloseable {
    private boolean closed;
    private int deliveries;
    private int closeCalls;

    @Override
    public void deliver(String requestId, String event) {
        if (closed) {
            throw new IllegalStateException("Transport is closed");
        }
        deliveries++;
        System.out.println("SEND " + requestId + ": " + event);
    }

    int deliveries() {
        return deliveries;
    }

    int closeCalls() {
        return closeCalls;
    }

    boolean isClosed() {
        return closed;
    }

    @Override
    public void close() {
        if (closed) {
            throw new IllegalStateException("Transport closed twice");
        }
        closed = true;
        closeCalls++;
        System.out.println("CLOSE transport");
    }
}

// Dedicated context per simulated request.
final class RequestContext implements AutoCloseable {
    private final String requestId;
    private boolean closed;
    private int closeCalls;

    RequestContext(String requestId) {
        if (requestId == null || requestId.trim().isEmpty()) {
            throw new IllegalArgumentException("requestId is required");
        }
        this.requestId = requestId;
    }

    String requestId() {
        requireOpen();
        return requestId;
    }

    void requireOpen() {
        if (closed) {
            throw new IllegalStateException(
                    "RequestContext is already closed");
        }
    }

    boolean isClosed() {
        return closed;
    }

    int closeCalls() {
        return closeCalls;
    }

    @Override
    public void close() {
        if (closed) {
            throw new IllegalStateException("Context closed twice");
        }
        closed = true;
        closeCalls++;
    }
}

// Consumer receives both shared and request-scoped dependencies via constructor.
final class RequestHandler {
    private final Transport transport;
    private final RequestContext context;

    RequestHandler(Transport transport, RequestContext context) {
        this.transport = Objects.requireNonNull(
                transport, "transport");
        this.context = Objects.requireNonNull(
                context, "context");
    }

    void handle(String event) {
        context.requireOpen();
        if (event == null || event.trim().isEmpty()) {
            throw new IllegalArgumentException("event is required");
        }
        transport.deliver(context.requestId(), event);
    }
}

// Owner of the request context; DOES NOT own the shared transport.
final class RequestScope implements AutoCloseable {
    private final RequestContext context;
    private final RequestHandler handler;
    private boolean closed;

    RequestScope(String requestId, Transport transport) {
        this.context = new RequestContext(requestId);
        this.handler = new RequestHandler(transport, context);
    }

    RequestContext context() {
        requireOpen();
        return context;
    }

    RequestHandler handler() {
        requireOpen();
        return handler;
    }

    private void requireOpen() {
        if (closed) {
            throw new IllegalStateException("RequestScope is closed");
        }
    }

    @Override
    public void close() {
        if (closed) {
            throw new IllegalStateException("Scope closed twice");
        }
        closed = true;
        context.close();
    }
}

// Factory holds the shared dependency and opens a new graph per request.
final class RequestScopeFactory {
    private final Transport transport;

    RequestScopeFactory(Transport transport) {
        this.transport = Objects.requireNonNull(
                transport, "transport");
    }

    RequestScope open(String requestId) {
        return new RequestScope(requestId, transport);
    }
}

public class Main {
    public static void main(String[] args) {
        // Composition root owns the shared transport.
        try (ConsoleTransport transport = new ConsoleTransport()) {
            RequestScopeFactory scopes = new RequestScopeFactory(transport);

            // Each request scope owns its own context.
            try (RequestScope request = scopes.open("REQ-101")) {
                request.handler().handle("created");
            }
            try (RequestScope request = scopes.open("REQ-102")) {
                request.handler().handle("updated");
            }

            // Both requests closed, yet transport remains open here.
            System.out.println(
                    "deliveries=" + transport.deliveries());
        } // Only now does the owner close the transport.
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
SEND REQ-101: created
SEND REQ-102: updated
deliveries=2
CLOSE transport
```

### 4.1. Why This Structure?

**`Transport` exposes only `deliver(...)`**, with no `close()`. `RequestHandler` borrows the injected transport and has no reason to close it. `ConsoleTransport` additionally implements `AutoCloseable` so the **composition root** can close the instance it created.

**`RequestScopeFactory` holds the shared transport**. Each `open(requestId)` call builds a `RequestScope` containing a fresh context and handler. Those instances live for that simulated request and are not retained for future requests.

**`RequestScope` owns `RequestContext`**. `try-with-resources` calls `RequestScope.close()` upon exiting the block, even if processing throws an exception. The scope closes only the context, never the transport.

**Two independent levels of ownership:** root is responsible for the transport; request scope is responsible for the context. Having a service hold references to both does not make the service their owner.

### 4.2. A Framework-Independent Lesson

Constructor injection, factories, and `try-with-resources` here are all plain Java. A DI container can automate creating/resolving object graphs and scopes similarly, yet **explicit configuration and contracts** determine what is shared, what is created fresh, and who cleans up. Never assume a request scope exists automatically just because a class name contains the word `Request`.

## 5. Testing Scope, Identity, and Close with a Fake

We keep `Main.java` intact, swapping the console adapter for `RecordingTransport` to measure side effects without depending on stdout, networking, or a database.

Create `ScopeIdentityResourceTest.java` **in the same directory**:

```java
// Fake merely tracks usage count and close count.
final class RecordingTransport implements Transport, AutoCloseable {
    private int deliveries;
    private int closeCalls;
    private boolean closed;
    private String lastRequestId;

    @Override
    public void deliver(String requestId, String event) {
        if (closed) {
            throw new IllegalStateException("Transport is closed");
        }
        deliveries++;
        lastRequestId = requestId;
    }

    int deliveries() {
        return deliveries;
    }

    int closeCalls() {
        return closeCalls;
    }

    boolean isClosed() {
        return closed;
    }

    String lastRequestId() {
        return lastRequestId;
    }

    @Override
    public void close() {
        if (closed) {
            throw new IllegalStateException("Transport closed twice");
        }
        closed = true;
        closeCalls++;
    }
}

public class ScopeIdentityResourceTest {
    public static void main(String[] args) {
        RecordingTransport shared = new RecordingTransport();
        RequestScopeFactory factory = new RequestScopeFactory(shared);

        RequestContext contextA = null;
        RequestContext contextB = null;
        RequestHandler escapedHandler = null;

        // Test acts as owner of the application-scoped dependency.
        try (RecordingTransport owned = shared) {
            try (RequestScope a = factory.open("REQ-A");
                 RequestScope b = factory.open("REQ-B")) {

                // Different scopes => different instances.
                check(a != b, "Each request needs its own scope");
                contextA = a.context();
                contextB = b.context();
                check(contextA != contextB, "Contexts must differ");
                check(a.handler() != b.handler(), "Handlers must differ");

                // Within the same scope, fetching handler again yields same instance.
                check(a.handler() == a.handler(),
                        "Same scope must reuse its handler");

                a.handler().handle("created");
                b.handler().handle("updated");

                // Both requests use the exact fake injected into the factory.
                check(shared.deliveries() == 2,
                        "Both requests must use the shared transport");
                check("REQ-B".equals(shared.lastRequestId()),
                        "Wrong last request ID");
                check(shared.closeCalls() == 0,
                        "Request must not close application transport");

                // Intentionally retain reference to test post-close behavior.
                escapedHandler = a.handler();
            }

            // try-with-resources has closed the request scopes.
            check(contextA != null && contextA.isClosed(),
                    "Context A must be closed");
            check(contextB != null && contextB.isClosed(),
                    "Context B must be closed");
            check(contextA.closeCalls() == 1,
                    "Context A must close exactly once");
            check(contextB.closeCalls() == 1,
                    "Context B must close exactly once");

            boolean rejectedExpiredContext = false;
            try {
                escapedHandler.handle("late");
            } catch (IllegalStateException expected) {
                rejectedExpiredContext = true;
            }
            check(rejectedExpiredContext,
                    "Handler must reject use after request close");
            check(shared.closeCalls() == 0,
                    "Shared transport must still be open");

            // Open a third request after the previous two closed.
            try (RequestScope c = factory.open("REQ-C")) {
                c.handler().handle("new-request");
            }
            check(shared.deliveries() == 3,
                    "Shared transport must be reusable");

            // Even when business code throws, request scope must close.
            RequestContext failedContext = null;
            boolean businessFailureSeen = false;
            try (RequestScope failing = factory.open("REQ-FAIL")) {
                failedContext = failing.context();
                throw new IllegalArgumentException(
                        "simulated business failure");
            } catch (IllegalArgumentException expected) {
                businessFailureSeen = true;
            }

            check(businessFailureSeen,
                    "Expected business failure must propagate");
            check(failedContext != null && failedContext.isClosed(),
                    "Failed request must still close its context");
            check(failedContext.closeCalls() == 1,
                    "Failed request context closes once");
            check(shared.closeCalls() == 0,
                    "Failure of request must not close shared transport");
        }

        check(shared.isClosed(),
                "Application resource must close after owner scope");
        check(shared.closeCalls() == 1,
                "Application resource must close exactly once");

        System.out.println("PASS");
    }

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }
}
```

Compile and run with the JDK:

```bash
javac -encoding UTF-8 Main.java ScopeIdentityResourceTest.java
java ScopeIdentityResourceTest
```

Expected output:

```text
PASS
```

This test deliberately uses `try (RecordingTransport owned = shared)` rather than closing the transport after each request. Declaring the resource variable inside `try` keeps compatibility across Java versions supporting `try-with-resources`. The reference variables held for post-scope inspection are local to the test, **not a pattern for storing request contexts inside application singletons**.

## 6. Analyzing the Key Assertions

### 6.1. Different Scopes Must Have Different Instances

```java
check(a != b, "Different request scope instances");
check(a.context() != b.context(), "Different request contexts");
```

Two requests get two distinct scopes and contexts. The second check catches a factory bug that accidentally **caches one `RequestContext`** and hands it out to every request.

Do not replace this with `!contextA.equals(contextB)`: a `RequestContext` could be a record or value object whose `equals` compares data, failing to reflect how many instances exist.

### 6.2. Same Scope Must Reuse the Same Instance

```java
check(a.handler() == a.handler(), "Handler reused inside one scope");
```

This catches a bug where `handler()` accidentally invokes `new RequestHandler(...)` on every lookup. If the contract promises the handler is **a single shared instance within the scope**, reference identity itself must stay stable across that scope.

Not every service must be request-scoped: if a handler is **stateless** and designed to be shared across requests, it can be application-scoped. Tests should reflect the **chosen contract**, not impose one identity rule on every type.

### 6.3. Closing a Request Must Not Close Application-Scoped Dependencies

```java
check(shared.closeCalls() == 0,
        "Borrowed application resource must not close per request");
```

This test protects **ownership**. If `RequestScope.close()` accidentally or intentionally calls `transport.close()`, the test fails. One finished request has no authority to tear down a resource still serving other requests.

If a real resource is a **connection leased from a pool**, the rule differs: the caller may need to call `Connection.close()` to return the lease to the pool when done, while the pool owner stays responsible for shutting down the pool. Never equate “returning a lease” with “closing the shared client/pool.”

### 6.4. Expired Contexts Must Expose Misuse of Scope

```java
RequestHandler escaped = a.handler();
// After RequestScope a closes:
// escaped.handle("late") throws IllegalStateException in the example.
```

In the sample code, `RequestContext.requireOpen()` actively rejects use after close. That is a **contract of this fixture**, not behavior every framework applies automatically to all request beans. A real object might silently retain stale request state or throw a different exception; tests must match the exact contract of that API.

### 6.5. Exception Paths Must Still Dispose Resources

```java
RequestContext failedContext = null;
try (RequestScope scope = factory.open("REQ-FAIL")) {
    failedContext = scope.context();
    throw new IllegalArgumentException("business failure");
} catch (IllegalArgumentException expected) {
    // Business failure observed.
}
check(failedContext != null && failedContext.isClosed(),
        "Scope closes even on failure");
```

This check catches paths that forget `close()` on abnormal exits. `try-with-resources` guarantees closing upon leaving the block; the resource's own close logic still needs to be correct.

## 7. Which Paths Must Resource-Disposal Tests Cover?

Calling one method and checking `close()` ran once is not enough. For real resources, cover these scenarios:

| Scenario | What to Verify | Test Type |
| --- | --- | --- |
| Normal completion | Owner closes at the right time, never prematurely. | Unit test with fake/spy. |
| Business operation throws exception | Cleanup still runs; exception propagates/reports per contract. | Failure-path unit test. |
| Opening multiple resources; second fails | Previously opened resource still closes. | Bootstrap unit/integration test. |
| Error inside `close()` | Error is recorded; remaining cleanup still considered. | Lifecycle/error-handling test. |
| Multiple consumers borrow one resource | One consumer finishing does not close the shared resource. | Identity and ownership test. |
| Resource used after shutdown | Contract-appropriate error instead of using a dead connection. | Unit/integration test. |
| Async tasks still running when owner closes | Does not close before tasks finish or cancel safely. | Concurrency/integration test. |
| Application context shutdown | Required destruction callbacks run in proper scope and order. | Container test with real configuration. |

### 7.1. Closing in Reverse Order with Multiple Resources

Conceptual example:

```java
// ResourceA, ResourceB are illustrative AutoCloseable types.
try (ResourceA first = openFirst();
     ResourceB second = openSecond(first)) {
    runWork(first, second);
}
```

In `try-with-resources`, resources initialize left-to-right and **close in reverse order**. If opening `second` fails after `first` succeeded, `first` still closes. This is especially important when assembling an object graph in the composition root.

If the `try` body already threw an exception and `close()` also throws, the close exception is attached as a **suppressed exception**. Inspect `Throwable.getSuppressed()` when testing close failures. Never accidentally swallow the primary failure with a cleanup exception.

### 7.2. “Close Once” vs. “Idempotent Close”

In our `ConsoleTransport` and `RequestContext`, a second `close()` **deliberately throws `IllegalStateException`** to expose ownership bugs. That is a pedagogical design choice.

In real applications, some resources permit repeated `close()` safely while others do not. These are two distinct requirements:

- **Clear ownership:** application logic has a single owner responsible for closing in that lifecycle.
- **Idempotency:** the implementation tolerates repeated close calls if the contract specifies it.

A unit test counting `closeCalls` catches two layers both thinking they are the owner, even if the real implementation happens to tolerate repeated closes.

## 8. Testing When Using a DI Container

Once plain Java is clear, apply the same reasoning to a DI container like Spring or Guice. Distinguish:

- **Contract and business unit tests:** assemble the object graph directly with constructors, fakes, and factories. No container startup needed.
- **Wiring/scope integration tests:** actually boot the container, resolve beans across scopes, and compare identities per framework contract.
- **Lifecycle integration tests:** close the context or end a real request scope and observe destruction callbacks and external resources.

### 8.1. Scope Verification Table

| Configured Scope Policy | Appropriate Identity Check | Caveats |
| --- | --- | --- |
| Spring singleton in one context | Resolve twice from the **same context** and compare references. | Singleton is per context/container, not automatically JVM-wide. |
| Prototype resolved from context | Request the bean twice independently; verify two instances per contract. | A prototype injected **once into a singleton** does not re-instantiate on every method call. |
| Request scope in web context | Within one request get the same target; across requests get different targets. | A proxy can keep the **same proxy reference** while swapping targets per request. |
| Factory `open()` returning new objects | Call twice, compare returned objects; verify per-object cleanup. | Container managing the factory does not mean it manages objects the factory creates with `new`. |

**Warning when using proxies:** If a request-scoped dependency is injected into a singleton via a scoped proxy, the field in the singleton holds **the exact same proxy** across requests. Checking `proxyA == proxyB` does not prove the underlying targets are identical. Test the **target object or scope-guaranteed behavior** according to framework mechanics rather than looking only at the wrapper.

### 8.2. Destruction Callbacks Differ Across Scopes

A framework may manage singleton lifecycles reliably on context shutdown, yet may not invoke destruction callbacks on prototype instances once handed out. In Spring, prototype beans are instantiated and injected by the container, yet the caller typically manages cleanup of the received instance.

Therefore, verify the **actual destruction rules of the scope in use**; never treat `@PreDestroy` or `AutoCloseable` on a class as proof the container will close every instance.

### 8.3. Distinguishing “Injected” from “Owned”

A scheduled task may receive a container-managed HTTP client via its constructor. The task uses the dependency legitimately, yet has no authority to close an application-scoped client. Conversely, if a factory opens a new `ReportSession` and transfers ownership to the caller, the caller must close it per contract even though the factory is a bean.

DI containers assist with **supplying dependencies**; ownership, appropriate scoping, and cleanup timing remain design responsibilities that must be tested.

## 9. Concurrency and Async Risks When Testing Scopes

The plain Java code above runs **sequentially** and does not prove thread safety. In real applications, multiple requests run concurrently. You must also check:

1. **No cross-request state bleeding:** request A must never observe request B's context or transaction ID.
2. **Thread-safe shared dependencies:** application-scoped clients/repositories must handle concurrent callers safely; a `final` field only freezes the reference, not thread safety of the collaborator.
3. **Proper shutdown timing:** after stopping new requests, drain or cancel background tasks per policy before closing shared transports or executors.
4. **No unintended extension of request scope:** never store request-scoped objects inside singletons or pass expired references to background jobs without valid scope propagation.
5. **Proper concurrency testing:** coordinate threads with `CountDownLatch`/`CyclicBarrier`, enforce wait bounds, and clean up executors in `finally` or proper scopes; avoid `Thread.sleep(...)` hoping threads interleave.

For real HTTP clients, pools, or databases, counting fake `closeCalls` is **insufficient** to rule out connection leaks, deadlocks, or lost data on shutdown. Write integration tests against real tools/resources and monitor active leases, connections, threads, or actual resource state.

## 10. Common Design and Testing Mistakes

### 10.1. Using `equals()` to Conclude Scope

Two distinct context instances carrying the same `requestId` may return `true` from `equals()` if it compares IDs. When verifying identity, use `==`.

### 10.2. Testing Only Method Calls Without Checking Creation Count

A buggy factory could instantiate a fresh object on every `handler()` call while business logic still appears to work. When a scope requires sharing within a request, verify stable identity inside that scope.

### 10.3. Closing Shared Dependencies Inside Each Consumer

If `RequestHandler.handle(...)` calls `transport.close()` after one request, the next request breaks. Tests must assert `transport.closeCalls() == 0` when a request scope closes and verify only the root closes it at the end.

### 10.4. Testing Cleanup Only on the Happy Path

Code may clean up on normal returns yet leak on exceptions. Use `try-with-resources` and test at least one failure mid-operation.

### 10.5. Assuming the Container Closes Factory-Created Objects

A factory bean returning `new Session(...)` does not automatically make that session a managed bean with destruction callbacks. Test ownership of produced items per **factory contract**, rather than assuming from the factory being injected.

### 10.6. Confusing Singleton with Thread-Safe

Singleton determines instance count within a scope, **not** safe concurrent access to mutable fields. Passing identity tests can still hide race conditions.

### 10.7. Comparing Proxies Instead of Target Instances

One shared proxy can delegate to per-request targets. Comparing `==` on the proxy misses target identity.

### 10.8. Exposing Unnecessary Test Hooks in Business APIs

Avoid adding `getInternalTransportForTesting()` to every service just to compare references. Inject a test-held fake, track calls through the fake, or assert identity at a **legitimate published factory/scope boundary**.

### 10.9. Relying on Garbage Collection to Verify Resource Closure

Garbage collection does not deterministically control when file descriptors, connections, or executors are released. For resources requiring explicit closure, test **close callbacks or API-visible release effects**, never GC eligibility.

## 11. DI Test Design Checklist

When adding a dependency to an object graph, answer in order:

1. **What scope is promised?** Application, request, prototype/transient, or unit of work?
2. **Who creates the instance?** Composition root, factory, DI container, external SDK, or request caller?
3. **When must two lookups return the exact same object?** Verify with `==` inside the same scope if required.
4. **When must they be distinct objects?** Verify `!=` across scopes or across factory calls when fresh creation is contracted.
5. **Who owns the resource?** One clear owner; consumers never close borrowed dependencies.
6. **When must it close?** After a request, after a job, or when the application stops serving?
7. **Do exceptions, cancellations, and timeouts clean up properly?** Test critical failure paths.
8. **Can it be used after closing?** Verify the contract-specified post-close behavior.
9. **Are providers, proxies, or pools involved?** Do not inspect the wrong object or confuse a lease with the pool.
10. **Are concurrency or async paths present?** Sequential unit tests are insufficient; write multi-threaded and real shutdown tests when required.

## 12. Self-Practice Exercises

**Exercise 1 — Identity.** A factory is required to produce a fresh `RequestContext` on every `open()`, yet two calls `open("A")` and `open("B")` return the same context. Write a Java assertion that catches the bug and explain why `equals()` can be misleading.

**Exercise 2 — Sharing.** Two independent `RequestHandler`s both receive one application client via their constructors. After the first scope closes, the client must stay open for the second scope. Choose the right moment for the owner to call `close()`.

**Exercise 3 — Error path.** Open a `RequestScope` with `try-with-resources`; throw `IllegalArgumentException` inside the block. How do you verify both that the context closed and that the business error still propagated?

**Exercise 4 — Prototype.** A Spring singleton receives a prototype bean via constructor injection. Does every method call on the singleton automatically create a new prototype? If a fresh session per operation is needed, how should factory/provider and ownership be designed?

**Exercise 5 — Proxy.** A singleton holds a proxy reference to a request-scoped dependency. A test compares the proxy across two requests and gets `true` from `==`. Can you conclude both requests share the same target instance? Why or why not?

**Exercise 6 — Async.** The root closes the transport while a worker is still using it. Is checking `closeCalls == 1` enough to prove proper lifecycle handling? Name two additional checks needed.

**Reference hints:**

1. `check(a.context() != b.context(), "...")` (while both scopes are open). `equals()` may compare equal contents, whereas identity must compare references.
2. Composition root or lifecycle manager closes after **all** requests/tasks finish, not when one consumer ends.
3. Capture the context reference in the test; after `catch`, check `context.isClosed()`/`closeCalls() == 1`; `try-with-resources` closes on exceptions too.
4. No. Dependencies resolve when the singleton is created; use a factory/provider to open a fresh session per operation and designate the caller/scope manager to close each session.
5. No. The proxy can keep a stable identity while resolving different contextual targets per request.
6. No. Verify tasks finish or cancel safely **before closing**, and verify no use-after-close occurs; if data must flush, check side-effect integrity too.

## 13. Key Takeaways

**Scope defines creation and sharing policies; identity determines whether two references point to the same instance; ownership and lifecycle dictate who closes a resource and when.** In DI, tests checking only business behavior are insufficient whenever an application uses singletons, request scopes, or closeable resources.

Start in **plain Java**: assemble the object graph at the composition root, inject via constructors, check references with `==`/`!=`, use fakes counting `close()` calls, and use `try-with-resources` to prove cleanup even under errors. When moving to a DI container, continue verifying at the real context level, paying attention to proxies, prototypes, scopes, and lifecycles—containers aid wiring, yet never replace explicit ownership contracts and tests.
