# Checklist for Choosing Contracts, Composition Roots, Scopes, and Ownership

When applying **Dependency Injection (DI)**, the question is not merely "should dependencies be passed via constructor?". A sound DI design must answer four interconnected questions:

1. **Contract:** What behavior does the consumer genuinely need, and at what level of abstraction?
2. **Composition root:** Who selects implementations and constructs the object graph?
3. **Scope:** How widely is an instance shared, and who owns its state?
4. **Ownership:** Who is responsible for closing or releasing resources, including when exceptions occur?

Optimizing only one question can still leave a system hard to test or broken in production. For instance, moving from `new JdbcRepository()` inside a service to constructor injection makes implementations swappable, yet if the composition root injects **the exact same transaction-stateful database session** into every request, you have traded a hidden-dependency bug for a scope bug. Conversely, using a properly scoped connection pool without clarifying who closes each connection can exhaust the pool.

This lesson belongs to the **Design Tradeoffs** chapter of the **Dependency Injection** module. We will use a checklist applicable before coding, during pull request reviews, and when refactoring. Then we will practice in **plain Java 17**, combining constructor injection, explicitly typed factories, a composition root, scopes, and cleanup; and finally identify when a DI container helps and when architectural decisions must still come from the application.

## 1. Four decisions that must stay consistent

The diagram below shows a common way to organize these responsibilities:

~~~mermaid
flowchart TD
    Requirements["Business needs"] --> Contract["Choose contracts / ports"]
    Contract --> Root["Composition root: pick implementations"]
    Root --> Scope["Choose scope / object identity"]
    Scope --> Ownership["Choose owners and cleanup"]
    Ownership --> Test["Test behavior, wiring, and lifecycle"]
    Test --> Review["Review tradeoffs, risks, future changes"]
~~~

This is a **reasoning sequence**, not a mandate to structure files into that exact number of layers. The four decisions influence one another: a contract returning fresh resources must clarify ownership; a factory creating per-request instances must align with the consumer's scope; a shared object must be checked for thread safety.

| Decision | Most important question | Symptoms when chosen poorly |
| --- | --- | --- |
| **Contract** | Does the consumer know too many infrastructure details or look up services itself? | Tests must boot the whole system; swapping adapters forces business edits |
| **Composition root** | Do implementation choices live in business classes or at the application boundary? | `new`, `System.getenv`, and service locators scattered inside use cases |
| **Scope** | Which exact instance is reused, and for how long? | Cross-request data leaks, race conditions, excessively costly re-creation |
| **Ownership** | Is the instance borrowed or is closing responsibility transferred? | Connection exhaustion, socket leaks, premature closing of shared resources |
| **Verification** | Which tests prove these choices actually work? | Unit tests pass while production wiring, lifecycle, or infra fails |

**Principle:** DI is a technique for **separating dependency usage from dependency selection and wiring**; it does not automatically solve concurrency, transaction, or resource-closing bugs. Those still require explicit contracts and targeted tests.

## 2. Checklist A — Choosing the contract the consumer actually needs

A good contract lets the consumer express **the behavior it needs** without forcing it to know infrastructure implementation details. However, creating an interface for every class at any cost makes code bloated.

### Questions to answer

- **[ ] Can the need be expressed as a cohesive behavior?** For example, `OrderStore.save(order)` and `ReceiptPublisher.publish(receipt)` rather than exposing `DatabaseConnection` or `ApplicationContext`.
- **[ ] Is the contract small and consumer-oriented?** An interface containing only the operations the consumer actually needs is usually more stable than one exposing an entire SDK/infrastructure API.
- **[ ] Is there a reason to swap implementations or fake the dependency?** Reasons include testing, environment differences, multiple providers, security isolation, or lifecycle policies.
- **[ ] Would a concrete class suffice?** A stable helper with no infrastructure dependencies and no need for substitution can be passed directly via constructor without a new interface.
- **[ ] Do required dependencies appear in the constructor?** If an object cannot fulfill its role without one, fail at initialization rather than letting a late runtime branch fail.
- **[ ] Should per-call values be method parameters instead?** `RequestContext`, current user, or idempotency keys generally do not belong inside a singleton service.
- **[ ] Must a fresh instance be created per operation, or is an existing instance reused?** If fresh creation is needed, consider a typed `SessionFactory`/`Supplier<Session>` with clear scope and ownership contracts.
- **[ ] Are you accidentally using a dependency bag/service locator?** `Dependencies.get(Class<T>)` lets consumers pull anything and hides real needs.

### Distinguishing interfaces, concrete classes, configs, and factories

| Need | Typically sensible choice | Tradeoff to accept |
| --- | --- | --- |
| Swap persistence adapter; easy fakes | `OrderStore` port | One extra abstraction layer to maintain |
| Immutable, stable value object | `record Money(...)` or concrete class | No interface required just for injection |
| Related timeout/endpoint values | Typed `ClientSettings` | Must validate and preserve immutability |
| Each operation needs a fresh session | `SessionFactory.open()` | Must document who closes the session and when |
| Multiple services combine into one clear capability | Facade `PaymentProcessor.authorize(...)` | Facade must hold real responsibility, not just be a bag of getters |
| A use case wants arbitrary access to all services | Avoid passing container/registry into domain | Composition root must wire dependencies more explicitly |

Compare the two constructors:

~~~java
// Hides real dependencies:
CheckoutService(Dependencies dependencies);

// Exposes consumer contracts:
CheckoutService(OrderStore store, ReceiptPublisher publisher, Clock clock);
~~~

These types are illustrative; the full program appears in Section 7. The second constructor **does not prove every implementation is right**, yet lets the compiler, reviewers, and tests see the exact required collaborators.

### When should you NOT abstract?

Do not create `IOrderFormatter`, `OrderFormatterImpl`, and a DI binding simply because the formatter is a class. If the formatter is a pure algorithm with no varying policy and easy direct tests, the concrete class is enough. Introduce abstractions when there is a **meaningful variation boundary, responsibility split, or substitution need**.

Conversely, do not wait for three implementations before creating a port for databases or networks: **being able to substitute a side-effecting dependency in tests** is already a valid reason.

## 3. Checklist B — Choosing where to assemble the object graph

The **composition root** is where the application determines **which implementations are used**, creates resources, and wires dependencies. In plain Java, this may be `main()` or a bootstrap function. In a DI container application, it may be configuration modules, registrations, bean definitions, or where the application context is built.

### Composition root review questions

- **[ ] Do business classes call `new` directly to construct database clients, HTTP clients, or queue publishers?** If so, consider moving adapter selection to the root.
- **[ ] Do services read `System.getenv` or deployment config files themselves?** Config validation and adapter selection belong at the application boundary.
- **[ ] Is there a clear place validating configuration before opening resources?** Missing or invalid config should be rejected before I/O whenever possible.
- **[ ] Are dependencies created **once or multiple times** deliberately?** The root must enforce scoped identity rather than accidentally creating two separate state stores.
- **[ ] Does a library class force applications into a fixed backend or secret source?** Libraries should accept explicit configs/ports; internal factories may create helpers without dictating the caller's infrastructure.
- **[ ] When two apps or tests need different configs, can two independent object graphs be built?** Avoid mutable global registries or misapplied Singleton patterns.
- **[ ] If using a DI container, are business services calling `container.getBean(...)`?** The container should serve the root, not act as a dependency locator inside the domain.
- **[ ] Is there at least a minimal wiring or smoke test initializing critical bindings?**

### Manual DI is not an incomplete state

~~~java
// Illustrates plain Java wiring.
OrderStore store = createOrderStore(settings);
ReceiptPublisher publisher = createPublisher(settings);
Clock clock = Clock.systemUTC();

OrderService service = new OrderService(store, publisher, clock);
~~~

A small application can stay on manual DI if configuration is easy to read and scopes and cleanup are clear. A DI container pays off when the volume of bindings, scopes, modules, lifecycle callbacks, or configuration needs outgrows comfortable manual management. **Containers do not replace choosing contracts and ownership**; they only automate parts of assembly and lifecycle per their rules.

### Note on multiple entry points

A web server, CLI command, background job, and integration test can have **different starting points**. Do not force them into one monolithic global root. Each entry point may have its own bootstrap, while **reusing explicit wiring factories/contracts** to avoid conflicting implicit configurations.

## 4. Checklist C — Choosing instance scope and identity

Scope answers: **within what boundary is a dependency reused?** It does not automatically guarantee thread safety, immutability, or transactional correctness.

| Scope | Typical meaning | Examples | What to watch for |
| --- | --- | --- | --- |
| **Application/singleton-scoped** | Same binding/context reuses one instance | Connection pools, stateless services, policy-bound caches | Shared mutable state, thread safety, teardown |
| **Request-scoped** | One instance per request | Request metadata, unit of work, certain transaction contexts | Retained too long by a singleton |
| **Operation/transient** | Fresh instance per open/creation | Per-operation sessions/streams, stateful processors | Costly creation, forgotten cleanup, resource open cost |
| **Factory/provider-scoped** | Factory has its own scope and issues products per contract | Shared pool issuing per-call sessions | Confusing factory scope with product scope |
| **Custom scope** | Per job, tenant session, transaction, or other boundary | Batch job context | Unclear scope end, async tasks outliving scope |

### Scope checklist

- **[ ] Does the object hold mutable state?** If so, does that state belong to the whole app, a request, a user, or one operation?
- **[ ] Will multiple threads access it concurrently?** If so, does the implementation have thread-safety guarantees or proper synchronization?
- **[ ] Must multiple consumers share the **exact same reference**?** Assert reference identity with `==` in wiring tests if required.
- **[ ] Are two registrations of the same class allowed separate instances?** A DI container singleton is usually scoped per binding/context, **not a single JVM-wide instance**.
- **[ ] Is a singleton holding a dependency shorter-lived than itself?** That is a *captive dependency*: e.g., a singleton retaining the first request's `RequestContext`.
- **[ ] Does the factory issue fresh products or cached instances?** Never infer this solely from the name `Provider` or `Supplier`.
- **[ ] When a request finishes, can any job or callback retain references to request-scoped resources?**
- **[ ] Is a shared cache/pool allowed to serve multiple tenants?** If not, enforce explicit isolation or partitioning.

~~~mermaid
flowchart TD
    Root["Application root"] --> Pool["Shared pool"]
    Root --> Service["Shared OrderService"]
    ReqA["Request A"] --> CtxA["RequestContext A"]
    ReqB["Request B"] --> CtxB["RequestContext B"]
    ReqA -->|"passes context per call"| Service
    ReqB -->|"passes context per call"| Service
    Service -->|"opens session per operation"| Factory["SessionFactory"]
    Factory -->|"borrows resource"| Pool
~~~

In this diagram, the **shared service** does not store `RequestContext`. It accepts request data as a parameter, while the factory can be shared to create per-task sessions. Avoid assuming "fewer instances" is always faster or safer: sharing a mutable session breaks isolation, whereas opening raw connections repeatedly can be far too expensive.

## 5. Checklist D — Defining ownership and cleanup

**Ownership** answers: *who must ensure `close()` or resource release runs?* Creator, user, and owner may be the same or different.

| Situation | Typical owner | Rule |
| --- | --- | --- |
| Composition root creates shared pool/client | Composition root / lifecycle manager | Close after all consumers stop using it |
| Service opens new session via caller-owned typed factory | Service for the duration of the operation | Use `try-with-resources`, including error paths |
| Service merely borrows connection pool via constructor | Owner outside the service | Service never closes the pool after one request |
| Factory opens a resource and fails mid-setup before returning | Factory | Clean up all partially opened resources |
| Container creates managed bean with lifecycle callbacks | Container per registration/framework | Check actual framework disposal rules |
| Caller supplies pre-built instance to container | Per handoff contract | Never assume the container may close external resources |

### Ownership checklist

- **[ ] Do APIs returning `AutoCloseable` specify *owned* vs. *borrowed*?**
- **[ ] If a factory creates fresh instances each call, does every instance have a clear owner and lifetime?**
- **[ ] For shared resources, do consumers know they are only borrowing access?**
- **[ ] If a second initialization step fails, are earlier opened resources cleaned up?**
- **[ ] When a business operation fails, does cleanup run in `finally`/`try-with-resources`?**
- **[ ] If `close()` also throws, is the primary exception preserved or handled properly?**
- **[ ] Do async tasks continue using the resource after the method returns?** If so, do not close early.
- **[ ] On container/context shutdown, are new tasks rejected, in-flight tasks drained, and underlying dependencies closed in proper order?**
- **[ ] Do tests or metrics detect steadily climbing active resources?**

### Never infer ownership from annotations

A singleton-scoped factory may issue thousands of caller-owned sessions. A container managing the **factory** does not automatically track every product manually instantiated by that factory outside container registration. Conversely, a framework may manage lifecycles for objects instantiated through specific registrations. Inspect the contracts of the **factory**, **binding**, and **container in use**.

### Closing resources too early is equally dangerous

~~~java
// Pseudocode: wrong if async work still uses the session.
try (OrderSession session = factory.open()) {
    return CompletableFuture.runAsync(
            () -> session.insert(order));
}
// session may be closed before the task executes.
~~~

This illustrates a hypothetical method, not a standalone runnable Java example. `try-with-resources` only knows synchronous block scope. With async work, you typically need to **open and close the session inside the task itself** or coordinate ownership until final completion.

## 6. Decision matrix: which risks take priority?

There is no need for abstract debates like "all singletons are bad" or "every class must have an interface." Look at **cost of change and the consequences of getting it wrong**.

| Decision | Benefit | Cost/tradeoff | Signal requiring deeper review |
| --- | --- | --- | --- |
| Small interface/port | Swappable adapters, fake tests, clear boundaries | Extra types and contracts to maintain | Port merely wraps one class with no variation reason |
| Inject concrete class | Low ceremony, readable | Hard to swap if concrete depends on infra | Tests must open real network/database |
| Manual composition root | Clear wiring, framework-free | Root can grow long in large apps | Wiring duplicated across many entry points |
| DI container | Automates bindings/scopes/lifecycle | Implicit config, proxies, harder-to-see scope bugs | Tests only run with container, hiding isolation issues |
| Singleton/application scope | Cuts creation cost, shares resources | Mutable state, thread safety, cleanup | Request/user state stored inside the object |
| Per-operation instance | Isolates state, clear lifecycle | Creation cost, per-call cleanup | Opening real sockets repeatedly instead of pooling |
| Typed factory | On-demand creation, preserves abstraction | Product ownership must be explicit | Provider returns borrowed instance yet caller closes it |
| Typed config object | Groups related values, validates invariants | Can become a "bag" if everything is stuffed in | Consumer receives full app settings unnecessarily |

**Prioritize reviewing high-impact failures**: cross-request/tenant data leaks, double charges, lost audits, connection leaks, closing the wrong pool, or running production with an unresilient default adapter. Polishing interface or constructor names helps, yet never outweighs state and resource safety.

## 7. Java 17 practice: deciding all four axes in one object graph

Scenario: a service accepts orders, uses a **fresh session for every save**, publishes a receipt afterward, and gets timestamps from `Clock`. Different calls carry distinct request contexts; the composition root creates a shared fake pool to issue sessions. We intentionally use plain Java so every decision stays visible.

Design:

| Component | Contract | Scope | Owner |
| --- | --- | --- | --- |
| `OrderService` | Accepts `OrderSessionFactory`, `ReceiptPublisher`, and `Clock` | Shareable in this sequential model | Composition root |
| `InMemorySessionPool` | Factory issuing `OrderSession` and holding data | Single shared instance in demo app | Closed by composition root |
| `OrderSession` | `insert(order)` and `close()` | One instance per order processing call | Closed by `OrderService.accept()` |
| `RequestContext` | Request data, `requesterId` | One value per invocation | Supplied by caller; no `close()` needed |
| `RecordingPublisher` | Publishes receipts; records to a list in demo | Shared fake in test | Test/composition root |
| `Clock` | Time source | Shareable in demo | Composition root |

~~~mermaid
flowchart LR
    Root["Composition root"] --> Pool["InMemorySessionPool"]
    Root --> Publisher["ReceiptPublisher"]
    Root --> Clock["Clock"]
    Pool --> Factory["OrderSessionFactory"]
    Factory --> Service["OrderService"]
    Publisher --> Service
    Clock --> Service
    Request["Per-call RequestContext"] --> Service
    Service -->|"open/close each time"| Session["OrderSession"]
~~~

Save all code below into a single `Main.java` file. Types other than `Main` are package-private so it runs in a single file. When splitting into a real library or application, pick appropriate packages and visibility for public APIs.

~~~java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;

record Order(String id, int quantity) {
    Order {
        Objects.requireNonNull(id, "id");
        if (id.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException("Invalid order");
        }
    }
}

record RequestContext(String requesterId) {
    RequestContext {
        Objects.requireNonNull(requesterId, "requesterId");
        if (requesterId.isBlank()) {
            throw new IllegalArgumentException("Missing requester");
        }
    }
}

record Receipt(String orderId, String requesterId, Instant acceptedAt) {
    Receipt {
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(requesterId, "requesterId");
        Objects.requireNonNull(acceptedAt, "acceptedAt");
    }
}

interface OrderSession extends AutoCloseable {
    void insert(Order order);

    @Override
    void close();
}

@FunctionalInterface
interface OrderSessionFactory {
    // Contract: open returns a FRESH session owned by the caller.
    OrderSession open();
}

@FunctionalInterface
interface ReceiptPublisher {
    void publish(Receipt receipt);
}

// Demo fake pool: holds shared data, issues short-lived sessions.
// No real concurrency or transactions.
final class InMemorySessionPool implements AutoCloseable {
    private final Map<String, Order> rows = new HashMap<>();
    private int opened;
    private int released;
    private boolean closed;

    OrderSession open() {
        if (closed) {
            throw new IllegalStateException("Pool already closed");
        }
        opened++;
        return new OrderSession() {
            private boolean sessionClosed;

            @Override
            public void insert(Order order) {
                Objects.requireNonNull(order, "order");
                if (sessionClosed || closed) {
                    throw new IllegalStateException("Session unavailable");
                }
                if (rows.containsKey(order.id())) {
                    throw new IllegalArgumentException("Duplicate order");
                }
                rows.put(order.id(), order);
            }

            @Override
            public void close() {
                if (!sessionClosed) {
                    sessionClosed = true;
                    released++;
                }
            }
        };
    }

    Optional<Order> findById(String id) {
        return Optional.ofNullable(rows.get(id));
    }

    int openedCount() {
        return opened;
    }

    int releasedCount() {
        return released;
    }

    boolean isClosed() {
        return closed;
    }

    @Override
    public void close() {
        if (closed) {
            return;
        }
        if (opened != released) {
            throw new IllegalStateException(
                    "Outstanding sessions: " + (opened - released));
        }
        closed = true;
    }
}

final class RecordingPublisher implements ReceiptPublisher {
    private final List<Receipt> sent = new ArrayList<>();

    @Override
    public void publish(Receipt receipt) {
        sent.add(Objects.requireNonNull(receipt, "receipt"));
    }

    List<Receipt> sent() {
        return List.copyOf(sent);
    }
}

final class OrderService {
    private final OrderSessionFactory sessions;
    private final ReceiptPublisher publisher;
    private final Clock clock;

    OrderService(
            OrderSessionFactory sessions,
            ReceiptPublisher publisher,
            Clock clock) {
        this.sessions = Objects.requireNonNull(sessions, "sessions");
        this.publisher = Objects.requireNonNull(publisher, "publisher");
        this.clock = Objects.requireNonNull(clock, "clock");
    }

    Receipt accept(Order order, RequestContext request) {
        Objects.requireNonNull(order, "order");
        Objects.requireNonNull(request, "request");

        // Caller-owned session lives only within a single processing call.
        try (OrderSession session =
                     Objects.requireNonNull(sessions.open(), "session")) {
            session.insert(order);
        }

        // Request data is never stored in a service field.
        Receipt receipt = new Receipt(
                order.id(), request.requesterId(), Instant.now(clock));
        publisher.publish(receipt);
        return receipt;
    }
}

public class Main {
    public static void main(String[] args) {
        Clock fixed = Clock.fixed(
                Instant.parse("2026-06-01T00:00:00Z"), ZoneOffset.UTC);
        RecordingPublisher notices = new RecordingPublisher();

        // Composition root owns the pool, not OrderService.
        InMemorySessionPool pool = new InMemorySessionPool();
        try (pool) {
            OrderSessionFactory factory = pool::open;
            OrderService service =
                    new OrderService(factory, notices, fixed);

            Order first = new Order("O-1", 2);
            Receipt accepted = service.accept(
                    first, new RequestContext("alice"));
            check(accepted.equals(new Receipt(
                    "O-1", "alice", Instant.parse("2026-06-01T00:00:00Z"))),
                    "Wrong receipt");
            check(pool.findById("O-1").equals(Optional.of(first)),
                    "Order must be saved");
            check(pool.openedCount() == 1 && pool.releasedCount() == 1,
                    "Session must be closed once");

            // Never retain alice's context for the next request.
            OrderService otherService =
                    new OrderService(factory, notices, fixed);
            Receipt second = otherService.accept(
                    new Order("O-2", 1), new RequestContext("bob"));
            check(second.requesterId().equals("bob"),
                    "Each request must have its own identity");
            check(pool.openedCount() == 2 && pool.releasedCount() == 2,
                    "Each operation needs its own closed session");

            // Error path: insert fails yet session still closes.
            boolean duplicateRejected = false;
            try {
                service.accept(new Order("O-1", 3),
                        new RequestContext("carol"));
            } catch (IllegalArgumentException expected) {
                duplicateRejected = true;
            }
            check(duplicateRejected, "Duplicate must be rejected");
            check(pool.openedCount() == 3 && pool.releasedCount() == 3,
                    "Error path must close the session");
            check(notices.sent().size() == 2,
                    "Failed insert must not publish receipt");

            // Missing request data is rejected before opening a session.
            int before = pool.openedCount();
            boolean requestRejected = false;
            try {
                service.accept(new Order("O-3", 1), null);
            } catch (NullPointerException expected) {
                requestRejected = true;
            }
            check(requestRejected && pool.openedCount() == before,
                    "Invalid request must not open resources");

            // Root retains authority to close pool after consumers finish.
            check(!pool.isClosed(), "Pool must be open inside root scope");
        }
        check(pool.isClosed(), "Composition root must close pool");
        check(pool.openedCount() == pool.releasedCount(),
                "All sessions must be returned");

        System.out.println("PASS");
    }

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }
}
~~~

Compile and run with JDK 17 or later:

~~~bash
javac -encoding UTF-8 Main.java
java Main
~~~

Expected output:

~~~text
PASS
~~~

### Reviewing all four decisions in the example

**Contract.** `OrderService` accepts only `OrderSessionFactory`, `ReceiptPublisher`, and `Clock`. It neither knows `InMemorySessionPool` as the concrete implementation nor receives `ApplicationContext` to look up repositories itself. `RequestContext` is a **per-call parameter**, not a dependency sharing the service's lifetime.

**Composition root.** `Main` creates the pool, publisher, and clock; selects `pool::open` as the factory; and builds two services sharing that factory. `OrderService` neither creates the pool nor decides the storage type.

**Scope.** The pool is shared between two services. Each `accept` call opens **a separate session** and processes its own request context. Checking `openedCount() == releasedCount()` proves all sessions were returned in the demo.

**Ownership.** `try (pool)` expresses root ownership of the pool; `try (OrderSession session = ...)` expresses service ownership of each factory-issued session for the duration of the operation. On a duplicate order, the exception still triggers session `close()`.

### Model limitations and tradeoffs

- `InMemorySessionPool` is only a **fake** backed by a `HashMap` and counters; it is **not thread-safe**, not a real connection pool, and does not simulate transactions. Do not use this code directly in production.
- After `session.insert(order)` succeeds, `publisher.publish(receipt)` can still fail. The order is persisted while no receipt is published; DI and `try-with-resources` **do not create a transaction spanning two systems**. When reliability is needed, design transactions/outbox, retries, and idempotency per requirements.
- The session is closed **before** publishing. That is one lifecycle choice in this example, not a rule for all workflows: some use cases need a transaction spanning multiple steps and must design contracts accordingly.
- With real HTTP/JDBC, factories often issue wrappers/sessions whose `close()` returns them to a pool rather than destroying physical connections. The ownership contract still requires callers to finish cleanup on time.
- `Clock.fixed(...)` stabilizes tests; production usually uses a system clock supplied by the composition root.

## 8. Checkpoint before writing DI container configuration

A DI container can register objects across scopes, yet **you should not move to a container before you can describe these decisions in framework-independent terms**.

A short *decision record* template:

| Field | Example for OrderService |
| --- | --- |
| **Consumer** | `OrderService` |
| **Required contracts** | `OrderSessionFactory`, `ReceiptPublisher`, `Clock` |
| **Source of implementation choice** | Application composition root |
| **Consumer scope** | Shareable if stateless and dependencies fit |
| **Shared dependency scope** | Application-scoped pool |
| **Factory product scope** | One session per operation |
| **Per-request data** | `RequestContext` via method parameter |
| **Owner/cleanup** | Root closes pool; `accept` closes session |
| **Error path** | Failed insert does not publish; session still closes |
| **Remaining risks** | Publish failure after insert; concurrency unverified |
| **Required tests** | Behavior, duplicate/failure, scope identity, lifecycle, integration |

When moving to a real container, singleton/application scope can apply to the factory/pool if supported by the framework and implementation; the service can receive an appropriate scope; and sessions continue to be issued per operation or transaction. **Never inject a single caller-owned session as a singleton just because its factory is a singleton.**

To prevent silent config bugs, add a **wiring smoke test** that builds the application context, resolves key entry points, verifies required dependencies, and checks teardown callbacks. Unit tests for `OrderService` can remain plain Java using fakes without needing a container.

## 9. Priority-ordered review checklist

For pull requests introducing DI changes, review in this order:

### Tier 1 — Must be resolved before merging

- **[ ] No cross-request/user/tenant data leaks** caused by sharing the wrong instance.
- **[ ] No forgotten caller-owned resources or prematurely closed shared resources.**
- **[ ] No failure paths emitting false-success side effects** (e.g., save fails yet confirmation still sends).
- **[ ] No silent fallback from a required production dependency to a No-Op/in-memory adapter** on misconfiguration.
- **[ ] No short-lived dependencies retained by singletons beyond valid lifetimes.**
- **[ ] Concurrent operations on shared dependencies have clear thread-safety contracts.**

### Tier 2 — Must be proven before going to production

- **[ ] Constructors explicitly list required dependencies, without unbounded dependency bags.**
- **[ ] Composition root validates config before opening resources whenever possible.**
- **[ ] Factories/providers document fresh creation, caching, scope, and ownership contracts.**
- **[ ] Shutdown, partial init failures, timeouts, and async cleanup have defined paths.**
- **[ ] Unit tests protect behavior; wiring/integration tests protect real bindings and resources.**

### Tier 3 — Maintainability improvements

- **[ ] Every port has a clear business boundary, with no pointless abstractions.**
- **[ ] Constructors are not bloated from a class holding too many responsibilities.**
- **[ ] Annotations/proxies are not used where a simple decorator or plain Java suffices.**
- **[ ] Tradeoffs are documented so future maintainers understand scope and owner choices.**
- **[ ] An incremental refactoring plan exists if legacy code still creates dependencies inline.**

Tiering helps the team avoid bikeshedding over interface names before fixing genuine risks like **pool exhaustion** or **broken state scoping**.

## 10. Common scenarios and how to apply the checklist

### 10.1. A service has only one concrete collaborator

If `TaxCalculator` is pure math, stateless, needs no fake, and is unlikely to swap implementations soon, injecting the concrete class makes sense. Constructor injection still makes the dependency relationship explicit. There is no need to add an interface just to satisfy "DI."

**Revisit when:** tax rules vary by country/provider, failure simulation is needed, or implementations must swap by configuration.

### 10.2. Two services need the same in-memory state store

The composition root should create **one instance** and pass the exact same reference to both if sharing is intentional. Wiring tests should assert identity/state across services. Using the Singleton pattern is not required; scope is decided by the root/container.

**Risk:** if the store is mutable and serves multiple requests, ensure thread safety, isolation, and proper data bounds.

### 10.3. Injecting a JDBC Connection into a singleton service constructor

A transaction-stateful connection/session rarely fits application-wide sharing. Inject an appropriate **DataSource/pool or typed session factory**, then borrow/return connections per operation according to contract.

**Risk:** holding sessions too long, failing to return to pool, or closing the pool itself.

### 10.4. A library meant for reuse across multiple applications

Libraries should expose **explicit ports or configuration APIs**, rather than reading environment variables and picking backends for every caller. Applications choose adapters at their composition roots; libraries may build internal helpers.

**Risk:** a mutable global registry causes two differently configured apps or tests to interfere with each other.

### 10.5. A singleton service needs the current user's data

Never store the first request's `RequestContext` in a singleton constructor. Pass needed data as **method parameters** or use a typed scoped provider/proxy if supported by the framework.

**Risk:** captive dependencies, user mix-ups, and accessing closed resources.

### 10.6. Choosing between a decorator and a proxy

Explicit decorators are easy to see at the root and easy to test in plain Java. Framework proxies are helpful for framework-supported cross-cutting concerns, yet you must check **proxy call paths**, self-invocation, advice ordering, and scopes.

**Risk:** assuming an annotation applies while direct target calls or internal self-calls bypass advice.

## 11. Mistakes when using the checklist

**The checklist is not a formula for creating infinite abstractions.** Checking off "has interface" does not prove the contract is well designed. A bloated interface or typed dependency bag can still hide needs.

**Scope is not a game of minimizing instance counts.** Singletons reuse expensive resources, yet request state must never be shared just to save allocations.

**Lifecycle does not end at `close()`.** Objects with callbacks or async tasks can keep using resources after a method returns. Tie cleanup to **final usage completion**.

**Fake-only tests are insufficient.** Fakes may not mirror isolation, transactions, or network errors; real JDBC/HTTP requires contract and integration tests.

**Container configuration does not replace an intentional composition root.** A DI container receives the registrations supplied by the application root; it cannot guess the right scopes, business constraints, or ownership rules on its own.

**Never assume every resource referenced by a container is closed by the container.** Ownership depends on registration mechanics, instance handoff, and framework lifecycle contracts.

## 12. Practice exercises

**Exercise 1 — Fill in the four-axis matrix.** A `ReportService` needs a JDBC repository, a formatter, and a clock; each request has its own user. Choose contracts, composition site, scope for each dependency, and owner of the connection pool/session. Explain why a pure formatter might not need an interface.

**Exercise 2 — Spot the captive dependency.** A singleton `EmailService` accepts `RequestContext` in its constructor. Point out the risks, and redesign it so request data is not retained beyond its scope.

**Exercise 3 — Turning a factory into a shared session.** In `Main.java`, suppose the root opens a single `OrderSession` and injects it straight into `OrderService`. List the bugs that can occur when two requests run concurrently, when one operation closes the session, and when the root closes the pool.

**Exercise 4 — Ownership on failure.** A factory opens a connection and then initializes an encoder, yet the second step throws an exception. Who closes the connection that was never returned to the caller? Design cleanup so the original exception is preserved.

**Exercise 5 — Add a test.** Extend the example so `ReceiptPublisher` throws after a successful insert. Identify the resulting state and describe transaction/outbox options; do not assume DI provides rollback.

**Exercise 6 — Deciding whether to use a container.** A small CLI has 5 services, no request scope, and only one closable client. Compare benefits/costs of manual DI vs. a container. Propose criteria for migrating as the app grows.

**Exercise 7 — Write a decision record.** For a real use case in your project, document contracts, root implementations, scopes, owners, error paths, tests, and unresolved risks. Do not merely write "use singleton" without explaining why.

## 13. Self-check comprehension

**Question 1.** Why must a DI design consider both contract and scope? **Because** accepting a dependency of the right interface does not guarantee the instance is shared or isolated properly for business state.

**Question 2.** Does constructor injection require every dependency to be an interface? **No.** Concrete classes can also be injected; abstractions should be justified by responsibility, substitutability, or testing.

**Question 3.** A singleton-scoped factory returns a fresh session each time. Do those sessions automatically become singletons? **No.** The factory's scope and its issued products' scope are two distinct contracts.

**Question 4.** Should a shared service store `RequestContext` in a field? **Usually no** if the context belongs to each request; pass it via method parameters or an appropriately scoped provider.

**Question 5.** If the composition root creates a pool and a service borrows it, who closes the pool? **The composition root/lifecycle manager** per contract; the service must not close a shared resource after individual operations.

**Question 6.** What does `try-with-resources` handle, and what does it not handle? **It closes caller-owned resources** within a synchronous block scope, including exception paths; it does not solve cross-system transactions or the lifecycle of async work running after the block exits.

**Question 7.** Does a DI container eliminate choosing ownership? **No.** A container only manages lifecycles according to configured registrations and contracts; resources created outside its management still need explicit owners.

**Question 8.** Which tests verify identity and lifecycles of real bindings? **Wiring/integration tests** at the composition root/container; consumer unit tests protect behavior once appropriate dependencies are supplied.

## Takeaways

- **Choose contracts based on real consumer needs:** small ports at variation boundaries, concrete classes when sufficient, typed factories for per-task resources, avoiding dependency bags and domain service locators.
- **The composition root** selects and wires implementations, validates config, and decides which instances are shared; a DI container can automate this without replacing those decisions.
- **Scope** must align with state and thread safety: sharing a pool/factory is not the same as sharing a session; request data must not be captured by singletons.
- **Ownership** must be explicit across factories, consumers, and containers: who creates, who borrows, who receives handoff, and who closes on both success and failure.
- **A checklist is only valuable when backed by evidence:** unit tests for behavior, wiring tests for identity/scopes, integration tests for real resources, and brief decision records for key tradeoffs.
