# Do Not Pass the Container or Assembly Point Down to Business Classes

## Learning Objectives

After this lesson, you will be able to:

- Explain why the **composition root** is where dependencies are chosen, created, and wired, while business classes focus on **using** the dependencies provided to them.
- Recognize passing `Container`, `ServiceProvider`, `ApplicationContext`, `DependencyRegistry`, or an all-purpose `Bootstrap` object into a service as a sign of **Service Locator** and hidden dependencies.
- Rewrite a service from self-lookup dependency resolution to **constructor injection** through narrow interfaces in plain Java.
- Distinguish a **purpose-built factory** from a general-purpose container; know when a factory is needed to create per-operation dependencies.
- Identify **scope and lifecycle** management boundaries, and test services using fake objects before scaling up to a DI container.

This lesson is part of the **Composition Root** chapter in the **Dependency Injection (DI)** and **Inversion of Control (IoC)** module. We focus on an architectural rule that applies even when a program uses only `new` in plain Java: **the assembly point knows how to create objects; business classes know only the contracts of the objects they use**.

## 1. What Is the Composition Root Responsible For?

The **composition root** is the place near the startup point of an application or execution flow where code decides which implementations to use, creates instances, and connects them into a complete **object graph**. In a small command-line application, this place is usually `main`. In web apps, workers, or scheduled programs, wiring code can reside in startup configuration and adapters at the system boundary.

The composition root typically does the following:

1. Reads the configuration needed to pick implementations for the runtime environment.
2. Creates lower-level dependencies: clients, repositories, gateways, loggers, factories.
3. Passes them into consumers via constructors or appropriate injection mechanisms.
4. Starts the application's entry point while defining which party is responsible for closing resources it owns.

For example, when processing an order, `OrderService` needs an inventory check port, a payment port, and a confirmation sending port. It does not need to know whether the payment port was constructed with sandbox or production credentials, or whether inventory is stored in memory or a database.

```mermaid
flowchart TB
    subgraph CR["Startup boundary / composition root"]
        M["Main / Bootstrap"]
        I["InMemoryInventory"]
        P["DemoPaymentGateway"]
        R["ConsoleReceiptSender"]
    end
    subgraph CORE["Business code"]
        O["OrderService"]
        IP["InventoryPort"]
        PP["PaymentPort"]
        RP["ReceiptPort"]
    end
    M -->|"creates"| I
    M -->|"creates"| P
    M -->|"creates"| R
    M -->|"injects via constructor"| O
    O -->|"uses"| IP
    O -->|"uses"| PP
    O -->|"uses"| RP
    I -.->|"implements"| IP
    P -.->|"implements"| PP
    R -.->|"implements"| RP
```

In the diagram, **uses** arrows go from the consumer to dependency contracts. **Creates** arrows originate only from `Main`, and dashed arrows represent an implementation fulfilling an interface. `OrderService` **does not hold** a reference to `Main`.

**IoC** appears here because `OrderService` no longer decides how to create and choose its collaborators. **DI** is the technique of passing the created collaborators into the service. The two concepts are related but not synonymous; using DI does not require a framework.

## 2. Common Mistake: Passing the Entire Container Down to Consumers

Suppose the program has a general-purpose object allowing lookup of any service:

```java
interface Container {
    <T> T resolve(Class<T> type);
}
```

A questionable design is having `OrderService` itself accept the container and look up what it needs:

```java
// Anti-pattern: abbreviated example using OrderRequest and
// InventoryPort, PaymentPort, ReceiptPort defined in the next section.
final class LocatorOrderService {
    private final Container container;

    LocatorOrderService(Container container) {
        this.container = container;
    }

    String place(OrderRequest order) {
        InventoryPort inventory = container.resolve(InventoryPort.class);
        PaymentPort payment = container.resolve(PaymentPort.class);
        ReceiptPort receipt = container.resolve(ReceiptPort.class);

        if (!inventory.reserve(order.sku, order.quantity)) {
            throw new IllegalStateException("Insufficient stock");
        }
        String transactionId = payment.charge(order.orderId, order.totalVnd);
        receipt.send(order.recipient, order.orderId, transactionId);
        return transactionId;
    }
}
```

This snippet appears to use constructor injection because `Container` is passed into the constructor. Yet **that is merely injecting a service locator**: the real business dependencies (`InventoryPort`, `PaymentPort`, `ReceiptPort`) are still looked up from inside the consumer.

### Why Does This Design Cause Problems?

| Issue | What happens with `LocatorOrderService` |
| --- | --- |
| **Hidden dependencies** | The constructor lists only `Container`; readers must open the method body to learn the service needs three business ports. |
| **Late failures** | A missing `PaymentPort` registration may only surface when `place(...)` runs, rather than when constructing the service. |
| **Hard to test in isolation** | Testing `place` requires building a fake container or registering types into a registry, even though the test only needs three fake objects. |
| **Coupling to assembly infrastructure** | The service knows the `resolve` API, scoping, and container lookup rules; hard to reuse outside that environment. |
| **Opaque scoping decisions** | Each `resolve(...)` call might return a new or existing instance based on hidden configuration; consumers can easily hold short-lived objects by mistake. |
| **Hard-to-check contracts** | The constructor signature fails to state required collaborators and does not force callers to provide them. |

Renaming `Container` to `AppContext`, `ServiceProvider`, `Application`, `Bootstrap`, or `Dependencies` **does not solve the problem** if its API still allows consumers to arbitrarily look up any service. A static singleton like `GlobalServices.get(PaymentPort.class)` exhibits the same hidden-dependency issue, even without a constructor parameter.

**What must be avoided is placing general-purpose lookup behavior inside business code.** Using a container *inside the composition root* to build and connect objects is fine; problems arise when the consumer itself knows and interacts with it.

## 3. Redesign: Constructor Explicitly Lists All Required Dependencies

Instead of `OrderService(Container container)`, let the constructor declare the **business capabilities** it needs:

```java
OrderService(InventoryPort inventory, PaymentPort payment, ReceiptPort receipt)
```

That way, anyone creating the service immediately sees what must be supplied, while concrete implementations are selected at the composition root.

### Complete Plain Java Example

Save all of the following into **`Main.java`** (JDK 8 or later):

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;

// Three contracts needed by business logic; no container APIs.
interface InventoryPort {
    boolean reserve(String sku, int quantity);
}

interface PaymentPort {
    String charge(String orderId, long totalVnd);
}

interface ReceiptPort {
    void send(String recipient, String orderId, String transactionId);
}

// Data for exactly one order placement operation.
final class OrderRequest {
    final String orderId;
    final String sku;
    final int quantity;
    final long totalVnd;
    final String recipient;

    OrderRequest(String orderId, String sku, int quantity,
                 long totalVnd, String recipient) {
        this.orderId = Objects.requireNonNull(orderId, "orderId");
        this.sku = Objects.requireNonNull(sku, "sku");
        this.recipient = Objects.requireNonNull(recipient, "recipient");
        if (quantity <= 0 || totalVnd <= 0) {
            throw new IllegalArgumentException("Quantity and total must be positive");
        }
        this.quantity = quantity;
        this.totalVnd = totalVnd;
    }
}

// Consumer: only knows how to use the three injected ports.
final class OrderService {
    private final InventoryPort inventory;
    private final PaymentPort payment;
    private final ReceiptPort receipt;

    OrderService(InventoryPort inventory, PaymentPort payment,
                 ReceiptPort receipt) {
        this.inventory = Objects.requireNonNull(inventory, "inventory");
        this.payment = Objects.requireNonNull(payment, "payment");
        this.receipt = Objects.requireNonNull(receipt, "receipt");
    }

    String place(OrderRequest order) {
        Objects.requireNonNull(order, "order");
        if (!inventory.reserve(order.sku, order.quantity)) {
            throw new IllegalStateException("Insufficient stock");
        }

        String transactionId = payment.charge(order.orderId, order.totalVnd);
        receipt.send(order.recipient, order.orderId, transactionId);
        return transactionId;
    }
}

// Simulated inventory implementation, no database used.
final class InMemoryInventory implements InventoryPort {
    private final Map<String, Integer> remaining;

    InMemoryInventory(Map<String, Integer> initialStock) {
        this.remaining = new HashMap<>(
                Objects.requireNonNull(initialStock, "initialStock"));
    }

    @Override
    public synchronized boolean reserve(String sku, int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
        int available = remaining.getOrDefault(sku, 0);
        if (available < quantity) {
            return false;
        }
        remaining.put(sku, available - quantity);
        return true;
    }
}

// Simulated implementation, does not charge real money.
final class DemoPaymentGateway implements PaymentPort {
    @Override
    public String charge(String orderId, long totalVnd) {
        System.out.println("[DEMO] Charged " + totalVnd + " VND");
        return "TX-" + orderId;
    }
}

// Simulated implementation, prints notification to console only.
final class ConsoleReceiptSender implements ReceiptPort {
    @Override
    public void send(String recipient, String orderId, String transactionId) {
        System.out.println("[DEMO] Confirmed " + orderId
                + " for " + recipient + " with code " + transactionId);
    }
}

// Composition root: creates implementations, wires, then invokes business logic.
public class Main {
    public static void main(String[] args) {
        Map<String, Integer> initialStock = new HashMap<>();
        initialStock.put("BOOK-1", 5);

        InventoryPort inventory = new InMemoryInventory(initialStock);
        PaymentPort payment = new DemoPaymentGateway();
        ReceiptPort receipt = new ConsoleReceiptSender();

        OrderService service = new OrderService(inventory, payment, receipt);
        OrderRequest order = new OrderRequest(
                "DH-01", "BOOK-1", 2, 150_000L, "customer@example.com");

        String transactionId = service.place(order);
        System.out.println("Order placed successfully: " + transactionId);
    }
}
```

Run:

```bash
javac -encoding UTF-8 Main.java
java Main
```

Expected output:

```text
[DEMO] Charged 150000 VND
[DEMO] Confirmed DH-01 for customer@example.com with code TX-DH-01
Order placed successfully: TX-DH-01
```

The example intentionally omits compensation if payment or confirmation fails; the program only illustrates **dependency boundaries and creation locations**. In real business logic, transactions, idempotency, and recovery must be designed explicitly rather than assuming three operations always complete together.

### Who Creates, Who Uses?

| Object | Where created in example | Where used via contract |
| --- | --- | --- |
| `InMemoryInventory` | `Main` | `OrderService` calls `InventoryPort.reserve(...)` |
| `DemoPaymentGateway` | `Main` | `OrderService` calls `PaymentPort.charge(...)` |
| `ConsoleReceiptSender` | `Main` | `OrderService` calls `ReceiptPort.send(...)` |
| `OrderService` | `Main` | `Main` calls `service.place(...)` |
| `OrderRequest` | `Main` for this order | `OrderService` receives data when `place(...)` is called |

`OrderService` receives only **three required dependencies** in its constructor. `OrderRequest` is **per-call data**, not an assembled and shared service object. `Objects.requireNonNull(...)` in the constructor detects missing references immediately upon creating the service; correctness of implementations still requires separate testing.

## 4. Trying Implementation Replacement Without a Container

The strength of the structure above is that `OrderService` can be tested with three simple fake objects. There is no need to boot a framework or set up a registry for unrelated classes.

Create **`OrderServiceCheck.java`** alongside `Main.java`:

```java
public class OrderServiceCheck {
    static final class FakeInventory implements InventoryPort {
        boolean available = true;
        int calls;

        @Override
        public boolean reserve(String sku, int quantity) {
            calls++;
            return available;
        }
    }

    static final class FakePayment implements PaymentPort {
        int calls;
        long lastAmount;

        @Override
        public String charge(String orderId, long totalVnd) {
            calls++;
            lastAmount = totalVnd;
            return "TEST-TX";
        }
    }

    static final class FakeReceipt implements ReceiptPort {
        int calls;
        String lastTransactionId;

        @Override
        public void send(String recipient, String orderId, String transactionId) {
            calls++;
            lastTransactionId = transactionId;
        }
    }

    public static void main(String[] args) {
        FakeInventory inventory = new FakeInventory();
        FakePayment payment = new FakePayment();
        FakeReceipt receipt = new FakeReceipt();
        OrderService service = new OrderService(inventory, payment, receipt);

        OrderRequest order = new OrderRequest(
                "DH-TEST", "BOOK-1", 1, 99_000L, "test@example.com");
        String tx = service.place(order);

        if (!"TEST-TX".equals(tx) || inventory.calls != 1
                || payment.calls != 1 || payment.lastAmount != 99_000L
                || receipt.calls != 1
                || !"TEST-TX".equals(receipt.lastTransactionId)) {
            throw new AssertionError("Service did not use dependencies properly");
        }

        // When inventory rejects, neither payment nor receipt may be called.
        inventory.available = false;
        try {
            service.place(order);
            throw new AssertionError("Must reject when out of stock");
        } catch (IllegalStateException expected) {
            // Expected test branch.
        }

        if (inventory.calls != 2 || payment.calls != 1 || receipt.calls != 1) {
            throw new AssertionError("Called downstream dependencies after out-of-stock");
        }
        System.out.println("PASS: OrderService uses injected contracts properly");
    }
}
```

Run:

```bash
javac -encoding UTF-8 Main.java OrderServiceCheck.java
java OrderServiceCheck
```

These checks swap **implementations at the creation site** while leaving `OrderService` untouched. This is a concrete example of DI: the consumer is not responsible for resolving configuration and instantiating dependencies.

## 5. When Do You Need to Create New Dependencies While Business Logic Runs?

A reason often given for passing a container down to a service is: "I have to `resolve()` a new object for every execution; constructor injection cannot do that." In truth, we need to distinguish **a stable dependency for creating resources** from **short-lived resources created per operation**.

For instance, exporting a report requires a file-writing session that must be closed afterward. You can define a **narrow factory**:

```java
interface ReportSession extends AutoCloseable {
    void writeLine(String line);

    @Override
    void close();
}

interface ReportSessionFactory {
    ReportSession open(String reportId);
}

final class ReportService {
    private final ReportSessionFactory factory;

    ReportService(ReportSessionFactory factory) {
        this.factory = java.util.Objects.requireNonNull(factory, "factory");
    }

    void export(String reportId, String content) {
        try (ReportSession session = factory.open(reportId)) {
            session.writeLine(content);
        }
    }
}
```

Here, `ReportService` does not ask a container "give me an arbitrary object of type X." It is injected with **a meaningful business capability**: `ReportSessionFactory.open(reportId)`. The factory may choose different ways to open resources, yet the contract clearly states **what it returns**, **within what scope it is used**, and **who must close it**.

### How Does a Narrow Factory Differ from a Service Locator?

| Purpose-built factory | Locator or general container |
| --- | --- |
| `ReportSession open(String reportId)` | `<T> T resolve(Class<T> type)` |
| Returns a specifically described resource/behavior | Can fetch any service in the application |
| Consumer constructor explicitly declares `ReportSessionFactory` | Constructor only exposes `Container` even when consumer needs many services |
| Has a concrete contract for `open`, `close`, errors, and lifecycle | Instantiation/scoping behavior typically depends on an externally configured registry |
| Easily faked with a small implementation in tests | Usually requires simulating part of a service registration/resolution system |

**Having `Factory` in the name does not automatically make it good.** Creating `UniversalFactory.create(Class<T> type)` so every service can access any dependency merely renames the service locator. A good factory has a single clear purpose, a clear return type, and a clear lifecycle contract.

When a container enters a large project, an **infrastructure adapter** may use the container or scoping mechanism internally to implement `ReportSessionFactory`. That dependency stays **behind the narrow interface** and does not leak into business code. The adapter should be tested separately to ensure it creates proper scopes and closes resources cleanly.

## 6. Scope and Lifecycle: What Does This Boundary Protect?

In the order example, `OrderService` can be reused across many orders if the injected implementations permit it. However, **constructor injection does not automatically create singletons**: if `Main` calls `new OrderService(...)` twice, those are two separate instances. If the same `InventoryPort` is passed to both, both services hold references to the same inventory instance.

With containers, common scopes include singleton, scoped/request, and transient/prototype, though exact names and rules vary by framework. The design rules to preserve are:

- **Shared, long-lived dependencies:** typically created at startup or corresponding scope; mutable state and thread safety must be examined.
- **Per-request data:** usually passed via method parameters or dedicated DTOs; do not stuff `currentUser` or `requestId` into fields of a shared service.
- **Short-lived resource objects:** require a per-operation creation mechanism and an explicit ownership/closing contract.
- **Consumer outliving a dependency:** must not retain references to expired-scope objects; consider a factory or adjusting lifecycle boundaries.

Sequence diagram for the factory case:

```mermaid
sequenceDiagram
    participant B as Bootstrap
    participant S as ReportService
    participant F as ReportSessionFactory
    participant R as ReportSession
    B->>S: new ReportService(factory)
    Note over S,F: Factory is held as a stable dependency
    B->>S: export(report-01, content)
    S->>F: open(report-01)
    F-->>S: session #1
    S->>R: writeLine(content)
    S->>R: close() session #1
    B->>S: export(report-02, content)
    S->>F: open(report-02)
    F-->>S: session #2
    S->>R: writeLine(content)
    S->>R: close() session #2
```

The diagram shows **one stable factory** and **two short-lived sessions**. That the factory actually returns distinct instances must be part of its contract; it cannot be assumed solely from the name `open` or the use of an interface.

If the composition root creates a shared `ExecutorService`, database pool, or client, it must also specify who closes them on shutdown. A consumer **must not close a shared resource just because it holds a reference to it**; ownership must be explicit. Conversely, when a factory returns a session whose ownership is handed to the consumer as in the example, `try-with-resources` is a clean way to express when it closes.

## 7. Can the Composition Root Use a Container?

**Yes.** The rule in this lesson does not ban DI containers; it restricts where business code sees the container. Both wiring styles below share the same goal:

```java
// Plain Java: Main directly calls new and connects dependencies.
OrderService service = new OrderService(inventory, payment, receipt);
```

```java
// Bootstrap pseudocode when using a DI container later:
// container.register(InventoryPort.class, ...);
// container.register(PaymentPort.class, ...);
// container.register(ReceiptPort.class, ...);
// OrderService service = container.resolve(OrderService.class);
// service.place(order);
```

The second block is **pseudocode**, because each DI container has its own registration and resolution APIs. What stays unchanged is that **`OrderService`'s constructor still accepts three business ports**. When using a container, calling `resolve(OrderService.class)` happens at the **startup boundary**, not inside `OrderService.place(...)`.

In applications with multiple entry points, there may be startup configurations for web requests, background jobs, CLI, and tests; there does not have to be strictly one `Main.java` file for everything. Each assembly point builds the graph appropriate for its execution flow. Controllers, listeners, scheduled jobs, and boundary adapters can receive framework-created dependencies and invoke **pre-injected services**. Business-rule logic remains unaware of the container.

### Are There Valid Exceptions?

Occasionally infrastructure must use the container to open a **new scope** for a request or job, or a framework adapter needs to resolve services for dispatching. That work belongs at the **infrastructure/integration boundary**, not as an excuse for `OrderService` to hold a `ServiceProvider` and call `resolve(...)` inside business branches. If business logic genuinely needs to pick a tool at runtime, consider a strategy interface, a narrow factory, or an implementation mapping inside a dedicated adapter.

Conversely, you do not need interfaces for **every** class just to avoid `new`: a simple entity or value object created inside a business method is not the same issue as instantiating repositories, payment clients, or transaction/session managers. The boundary to manage is **collaborators providing behavior and resources with meaningful lifecycles**.

## 8. Refactoring Steps for a Class Currently Depending on a Container

Suppose you encounter a constructor `CheckoutService(Container container)`. You can improve it with these steps:

1. **Find all lookup calls:** list `container.resolve(...)`, `serviceProvider.getService(...)`, static registries, and equivalent calls in the class.
2. **Identify real needs:** for each lookup result, note which behaviors are used (`reserve`, `charge`, `send`...), whether it is required, and its intended scope.
3. **Move stable dependencies to the constructor:** declare narrow interfaces and hold them in `private final` fields where appropriate; fail fast if required dependencies are missing.
4. **Handle short-lived dependencies:** if each run needs a fresh object, inject a factory with a specific API; clarify `open/close` contracts and lifecycle ownership.
5. **Relocate implementation choice:** move instantiation and wiring statements to the composition root or infrastructure adapters. Remove lookup logic and container fields from the business class.
6. **Test in plain Java:** construct the service directly with fakes, verify happy paths, error paths, and absence of unintended side effects.
7. **Review scopes:** check which objects are shared, whether short-lived dependencies are trapped in long-lived services, and who closes resources.

### Warning Signs to Pause and Review Design

| Sign | Question to ask |
| --- | --- |
| Constructor only takes `ApplicationContext context` | Which real business dependencies are being hidden? |
| Business method calls `resolve(...)` multiple times | Why aren't collaborators supplied from outside? |
| Service opens a container scope on every execution | Could a factory or boundary adapter manage scoping instead? |
| Have to boot the whole container just to test one `if` | Can the consumer be constructed directly with fakes via its constructor? |
| Class needs too many constructor parameters | Is it taking on too many responsibilities? Avoid wrapping them in a container or an unbounded `Dependencies` bag just to hide the count. |
| Request-scoped dependency held inside a singleton | Is a scope being stretched improperly, mixing data or using expired objects? |

## 9. Self-Check Exercise

Given the following class:

```java
class ShippingService {
    private final Container container;

    ShippingService(Container container) {
        this.container = container;
    }

    void ship(String orderId) {
        LabelPrinter printer = container.resolve(LabelPrinter.class);
        TrackingGateway tracking = container.resolve(TrackingGateway.class);
        printer.print(orderId);
        tracking.register(orderId);
    }
}
```

Assume `LabelPrinter` and `TrackingGateway` are existing interfaces. Answer:

1. What are the two real business dependencies? Why is `Container` not an adequate description of `ShippingService`'s contract?
2. If both implementations are stable across the service's lifetime, what should the new constructor look like?
3. If `LabelPrinter` must open a separate connection session for every print job while `TrackingGateway` can be shared, how should the design change?
4. To test the `ship(...)` branch without calling a real printer device, is it necessary to start the container?

**Suggested answers:**

1. The two collaborators are `LabelPrinter` and `TrackingGateway`. `Container` only exposes an object-lookup mechanism and fails to express the two capabilities the service needs.
2. You can use `ShippingService(LabelPrinter printer, TrackingGateway tracking)` and create them in the composition root.
3. You can inject a `LabelPrintSessionFactory` to acquire and close a session per call, while `TrackingGateway` is injected directly. The factory contract must specify who closes the session; do not bring the container back into the service.
4. No. Simply fake the needed interfaces, construct `ShippingService` directly, and check call counts and received data.

## 10. Takeaways When Moving to a DI Container

A DI container automates **registering, creating, wiring, and managing scopes** for objects. Yet a container does not replace the programmer's design responsibilities: consumers must still declare dependencies explicitly, contracts must remain narrow, and sharing or closing resources must follow consistent rules.

Whenever you look at any business class, ask yourself: **"Can I construct this class in a test simply by passing meaningful business fakes, without knowing which framework boots the application?"** If yes, the boundary between **creation/assembly** and **usage** has likely been preserved properly. That is the foundation for applying DI and IoC sustainably as the system grows.
