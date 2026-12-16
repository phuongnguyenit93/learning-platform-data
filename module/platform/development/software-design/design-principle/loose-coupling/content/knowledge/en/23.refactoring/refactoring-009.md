# Eliminating Global State and Controlling Lifecycles

The examples below are standalone illustrations organized by boundary; referenced types such as repositories, commands, or domain models are defined within their corresponding modules. When a snippet contains multiple `public` declarations, place each top-level type in its own `.java` file named after the type.

Global state is data that multiple parts of a program can access or mutate without receiving it through an explicit collaboration contract. In Java, such state often appears as `static` mutable fields, singletons holding mutable data, shared registries, arbitrarily read environment variables, `ThreadLocal`, or global caches. It causes a component's behavior to depend on execution history and interaction order elsewhere.

Eliminating global state does not mean banning all shared data. An application may still have shared caches, connection pools, schedulers, or counters. What is needed is defining **who owns the state, who may read/write it, what the sharing scope is, and when the state or resource ends its lifecycle**. When these decisions are expressed via constructors, factories, scopes, and `close()`, dependencies become observable, tests isolate cleanly, and resources are released on time.

This lesson guides you through identifying global state, converting it into owned dependencies, choosing appropriate scopes, managing resources and background tasks, and testing isolation and cleanup. Examples use plain Java to clarify principles applicable to Spring or other DI frameworks.

## 1. What is global state?

A value is state when it can change over time and affect the outcomes of subsequent processing. State becomes global when multiple components can access it through a shared point without declaring a direct dependency.

Common forms:

| Form | Example | Key risk |
|---|---|---|
| `static` mutable field | `static Map`, `static AtomicLong` | All instances share data and affect one another |
| Mutable singleton | `Registry.getInstance()` | Consumers can mutate state outside their ownership |
| Global service locator | `Services.get(PaymentClient.class)` | Dependencies are hidden inside method bodies |
| Arbitrarily read environment/system properties | `System.getenv()` across classes | Tests and runtime couple to process configuration |
| `ThreadLocal` | User/session context bound to thread | Data can leak when threads are reused |
| Global cache | `static ConcurrentHashMap` | Hard to control invalidation, memory, and tenant isolation |
| Static mutable test fixture | Shared test data | Tests become order-dependent or flaky in parallel |

Not every `static` is problematic global state. Immutable constants like `static final` value objects, pure functions, and stateless utilities are generally safe. Look at mutability, ownership, and observable impact rather than merely checking for the `static` modifier.

## 2. Why does global state increase coupling?

Suppose an order-number service uses a static counter:

```java
public final class OrderNumberService {
    private static long nextNumber = 1;

    public String next() {
        return "ORD-" + nextNumber++;
    }
}
```

Every instance of `OrderNumberService` shares `nextNumber`. Results depend on how many times it was called earlier across the entire process. Earlier tests can cause later tests to receive unexpected numbers. When multiple threads call concurrently, `nextNumber++` is not atomic; two requests may read the same value and generate duplicate numbers.

Callers also cannot control the counter's scope. A test wanting to start at 1, a tenant needing its own sequence, or an application reinitializing the service are all bound to the same variable.

Global state also hides collaboration relationships. Reading the signature `next()` gives no clue whether it depends on a counter, a database sequence, or a remote service. Consumers cannot explicitly substitute fakes.

## 3. Distinguish global constants from mutable state

The following patterns typically do not create shared mutable state:

```java
public final class OrderRules {
    public static final int MAX_ITEMS_PER_ORDER = 100;
    public static final String DEFAULT_CURRENCY = "VND";

    private OrderRules() {}
}
```

These values are constants that never change after class loading. An immutable object can also be shared safely if all components only read it and it holds no references to externally mutable data.

Conversely, `static final List<String>` only fixes the list reference; list contents can still mutate if the list itself is mutable. `final` does not make an object immutable.

```java
import java.util.HashMap;
import java.util.Map;

public final class FeatureFlags {
    public static final Map<String, Boolean> FLAGS = new HashMap<>();
}
```

This remains global mutable state. If data needs configuration per environment, tenant, or release, build an immutable configuration object and pass it to the component owning the related behavior.

## 4. Identify the owner before refactoring

Before replacing a global variable, answer four questions:

1. **Who creates the state?** Application bootstrap, request handler, factory, or domain object?
2. **Who is allowed to modify it?** A single service, multiple workers, or any consumer?
3. **Who observes the state?** One use case, one request, the whole application, or multiple processes?
4. **When does the state end?** After a method, request, job, application shutdown, or is it durably persisted?

For example, an order number counter may need to live for the application's lifetime. A variable holding `currentUserId` only makes sense within a request or security context. A JDBC connection usually belongs to one operation or transaction. These three states need different owners and lifecycles.

If you cannot name an owner, do not rush to convert a static variable into another singleton. A singleton still retains the same problems if any component can read and write it arbitrarily.

## 5. Refactor a global counter into an explicit dependency

Define a contract based on consumer needs:

```java
public interface OrderNumberGenerator {
    String nextOrderNumber();
}
```

An in-memory implementation encapsulates state inside the object:

```java
import java.util.concurrent.atomic.AtomicLong;

public final class SequentialOrderNumberGenerator
        implements OrderNumberGenerator {
    private final AtomicLong nextNumber;

    public SequentialOrderNumberGenerator(long firstNumber) {
        this.nextNumber = new AtomicLong(firstNumber);
    }

    @Override
    public String nextOrderNumber() {
        return "ORD-" + nextNumber.getAndIncrement();
    }
}
```

`AtomicLong` protects increments across multiple threads in one process. State still exists, yet now has an owner: the `SequentialOrderNumberGenerator` instance. Sharing scope is decided by the composition root: one instance for the whole application, or one instance per isolated task.

The consumer receives the generator via constructor:

```java
import java.util.List;
import java.util.Objects;

public record CreateOrderCommand(List<OrderItem> items) {
    public CreateOrderCommand {
        items = List.copyOf(items);
    }
}
public record OrderItem(String sku, int quantity) {}
public record Order(String number, List<OrderItem> items) {
    public Order {
        items = List.copyOf(items);
    }
}

public interface OrderRepository {
    void save(Order order);
}

public final class CreateOrderService {
    private final OrderNumberGenerator numbers;
    private final OrderRepository orders;

    public CreateOrderService(
        OrderNumberGenerator numbers,
        OrderRepository orders
    ) {
        this.numbers = Objects.requireNonNull(numbers);
        this.orders = Objects.requireNonNull(orders);
    }

    public Order create(CreateOrderCommand command) {
        Order order = new Order(numbers.nextOrderNumber(), command.items());
        orders.save(order);
        return order;
    }
}
```

Now the service does not care whether sequences come from an in-memory counter, a database, or an external service. The dependency appears explicitly in the constructor, and tests can supply their own implementation.

### 5.1. Tests independent of execution history

```java
final class FixedOrderNumberGenerator implements OrderNumberGenerator {
    private final String value;

    FixedOrderNumberGenerator(String value) {
        this.value = value;
    }

    @Override
    public String nextOrderNumber() {
        return value;
    }
}
```

Each test creates a generator with deterministic numbers. Tests do not need to reset static fields or care how many times other tests called the service.

### 5.2. In-process atomicity does not guarantee distributed uniqueness

`AtomicLong` only synchronizes threads sharing the same instance in one JVM. It does not share sequences across multiple processes, containers, or nodes; after a restart, the counter may reset to its initial value. If order numbers must be globally unique across the system, use a database sequence, UUID/ULID, or a suitable ID-issuing service. Place that choice behind `OrderNumberGenerator` so consumers do not depend on the specific mechanism.

## 6. Turn system time and randomness into dependencies

Code calling `LocalDate.now()` or `Instant.now()` directly depends on the machine clock. This makes tests vary by execution time and makes exact expiration boundaries hard to simulate.

Java provides `java.time.Clock` to pass a time source:

```java
import java.time.Clock;
import java.time.LocalDate;
import java.util.Objects;

public final class SubscriptionPolicy {
    private final Clock clock;

    public SubscriptionPolicy(Clock clock) {
        this.clock = Objects.requireNonNull(clock);
    }

    public boolean isActiveUntil(LocalDate validUntil) {
        return !LocalDate.now(clock).isAfter(validUntil);
    }
}
```

Production can inject `Clock.systemUTC()`; if rules rely on local calendar dates, configure `Clock` with the appropriate business `ZoneId`. Tests can inject `Clock.fixed(...)` with the same zone so outcomes do not depend on the real clock.

Similarly, if behavior depends on randomness, IDs, or external data sources, define a small abstraction for that need. Do not wrap every utility method; externalize dependencies only when consumers need to control, substitute, or bound their lifecycles.

## 7. Move process configuration into immutable objects

Reading environment variables in arbitrary classes turns configuration into a hidden dependency:

```java
final class EmailSender {
    void send(Email email) {
        String host = System.getenv("SMTP_HOST");
        String apiKey = System.getenv("SMTP_API_KEY");
        // Create client and send email...
    }
}
```

Tests must alter the environment or depend on the host machine. Every call also re-reads the same config source and may repeatedly construct clients.

Read configuration at bootstrap, validate once, and pass immutable objects:

```java
import java.util.Objects;

public record MailSettings(String host, int port) {
    public MailSettings {
        if (host == null || host.isBlank()) {
            throw new IllegalArgumentException("SMTP host is required");
        }
        if (port < 1 || port > 65535) {
            throw new IllegalArgumentException("SMTP port is invalid");
        }
    }
}

public record Email(String recipient, String subject, String body) {}

public interface MailTransport {
    void send(MailSettings settings, Email email);
}

public final class EmailSender {
    private final MailSettings settings;
    private final MailTransport transport;

    public EmailSender(MailSettings settings, MailTransport transport) {
        this.settings = Objects.requireNonNull(settings);
        this.transport = Objects.requireNonNull(transport);
    }

    public void send(Email email) {
        transport.send(settings, email);
    }
}
```

`MailSettings` is a non-secret configuration snapshot for an instance; credentials should be fetched from a secret provider at bootstrap and passed into the configured transport while avoiding logging sensitive values. If configuration needs hot reloading while running, model reloading with a provider having an explicit contract, defining thread safety and when consumers observe new versions.

## 8. Define scope for each kind of state

Scope is the boundary within which an object or state is shared. Scopes should reflect real business needs and lifecycles.

| Scope | Typical owner | Example | What to protect |
|---|---|---|---|
| Method / operation | Method or operation | Local variables, JDBC connection | Prevent references from escaping unnecessarily |
| Request | Request handler or request scope | Request context, correlation ID | Prevent data leaks across requests |
| Job / task | Job runner | Retry counter or job processing state | Cleanup when job succeeds or fails |
| Session | Session manager | Login session state | Expiration, isolation, and cleanup |
| Application | Application runtime / composition root | Shared HTTP client, cache, scheduler | Thread safety, memory bounds, and shutdown |
| Persistent | Database or durable store | Sequences, orders, account balances | Transactions, consistency, and recovery |

Do not use an application singleton to store request-scoped data. A mutable singleton can be accessed concurrently by multiple requests; if it stores `currentUser`, one user's data can be read by another request.

Conversely, you do not need to create a brand-new HTTP client per request if the client is designed to be thread-safe and documentation recommends reuse. Share it at application scope, while designating an owner to close it on shutdown.

## 9. Singleton does not mean safe global state

A singleton controls instance count. It does not by itself solve ownership, write permissions, or thread safety.

```java
public final class CurrentUser {
    private static final CurrentUser INSTANCE = new CurrentUser();
    private String userId;

    private CurrentUser() {}

    public static CurrentUser getInstance() {
        return INSTANCE;
    }

    public void setUserId(String userId) {
        this.userId = userId;
    }

    public String getUserId() {
        return userId;
    }
}
```

The instance is created safely, yet `userId` remains mutable and shared across all requests. Two concurrent requests can overwrite each other's data.

If user ID belongs to a request, pass it via `RequestContext` or use case arguments. If an application-scoped object legitimately holds shared state, restrict write APIs, synchronize concurrent updates, and define clear lifecycle rules.

## 10. Control read and write access to shared state

When state genuinely must be shared, define which operations may mutate it. Avoid returning mutable references that consumers can edit freely.

```java
import java.util.HashMap;
import java.util.Map;

public final class InMemoryInventory {
    private final Map<String, Integer> quantities = new HashMap<>();

    public synchronized void add(String sku, int amount) {
        if (amount <= 0) {
            throw new IllegalArgumentException("amount must be positive");
        }
        quantities.merge(sku, amount, Integer::sum);
    }

    public synchronized int available(String sku) {
        return quantities.getOrDefault(sku, 0);
    }
}
```

Here the object owns the map and never hands it to consumers. Synchronized methods establish a clear read/write boundary. In real systems, choose locks, concurrent collections, actors/queues, or database transactions based on contention and consistency requirements.

Synchronization does not replace ownership design. Define who may call `add`, who initializes data, whether data must persist durably, and what happens on process restart.

## 11. Be cautious with ThreadLocal and implicit context

`ThreadLocal` is sometimes used to hold user context, transactions, or request metadata. It feels like a local variable, yet actually binds data to a thread and hides dependencies.

In a thread pool, threads are reused for subsequent requests. Without calling `remove()` in `finally`, prior request data can linger. Async tasks may execute on different threads without inheriting context; reactive pipelines also do not guarantee a single thread across execution.

Prefer passing context explicitly:

```java
public record RequestContext(String requestId, String actorId) {}

public final class ApproveOrderService {
    public ApprovalResult approve(
        RequestContext context,
        String orderId
    ) {
        // Use actorId/requestId per defined contract.
        return new ApprovalResult(true, orderId, context.requestId());
    }
}

record ApprovalResult(boolean approved, String orderId, String requestId) {}
```

If a framework requires `ThreadLocal` at an integration boundary, confine it inside adapters/filters/interceptors, set and clear context at the exact same lifecycle boundary, and verify propagation into async tasks. Never let the domain/application read a global `ThreadLocal` directly.

## 12. Object lifecycle: whoever creates usually closes

A dependency may outlive the method that created it. When an object holds off-heap resources or runs background tasks, an owner must be responsible for terminating it.

Lifecycle responsibilities typically include:

- Initializing with valid configuration.
- Publishing the object once ready.
- Stopping new work on shutdown.
- Waiting for in-flight work to finish within bounds.
- Closing connections, streams, sockets, clients, or executors owned by the object.
- Releasing cache/session/request state per scope.
- Handling cleanup errors and avoiding closing the same resource multiple times when ownership disallows it.

A useful rule is that **resource ownership must be explicit**. If a method opens a file or connection solely for one operation, that method can own and close it via `try-with-resources`. If a client is shared throughout the application's lifetime, the application runtime owns and closes it on shutdown.

## 13. Manage short-lived resources with try-with-resources

Java's `AutoCloseable` closes resources automatically upon exiting a block:

```java
public final class OrderStoreUnavailable extends RuntimeException {
    public OrderStoreUnavailable(String message, Throwable cause) {
        super(message, cause);
    }
}
```

This is an application-contract error so consumers do not depend on `SQLException`. `OrderId` and `Order` are domain types of the repository.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

public Order load(OrderId id) {
    String sql = "select id, amount, currency from orders where id = ?";
    try (Connection connection = dataSource.getConnection();
         PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setString(1, id.value());
        try (ResultSet result = statement.executeQuery()) {
            if (!result.next()) {
                return null;
            }
            return mapOrder(result);
        }
    } catch (SQLException ex) {
        throw new OrderStoreUnavailable("Cannot load order", ex);
    }
}
```

This is a method body inside a repository with a `DataSource` field and a `mapOrder(ResultSet)` helper.

The connection, statement, and result set are closed even if querying or mapping throws an exception. If the connection belongs to a caller-managed transaction, the repository must not arbitrarily close a caller-owned connection; ownership must align with the system's transaction abstraction.

Never hold connections in static or singleton fields for ad-hoc reuse. A connection pool or `DataSource` manages pooling; each operation borrows a connection and returns it by closing the handle per the pool's contract.

## 14. Manage long-lived resources at the application lifecycle

An HTTP client or scheduler can be shared for the lifetime of the application. The application runtime creates it, injects it into adapters, and closes it on shutdown.

```java
import java.util.Objects;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.TimeUnit;

public interface PaymentHttpClient extends AutoCloseable {
    @Override
    void close();
}

public final class ApplicationRuntime implements AutoCloseable {
    private final PaymentHttpClient paymentClient;
    private final ScheduledExecutorService scheduler;

    public ApplicationRuntime(
        PaymentHttpClient paymentClient,
        ScheduledExecutorService scheduler
    ) {
        this.paymentClient = Objects.requireNonNull(paymentClient);
        this.scheduler = Objects.requireNonNull(scheduler);
    }

    @Override
    public void close() {
        scheduler.shutdown();
        boolean terminated;
        try {
            terminated = scheduler.awaitTermination(10, TimeUnit.SECONDS);
            if (!terminated) {
                scheduler.shutdownNow();
                terminated = scheduler.awaitTermination(10, TimeUnit.SECONDS);
            }
        } catch (InterruptedException ex) {
            scheduler.shutdownNow();
            Thread.currentThread().interrupt();
            throw new IllegalStateException("Interrupted while stopping workers", ex);
        }
        if (!terminated) {
            throw new IllegalStateException("Workers did not stop within the shutdown deadline");
        }
        paymentClient.close();
    }
}
```

`PaymentHttpClient` in this example is an assumed abstraction with `close()`. If workers do not stop within the deadline, the runtime throws an error and leaves the client unclosed to avoid closing a dependency while tasks still use it; the shutdown coordinator must decide next steps. Production shutdown may also need to log cleanup errors and continue closing other independent resources. That policy belongs in the lifecycle owner rather than scattered across business services.

At bootstrap, the runtime can be managed with `try-with-resources` if the application has a clear termination point:

```java
try (ApplicationRuntime runtime = createRuntime()) {
    startServer(runtime);
    awaitShutdownSignal();
}
```

When the block exits, `close()` is called. For continuously running servers, the framework or shutdown coordinator invokes corresponding lifecycle callbacks. Never rely solely on the garbage collector to release sockets, threads, or file handles.

## 15. Handle caches and registries with clear lifecycles

Caches often require shared state, yet need bounded scope and policies:

- Is the owner the application, tenant, or request?
- How stale may data be?
- Who invalidates entries when source data changes?
- What are size limits and eviction policies?
- Must the cache isolate by tenant or security principal?
- Can the cache be bypassed to read the primary source while remaining business-correct?

An application-scoped cache should be injected into components that need it. Never use a `static Map` merely for easy access. If caching is an optimization detail, consumer APIs should express the needed behavior such as `CustomerLookup` rather than exposing internal map structures and management operations.

Plugin registries also need explicit owners and registration timing. Global registration in static initializers makes class-loading order affect outcomes. Instead, bootstrap can create the registry, register configured adapters, and pass the registry solely to the component responsible for lookup.

## 16. Safely refactor global state step by step

Do not delete global variables before understanding which behaviors consumers rely on. Follow this sequence:

1. **Find all reads and writes.** Use code search to list consumers, mutations, and tests depending on the state.
2. **Describe current behavior.** Document sharing scope, reset behavior, update ordering, thread safety, and persistence.
3. **Add characterization tests.** Lock down behaviors to preserve before altering structure.
4. **Identify owner and scope.** Pick request, job, application, or persistent store.
5. **Define abstractions by need.** Create a port only if consumers need to swap or control the dependency.
6. **Inject via constructor/parameters.** Replace global access with explicit dependencies.
7. **Instantiate at the composition root.** Choose implementation and instance scope at bootstrap.
8. **Restrict write access.** Avoid returning mutable references; expose meaningful operations.
9. **Add cleanup.** Place `close()` or `try-with-resources` at the appropriate owner.
10. **Remove old global access paths.** Delete only after all consumers have migrated and tests confirm.
11. **Test concurrency and multiple scopes.** Verify no state leaks across requests, tenants, or tests.

Incremental changes reduce risk. During transition, a temporary adapter may wrap legacy global state, while restricting new consumers and scheduling that adapter's removal.

## 17. Test isolation and lifecycles

A good design lets tests construct dependencies with deterministic initial state:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

@Test
void eachGeneratorStartsFromItsOwnInitialValue() {
    OrderNumberGenerator first = new SequentialOrderNumberGenerator(1);
    OrderNumberGenerator second = new SequentialOrderNumberGenerator(1);

    assertEquals("ORD-1", first.nextOrderNumber());
    assertEquals("ORD-1", second.nextOrderNumber());
    assertEquals("ORD-2", first.nextOrderNumber());
}
```

The test confirms each instance has isolated state independent of another instance's history.

For resource owners, tests should verify cleanup is called at the right time:

```java
final class RecordingPaymentClient implements PaymentHttpClient {
    private boolean closed;

    @Override
    public void close() {
        closed = true;
    }

    boolean isClosed() {
        return closed;
    }
}
```

After closing `ApplicationRuntime`, the test verifies the client is closed and the scheduler has stopped. Tests can use fake resources or test doubles; separate integration tests verify real clients close sockets/connections per contract.

Test categories to consider:

- **Isolation:** two services/requests do not read or write each other's state unintentionally.
- **Determinism:** clocks, randomness, and ID sources are controllable in tests.
- **Concurrency:** shared updates neither lose data nor create invalid state.
- **Scope:** request-scoped dependencies are not retained inside singletons past the request.
- **Cleanup:** resources close on success, exceptions, and shutdown.
- **Restart/recovery:** state needing durability does not vanish or revert to unsafe values after restarts.

## 18. Common mistakes when removing global state

| Practice | Remaining issue | How to fix |
|---|---|---|
| Turning a `static Map` into a mutable singleton | All consumers still touch the same hidden state | Inject the instance into the proper owner and restrict write APIs |
| Injecting a singleton holding request data | Request data can leak between users | Use request scope or pass context as a parameter |
| Using `AtomicLong` for cluster-wide unique IDs | Atomic synchronizes only within one JVM | Use distributed sequences/stores/services |
| Reading environment variables in every service | Configuration remains a hidden dependency | Read and validate at bootstrap; inject settings |
| Using `ThreadLocal` without `remove()` | Context can leak via thread pools | Pass explicit context or clean up in `finally` |
| Relying on GC to close resources | Files/sockets/threads may linger too long | Use explicit owners, `AutoCloseable`, and shutdown lifecycles |
| Closing a shared client per request | Other requests may touch a closed resource | Application owner closes once on shutdown |
| Closing client before background tasks finish | Running workers may use closed resources | Stop new tasks, drain/cancel per policy, then close dependencies |
| Deleting global state without characterization tests | Can accidentally alter semantics | Record and test behavior before refactoring |

## 19. Deciding between sharing and creating new instances

There is no rule that "every request must create every dependency anew" or "every dependency should be a singleton." Decide based on semantics, cost, thread safety, and lifecycle:

| Dependency | Usually appropriate approach | Reason |
|---|---|---|
| Immutable configuration | Share at application scope | No mutation after initialization |
| Stateless service | Shareable if thread-safe | Holds no per-request state |
| Thread-safe HTTP client | Share over application lifecycle | Reuses connection pools and resources |
| JDBC connection | Borrow per operation/transaction | Never share arbitrarily across requests/threads |
| Request context | One instance per request | Isolates actor and correlation metadata |
| Mutable cache | Share with explicit owner and concurrency policy | Requires mutation, eviction, and invalidation control |
| Domain entity | Instantiate per aggregate/use case | State belongs to a specific business object |

If unsure whether an object is thread-safe, check the library contract and safely assume mutable instances must not be shared until verified. Configure scopes at the composition root or framework configuration rather than letting individual consumers decide ad hoc.

## 20. Self-assessment checklist

- Are there any `static` mutable fields, mutable singletons, or global registries?
- Does every piece of shared state have a defined owner and scope?
- Do consumers read/write state through explicit dependencies?
- Can configuration, clock, randomness, and ID sources be substituted in tests?
- Is request/session state stored inside application singletons?
- Is `ThreadLocal` confined and cleaned up at the right lifecycle boundary?
- Does shared state have clear thread-safety policies and write permissions?
- Who creates resources and who is responsible for closing them?
- Do short-lived connections, streams, and files use `try-with-resources`?
- Are HTTP clients, schedulers, and worker pools closed on application shutdown?
- Is cleanup tested for both success and exception paths?
- Is state that must survive restarts stored in a durable store?
- Does the refactor include characterization tests and cross-scope isolation checks?

## Conclusion

Eliminating global state means making ownership, read/write permissions, and sharing scopes explicit. Replacing `static` mutable fields with injected dependencies lets consumers control implementations and gives tests deterministic initial state. Choose matching scopes to isolate requests, jobs, and applications; use `try-with-resources`, `AutoCloseable`, and lifecycle owners to release resources on time. Shared state may still be necessary, yet requires concurrency, cleanup, and persistence policies. When owners and lifecycles are explicit in the design, components depend less on hidden execution history and implementation changes become easier to control.
