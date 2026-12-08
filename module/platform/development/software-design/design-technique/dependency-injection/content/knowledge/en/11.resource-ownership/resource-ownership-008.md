# Shared Resources vs. Per-Request Resources

In a Java application, not every object should be created fresh or closed at the same time. A **connection pool** can serve many requests throughout the application's runtime, whereas a **connection borrowed from the pool** is usually only used within the scope of one operation or transaction and then returned. An application service can be shared, whereas user data, transactions, and processing state must belong to each individual request.

When applying **Dependency Injection (DI)**, the question "which object to inject?" must go together with three other questions: **who creates it, who may use it, and who is responsible for releasing it?** If one service closes a resource it only borrowed, another service can break. If a singleton retains a resource from the first request, subsequent requests may read the wrong data or use an already-closed resource.

This lesson sits in the **Resource Ownership** chapter of the **DEPENDENCY_INJECTION** module. We will separate using dependencies from creating and wiring them, use **constructor injection** and a **composition root**, and practice in plain Java before comparing with DI container scopes and lifecycles.

## 1. Expected Outcomes

After this lesson, you will be able to:

- Distinguish **shared resources** from **per-request resources** based on usage scope and lifecycle contracts.
- Distinguish **owning a resource** (bearing closing responsibility) from **being permitted to use it** (borrowing a reference for a bounded duration).
- Design an object graph in which the composition root manages long-lived resources while the request handler manages per-invocation resources.
- Use factories and `try-with-resources` to create, use, and release short-lived resources at the right time.
- Explain why `close()` on a connection borrowed from a pool means something different from closing the pool itself, depending on the library contract.
- Recognize bugs involving shared request state, use-after-close, mistakenly closing shared resources, and resource leaks.
- Test lifecycle boundaries in plain Java without needing a container or network connections.

## 2. Sharing, Lifetime, and Ownership Are Three Distinct Dimensions

A dependency may be a plain object needing no closing, or represent an external-to-JVM resource that must be released. To choose the right lifecycle, ask three separate questions:

| Dimension to Examine | Practical Question | Example |
| --- | --- | --- |
| **Sharing** | Which places receive the same instance? | Two services share one stateless repository adapter |
| **Lifetime** | Until when is the instance or resource permitted to be used? | Unit of work is valid until the end of the transaction |
| **Ownership** | Who must close or return the resource, even on error? | Handler opening a session must close it; host creating a pool closes the pool |

**One object can be used by many places while having only a single owner.** For example, the composition root creates a pool and injects the pool or a pool-backed factory into multiple components. Those components use the pool's capabilities per contract, while the root/host is responsible for closing the pool when the application stops.

Conversely, a handler may obtain a resource valid only during a request from a factory. Even though the factory is a shared object, **the resource returned by the factory does not thereby become shared**. Resource ownership transfers to the handler if the `open()` contract stipulates the handler must close the result.

### 2.1. "Long-Lived" Does Not Mean "Thread-Safe"

An application-scoped object can be invoked by multiple threads simultaneously. If it holds a mutable `ArrayList` or a `currentUserId` state updated per request, sharing it can cause race conditions or data corruption. Concurrency safety cannot be inferred from scope alone.

Likewise, a request-scoped object is not automatically thread-safe: a single request may spawn multiple parallel tasks. You must evaluate **actual concurrency**, not just annotation names.

### 2.2. "Closed" Does Not Mean "No Longer Referenced"

In Java, an object can still remain on the heap after `close()` is called. What changes is the **usage contract**: the stream, session, or connection may no longer be valid. Keeping a reference to a closed object risks **use-after-close**; do not wait for the garbage collector to free external-to-JVM resources.

`AutoCloseable` lets you express a closing operation, yet **does not prescribe globally** that `close()` always returns a connection to a pool, closes a physical socket, or rolls back a transaction. That depends on the specific resource type and library.

## 3. Which Resources Are Typically Shared, and Which Should Be Per-Request?

| Component | Typical Scope | Common Owner | What Must Be Checked |
| --- | --- | --- | --- |
| Connection pool / datasource pool | Application or long-lived module | Composition root, application host, or container | Concurrent access support, who closes the pool at shutdown |
| Reusable HTTP client | Can be shared long-term | Root/host per library documentation | Thread safety, timeouts, shutdown mechanism if present |
| Shared cache | Application, per tenant, or per module | Component responsible for the cache | Partition keys, TTL, concurrency, invalidation |
| Immutable configuration / `Clock` | Usually shared | Root or framework | Whether it holds request data/secrets it shouldn't retain |
| Connection borrowed from pool | One operation/transaction, per policy | Code borrowing the connection or transaction manager | Return-to-pool timing, transaction, never store in a singleton |
| Transaction / unit of work | One unit of work | Request/task handler or transaction manager | Commit, rollback, close on error |
| Request context / user identity | One valid request/task | Request boundary or framework | Never retain across requests, never mix tenants |
| Temporary file-reading stream | One data-consuming operation | Code opening the stream, unless ownership is explicitly transferred | Close on completion or error |
| Temporary buffer serving one request | One processing run | Handler or operation scope | Do not leak data to another request |

These are **common choices**, not absolute laws. A client usable only on one thread cannot be shared arbitrarily; a connection may be held across a transaction spanning multiple calls rather than just a single method. The right decision comes from the dependency's contract and business boundaries.

### 3.1. Example: Connection Pool and Borrowed Connections

The following diagram illustrates two levels of ownership:

```mermaid
flowchart TD
    Root["Composition root / Application host"]
    Pool["ConnectionPool: long-lived"]
    Service["OrderService: shareable"]
    Req1["Request A / Unit of work A"]
    Req2["Request B / Unit of work B"]
    Conn1["Connection A: borrowed"]
    Conn2["Connection B: borrowed"]

    Root -->|"creates and closes on shutdown"| Pool
    Root -->|"wires"| Service
    Req1 -->|"borrows from pool"| Conn1
    Req2 -->|"borrows from pool"| Conn2
    Conn1 -.->|"issued by"| Pool
    Conn2 -.->|"issued by"| Pool
    Req1 -->|"calls business logic"| Service
    Req2 -->|"calls business logic"| Service
```

Depending on the pool type, calling `close()` on a **borrowed connection wrapper** usually returns the connection to the pool, whereas closing **the pool** releases the pool's management resources. Do not guess: a direct `java.sql.Connection` may close the physical connection, whereas a connection obtained from a pool may be a proxy with return-to-pool semantics. Many `DataSource`s do not declare `AutoCloseable` on the general interface; the pool closing API belongs to the concrete implementation.

Therefore, **the borrower fulfills its obligation to return the resource**, while **the pool owner manages the pool's lifecycle**. Both actions may share the name `close`, yet sit at different levels of ownership.

## 4. Two Symmetric Bugs: Holding Too Long and Closing Too Early

### 4.1. Singleton Holding a Request-Scoped Object

```java
// Conceptual code illustrating a scope error.
final class CheckoutService {
    private final RequestSession session;

    CheckoutService(RequestSession session) {
        this.session = session;
    }

    void checkout() {
        session.writeOrder();
    }
}
```

If `CheckoutService` is shared across the whole application while `RequestSession` is only valid during the first request, the service holds onto an expired dependency. This is a **captive dependency**. The failure may be a closed session, wrong tenant, or stale state from an old request.

The fix depends on needs: pass `RequestSession` as a parameter for each processing run; create a separate service per request; or inject a factory/provider and resolve the session within the valid scope. **Do not fix it by keeping the session open indefinitely.**

### 4.2. Service Closing a Shared Resource It Only Borrowed

```java
// Conceptual code illustrating an ownership error.
final class OrderService {
    private final SharedClient client;

    OrderService(SharedClient client) {
        this.client = client;
    }

    void process(Order order) {
        client.send(order);
        client.close(); // Wrong if the root/host owns the shared client.
    }
}
```

Closing `SharedClient` after one request can break other requests. In this design, the service **was granted usage rights**, not **ownership to close**. Only the root/host managing the overall lifecycle gets to decide when the client must stop, after stopping new requests and finishing in-flight work that uses it.

### 4.3. Creating a Per-Request Resource Without Closing It

```java
// Conceptual code: transactionFactory is an injected dependency.
void handle(Command command) {
    UnitOfWork unit = transactionFactory.open();
    unit.process(command);
    unit.commit();
    // Missing close on success and on exception.
}
```

The resource may be held until GC, timeout, or container cleanup; those events **do not substitute for cleanup by contract**. With `AutoCloseable`, use `try-with-resources` or a lifecycle mechanism with equivalent guarantees. If `UnitOfWork.close()` should roll back when uncommitted, document this explicitly in the contract rather than assuming every implementation does so.

## 5. Ownership Boundaries in a Manual DI Application

An easy-to-control model splits into a **long-lived object graph** and a **per-request graph portion**.

```mermaid
flowchart TB
    Root["Composition root<br/>initializes application"]
    Store["SharedOrderStore<br/>application lifetime"]
    Policy["OrderPolicy<br/>stateless"]
    Service["PlaceOrderService<br/>application lifetime"]
    Factory["UnitOfWorkFactory<br/>application lifetime"]
    Handler["PlaceOrderHandler<br/>application lifetime"]
    LeaseA["UnitOfWork A<br/>owned by request A"]
    LeaseB["UnitOfWork B<br/>owned by request B"]

    Root -->|"creates and owns"| Store
    Root -->|"creates"| Policy
    Root -->|"creates"| Service
    Root -->|"creates"| Factory
    Root -->|"creates"| Handler
    Service --> Policy
    Handler --> Service
    Handler --> Factory
    Factory -->|"uses, does not close store"| Store
    Factory -.->|"opens when A arrives"| LeaseA
    Factory -.->|"opens when B arrives"| LeaseB
```

**The composition root** is responsible for creating and closing `SharedOrderStore` when the application stops. `PlaceOrderHandler` holds the shareable dependencies and **on each `handle(...)` call** borrows/creates a new `UnitOfWork`. The handler closes that unit of work upon completion; it does not close the shared store.

Distinguish **creating** from **owning**: a factory can create a resource and then **transfer closing responsibility** to the caller by contract. Thus, you cannot look solely at where `new` appears to conclude who must call `close()`.

## 6. Plain Java Example: Shared Resource and Per-Request Resource

This example builds an in-memory shared order store and a per-request `UnitOfWork`. The unit of work temporarily stages an order; when `commit()` is called, it writes to the shared store; when `close()` is called, it releases temporary state. **This is a teaching model, not a real database transaction**: there is no JDBC, pooling, networking, multithreading, or rollback of an already-executed commit.

Save all code into **`Main.java`**; run with JDK 11 or higher.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public class Main {
    // Contract for business policy, shareable.
    interface OrderPolicy {
        void validate(String orderId);
    }

    static final class RequiredOrderIdPolicy implements OrderPolicy {
        @Override
        public void validate(String orderId) {
            Objects.requireNonNull(orderId, "orderId");
            if (orderId.isBlank()) {
                throw new IllegalArgumentException("order ID is blank");
            }
        }
    }

    // Resource contract scoped to a single unit of work.
    interface OrderUnitOfWork extends AutoCloseable {
        void stage(String orderId);
        void commit();

        @Override
        void close();
    }

    interface UnitOfWorkFactory {
        // Caller receives ownership and must close the result.
        OrderUnitOfWork open(String requestId);
    }

    // Shared resource owned by the application root.
    static final class SharedOrderStore implements AutoCloseable {
        private final List<String> committed = new ArrayList<>();
        private boolean closed;

        void ensureOpen() {
            if (closed) {
                throw new IllegalStateException("shared store is closed");
            }
        }

        void append(String record) {
            ensureOpen();
            committed.add(record);
        }

        List<String> snapshot() {
            ensureOpen();
            return List.copyOf(committed);
        }

        boolean isClosed() {
            return closed;
        }

        @Override
        public void close() {
            if (!closed) {
                closed = true;
                System.out.println("Shared store closed");
            }
        }
    }

    // Resource belonging to exactly one request: must not be kept across requests.
    static final class InMemoryOrderUnitOfWork implements OrderUnitOfWork {
        private final SharedOrderStore store;
        private final String requestId;
        private String pendingOrderId;
        private boolean committed;
        private boolean closed;

        InMemoryOrderUnitOfWork(SharedOrderStore store, String requestId) {
            this.store = Objects.requireNonNull(store, "store");
            this.requestId = Objects.requireNonNull(requestId, "requestId");
            if (requestId.isBlank()) {
                throw new IllegalArgumentException("request ID is blank");
            }
            store.ensureOpen();
        }

        private void ensureUsable() {
            if (closed) {
                throw new IllegalStateException("unit of work is closed");
            }
        }

        @Override
        public void stage(String orderId) {
            ensureUsable();
            if (committed || pendingOrderId != null) {
                throw new IllegalStateException("already staged or committed");
            }
            pendingOrderId = Objects.requireNonNull(orderId, "orderId");
        }

        @Override
        public void commit() {
            ensureUsable();
            if (committed || pendingOrderId == null) {
                throw new IllegalStateException("nothing to commit");
            }
            store.append(requestId + "/" + pendingOrderId);
            committed = true;
        }

        @Override
        public void close() {
            if (!closed) {
                closed = true;
                pendingOrderId = null;
                System.out.println("Request resource closed: " + requestId);
            }
        }
    }

    // Long-lived factory, yet each open() returns a new resource.
    static final class InMemoryUnitOfWorkFactory implements UnitOfWorkFactory {
        private final SharedOrderStore sharedStore;

        InMemoryUnitOfWorkFactory(SharedOrderStore sharedStore) {
            this.sharedStore =
                    Objects.requireNonNull(sharedStore, "sharedStore");
        }

        @Override
        public OrderUnitOfWork open(String requestId) {
            OrderUnitOfWork unit =
                    new InMemoryOrderUnitOfWork(sharedStore, requestId);
            System.out.println("Request resource opened: " + requestId);
            return unit;
        }
    }

    // Shared business service; does not hold per-request UnitOfWork.
    static final class PlaceOrderService {
        private final OrderPolicy policy;

        PlaceOrderService(OrderPolicy policy) {
            this.policy = Objects.requireNonNull(policy, "policy");
        }

        void place(String orderId, OrderUnitOfWork unit) {
            policy.validate(orderId);
            unit.stage(orderId);
        }
    }

    // Handler owns the short-lived resource for exactly one invocation.
    static final class PlaceOrderHandler {
        private final PlaceOrderService service;
        private final UnitOfWorkFactory units;

        PlaceOrderHandler(
                PlaceOrderService service,
                UnitOfWorkFactory units) {
            this.service = Objects.requireNonNull(service, "service");
            this.units = Objects.requireNonNull(units, "units");
        }

        void handle(String requestId, String orderId) {
            try (OrderUnitOfWork unit = units.open(requestId)) {
                service.place(orderId, unit);
                unit.commit();
            } // Closes even when validate/commit throws an error.
        }
    }

    // Root keeps handle to shared resource to close on shutdown.
    static final class Application implements AutoCloseable {
        final SharedOrderStore store;
        final PlaceOrderHandler handler;

        Application(SharedOrderStore store, PlaceOrderHandler handler) {
            this.store = Objects.requireNonNull(store, "store");
            this.handler = Objects.requireNonNull(handler, "handler");
        }

        @Override
        public void close() {
            store.close();
        }
    }

    // Composition root: creates long-lived graph without opening any UnitOfWork.
    static Application compose() {
        SharedOrderStore store = new SharedOrderStore();
        OrderPolicy policy = new RequiredOrderIdPolicy();
        PlaceOrderService service = new PlaceOrderService(policy);
        UnitOfWorkFactory factory = new InMemoryUnitOfWorkFactory(store);
        PlaceOrderHandler handler = new PlaceOrderHandler(service, factory);
        return new Application(store, handler);
    }

    public static void main(String[] args) {
        Application app = compose();
        try (app) {
            app.handler.handle("REQ-1", "O-1");
            app.handler.handle("REQ-2", "O-2");

            // Failure path test: resource is still closed when validation fails.
            boolean rejected = false;
            try {
                app.handler.handle("REQ-BAD", " ");
            } catch (IllegalArgumentException expected) {
                rejected = true;
                System.out.println("Invalid order rejected");
            }
            if (!rejected) {
                throw new AssertionError("invalid order was accepted");
            }

            List<String> expected = List.of("REQ-1/O-1", "REQ-2/O-2");
            if (!app.store.snapshot().equals(expected)) {
                throw new AssertionError("unexpected shared store content");
            }
            System.out.println("Committed: " + app.store.snapshot());
        } // Application closes the shared store after the requests.

        if (!app.store.isClosed()) {
            throw new AssertionError("shared store was not closed");
        }
        System.out.println("Plain Java verification: PASS");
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
Request resource opened: REQ-1
Request resource closed: REQ-1
Request resource opened: REQ-2
Request resource closed: REQ-2
Request resource opened: REQ-BAD
Request resource closed: REQ-BAD
Invalid order rejected
Committed: [REQ-1/O-1, REQ-2/O-2]
Shared store closed
Plain Java verification: PASS
```

### 6.1. Reading Ownership Boundaries Through the Code

1. `compose()` creates **one** `SharedOrderStore`, policy, service, factory, and handler. It has not opened any `OrderUnitOfWork`.
2. `PlaceOrderHandler.handle(...)` calls `units.open(requestId)` to obtain a dedicated resource for the current request. The factory contract stipulates **the caller must close** the result.
3. `PlaceOrderService` only needs `OrderPolicy` in its constructor. The per-request resource is passed into the `place(...)` method and is not stored in a service field.
4. The `try-with-resources` block guarantees `unit.close()` is called even when validate or commit throws an exception.
5. `unit.close()` clears temporary request state; **it does not call `SharedOrderStore.close()`**.
6. Only after the requests complete does `Application.close()` close the shared store. If shutdown happens while requests are still running, a real host must stop accepting work and coordinate completing/canceling in-flight requests before closing the store.

In the example, `stage` only holds **one** ID, and `commit` writes **one** record; therefore no complex transaction model is needed. A real transaction may involve multiple operations and its own atomicity/rollback semantics. Do not assume that `try-with-resources` alone automatically rolls back or commits all changes properly.

### 6.2. Concurrency Limitations

`SharedOrderStore` uses an unsynchronized `ArrayList` and `boolean` fields. The example deliberately runs sequentially to illustrate ownership; do not use this implementation directly for concurrent HTTP requests. In real applications, the shared store or adapter must support concurrent access per contract or be protected by an appropriate mechanism. Creating a separate `OrderUnitOfWork` per request does not automatically make the shared store thread-safe.

### 6.3. One Owner, Multiple Consumers

In this graph, the factory is permitted to use the shared store, yet **has no authority to close the shared store**. `Application` keeps ownership at the root level. Conversely, the handler does not instantiate `InMemoryOrderUnitOfWork` directly with `new`, yet once `open()` returns, the handler **receives closing responsibility** for the resource.

Ownership is a **contract**, not an automatic property of an interface or the `final` keyword. If you want to swap the implementation to a database, the new adapter/factory simply honors the corresponding contract; the business class still uses `OrderUnitOfWork` and needs no knowledge of where data is stored.

## 7. Using Shared Resources in Long-Lived Components: What to Watch For?

A service with constructor injection of a shared resource is often appropriate:

```java
// Conceptual code, assuming SharedClient is safe for long-lived, shared use.
final class CatalogService {
    private final SharedClient client;

    CatalogService(SharedClient client) {
        this.client = java.util.Objects.requireNonNull(client);
    }

    Catalog load(String id) {
        return client.fetch(id);
    }
}
```

This works **if** `SharedClient` is designed for reuse and the root/host keeps it active throughout `CatalogService`'s lifetime. Check the client's documentation for thread safety, timeouts, retries, and shutdown. An instance registered as a singleton in a DI container does not automatically become concurrency-safe.

Conversely, when `CatalogService` receives a `RequestConnection` and stores it in a field while the service itself is long-lived, a **captive dependency** can arise. Use a factory/provider or pass the connection/unit of work per operation scope, unless the service is also created separately within the same lifetime scope.

### 7.1. Sharing Objects Does Not Mean Sharing Business Data Across Tenants

A shared cache or repository usually requires tenant partitioning keys, authorization policies, and transaction boundaries. **Sharing infrastructure** does not mean every request may see the same data. Separating per-request resources does not replace access-control checks either.

If a shared cache is keyed only by `orderId`, two tenants with the same ID can collide. That is not necessarily a lifecycle bug; it is a bug in **keys, isolation, and data contracts** that must be designed separately.

### 7.2. At Which Layer Is `close()` Called?

Distinguish:

- **Closing a per-request lease:** returning a connection, ending a session, or freeing a temporary buffer; usually done by the handler/task boundary.
- **Closing a shared client/pool:** stopping use of a shared instance after consumers finish; usually done by the application root or container lifecycle.
- **Closing a stream opened directly by a service:** the service may be the owner if the factory contract grants ownership and the stream is only used within a single method.

Do not invent a rule like "all `close()` calls must live in `Main`." The root manages **long-lived resources**, whereas operation/request owners must close **short-lived resources right when work finishes**.

## 8. Exceptions, Cancellation, and Shutdown Order

### 8.1. When a Request Fails

`try-with-resources` calls `close()` upon exiting the block, even if code inside throws an exception. If both the main operation and `close()` throw errors, Java keeps the primary error and attaches the close error as a **suppressed exception**. When diagnosing, inspect both rather than looking only at the outermost message.

```java
// Structural pattern: unitFactory is injected, UnitOfWork implements AutoCloseable.
try (UnitOfWork unit = unitFactory.open()) {
    unit.execute(command);
    unit.commit();
} // If execute/commit throws an exception, close is still called.
```

However, whether `close()` rolls back depends on `UnitOfWork`'s contract. One implementation may automatically roll back an uncommitted transaction, while another requires an explicit `rollback()` call. Define rollback/cleanup logic that is meaningful to the business and test it.

### 8.2. When the Application Stops

The general shutdown order is usually:

1. **Stop accepting new requests or work.**
2. **Wait for or cancel running work** per defined timeouts and policies.
3. **Close per-request/task resources** still owned by those tasks.
4. **Close shared resources** such as pools, clients, or broker connections owned by the root.
5. **Record close failures** and continue attempting to release remaining resources.

If the root closes the pool while a request holds a connection, that request may fail. If the root never closes the pool, the application may leak sockets/threads or fail on restart. Closing order should **reverse the actual runtime usage relationships**, not merely class-name order.

### 8.3. When a Factory Fails Mid-Way While Creating a Resource

If a factory opens a socket and then fails to create a session, the factory must have a strategy to clean up **parts already created whose ownership has not yet been transferred** to the caller. The caller can only close a resource if it has received a valid handle. That is why cleanup responsibility must be designed right inside the adapter creation layer.

## 9. Asynchronous Boundaries and Background Tasks

A common mistake is creating a per-request resource and handing it to a callback that runs **after the request ends**:

```java
// Sketch of an anti-pattern, not a standalone Java example.
void handle(RequestSession session, Executor executor) {
    executor.execute(() -> generateReport(session));
} // Request may close session before the task runs.
```

The lambda holds a reference to `session`, even though the request owner has closed it. When the task runs, it can encounter use-after-close or stale context data.

A safer design is passing the **minimal immutable data** needed for the task, while the task opens its own resource for its own lifetime:

```java
// Conceptual code, not a complete program.
void handle(String reportId, Executor executor) {
    String idForTask = reportId;
    executor.execute(() -> {
        try (UnitOfWork unit = unitFactory.open()) {
            reportWorker.generate(idForTask, unit);
            unit.commit();
        }
    });
}
```

Even when replaced with a factory, you must handle **async errors, queue rejections, cancellation, timeouts, tasks still running at shutdown**, and transferring data with appropriate permissions. Avoid implicitly using request authentication credentials inside background tasks; if a task needs authorization, establish an explicit delegation model and expiration.

## 10. Using a DI Container and Scopes

A DI container can instantiate singletons, request beans, transients/prototypes, and scoped proxies, yet it does not automatically know the **business resource ownership** of each adapter. Clarify:

- Which beans are created once in the container; which are created per request, session, or job?
- If a singleton receives a request-scoped dependency, does the container use a proxy/provider or create and hold the real target? Do calls happen inside an active scope?
- If injecting a transient/prototype object, who is responsible for closing it? Does the container automatically destroy those instances?
- Once a component is injected, is it truly ready (started, valid connection)?
- Who stops listeners, awaits request completion, and closes shared resources on shutdown?

Behavior **varies by framework**. Some containers manage lifecycles for singleton beans; some do not automatically close every object created through providers or short scopes; some frameworks use proxies to look up targets by context. Do not infer from annotation names. Check the framework documentation and test the actual configuration.

### 10.1. Scoped Proxies Do Not Replace Ownership

A proxy can help a singleton invoke the right request-scoped resource while a request is active. Yet if code **extracts and stores the real target** or runs outside a request scope, bugs still happen. A proxy also does not replace developer decisions about **commit/rollback** or responsibility for **closing borrowed resources**.

### 10.2. Transient Does Not Necessarily Mean Recreated on Every Call

If the container creates a shared service and **resolves a transient** at its constructor, the service may keep that transient instance for its entire lifetime. When a fresh resource is needed per request, inject an **appropriate factory/provider** or construct the per-request graph separately. Check whether a provider returns a fresh instance, a scoped instance, or a proxy; each mechanism has different rules.

## 11. Ownership Design and Review Checklist

When adding or modifying a dependency, evaluate in sequence:

1. **Describe the real resource.** Is this a service/stateless object, connection, pool, transaction, stream, request context, or immutable data?
2. **Determine the valid usage scope.** Is the resource used for a single call, a request, a transaction, a task, or the whole application?
3. **Document creation and ownership transfer contracts.** When a factory opens a lease, who receives closing responsibility? Is a consumer allowed to close an injected dependency?
4. **Inspect the object graph structure.** Does a long-lived component hold a field pointing to a short-lived resource? Are there indirect references via facades, callbacks, or caches?
5. **Check concurrency safety.** Do multiple requests or threads share the instance? Do the data structures or client support it?
6. **Specify success and failure paths.** When work succeeds, how are commit/close performed; when validation, I/O, transaction, or shutdown throws, how does cleanup run?
7. **Verify termination order.** Stop work-accepting sources first, await/cancel requests, close leases, and only then close shared resources where appropriate.
8. **Inspect async boundaries.** Can callbacks/tasks hold resources past expiration, run during shutdown, or need their own factory/scope?
9. **Test in plain Java first.** Inject dependencies via constructor and use test doubles to assert creation timing, close counts, no shared request state, and no premature closing of shared resources.
10. **Run integration tests with real adapters when needed.** Pool behavior, transaction rollback, thread safety, and lifecycle hooks must be verified in the corresponding environment.

Do not put `AutoCloseable` on every Java object. An immutable value object or a service containing pure logic usually has no resources to close. Adding artificial lifecycles to such objects complicates design without solving real problems.

## 12. Object Graph Analysis Exercise

Suppose an application has this structure:

```text
Application (lives until shutdown)
  -> PaymentService (shared)
      -> PaymentGatewayClient (shared, connects to provider)
  -> RequestHandler (shared)
      -> UnitOfWorkFactory (shared)
          -> DatabasePool (shared)

Each request:
  RequestHandler.handle(...)
    -> UnitOfWork (borrows a connection)
       -> calls PaymentService and persists data
    -> commit/rollback
    -> close UnitOfWork
```

Answer:

1. Who should close `PaymentGatewayClient` and `DatabasePool`? When?
2. Who is responsible for closing the `UnitOfWork` returned by the factory?
3. If `PaymentService` stores `UnitOfWork` in a field for reuse, what is the consequence?
4. If the handler calls `DatabasePool.close()` after handling one successful request, what happens to the next request?
5. If a request sends payment successfully yet the database transaction rolls back, does DI solve consistency?

**Hint:** The root/host owns shared resources and closes them at shutdown; the handler/transaction boundary owns the lease; services must not hold short-lived `UnitOfWork` instances. Succeeding in payment while failing to write data requires business strategies such as idempotency, outbox/saga, or compensation depending on the problem; DI does not provide distributed transactions.

## 13. Self-Check

**Scenario A.** The root creates a shared network client and passes it into two services. Service A calls `client.close()` after each processing run. What is the problem?

**Hint:** Service A was only granted usage rights, not ownership to close the shared client. It can leave Service B and subsequent requests using a closed client. The root/host should manage shutdown timing.

**Scenario B.** A factory is registered as a singleton, yet each `open()` returns a new `UnitOfWork`. Do the units of work automatically become singletons?

**Hint:** No. The factory's lifetime and the lifetime of **objects the factory creates** are two separate decisions. Keep the fresh-creation contract and specify that the caller must close.

**Scenario C.** A long-lived `OrderService` receives `RequestSession` in its constructor. The session closes when the request finishes. What can happen?

**Hint:** The service holds the session past its lifetime, risking a captive dependency, stale request data, or use-after-close. Pass the session per processing run or create the service at request scope.

**Scenario D.** A stateless shared service receives an immutable `Clock` via constructor. Is it mandatory to create a new `Clock` per request to avoid a captive dependency?

**Hint:** No. A `Clock` designed to be shared properly can live alongside the application. Decide by the resource's contract, not by how many requests occur.

**Scenario E.** The request handler uses `try-with-resources` for a connection borrowed from a pool. Can you assume `connection.close()` will close the pool?

**Hint:** No. With a pool proxy, close typically returns the connection to the pool; the pool has a separate lifecycle. With an unpooled connection, close may close the physical connection. Rely on the API/implementation contract.

**Scenario F.** A callback running after the request holds a reference to an already-closed `UnitOfWork`. Should you extend the unit of work's lifetime so the callback can use it?

**Hint:** Usually no. The task needs allowed data passed across the boundary and a fresh resource matching the task's lifetime; errors, cancellation, and access permissions must be designed explicitly.

## 14. Key Takeaways

- **Shared resources** have lifetimes managed by the root/host; **per-request resources** are opened, used, and released within the appropriate request or unit-of-work boundary.
- **Sharing does not mean owning.** Services can borrow a shared dependency without closing it; callers can receive ownership of a resource created by a factory.
- **Constructor injection** makes long-lived dependencies explicit; **factories/method parameters** enable using short-lived resources at the right time.
- **Closing a lease is not necessarily closing the pool.** The meaning of `close` depends on the specific resource contract.
- **Assigning the right scope is not enough.** You must verify thread safety, per-tenant data isolation, commit/rollback, error handling, and shutdown order.
- **DI containers assist with scopes and lifecycles, yet do not replace ownership decisions.** Plain Java is a good place to clarify boundaries before moving into a framework.

When wiring a dependency into an object graph, ask: **"Who shares it, until when is it valid, who is allowed to close it, and if a request fails, who still must clean it up?"** Those four questions usually point to the right resource boundary better than a mechanically applied "singleton or request" rule.
