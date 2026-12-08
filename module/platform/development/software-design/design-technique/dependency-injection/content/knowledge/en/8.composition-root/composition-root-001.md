# Composition Root and Its Place in Application Architecture

## 1. What Is a Composition Root?

A **Composition Root** is the place where an application **creates, configures, and wires objects together** into a complete object graph before handing control over to the main execution flow.

In **Dependency Injection (DI)**, business classes receive their collaborators (dependencies) from the outside, typically through constructors. The Composition Root is the side that **provides** those dependencies: it decides which implementation to use, in what order to instantiate them, which objects are shared, and which resources must be closed. Moving these decisions outside business classes is a concrete application of **Inversion of Control (IoC)**.

For example, `OrderService` needs `OrderRepository` to save orders and `ReceiptSender` to send confirmations. The business class only needs to use those two contracts; the Composition Root can choose in-memory storage in a demo program, a database and an email service in a real environment, or fakes in tests.

```text
                  COMPOSITION ROOT
                 (startup boundary)
                         |
           create, choose, connect, manage
                         |
             +-----------+-------------+
             |                         |
             v                         v
       Repository adapter        Sender adapter
             |                         |
             | implements              | implements
             v                         v
       OrderRepository           ReceiptSender
             ^                         ^
             | uses                    | uses
             +-----------+-------------+
                         |
                    OrderService
                         ^
                         | uses
                  Entry point / UI
```

**Do not think of the Composition Root as a "god class" containing all application logic.** It is a responsibility boundary: keeping assembly decisions close to startup, while business behavior stays in dedicated components.

After this lesson, you will be able to:

- Identify where the Composition Root belongs in CLI, web, batch job, and test applications.
- Separate **using dependencies** from **creating and wiring dependencies** using plain Java.
- Inspect source-code dependency direction so business logic stays unaware of databases, frameworks, or DI containers.
- Manage implementation selection, scope, and resource lifecycle at the assembly boundary.
- Recognize common mistakes such as scattered dependency creation, Service Locator, and incorrect scoping.

## 2. Where Does the Composition Root Sit in Architecture?

The assembly point typically lives **near the entry point** of the process, where the application has sufficient configuration information and authority to create infrastructure adapters. The exact location depends on the application type.

| Application type | Common Composition Root location | Responsibilities |
| --- | --- | --- |
| Java CLI program | `main(...)` or a bootstrap function called by `main` | Read configuration, create adapters, create services, run the command, and close resources. |
| Web application | Application startup bootstrap, application configuration, or DI container configuration area | Create shared components, register controllers/handlers, configure dependencies and request scopes. |
| Background worker / batch job | Worker/job startup entry point | Create clients, repositories, and processors; manage resources and per-job lifecycles. |
| Desktop application | UI startup point or bootstrap component | Assemble services and adapters before registering event handlers; create UI components with appropriate lifecycles. |
| Tests | Setup/test fixture or right at the start of each test | Build a small graph, pass fakes/stubs, configure tests independently of real environments. |

A process typically has **one primary assembly boundary at startup**, though not every `new` call has to live in a single method or a single file. The Composition Root can delegate to factories or configuration functions with clear responsibilities. With multiple executables (an API server, CLI, and separately running worker), each executable may need its own Composition Root.

### 2.1. Position in a Layered Architecture

Consider an application architecture with three groups of components:

- **Business/application layer**: `OrderService`, order-processing rules, and the contracts it needs.
- **Adapters/infrastructure**: implementations calling a database, HTTP, email, message broker, or storing in memory.
- **Bootstrap/Composition Root**: chooses implementations and wires them to serve the entry point.

```text
                          AT STARTUP
                   Composition Root / Bootstrap
                      |             |
                      v             v
                Web/CLI adapter   Infrastructure adapters
                      |             |
                      v             | implements
                  OrderService      |
                      |             |
                      v             v
                  OrderRepository, ReceiptSender
                    (application contracts)
```

At **runtime**, calls may flow from the controller to the service and then to the database adapter. However, **source-code dependencies (compile-time dependencies)** can point from the service toward infrastructure-independent interfaces, while adapters implement those interfaces. The Composition Root knows both sides in order to connect them.

This supports the **Dependency Inversion Principle (DIP)**: business code does not need to import concrete classes like `JdbcOrderRepository` or `SmtpReceiptSender`. The Composition Root is allowed to know concrete implementations; that is its exact responsibility.

### 2.2. Do Not Treat Every `new` Call as a Composition Root

Learners sometimes mistakenly assume that calling `new` anywhere creates a Composition Root. In reality, creating `new Order(...)` or `new ArrayList<>()` inside business logic is usually just creating **value objects or internal data**. The Composition Root primarily handles **replaceable collaborators**, objects requiring configuration, infrastructure dependencies, and resources with explicit lifecycles.

If controllers, services, and repositories all create their own HTTP clients, loggers, and database adapters, the application has many **scattered dependency decision points**; those points should not be treated as peer Composition Roots.

## 3. Practical Example: A Composition Root in Plain Java

Let us build a small order confirmation application:

1. `ConsoleOrderController` receives the request.
2. `OrderService` confirms the order and coordinates two dependencies.
3. `OrderRepository` saves the order.
4. `ReceiptSender` sends the confirmation notice.
5. `App.main` creates and wires the entire object graph.

### 3.1. Specify Contracts, Separate from Infrastructure Details

Save all of the following code into `App.java`:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

// Data object: can be created directly inside business logic.
final class Order {
    final String id;
    final long amountVnd;

    Order(String id, long amountVnd) {
        this.id = id;
        this.amountVnd = amountVnd;
    }
}

// Contracts sitting at the application boundary.
interface OrderRepository {
    void save(Order order);
}

interface ReceiptSender {
    void sendConfirmation(Order order);
}

// Orchestration logic is unaware of concrete repository/sender.
final class OrderService {
    private final OrderRepository repository;
    private final ReceiptSender sender;

    OrderService(OrderRepository repository, ReceiptSender sender) {
        this.repository = Objects.requireNonNull(repository, "repository");
        this.sender = Objects.requireNonNull(sender, "sender");
    }

    void confirm(String orderId, long amountVnd) {
        if (orderId == null || orderId.trim().isEmpty()) {
            throw new IllegalArgumentException("Invalid order ID");
        }
        if (amountVnd <= 0) {
            throw new IllegalArgumentException("Amount must be positive");
        }

        Order order = new Order(orderId, amountVnd);
        repository.save(order);
        sender.sendConfirmation(order);
    }
}

// Demo adapter: stores only in memory, not a real database.
final class InMemoryOrderRepository implements OrderRepository {
    private final List<Order> savedOrders = new ArrayList<>();

    @Override
    public void save(Order order) {
        savedOrders.add(order);
    }
}

final class ConsoleReceiptSender implements ReceiptSender {
    @Override
    public void sendConfirmation(Order order) {
        System.out.println("Sent confirmation for " + order.id
                + ", amount " + order.amountVnd);
    }
}

// Entry point receives external work; does not choose adapters itself.
final class ConsoleOrderController {
    private final OrderService orders;

    ConsoleOrderController(OrderService orders) {
        this.orders = Objects.requireNonNull(orders, "orders");
    }

    void handle(String orderId, long amountVnd) {
        orders.confirm(orderId, amountVnd);
        System.out.println("Processed " + orderId + " successfully");
    }
}

public class App {
    public static void main(String[] args) {
        // Composition Root: create and wire once before use.
        OrderRepository repository = new InMemoryOrderRepository();
        ReceiptSender sender = new ConsoleReceiptSender();

        OrderService orders = new OrderService(repository, sender);
        ConsoleOrderController controller =
                new ConsoleOrderController(orders);

        // Hand control over to the assembled entry point.
        controller.handle("ORDER-42", 120_000);
    }
}
```

Compile and run:

```bash
javac App.java
java App
```

Expected output:

```text
Sent confirmation for ORDER-42, amount 120000
Processed ORDER-42 successfully
```

In this example:

- `OrderService` knows the **contracts** `OrderRepository` and `ReceiptSender`; it does not call `new InMemoryOrderRepository()` or `new ConsoleReceiptSender()`.
- `ConsoleOrderController` only holds `OrderService`; the controller does not decide which repository or sender to choose.
- `App.main` is the **Composition Root**: it creates concrete implementations, passes them via constructors, and only then invokes the controller.
- `Order` is simple data created by business logic during processing. It is not a collaborator that needs to be injected.
- The example uses memory and console to focus on wiring; it does not provide durable persistence or real email delivery.

**Note on semantics:** the example calls `repository.save` and then `sender.sendConfirmation`. If the send step fails, the order has already been saved in the corresponding implementation. The Composition Root does not automatically solve cross-system transactions; real systems must design failure rules, idempotency, retries, or an outbox when consistency is required.

### 3.2. When Replacing an Adapter, Where Do You Change Code?

Suppose the real application has `SqlOrderRepository` and `EmailReceiptSender` implementing the two interfaces above. The deployment wiring code might look like:

```java
// Illustrative code; the adapters and configuration below are not defined
// in App.java, so this is not a standalone runnable snippet.
OrderRepository repository = new SqlOrderRepository(dataSource);
ReceiptSender sender = new EmailReceiptSender(mailClient);
OrderService service = new OrderService(repository, sender);
```

The business logic in `OrderService` does not change. The Composition Root is responsible for creating `dataSource`, `mailClient`, and the environment-appropriate adapters; if they need closing, there must be a closing plan. **The value of DI lies in the ability to change how things are wired without modifying the logic that uses the dependencies.**

## 4. Testing: Each Test Can Be a Small Composition Root

A unit test only needs to create the objects serving the behavior under test. No DI container, database, or network is required.

Save `OrderServiceTest.java` alongside `App.java`:

```java
final class RecordingRepository implements OrderRepository {
    Order saved;
    int calls;

    @Override
    public void save(Order order) {
        saved = order;
        calls++;
    }
}

final class RecordingSender implements ReceiptSender {
    Order sent;
    int calls;

    @Override
    public void sendConfirmation(Order order) {
        sent = order;
        calls++;
    }
}

public class OrderServiceTest {
    public static void main(String[] args) {
        RecordingRepository repository = new RecordingRepository();
        RecordingSender sender = new RecordingSender();

        // Small Composition Root for the test.
        OrderService service = new OrderService(repository, sender);
        service.confirm("TEST-1", 50_000);

        if (repository.calls != 1 || sender.calls != 1
                || repository.saved != sender.sent
                || !"TEST-1".equals(repository.saved.id)
                || repository.saved.amountVnd != 50_000) {
            throw new AssertionError("Dependencies were not used correctly");
        }

        boolean missingDependencyRejected = false;
        try {
            new OrderService(null, sender);
        } catch (NullPointerException expected) {
            missingDependencyRejected = true;
        }
        if (!missingDependencyRejected) {
            throw new AssertionError("Missing required dependency check");
        }

        System.out.println("PASS");
    }
}
```

Run:

```bash
javac App.java OrderServiceTest.java
java OrderServiceTest
```

Result: `PASS`.

**Important distinction:** the test above proves that `OrderService` coordinates the two dependencies it received correctly. It **does not prove** that the real application configuration boots, that SQL runs properly, or that emails are actually sent. To verify wiring in a real environment, you also need **smoke tests or integration tests** going through the corresponding Composition Root and real adapters.

## 5. Dependency Graph and Initialization Order

The Composition Root must instantiate objects in an order that builds a valid graph. For an acyclic graph, we typically create **leaf dependencies first**, and then create the objects that consume them.

```text
       DataSource ──────> SqlOrderRepository ──┐
                                                ├──> OrderService ──> Controller
       MailClient ──────> EmailReceiptSender ───┘
```

Arrows in the diagram above represent **objects passed along during assembly**, not a requirement for each class to know the concrete class of its dependency.

Typical order:

1. Read and validate configuration at startup.
2. Create foundational dependencies such as clients, connection pools, clocks, or configuration objects.
3. Create infrastructure adapters from those foundational dependencies.
4. Create application services by passing adapters according to their contracts.
5. Create controllers, handlers, jobs, or entry points.
6. Begin accepting work only after the required graph is ready.

If `ServiceA` requires `ServiceB` and `ServiceB` also requires `ServiceA` through their constructors, that is a **dependency cycle** that the Composition Root cannot solve merely by reordering `new` calls. You need to revisit responsibility boundaries, event design, callbacks, or contract splitting to eliminate the actual cycle.

Do not overuse constructor injection and conclude that a constructor taking too many parameters is a "container problem." A long constructor may signal that a class is doing too much; a container only wires dependencies and does not improve a class's responsibilities.

## 6. Scope and Lifecycle: Responsibilities Must Be Clear at the Assembly Point

Creating the right object types is not enough: the Composition Root must also determine **how long an object lives** and **who owns releasing resources**.

### 6.1. Common Scopes

| Scope | Common organization | Risks to control |
| --- | --- | --- |
| Application-wide shared | Create one instance at startup and pass it to multiple services. | Objects with per-request mutable state or non-thread-safe behavior will cause bugs when shared. |
| Separate instance per use | Create a new dependency or service per unit of work. | Initialization cost, resource management, and instance count. |
| Per request or unit of work | Create a subgraph when the request starts; release it when it ends. | Accidentally capturing a short-lived dependency inside a long-lived singleton. |

A stateless `OrderService` without per-request state can be shared **if both it and its shared dependencies are safe for concurrent access**. For example, `InMemoryOrderRepository` using `ArrayList` in Section 3 is **not thread-safe**; you should not drop that exact example into a multithreaded web server and share it across all requests by default.

When per-request data such as `CurrentUser`, `RequestContext`, or a transaction-scoped persistence context is needed, do not pass the first request's instance into a singleton to be reused forever. The Composition Root or scope management system must supply the right dependency for each execution.

### 6.2. Managing Closeable Resources

For clients, connection pools, executors, or components holding resources, the creator must establish closing rules. Below is an outline of a Composition Root managing resources:

```java
// Pseudocode: concrete DataSource/HTTP client and adapters
// depend on external libraries; not standalone runnable code.
try (ManagedDataSource dataSource = createDataSource(config);
     ManagedMailClient mailClient = createMailClient(config)) {

    OrderRepository repository = new SqlOrderRepository(dataSource);
    ReceiptSender sender = new EmailReceiptSender(mailClient);
    OrderService service = new OrderService(repository, sender);

    runApplication(service);
} // Close resources owned by the root when the execution flow ends.
```

`try-with-resources` applies directly only to types implementing `AutoCloseable` or `Closeable`; a general `DataSource` is not guaranteed to be `AutoCloseable`. In long-running web applications, closing is usually performed by the server/container lifecycle at shutdown.

**DI does not close resources automatically** and does not guarantee thread safety. A container can assist with scope/lifecycle management, but each binding still has to obey the rules of the application and libraries in use.

## 7. Design Mistakes That Undermine the Composition Root

### 7.1. Creating Adapters Directly Inside Business Classes

```java
// Example to avoid.
final class BrokenOrderService {
    private final OrderRepository repository =
            new InMemoryOrderRepository();
}
```

`BrokenOrderService` chooses the implementation itself. Swapping in an SQL repository or a fake in tests requires modifying the business class or using invasive workarounds. Move adapter selection back to the Composition Root and pass dependencies via the constructor.

### 7.2. Service Locator: Looking Up Dependencies Implicitly at Runtime

```java
// Illustrative example of a pattern to avoid in business logic:
OrderRepository repository =
        GlobalRegistry.get(OrderRepository.class);
```

A registry may reside inside a container, but when business logic looks up dependencies itself, those dependencies become **hidden** and hard to see from the constructor signature. The system still has a central service registry, yet dependency selection and retrieval have been scattered into business logic.

At the application boundary, a container may perform lookups to create entry points. Keep container API dependencies at the bootstrap/adapter boundary and avoid pushing that lookup mechanism deep into domain/service classes.

### 7.3. Instantiating in Every Controller/Handler

```java
// Pseudocode: a controller creates its own client, repository, and service.
void onRequest(Request request) {
    DbClient db = new DbClient(config);
    OrderService service =
            new OrderService(new SqlOrderRepository(db), sender);
    service.confirm(request.id(), request.amountVnd());
}
```

If every request opens its own connection pool or creates expensive clients, resource management can break and configuration gets duplicated across multiple entry points. If per-request objects are needed, create them through a well-designed factory/scope and reuse appropriate resources.

Not every function creating per-request instances is wrong; what matters is that **assembly decisions, lifetimes, and ownership are centralized and controlled**.

### 7.4. Letting the Composition Root Do Business Logic

A root bloated with discount conditions, payment rules, authorization checks, and order state transitions has exceeded its role. The root should select strategies/adapters and pass them to services; the services or dedicated domain components should execute the rules.

### 7.5. Hiding Default Decisions Inside Constructors

```java
OrderService(OrderRepository repo, ReceiptSender sender) {
    this.repository = repo == null ? new InMemoryOrderRepository() : repo;
    this.sender = sender == null ? new ConsoleReceiptSender() : sender;
}
```

This constructor silently substitutes `null` with another implementation, making configuration mistakes hard for the root to detect. If a dependency is required, use `Objects.requireNonNull` to fail fast. If there is a demo mode, the root itself should **explicitly** pass the demo adapter.

## 8. Where Does a DI Container Fit In?

When an object graph grows large with many configurations and scopes, writing all wiring with `new` can create boilerplate. A **DI container** automates part of this work: accepting binding definitions, creating instances, supplying dependencies, and managing certain scopes and lifecycle hooks depending on the framework's capabilities.

However:

- **Composition Root is an architectural concept; a DI container is a tool.** You can have a Composition Root without a container, as in the Java example above.
- When using a container, configuring/initializing the container and registering entry points still belong to the Composition Root or bootstrap.
- If a framework creates controllers/beans itself, the assembly point may be expressed through framework configuration and lifecycle hooks; there does not necessarily have to be a single `main` method containing every `new` call.
- Do not inject the global container into every service so they can fetch dependencies themselves. The container participates during assembly; business code receives explicit dependencies.
- A container does not automatically turn a graph into good architecture: a class taking 20 dependencies, initialization cycles, or wrong scopes remain design problems.

An effective learning path is to **wire the graph manually in plain Java first**, understand constructor injection, initialization order, and ownership, and then move repetitive wiring to a container when there is a concrete reason.

## 9. Process for Designing a Composition Root for a New Application

You can proceed in this sequence:

1. **List the entry points**: HTTP controllers, CLI commands, scheduled jobs, listeners, or UI events; identify when work begins arriving.
2. **Identify dependencies from the business core outward**: which repositories, senders, clocks, or API clients do services need? Keep contracts small and tailored to business needs.
3. **Select adapters per environment**: production, local, and test may use different implementations; place those decisions at bootstrap.
4. **Design scope and ownership**: which components are shared, which are bound to a request; who creates and closes resources?
5. **Assemble from the leaves up**: create clients/configs, adapters, services, and finally entry points; validate required configuration early.
6. **Run a smoke test on the startup graph**: instantiate with expected configurations to catch missing bindings or cycles; use integration tests for real adapters where appropriate.
7. **Keep the root focused on wiring**: move business rules out to services; when wiring grows long, split it into clearly named factories/modules coordinated by the root.

Long wiring code does not have to sit in one giant file. A simple structure might look like:

```text
bootstrap/
    App.java                <- entry point, coordinates composition
    InfrastructureFactory  <- creates adapters/clients, defines ownership
application/
    OrderService           <- handles use cases, takes interfaces
    OrderRepository        <- persistence contract
    ReceiptSender          <- notification contract
infrastructure/
    SqlOrderRepository     <- database adapter
    EmailReceiptSender     <- email adapter
presentation/
    OrderController        <- receives requests, calls service
```

The diagram shows the **responsibilities** of each part; folder/package names may vary by project convention. Factories in bootstrap can accept configuration and return objects, while calling them remains coordinated at the assembly boundary.

## 10. Practice Exercises

**Context:** a reporting application has `ReportService`, `ReportRepository`, `ReportFormatter`, and `ReportPublisher`. The CLI environment needs to read data from a file and output to the console; the web environment needs to read from a database and publish reports via email.

Complete the following:

1. Sketch the object graph for CLI and web, marking shared interfaces and differing adapters.
2. Write the constructor `ReportService(ReportRepository repository, ReportFormatter formatter, ReportPublisher publisher)` with required-dependency validation. State which classes are allowed to know about the file system or SMTP client.
3. Write two assembly points (or two entry point configurations) to select the appropriate adapters without modifying `ReportService`.
4. Identify which dependencies can live for the lifetime of the application and which should exist only per request/job. Who will close the closeable resources?
5. Write a test using a fake `ReportRepository` and a fake `ReportPublisher`; state one integration test needed to verify the web application's wiring.
6. If `ReportService` begins requiring 12 dependencies, analyze the responsibility problem before deciding to add a DI container.

**Reference hints:** both CLI and web share the service and contracts, while each executable's Composition Root selects its own adapters. `ReportService` depends on the interfaces serving its use case. Adapters contain file/DB/SMTP details. Unit tests wire a small graph with fakes; integration tests verify real adapters and scopes. With many dependencies, consider splitting service responsibilities or introducing meaningful collaborator abstractions rather than just trying to automate a long constructor.

**Key takeaway:** The Composition Root is the **assembly boundary near the entry point**. It selects implementations, creates and connects the object graph, and controls configuration, scope, and ownership; business logic simply uses the dependencies passed to it. Understanding and practicing the Composition Root in plain Java keeps architecture clear before introducing a DI container.
