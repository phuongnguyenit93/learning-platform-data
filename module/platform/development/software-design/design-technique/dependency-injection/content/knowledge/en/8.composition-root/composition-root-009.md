# Separating Object Creation from Starting Operations with Side Effects

When using **Dependency Injection (DI)**, we often say the composition root is where objects are created and wired into an **object graph**. Yet an application has another job: **starting active operations** such as opening HTTP ports, registering message consumers, launching scheduled jobs, reading from external systems, or sending notifications. If those actions happen directly inside constructors, a single `new` call can cause the system to begin working before the dependency graph is ready.

This lesson belongs to the **Composition Root** chapter of the **DEPENDENCY_INJECTION** module. We separate two moments: **creating/wiring objects** and **activating side effects**. The focus is on designing clear constructor injection, letting the composition root control startup and shutdown, managing scopes/lifecycles, and testing in **plain Java** before adopting a DI container.

## 1. Learning Outcomes

After this lesson, you will be able to:

- Distinguish **construction**, **composition**, and **activation/startup** in an application's lifecycle.
- Spot constructors, static initializers, or factories that silently open connections, register listeners, spawn threads, or trigger side effects.
- Design an object graph that can be assembled and checked before **registering event listeners** or activating external operations.
- Use a dedicated `start()` step alongside `close()/stop()` to control startup order and resource cleanup.
- Explain who is responsible when startup fails partway through, when readiness checks are needed, and when components have different long/short scopes.
- Write plain Java tests that clearly separate **merely creating objects** from **starting to produce side effects**.

## 2. Three Phases That Should Not Be Conflated

In a typical organization, an application can pass through these three phases:

| Phase | Question | Example | Completion signal |
| --- | --- | --- | --- |
| **Construction** — creating objects | What data and dependencies does an object need to be valid? | `new OrderService(repository, sender)` | A valid instance exists; the app is not necessarily active yet |
| **Composition** — wiring | Which instances connect to one another, and who shares/owns them? | Root creates repository, sender, service, listener, and connects them | Object graph has all required components |
| **Activation** — starting work | When does the system begin accepting work or causing external effects? | `listener.start()` registers handler, `server.start()` accepts requests | Activity has started per each component's contract |

**Construction** and **composition** often occur close together; both can happen inside the same `compose()` function. However, successfully creating an object **does not mean** it is ready to accept work. Conversely, an application might activate operations too early before all dependencies are wired or verified.

A helpful lifecycle mental model:

```mermaid
flowchart LR
    A["Read & validate config"]
    B["Construct objects"]
    C["Assemble graph"]
    D["Activate operations"]
    E["Ready for work"]
    F["Stop accepting work"]
    G["Close resources"]
    A --> B --> C --> D --> E --> F --> G
```

This is a **mental model**, not a rule that every app always has exactly seven steps. For example, a pure calculation program can assemble and invoke a use case directly without a `start/stop` lifecycle. An on-demand client might perform I/O on its first method call. Those differences should be **explicitly documented in the lifecycle contract**, rather than hidden inside constructors.

### 2.1. What Is a "Side Effect" in the Context of Startup?

Here, a side effect is behavior that alters observable state outside constructing the object's value/state. For example:

- Opening sockets, binding HTTP ports, connecting to databases, sending network requests.
- Registering listeners on an event bus, subscribing to topics, enabling consumers to read messages.
- Spawning threads, timers, scheduled jobs, or background processing loops.
- Writing files, modifying durable storage, sending emails/notifications, or emitting events.
- Writing to a shared registry, mutating global state, or opening closeable resources.

Not every side effect is bad. **Applications must perform side effects to be useful.** The design question is **when those side effects happen, whether they are controllable, and who is responsible for stopping/recovering them**.

Allocating memory, assigning `final` fields, and validating arguments inside a constructor are normal operations. Aiming for "lightweight constructors" cannot guarantee **every `new` call is completely free of side effects**: a third-party library constructor might open a connection itself. Therefore, understand the semantics of the factories/constructors you use and choose boundaries appropriately.

## 3. The Problem When Constructors Start Operations Themselves

Suppose an application receives orders from an event source. A listener class forwards events to `OrderService`:

```java
// Conceptual code illustrating an anti-pattern; OrderEventSource is a hypothetical API.
final class OrderEventListener {
    private final OrderEventSource source;

    OrderEventListener(OrderEventSource source, OrderService orders) {
        this.source = source;
        // Just constructing the object starts subscribing to events!
        source.subscribe(orders::process);
    }
}
```

This approach creates several problems:

1. **Accepting work before the graph is finished.** The event source might fire callbacks early while other components are not yet initialized or ready.
2. **Constructor can fail due to environment issues.** Network, authentication, or consumer-registration failures break object construction, making it hard for callers to separate configuration errors from activation errors.
3. **Tests struggle to separate phases.** Simply creating the listener in a unit test registers the handler and may receive unintended events.
4. **Unclear subscription ownership.** Without holding the subscription handle, who unsubscribes when stopping the application?
5. **Duplicate activation.** Instantiating the object again can spawn extra listeners, threads, or timers unexpectedly.

Another variation:

```java
// Illustrative code: pattern you should NOT adopt by default.
final class JobScheduler {
    JobScheduler() {
        new Thread(this::runForever).start();
    }

    private void runForever() {
        // Job processing loop (omitted).
    }
}
```

The constructor launches a standalone thread before the caller gets a chance to keep a handle, attach a shutdown policy, or confirm all dependencies are ready. This pattern also lacks a way to stop the thread. **Moving `start()` inside a constructor does not remove the problem**: side effects still happen during construction.

## 4. Principle: Constructors Set Up State, Lifecycle Activates Operations

A more controllable structure is:

```java
final class OrderEventListener implements AutoCloseable {
    private final OrderEventSource source;
    private final OrderService orders;
    private Subscription subscription;

    OrderEventListener(OrderEventSource source, OrderService orders) {
        this.source = java.util.Objects.requireNonNull(source);
        this.orders = java.util.Objects.requireNonNull(orders);
    }

    void start() {
        if (subscription != null) {
            throw new IllegalStateException("already started");
        }
        subscription = source.subscribe(orders::process);
    }

    @Override
    public void close() {
        if (subscription != null) {
            subscription.close();
            subscription = null;
        }
    }
}
```

This is **structural illustration code**; `OrderEventSource` and `Subscription` are defined in full in the runnable example in Section 5. Key differences:

- The constructor only accepts two required dependencies and stores valid state.
- `start()` marks an **explicit activation boundary**: only here is the callback registered.
- `close()` expresses the **deactivation boundary** and subscription ownership.
- The composition root can build the entire graph, verify configuration, and then choose when to invoke `start()`.

**Note on API design:** `start()` can be specified as call-once, idempotent on repeat calls, or restartable after stopping. There is no single default Java rule. This example chooses to **fail if `start()` is called twice while a subscription is active**; once `close()` succeeds, the state returns to unsubscribed. If stricter `NEW/RUNNING/STOPPED/FAILED` states are needed, design an explicit state machine and transition rules.

## 5. Plain Java Example: Wire First, Subscribe Later

The following example has an `OrderService` processing orders, an in-memory repository, and a sender recording receipt requests. `InMemoryOrderEventSource` simulates an in-process event bus so we can **observe exactly when the listener registers and unregisters**. Registering/unregistering updates the callback list and logs to console; the program **opens no network connections, runs no background threads, and sends no real emails**.

Save everything into **`Main.java`**:

```java
import java.util.ArrayList;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Objects;
import java.util.Set;
import java.util.function.Consumer;

public class Main {
    // Required contracts.
    interface OrderRepository {
        void save(String orderId);
        int count();
    }

    interface ReceiptSender {
        void requestReceipt(String orderId);
    }

    // Contract managing a single subscription, cancellable on close.
    interface Subscription extends AutoCloseable {
        @Override
        void close();
    }

    interface OrderEventSource {
        Subscription subscribe(Consumer<String> handler);
    }

    // Business logic: unaware of event bus or when registration happens.
    static final class OrderService {
        private final OrderRepository repository;
        private final ReceiptSender sender;

        OrderService(OrderRepository repository, ReceiptSender sender) {
            this.repository = Objects.requireNonNull(repository, "repository");
            this.sender = Objects.requireNonNull(sender, "sender");
        }

        void process(String orderId) {
            Objects.requireNonNull(orderId, "orderId");
            if (orderId.isBlank()) {
                throw new IllegalArgumentException("blank order id");
            }
            repository.save(orderId);
            sender.requestReceipt(orderId);
        }
    }

    // Demo adapter holding data in memory only.
    static final class InMemoryOrderRepository implements OrderRepository {
        private final Set<String> ids = new LinkedHashSet<>();

        @Override
        public void save(String orderId) {
            if (!ids.add(orderId)) {
                throw new IllegalArgumentException("duplicate order id");
            }
        }

        @Override
        public int count() {
            return ids.size();
        }
    }

    static final class RecordingReceiptSender implements ReceiptSender {
        final List<String> requests = new ArrayList<>();

        @Override
        public void requestReceipt(String orderId) {
            requests.add(orderId);
            System.out.println("Receipt requested for " + orderId);
        }
    }

    static final class InMemoryOrderEventSource implements OrderEventSource {
        private final List<Consumer<String>> handlers = new ArrayList<>();

        @Override
        public Subscription subscribe(Consumer<String> handler) {
            Objects.requireNonNull(handler, "handler");
            handlers.add(handler);
            System.out.println("Listener registered");

            return new Subscription() {
                private boolean closed;

                @Override
                public void close() {
                    if (!closed) {
                        closed = true;
                        handlers.remove(handler);
                        System.out.println("Listener unregistered");
                    }
                }
            };
        }

        void emit(String orderId) {
            // Copy so iteration is unaffected if callbacks mutate the list.
            for (Consumer<String> handler : List.copyOf(handlers)) {
                handler.accept(orderId);
            }
        }

        int subscriberCount() {
            return handlers.size();
        }
    }

    // Activation adapter: registers callback only when start() is called.
    static final class OrderEventListener implements AutoCloseable {
        private final OrderEventSource events;
        private final OrderService orders;
        private Subscription subscription;

        OrderEventListener(OrderEventSource events, OrderService orders) {
            this.events = Objects.requireNonNull(events, "events");
            this.orders = Objects.requireNonNull(orders, "orders");
        }

        void start() {
            if (subscription != null) {
                throw new IllegalStateException("listener already started");
            }
            subscription = events.subscribe(orders::process);
        }

        @Override
        public void close() {
            if (subscription != null) {
                subscription.close();
                subscription = null;
            }
        }
    }

    // Groups components whose lifecycle the root controls.
    static final class Application implements AutoCloseable {
        final InMemoryOrderEventSource events;
        final InMemoryOrderRepository repository;
        final RecordingReceiptSender receipts;
        private final OrderEventListener listener;

        Application(
                InMemoryOrderEventSource events,
                InMemoryOrderRepository repository,
                RecordingReceiptSender receipts,
                OrderEventListener listener) {
            this.events = Objects.requireNonNull(events);
            this.repository = Objects.requireNonNull(repository);
            this.receipts = Objects.requireNonNull(receipts);
            this.listener = Objects.requireNonNull(listener);
        }

        void start() {
            listener.start();
        }

        @Override
        public void close() {
            listener.close();
        }
    }

    // COMPOSITION ROOT: builds graph without registering listener yet.
    static Application compose() {
        InMemoryOrderRepository repository = new InMemoryOrderRepository();
        RecordingReceiptSender receipts = new RecordingReceiptSender();
        OrderService orders = new OrderService(repository, receipts);
        InMemoryOrderEventSource events = new InMemoryOrderEventSource();
        OrderEventListener listener = new OrderEventListener(events, orders);
        return new Application(events, repository, receipts, listener);
    }

    public static void main(String[] args) {
        Application app = compose();

        // Merely creating and wiring registers no callbacks yet.
        if (app.events.subscriberCount() != 0) {
            throw new AssertionError("composition activated the listener");
        }
        System.out.println("After compose: listeners=0");

        try (app) {
            app.start(); // Explicit activation boundary.
            if (app.events.subscriberCount() != 1) {
                throw new AssertionError("listener not registered");
            }
            System.out.println("After start: listeners=1");

            app.events.emit("O-001");
            if (app.repository.count() != 1
                    || !app.receipts.requests.equals(List.of("O-001"))) {
                throw new AssertionError("unexpected order processing");
            }
            System.out.println("After event: orders=1, receipts=1");
        } // Automatically invokes Application.close(), unregistering listener.

        if (app.events.subscriberCount() != 0) {
            throw new AssertionError("listener was not unregistered");
        }
        app.events.emit("O-002");
        if (app.repository.count() != 1) {
            throw new AssertionError("event processed after shutdown");
        }
        System.out.println("After close: listeners=0");
        System.out.println("Plain Java verification: PASS");
    }
}
```

Run with **JDK 11 or later**:

```bash
javac -encoding UTF-8 Main.java
java Main
```

Expected output:

```text
After compose: listeners=0
Listener registered
After start: listeners=1
Receipt requested for O-001
After event: orders=1, receipts=1
Listener unregistered
After close: listeners=0
Plain Java verification: PASS
```

### 5.1. Reading the Execution Sequence

1. `compose()` constructs the repository, sender, business service, event source, and listener; it **does not call `subscribe`**.
2. Before `start()`, `subscriberCount() == 0`; emitting a simulated event at this point does not process anything.
3. `app.start()` calls `listener.start()`, where the adapter registers the callback and receives a `Subscription` to manage.
4. `emit("O-001")` triggers the callback; `OrderService` executes business logic, saves the ID, and requests a receipt.
5. Exiting `try (app)`, `close()` unregisters the listener. The subsequent event `O-002` is not processed.

In this example, registration is an **observable in-memory side effect**, modeling actions like subscribing to a message broker or opening an endpoint. In real systems, adapters may receive events immediately upon registration, process concurrently, lose connections, or fail callbacks. `ArrayList` and `LinkedHashSet` here **do not support safe concurrent access**; do not copy this demo model into production without proper thread-safety rules.

### 5.2. Who Knows Whom?

```mermaid
flowchart TD
    Root["Composition root: compose()"]
    OrderService["OrderService — business logic"]
    Listener["OrderEventListener — lifecycle adapter"]
    Bus["InMemoryOrderEventSource"]
    Repo["InMemoryOrderRepository"]
    Sender["RecordingReceiptSender"]
    Root -->|"creates and wires"| OrderService
    Root -->|"creates"| Listener
    Root -->|"creates"| Bus
    Root -->|"creates"| Repo
    Root -->|"creates"| Sender
    Listener -->|"calls process when event arrives"| OrderService
    Listener -->|"start: subscribe"| Bus
    OrderService -->|"via OrderRepository"| Repo
    OrderService -->|"via ReceiptSender"| Sender
```

The diagram shows the **runtime** object graph; in source code, `OrderService` depends only on the `OrderRepository` and `ReceiptSender` contracts. `OrderEventListener` knows `OrderService` and the `OrderEventSource` contract, while the root knows concrete implementations to wire them. **Event registration** lives at the adapter's lifecycle boundary, never mixed into business service constructors.

## 6. Assigning Responsibilities by Boundary

| Component | Should know / do | Should not silently do |
| --- | --- | --- |
| **Business service** | Apply policies, work with dependencies via contracts | Read system config to pick adapters, start consumers/threads |
| **Constructor** | Validate required dependencies, assign fields, establish invariants | Open network ports, register listeners, emit unintended events |
| **Composition root** | Read config, choose adapters, build graph, define resource owners | Contain per-order business rules |
| **Lifecycle adapter** | `start`, `stop/close` activities it manages; report activation errors clearly | Activate itself during construction unless contract explicitly states so |
| **Application host** | Decide when work intake begins, readiness, shutdown | Assume "objects constructed" means all external systems are ready |

In a small app, the root and host may both live inside `main`. In a web app or worker, the host may be provided by a framework. **This is a logical separation of responsibilities**, not a rule forcing every table row to be a distinct class.

## 7. Startup Sequence and Serving Readiness

General sequence when an application must accept requests or events:

1. **Read and validate configuration before creating the graph**: require valid URLs, ports, credential references, and timeouts. Never log credentials.
2. **Build the object graph**: configure adapters, perform constructor injection, check for missing components or invalid dependencies.
3. **Initialize managed resources**: open required connections, check mandatory application prerequisites, arrange rollback mechanisms.
4. **Activate work-intake sources in a controlled way**: register message consumers, open request ports, or start schedulers once required dependencies are ready.
5. **Mark readiness** according to criteria for handling real work, then maintain runtime health checks.
6. **On shutdown**, stop accepting new work, finish/cancel in-flight work per policy, then release resources and close the graph.

Depending on the system, steps 3 and 4 may swap order or happen partially. For instance, an HTTP server might need to **bind a port early** yet withhold traffic until readiness is met; a message consumer might need to connect before it can pause/resume. What to uphold is **never putting the system into a work-accepting state while essential dependencies are unready**, or having an explicit reject/wait mechanism during that window.

### 7.1. "Created," "Started," and "Ready" Are Three Different States

- **Created**: instance exists, constructor-level required configuration is valid.
- **Started**: activation call has executed per the component's contract. Remote dependencies are not guaranteed healthy yet.
- **Ready**: application meets self-defined criteria for accepting real work; may include checking critical backends, warmup, or essential connections.

For example, `server.start()` may bind a port successfully while the database is unreachable. You cannot infer **ready** solely from started status. Conversely, an offline batch app may not need a public readiness endpoint.

### 7.2. Lazy Initialization Does Not Eliminate Side Effects

Not every connection must open at startup. An adapter might **connect on the first request**. In that case, the side effect is deferred from construction/start to a business or adapter call, yet you still must determine:

- Who is responsible for opening and closing the connection?
- How are initialization failures reported to callers?
- Do concurrent first calls create duplicate connections?
- Does health/readiness treat an unopened connection as ready?

Use lazy initialization only when it fits desired latency, availability, and error policies.

## 8. Partial Startup Failure: Who Cleans Up?

When a system has multiple components to start, failures often happen **after several components have already activated**. For example:

```text
1. Repository client initializes successfully
2. Message consumer begins subscribing
3. HTTP server port binding fails
4. Application fails to reach ready state
```

Merely throwing an exception at step 3 without cancelling the subscription and closing the client leaves part of the application accepting work or holding resources. The root/host must define **cleanup responsibility**.

| Case | Action to account for |
| --- | --- |
| Missing dependency during graph wiring | Stop before activation; report diagnosable configuration error |
| One component fails completely during start | Release already-created resources and previously started components |
| Component starts partially then throws | Component itself must roll back or return handles early enough for root cleanup |
| One component is already receiving work when another fails | Stop accepting new work, apply strategy for in-flight work |
| Closing a component fails | Continue attempting to close remaining resources; aggregate/log close errors per policy |
| Startup timeout | Cancel/abort hanging operations if APIs support it; avoid orphaned live resources |

**Useful rule:** the party that **creates or activates** a resource must know how to release it or explicitly transfer ownership to another component. Usually, stop components in **reverse order** of activation; exact order depends on actual usage relationships.

### 8.1. `try-with-resources` Helps Close the Graph Within Clear Scope

The main example uses:

```java
Application app = compose();
try (app) {
    app.start();
    // Run application until intended work completes.
}
```

With `Application implements AutoCloseable`, Java calls `close()` when exiting the block even if an exception occurs inside. This centralizes ownership at the lifecycle coordinator.

In long-running programs like web servers, the host must **keep the execution block alive** until a stop signal arrives, coordinating with shutdown hooks or framework lifecycle mechanisms. The main example is a console program processing one event and closing immediately so learners can clearly observe both phases.

**Limitation:** `try-with-resources` calls `close()` only on the managed object; it does not automatically know about every listener, thread, and client deep inside the graph. `Application.close()` or the lifecycle manager must implement that cleanup properly. If a component can partially start and fail before handing back a `Subscription`/resource handle, that component itself must track partial startup state for cleanup.

### 8.2. Avoid Duplicate Starts and Inconsistent Shutdowns

Lifecycle contracts should define:

- Calling `start()` a second time while running: ignore or throw?
- After `close()`, can `start()` be called again?
- Is calling `close()` twice safe?
- If `start()` throws mid-way, which state does the object enter?
- Can callbacks still be executing when `close()` returns?

The Java example chose for a second `start()` while subscribed to throw `IllegalStateException`; `close()` is a no-op if not started and is designed to be safe to call repeatedly. It did not need a `FAILED` state because it manages only one simulated in-memory subscription, though that is something to add when working with real servers or brokers.

## 9. Testing Construction and Activation Separately

One advantage of separating phases is more precise testing. For the Section 5 example:

| What to prove | Action | Observation |
| --- | --- | --- |
| Graph wiring does not self-activate | `Application app = compose()` | `subscriberCount() == 0` |
| Only start registers | `app.start()` | `subscriberCount() == 1` |
| Business logic runs on event | `app.events.emit("O-001")` | Repository and recording sender hold data |
| Stop unregisters listener | `app.close()` | `subscriberCount() == 0` |
| Events ignored after stop | `emit("O-002")` | Processed order count unchanged |

In unit tests for `OrderService`, there is no need to construct `OrderEventListener` or call `app.start()` at all:

```java
// Uses nested classes from Main in Section 5.
Main.InMemoryOrderRepository repo = new Main.InMemoryOrderRepository();
Main.RecordingReceiptSender sender = new Main.RecordingReceiptSender();
Main.OrderService orders = new Main.OrderService(repo, sender);

orders.process("T-001");

if (repo.count() != 1
        || !sender.requests.equals(java.util.List.of("T-001"))) {
    throw new AssertionError("incorrect business behavior");
}
```

This test intentionally verifies only **business logic using dependencies**, not real broker registration. Adapters need separate tests covering subscribe/unsubscribe, network failures, concurrent callbacks, retries, and connection recovery. For production apps, include integration tests proving bootstrap selects the right adapters and real startup/shutdown works.

## 10. When May Constructors Create Resources?

The principle "avoid side effects in constructors" is a **design guideline**, not an absolute ban. Some libraries specify that constructors/factories **open files, sockets, or connections** to construct a valid object. For instance, `new FileInputStream(path)` opens a file; when used, that call must sit at a **controllable resource-ownership boundary**, and the caller must close the stream.

When integrating third-party libraries, check:

1. Does the constructor/factory perform I/O or spawn threads?
2. Does the object start **accepting work** immediately upon creation?
3. Are there separate `start`, `connect`, `listen`, or `subscribe` APIs?
4. Does the returned resource expose `close`, `shutdown`, `unsubscribe`, or another release mechanism?
5. If construction or start fails, how are partially allocated resources reclaimed?

If a library forces resource allocation inside a constructor, the composition root can still **own that operation directly**, ensure cleanup on error, and enable traffic intake only once all readiness conditions are satisfied. In some cases, wrap the library in an adapter with an explicit lifecycle so business code stays decoupled from initialization details.

## 11. Moving to a DI Container

A DI container can automate construction/composition, implementation selection, and scope management, yet that **does not automatically separate side effects from bean/component creation time**. A constructor, factory method, post-initialization callback, or lifecycle hook can still open connections, register consumers, or spawn threads.

When learning a framework, determine specifically:

- Does the container instantiate objects **eagerly** or **lazily**, and can instantiation occur before the application is ready?
- Are there separate hooks for **start/stop**, or only a "constructed" hook? Does that hook run before or after all essential dependencies and config are ready?
- Who manages shutdown and resource closing order? Are timeouts, graceful shutdown, and cancellation of in-flight work supported?
- Can a long-lived component hold a reference to a shorter-scoped dependency?
- How does accepting incoming traffic relate to the **readiness** of essential adapters?

Some frameworks offer post-construct callbacks or component lifecycles. Yet **"successfully injected" does not mean "should start accepting work immediately."** Activation boundaries must align with the framework's actual startup capabilities and ordering.

## 12. Common Mistakes

| Sign | Risk | How to handle |
| --- | --- | --- |
| Constructor calls `listen()`, `subscribe()`, or `new Thread(...).start()` | Object starts operating before graph is ready | Move activation into a controlled lifecycle step |
| Factory meant only to "create" sends business emails or audit logs | Initialization triggers unpredictable effects | Separate adapter creation from intentional use-case invocation |
| `@Inject` is present so bean is assumed "ready" | Dependencies assigned, yet connections or environment may be unready | Define separate readiness criteria |
| Startup fails yet earlier listeners stay active | Resource leaks, processing work while app is failing | Track handles and clean up on failure |
| Calling `start()` twice spawns two consumers | Duplicate event processing and hard shutdown | Define lifecycle states, block or handle repeat calls |
| `close()` closes one client while forgetting listeners/timers | Leaked callbacks/threads/resources | Audit ownership and shutdown order |
| Enabling traffic before essential repository is ready | Initial request failures, inconsistent operation | Add gating/readiness and clear retry/rejection policies |
| Using global container lookup inside callbacks | Hidden dependencies, hard-to-control tests and lifecycles | Use constructor injection, supply dependencies during graph assembly |
| Root contains pricing or per-order email logic | Business responsibilities misplaced into bootstrap | Root wires services; services execute rules when invoked |

## 13. Practical Process When Adding a Component with Side Effects

1. **Identify the real activation event.** Does the component merely need to exist, need a connection, or start accepting work? State the intended timing clearly.
2. **Write the constructor with required dependencies.** Check `null` and invariants verifiable from available data; avoid unnecessary I/O.
3. **Design a lifecycle API if needed.** Choose `start/stop/close`, describe states, idempotency/repeatability, and error reporting.
4. **Build the graph at the composition root.** Centralize implementation choice, configuration, sharing, and resource ownership.
5. **Start in dependency order.** Ensure essential services are ready before activating work-intake sources.
6. **Keep cleanup handles.** Store subscriptions, servers, or closeables at the responsible component/root; prepare for partial startup failures.
7. **Write tests for both boundaries.** Construction does not self-subscribe/start; activation produces expected effects; shutdown revokes effects.
8. **Evaluate operational conditions.** Add readiness, timeouts, retries, idempotency, in-flight callback handling, and graceful shutdown when business requirements demand them.

If an application is just a short computation function, many steps above are unnecessary. Conversely, for continuous servers, consumers, or schedulers, separating construction from activation makes **diagnosing startup errors and controlling resources** clear.

## 14. Self-Check

**Scenario A.** `NotificationConsumer` calls `broker.subscribe(...)` in its constructor. When an integration test creates an instance just to check configuration, the consumer starts reading real messages. Which boundary should change?

**Hint:** The constructor should only accept clients/contracts and store valid config. Subscription moves to `start()` or host lifecycle. The root calls `start` after the graph is complete and plans how to cancel the subscription.

**Scenario B.** The root creates `OrderService`, `OrderEventListener`, and `HttpServer` successfully, then calls `listener.start()` followed by `server.start()`. The server fails to bind its port; the listener keeps receiving orders. Who is responsible?

**Hint:** The host/root coordinating startup must clean up already-activated components when a later step fails. The listener must provide a reliable `close` mechanism; a port-binding failure must never leave a graph unintentionally accepting work.

**Scenario C.** A bean has `@Component` and receives all dependencies; the container constructs the bean successfully. Can we conclude the service is ready to handle requests?

**Hint:** Not yet. We only know the bean was constructed/injected per config. Readiness also depends on whether essential operations have started properly and required resources are fit to serve.

**Scenario D.** An adapter uses `new FileInputStream(path)` inside a factory; the stream is closed via `try-with-resources`. Is this an absolute violation of "side-effect-free construction"?

**Hint:** Not an absolute violation. Opening a file is a side effect inherent to creating that resource. What matters is that it happens at an intentional boundary with clear ownership and cleanup, without forcing business services to decide when to open resources.

**Scenario E.** After creating a listener, a test asserts `subscriberCount() == 0` without ever calling `start()`. What does this test prove and what does it not prove?

**Hint:** It proves construction/composition does not self-register in the adapter under test. It does not prove `start` registers properly, callbacks process properly, `close` unregisters cleanly, or real network adapters work.

## 15. Key Takeaways

- **Object creation** builds valid instances; **composition** connects dependencies; **activation** begins accepting work or causing external effects.
- **Constructor injection** surfaces required dependencies, yet does not guarantee constructors avoid I/O. You must intentionally design lifecycle boundaries.
- **The composition root** is the right place to build the graph and coordinate when each component starts/stops; business rules remain in business services.
- **Started does not guarantee ready.** Especially for servers/consumers, readiness criteria and partial-startup failure handling must be specified separately.
- **Any resource created or activated must have a clear owner and release path.** Shutdown and partial-startup failure are part of the design, not minor details.
- **Plain Java is enough to learn this boundary.** A DI container can automate wiring and lifecycles, yet cannot choose the right operational policies for you.

Whenever you add a component to the composition root, ask yourself: **"Am I only creating and wiring objects, or have I started an operation with side effects? If the next step fails, who stops it?"** Clearly separating those two concerns makes systems easier to test, safer to start, and intentional in lifecycle management.
