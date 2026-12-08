# Testing a Small Graph Without Starting a Framework

When learning **Dependency Injection (DI)**, we often see an example of one service receiving a repository via its constructor. But how do we know **an entire group of objects** is wired correctly? Do we have to run a web application, boot Spring, or connect to a database just to verify it? For a small graph, the answer is **no**: we can build the graph in plain Java, replace boundary dependencies with test objects, and run quick checks through `main()`.

This lesson belongs to the **Manual DI** chapter of the **DEPENDENCY_INJECTION** module. The goal is to practice constructor injection and a **composition root**, understand the role of **Inversion of Control (IoC)**, verify object wiring, and observe scope/lifecycle decisions before considering a DI container. The examples use Java 11 or later and require no testing libraries.

## 1. What does “testing a graph” actually test?

A **dependency graph** consists of objects as nodes and the relationships where one object needs another as edges. Consider an order-creation feature:

```mermaid
flowchart TD
    Root["Composition root"] --> Service["OrderService"]
    Root --> Pricing["StandardPriceRule"]
    Root --> Store["InMemoryOrderStore"]
    Root --> Sender["ConsoleReceiptSender"]
    Root --> Clock["Clock"]
    Service -->|"PriceRule"| Pricing
    Service -->|"OrderStore"| Store
    Service -->|"ReceiptSender"| Sender
    Service -->|"Clock"| Clock
```

`OrderService` needs four direct collaborators: a pricing rule, an order store, a receipt sender, and a time source. It does not need to know whether callers use memory, a database, or a notification API. The **composition root** is where real objects are created and wired together.

There are different testing questions to distinguish clearly:

| Check | Question to answer | How to observe |
| --- | --- | --- |
| **Valid initialization** | Are all required dependencies supplied? | Instantiate the service; constructor rejects `null` |
| **Correct collaborator wiring** | Does the service use the exact store, sender, and clock we wired? | Place an order and inspect fake/in-memory adapters and fixed clock |
| **Business interaction** | Save order before notifying? Stop on save failure? | Test double records calls or deliberately throws errors |
| **Scope and sharing** | Do two graphs accidentally share state? | Build two graphs, compare instances and data |
| **Real integration** | Do DB, HTTP, config, and permissions actually work? | Separate integration tests against real resources or staging environments |

The first three categories and most scope checks can be run **without starting a framework**. They do not replace integration tests, because a fake does not prove a DB connection or real message delivery succeeds.

## 2. Picking the scope of a small graph

We use a simple flow: `OrderService.place(orderId, unitPriceCents, quantity)` calculates the total, grabs the timestamp, saves the order, and requests sending a receipt. To avoid floating-point drift in a monetary example, amounts are represented in **minor units (`cents`)** using `int` within the exercise's scope; real financial systems also require currency specification, rounding, and numeric limits.

The service's contracts consist of:

```java
interface PriceRule {
    int totalCents(int unitPriceCents, int quantity);
}

interface OrderStore {
    void save(Order order);
}

interface ReceiptSender {
    void send(Order order);
}
```

`Order` is an application data type. `Clock` is a built-in abstraction in `java.time`. The three illustrative interfaces simply express capabilities the service uses. They expose no SQL, email libraries, or HTTP protocols.

These relationships show the meaning of IoC: **the service describes what it needs**, while **the wiring point decides what to create and which instances to use**. DI is the act of supplying instances via constructors; no container is needed to do that.

## 3. Building the graph in plain Java

Create `SmallGraphApp.java` with the complete contents:

```java
import java.time.Clock;
import java.time.Instant;
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;

public final class SmallGraphApp {
    private SmallGraphApp() {}

    public interface PriceRule {
        int totalCents(int unitPriceCents, int quantity);
    }

    public interface OrderStore {
        void save(Order order);
    }

    public interface ReceiptSender {
        void send(Order order);
    }

    public static final class Order {
        private final String id;
        private final int totalCents;
        private final Instant createdAt;

        public Order(String id, int totalCents, Instant createdAt) {
            this.id = Objects.requireNonNull(id, "id");
            this.totalCents = totalCents;
            this.createdAt = Objects.requireNonNull(createdAt, "createdAt");
        }

        public String id() { return id; }
        public int totalCents() { return totalCents; }
        public Instant createdAt() { return createdAt; }
    }

    public static final class OrderService {
        private final PriceRule priceRule;
        private final OrderStore store;
        private final ReceiptSender sender;
        private final Clock clock;

        public OrderService(
                PriceRule priceRule, OrderStore store,
                ReceiptSender sender, Clock clock) {
            this.priceRule = Objects.requireNonNull(priceRule, "priceRule");
            this.store = Objects.requireNonNull(store, "store");
            this.sender = Objects.requireNonNull(sender, "sender");
            this.clock = Objects.requireNonNull(clock, "clock");
        }

        public Order place(String orderId, int unitPriceCents, int quantity) {
            if (orderId == null || orderId.trim().isEmpty()) {
                throw new IllegalArgumentException("orderId must not be blank");
            }
            if (unitPriceCents <= 0 || quantity <= 0) {
                throw new IllegalArgumentException("price and quantity must be positive");
            }

            int total = priceRule.totalCents(unitPriceCents, quantity);
            Order order = new Order(orderId, total, clock.instant());
            store.save(order);
            sender.send(order);
            return order;
        }
    }

    public static final class StandardPriceRule implements PriceRule {
        @Override
        public int totalCents(int unitPriceCents, int quantity) {
            return Math.multiplyExact(unitPriceCents, quantity);
        }
    }

    public static final class InMemoryOrderStore implements OrderStore {
        private final Map<String, Order> data = new HashMap<>();

        @Override
        public void save(Order order) {
            data.put(order.id(), order);
        }

        public Order find(String orderId) {
            return data.get(orderId);
        }
    }

    public static final class ConsoleReceiptSender implements ReceiptSender {
        @Override
        public void send(Order order) {
            System.out.println("Receipt requested for " + order.id());
        }
    }

    // A small application graph exposing two access points for verification.
    public static final class DemoGraph {
        public final OrderService service;
        public final InMemoryOrderStore store;

        private DemoGraph(OrderService service, InMemoryOrderStore store) {
            this.service = service;
            this.store = store;
        }
    }

    // Centralized wiring; allows passing test sender/clock when needed.
    public static DemoGraph composeGraph(ReceiptSender sender, Clock clock) {
        Objects.requireNonNull(sender, "sender");
        Objects.requireNonNull(clock, "clock");

        PriceRule priceRule = new StandardPriceRule();
        InMemoryOrderStore store = new InMemoryOrderStore();
        OrderService service = new OrderService(priceRule, store, sender, clock);
        return new DemoGraph(service, store);
    }

    public static void main(String[] args) {
        // Composition root chooses adapters for the demo run.
        DemoGraph graph = composeGraph(
            new ConsoleReceiptSender(), Clock.systemUTC());
        Order created = graph.service.place("OD-001", 1500, 2);
        System.out.println("Saved amount (cents): "
            + graph.store.find(created.id()).totalCents());
    }
}
```

Compile and run in the directory containing the file:

```bash
javac SmallGraphApp.java
java SmallGraphApp
```

Sample output:

```text
Receipt requested for OD-001
Saved amount (cents): 3000
```

In `main()`, we create `ConsoleReceiptSender` and `Clock.systemUTC()`; `composeGraph(...)` creates the price rule, store, and service. This is **manual wiring at one central point**. `OrderService` does not call `new InMemoryOrderStore()` or `new ConsoleReceiptSender()` inside business logic.

`DemoGraph` exposes `service` and `store` so the practice lesson can inspect results easily. In real applications, you do not have to expose the entire graph: the composition root can return only the entry-point object or wire it into the application runtime layer.

**Note:** this is a simulation. `InMemoryOrderStore` loses data on program exit, `HashMap` is not safe for concurrent writes from multiple threads, and `ConsoleReceiptSender` only prints a message. `Math.multiplyExact` intentionally throws `ArithmeticException` if integer multiplication overflows.

## 4. Testing the graph through behavior, without reflection

To catch a miswired edge, test authors sometimes try reading private fields via reflection and comparing instances. That makes tests fragile against internal structure. For a small graph, **observing behavior at the boundaries** is usually clearer: saving the order into the supplied store, sending via the supplied sender, and recording the timestamp from the supplied clock.

Create a second file `SmallGraphCheck.java` in the same directory as `SmallGraphApp.java`:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;

public final class SmallGraphCheck {
    private static final Instant FIXED_TIME =
        Instant.parse("2026-01-10T10:15:30Z");

    private static Clock fixedClock() {
        return Clock.fixed(FIXED_TIME, ZoneOffset.UTC);
    }

    public static void main(String[] args) {
        testGraphWiring();
        testCallOrder();
        testMissingDependency();
        testInvalidInputDoesNotCallAdapters();
        testSaveFailureStopsNotification();
        testSeparateGraphScopes();
        System.out.println("PASS: 6 checks for the small dependency graph");
    }

    private static void testGraphWiring() {
        List<String> sentIds = new ArrayList<>();
        SmallGraphApp.ReceiptSender sender =
            order -> sentIds.add(order.id());

        SmallGraphApp.DemoGraph graph =
            SmallGraphApp.composeGraph(sender, fixedClock());
        SmallGraphApp.Order order = graph.service.place("OD-101", 1200, 3);

        check(graph.store.find("OD-101") == order,
              "Service must use the store created for this graph");
        check(order.totalCents() == 3600, "Wrong amount");
        check(FIXED_TIME.equals(order.createdAt()), "Wrong clock");
        check(sentIds.equals(Arrays.asList("OD-101")), "Wrong sender");
    }

    private static void testCallOrder() {
        List<String> events = new ArrayList<>();
        SmallGraphApp.OrderStore store = order -> events.add("save");
        SmallGraphApp.ReceiptSender sender = order -> events.add("send");

        SmallGraphApp.OrderService service = new SmallGraphApp.OrderService(
            new SmallGraphApp.StandardPriceRule(), store, sender, fixedClock());
        service.place("OD-102", 900, 1);

        check(events.equals(Arrays.asList("save", "send")),
              "Expected save before send");
    }

    private static void testMissingDependency() {
        boolean rejected = false;
        try {
            new SmallGraphApp.OrderService(
                new SmallGraphApp.StandardPriceRule(),
                null, order -> {}, fixedClock());
        } catch (NullPointerException expected) {
            rejected = "store".equals(expected.getMessage());
        }
        check(rejected, "Constructor must reject missing store immediately");
    }

    private static void testInvalidInputDoesNotCallAdapters() {
        AtomicInteger calls = new AtomicInteger();
        SmallGraphApp.OrderStore store = order -> calls.incrementAndGet();
        SmallGraphApp.ReceiptSender sender = order -> calls.incrementAndGet();
        SmallGraphApp.OrderService service = new SmallGraphApp.OrderService(
            new SmallGraphApp.StandardPriceRule(), store, sender, fixedClock());

        boolean rejected = false;
        try {
            service.place("OD-103", 100, 0);
        } catch (IllegalArgumentException expected) {
            rejected = true;
        }
        check(rejected && calls.get() == 0,
              "Invalid request must not touch store or sender");
    }

    private static void testSaveFailureStopsNotification() {
        AtomicInteger sends = new AtomicInteger();
        SmallGraphApp.OrderStore failingStore = order -> {
            throw new IllegalStateException("Storage unavailable");
        };
        SmallGraphApp.ReceiptSender sender = order -> sends.incrementAndGet();
        SmallGraphApp.OrderService service = new SmallGraphApp.OrderService(
            new SmallGraphApp.StandardPriceRule(),
            failingStore, sender, fixedClock());

        boolean failed = false;
        try {
            service.place("OD-104", 200, 2);
        } catch (IllegalStateException expected) {
            failed = true;
        }
        check(failed && sends.get() == 0,
              "Notification must not be attempted after save failure");
    }

    private static void testSeparateGraphScopes() {
        SmallGraphApp.ReceiptSender silentSender = order -> {};
        SmallGraphApp.DemoGraph first =
            SmallGraphApp.composeGraph(silentSender, fixedClock());
        SmallGraphApp.DemoGraph second =
            SmallGraphApp.composeGraph(silentSender, fixedClock());

        check(first.service != second.service, "Services must differ");
        check(first.store != second.store, "Stores must differ");
        first.service.place("OD-105", 100, 1);
        check(first.store.find("OD-105") != null, "First graph lost order");
        check(second.store.find("OD-105") == null,
              "Second graph unexpectedly shares the first store");
    }

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }
}
```

Run both files:

```bash
javac SmallGraphApp.java SmallGraphCheck.java
java SmallGraphCheck
```

If all checks pass, the program prints:

```text
PASS: 6 checks for the small dependency graph
```

The `check(...)` helper throws `AssertionError` when a condition is false, so checks still take effect without enabling the `-ea` flag. If any of the six cases fails, the program stops with details about the violated condition. The tests need no database, HTTP server, annotations, or Spring context.

### 4.1. What does each check detect?

| Check | Wiring/behavior verified | Scope limitation of conclusion |
| --- | --- | --- |
| `testGraphWiring` | `service → store`, `service → sender`, `service → clock`, and pricing rule | Does not confirm real DB adapter is properly configured |
| `testCallOrder` | Calls `save` before `send` | Does not confirm reliable notification delivery |
| `testMissingDependency` | Constructor rejects missing store right at assembly | Does not catch misconfiguration inside adapters |
| `testInvalidInputDoesNotCallAdapters` | Invalid inputs cause no side effects | Only checks the selected invalid-input case |
| `testSaveFailureStopsNotification` | Save error propagates and sending is skipped | Does not check failures occurring after a successful save |
| `testSeparateGraphScopes` | Two `compose` calls create two independent stores/services | Does not guarantee thread safety when a single graph is shared |

In `testGraphWiring`, we create a sender that records order IDs and use `Clock.fixed(...)` to deterministically control the outcome. After calling `service.place(...)`, observations on the store, sender, and `Order` prove the service used the expected test instances. This verifies **the assembled dependency paths** through a concrete execution flow.

In `testCallOrder` and `testSaveFailureStopsNotification`, we create **test doubles** directly using lambdas. They implement just one interface method without standing up real adapters. Thanks to constructor injection, a test can replace one edge in the graph without modifying `OrderService`.

## 5. Testing deeply enough without turning every test into a full-system test

When testing manual DI, distinguish **consumer unit tests** from **composition root smoke tests**:

- **Consumer unit tests:** directly instantiate `OrderService` with test doubles to verify processing rules. `testCallOrder` and `testSaveFailureStopsNotification` belong here.
- **Graph smoke tests:** run the actual `composeGraph(...)` assembly function, then observe a representative outcome through the wired collaborators. `testGraphWiring` and `testSeparateGraphScopes` belong here.
- **Integration tests:** use real adapters against test resources to verify connections, queries, protocols, transactions, and configuration. This lesson does not run those yet.

Merely calling `new OrderService(...)` without error is **not enough** to prove correct wiring. For example, the composition root might create `storeA` for inspection while passing `storeB` to the service; both are non-null, and the application still boots. Behavior checks such as `graph.store.find("OD-101") == order` catch instance mismatches within the tested flow.

Conversely, there is no need to test every `new` call with reflection or write tests that merely duplicate initialization expressions. Pick error-prone connections, branches, and lifecycle decisions that have practical impact.

## 6. Common wiring mistakes and how to catch them

### 6.1. Missing required dependency

```java
new SmallGraphApp.OrderService(priceRule, null, sender, clock);
```

The constructor uses `Objects.requireNonNull`, so the error surfaces **right at object creation**, naming the `store` dependency. A service can also be initialized with invalid non-null inputs, so beyond null checks you must verify the configuration adapters actually use.

### 6.2. Accidentally creating two instances of a stateful component

```java
SmallGraphApp.InMemoryOrderStore observed =
    new SmallGraphApp.InMemoryOrderStore();
SmallGraphApp.InMemoryOrderStore injected =
    new SmallGraphApp.InMemoryOrderStore();

SmallGraphApp.OrderService service = new SmallGraphApp.OrderService(
    priceRule, injected, sender, clock);
```

`observed.find(id)` still returns `null` after `service.place(...)` because data was written to `injected`. `testGraphWiring` catches this class of bug whenever the observation handle uses a different instance from the service. Not every object must be shared: a stateless pricing rule can be created separately without harm; the store in the example holds state that must be tracked.

### 6.3. Hiding dependency creation inside the service

```java
final class BadOrderService {
    private final SmallGraphApp.OrderStore store =
        new SmallGraphApp.InMemoryOrderStore();
}
```

Here, the store cannot be chosen from the composition root, making it hard for unit tests to swap only the storage branch. This case reinforces why constructor injection is used: dependency creation belongs at the wiring point, while the service only uses the contract it receives.

### 6.4. Constructor dependency cycle

An `A → B → A` graph where both `A` and `B` require the other's instance right in their constructors cannot be wired with a normal sequence of `new` calls without breaking initialization contracts. Trying to pass `null`, creating half-initialized objects, or adding a service locator as a workaround usually hides a design with tangled responsibilities.

See whether responsibilities can be split, one direction of interaction turned into events, or an independent contract extracted for a shared role. A DI container does not automatically turn a flawed dependency cycle into a clean design either.

### 6.5. Constructors or factories causing premature side effects

A plain Java graph initializes quickly when constructors only accept and validate dependencies. If an adapter **opens network connections, spawns threads, or writes files immediately on construction**, smoke tests can trigger side effects even before calling business methods. Separate configuration from opening resources, or supply replacement test adapters at an appropriate boundary. Never assume `new` is always cheap or harmless for every adapter.

## 7. Scope and lifecycle in a manual graph

In the example, each call to `composeGraph(...)` creates a fresh `InMemoryOrderStore`, `StandardPriceRule`, and `OrderService`. `ReceiptSender` and `Clock` are passed in from outside and thus **can** be reused across graphs at the caller's discretion. `testSeparateGraphScopes` verifies this for the store and service.

| Component | Lifecycle in the example | What to watch when scaling |
| --- | --- | --- |
| `OrderService` | One instance per compose call | If shared across threads, collaborators must also be thread-safe |
| `InMemoryOrderStore` | One separate store per graph | `HashMap` is not thread-safe; unsuitable for durable persistence |
| `StandardPriceRule` | One instance per graph | Stateless; safe to share as long as the design stays immutable |
| `ReceiptSender` | Supplied by caller | Real adapters may need connection/client/pool management |
| `Clock` | Supplied by caller | `Clock.fixed` in tests; `Clock.systemUTC` in demo |

**Constructor injection does not automatically manage scope.** It only makes clear which instance is provided. The composition root must decide whether to create fresh, share, create per request/job, or close resources at the end of their lifecycle.

If a real adapter manages resources, closing rules can be placed at the wiring point. An illustrative example with a resource implementing `AutoCloseable`:

```java
// resource is created at the composition root, e.g., an adapter with close().
try (SomeCloseableResource resource = createResource()) {
    // Create components using resource and run work here.
}
// close() is invoked when exiting the try block.
```

`SomeCloseableResource` and `createResource()` are hypothetical names to illustrate the principle, **not part of the runnable code in section 3**. Actual implementation depends on the library, resource sharing capability, and application lifecycle. Long-lived server applications typically have an explicit shutdown phase rather than closing connections after every business call.

## 8. Workflow for testing a small graph before adding a DI container

1. **Sketch the key edges.** Starting from the service/entry point, list required constructors and branches involving external resources.
2. **Centralize `new` calls.** Place instantiation inside `main()`, bootstrap, or a small, clearly named composition root function.
3. **Fail fast on errors.** Constructors validate required collaborators; adapter config is validated at appropriate boundaries.
4. **Use safe adapters for smoke tests.** Replace network/DB with memory or fakes; pass `Clock.fixed` when time affects results.
5. **Run a representative behavior flow.** Check storage destination, delivery destination, timestamps, call order, and error handling.
6. **Verify sharing and lifecycle.** Construct two graphs or two scopes to catch unintended shared state; check which resources need closing.
7. **Keep integration tests separate.** Once the plain-Java graph is solid, test real adapters against a suitable environment. Containers only automate wiring; behavioral checks remain valuable.

For small programs, the steps above can live in a test file using `main()` and `AssertionError`. Moving to JUnit lets those same checks become standalone test methods. Moving to Spring or a DI container preserves the interfaces, constructors, and most unit tests; the main change lies in how the composition root declares and instantiates objects.

### Practice exercise

Suppose you add `InventoryGateway` to `OrderService` to check stock levels before saving. Try making three deliberate changes:

1. Define the minimal capability `boolean hasStock(String productId, int quantity)` and pass it into the constructor; update `composeGraph(...)` to supply an in-memory adapter.
2. Write a check verifying that when `hasStock(...)` returns `false`, the program does not call `OrderStore.save(...)` or `ReceiptSender.send(...)`.
3. Create two graphs with two different stock datasets and verify order outcomes do not leak state between graphs.

Then ask yourself: is each test you just wrote checking **business rules**, **wiring**, or **scope**? If the goal is testing a real database, which environment and test level must change?

**Key takeaway:** for small dependency graphs, **plain Java checks are enough to catch many critical wiring bugs**: missing collaborators, wrong instances, call order, error boundaries, and unintended state sharing. Manual DI clearly shows how constructor injection, the composition root, and IoC work together before a DI container automates creating and managing objects.
