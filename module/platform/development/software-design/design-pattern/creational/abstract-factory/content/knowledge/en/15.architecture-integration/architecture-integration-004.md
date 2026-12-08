# Using a Factory at the Infrastructure Boundary in Layered or Ports-and-Adapters Architecture

**Chapter:** Architecture Integration  
**Topic:** `SOFTWARE_DESIGN_DESIGN_PATTERN_CREATIONAL_ABSTRACT_FACTORY` — Learning about Abstract Factory in design patterns.

## Learning Objectives

After this lesson, you will be able to:

- Identify **infrastructure boundaries** and dependency direction in layered architecture or **ports and adapters** (hexagonal architecture).
- Distinguish **port** (the contract the application needs), **adapter** (the implementation connecting to infrastructure), **Abstract Factory** (creating a family of related adapters), and **composition root** (assembling the entire application).
- Organize the selection of an adapter family—such as in-memory storage or file-based storage—**outside business classes**.
- Write Java code for an application service that depends only on interfaces and can work with multiple infrastructure families.
- Recognize when a family-based factory is needed, when injecting individual adapters directly suffices, and what risks regarding transactions, lifecycles, and configuration arise when integrating real infrastructure.

## 1. Context: Swapping Infrastructure Without Modifying Business Logic

Suppose an order-processing application has a **place order** operation:

1. Validate the order input data.
2. Save the order through an `OrderRepository`.
3. Record an audit event through an `AuditTrail`.

In a learning environment, we want to store orders and audit events **in memory** for fast execution and easy experimentation. In another environment, we want both components to **write to files** so the data can be inspected after the program finishes.

If `OrderService` directly writes `new InMemoryOrderRepository()` or `new FileAuditTrail(...)`, the service becomes coupled to details unrelated to business rules. Every time the storage target changes, the service code must be modified. If the repository accidentally uses memory while the audit writes to files, the infrastructure configuration of the same processing flow can become inconsistent.

**Abstract Factory** can help create an **adapter suite** belonging to the same infrastructure choice, for example:

| Infrastructure family | `OrderRepository` product | `AuditTrail` product | Concrete factory |
| --- | --- | --- | --- |
| Memory | `InMemoryOrderRepository` | `InMemoryAuditTrail` | `MemoryInfrastructureFactory` |
| File | `FileOrderRepository` | `FileAuditTrail` | `FileInfrastructureFactory` |

In this table, **columns** are the dependency types the application requires, and **rows** represent an intentional infrastructure configuration. Both adapters in a row must conform to **the contracts the application uses**. The File-row factory also knows the root directory designated for that environment's files.

Grouping repository and audit into the same family is **a design choice of this example**, not a mandatory rule for every system. In a real application, the repository might reside in a database while auditing goes through a message broker if there is no reason to select and swap them as a single suite. You should only create an Abstract Factory for multiple products when there is **a genuine selection constraint or shared configuration**.

## 2. Where Does the Infrastructure Boundary Sit?

### 2.1. In Layered Architecture

A common division:

| Layer | Role | Example |
| --- | --- | --- |
| **Domain** | Defines entities and business invariants | `Order`, valid-order rules |
| **Application** | Orchestrates use cases, declares required dependencies | `OrderService`, `OrderRepository`, `AuditTrail` |
| **Infrastructure** | Implements communication with external mechanisms | `FileOrderRepository`, `InMemoryAuditTrail` |
| **Bootstrap / Composition root** | Reads configuration, selects implementations, wires the object graph | `ApplicationBootstrap`, `InfrastructureFactory` |

Many ways of organizing layered architecture allow different layer names and dependency directions. In this lesson, we apply the key principle of **Dependency Inversion**: **application defines the required interfaces; infrastructure implements those interfaces; application does not import concrete adapter classes**.

If `OrderRepository` were placed inside the `infrastructure` package, the service would have to depend on the infrastructure package even though it only uses the contract. In systems aiming to decouple the core from infrastructure, contracts usually belong to **application or an abstraction module that the core is allowed to depend on**, while implementation classes sit outside.

### 2.2. In Ports and Adapters

In ports-and-adapters terminology:

- **Outbound port**: `OrderRepository` and `AuditTrail` are interfaces describing capabilities the application requires.
- **Outbound adapter**: `InMemoryOrderRepository`, `FileOrderRepository`, `InMemoryAuditTrail`, and `FileAuditTrail` provide concrete capabilities.
- **Application service**: `OrderService` calls only the two ports; it does not know which adapters are running.
- **Composition root**: the place that selects the adapter family, creates instances, injects the ports into `OrderService`, and starts the use case.

Dependency and assembly diagram:

```mermaid
flowchart TB
    Entry["main / composition root"] --> Select{"Select infrastructure family"}
    Select --> Memory["MemoryInfrastructureFactory"]
    Select --> File["FileInfrastructureFactory"]
    Memory --> MemoryAdapters["InMemoryOrderRepository + InMemoryAuditTrail"]
    File --> FileAdapters["FileOrderRepository + FileAuditTrail"]
    MemoryAdapters --> Ports["OrderRepository + AuditTrail (outbound ports)"]
    FileAdapters --> Ports
    Entry --> Service["new OrderService(ports)"]
    Service --> Ports
    Service --> UseCase["placeOrder(...)"]
```

In the diagram, arrows from factories to adapters depict **the creation process**, whereas `OrderService → ports` depicts **source-code dependency**. Not all arrows represent the same kind of relationship. Concrete adapters implement ports, while the service is only allowed to know the ports.

### 2.3. Which Layer Should Hold the Factory Interface?

There are two sensible choices depending on who needs to call the factory:

1. **Only bootstrap needs the factory:** declare `InfrastructureFactory` in the configuration/assembly area outside the application. Bootstrap uses the factory to obtain the ports and passes them directly to the service. This is the choice in the example below; domain and application **do not even need to know the factory exists**.
2. **Application needs to request creating a dependency suite while executing a use case:** you can declare a **factory port** on the application side, letting an outer adapter implement that port. Use this approach only when on-demand creation is genuinely part of the use-case contract (for example, creating an isolated session), and be sure to specify lifecycle and resource ownership clearly.

Using Abstract Factory **does not force** the application to depend directly on the factory interface. It can perfectly well depend only on the product ports.

## 3. Distinguishing Four Easily Confused Responsibilities

| Component | Answers the question | Should it know concrete infrastructure classes? |
| --- | --- | --- |
| `OrderRepository` / `AuditTrail` | "What does the application need to be able to do?" | **No**; these are ports |
| `FileOrderRepository` / `FileAuditTrail` | "How is that done using files?" | **Yes**; these are concrete adapters |
| `FileInfrastructureFactory` | "From which configuration is the File adapter suite assembled?" | **Yes**; creates the right family members |
| `ApplicationBootstrap` | "Which family does this run use, and where are they injected?" | **Yes**; it is the composition root |

**A factory differs from a composition root:** a factory knows how to create a group of related products, whereas the composition root knows **which objects are used by which use cases**. Calling `new FileOrderRepository(...)` inside `FileInfrastructureFactory` makes sense. Calling `new FileOrderRepository(...)` inside `OrderService` is a sign the service is crossing the boundary.

**A factory differs from a service locator:** with a service locator, a service can call a global object to fetch hidden dependencies itself. In this example, `OrderService` explicitly declares its dependencies in its constructor; bootstrap is where they are supplied.

## 4. Complete Java Example: Two Adapter Families at the Infrastructure Boundary

The following Java 8 example includes all three parts: **core** (entity + ports + service), **infrastructure** (adapters + concrete factories), and **bootstrap** (reads the choice and wires everything). All classes are in one file so it can be run immediately; in real projects, split them into packages/modules along boundaries.

With the `memory` profile, data is kept only during execution. With the `file` profile, orders and audit records are written to two UTF-8 files in the same configured directory. The example focuses on **how infrastructure is wired**, and does not provide transactions, multi-threaded write synchronization, or production persistence.

Save all the code below into **`InfrastructureBoundaryDemo.java`**:

```java
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.nio.file.StandardOpenOption;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.Objects;

// ===== DOMAIN: order data and invariants =====
final class Order {
    final String id;
    final String item;

    Order(String id, String item) {
        this.id = validField(id, "id");
        this.item = validField(item, "item");
    }

    private static String validField(String value, String field) {
        Objects.requireNonNull(value, field);
        // Uses a |-delimited line format in the example's File adapter.
        if (value.trim().isEmpty() || value.contains("|")
                || value.contains("\n") || value.contains("\r")) {
            throw new IllegalArgumentException("Invalid " + field + " data");
        }
        return value;
    }
}

// ===== APPLICATION: outbound ports =====
interface OrderRepository {
    void save(Order order);
}

interface AuditTrail {
    void record(String event);
}

// ===== APPLICATION: use case knows only ports =====
final class OrderService {
    private final OrderRepository orders;
    private final AuditTrail audit;

    OrderService(OrderRepository orders, AuditTrail audit) {
        this.orders = Objects.requireNonNull(orders, "orders");
        this.audit = Objects.requireNonNull(audit, "audit");
    }

    void placeOrder(String id, String item) {
        Order order = new Order(id, item);
        orders.save(order);
        audit.record("ORDER_CREATED|" + order.id);
        System.out.println("Recorded order " + order.id);
    }
}

// ===== INFRASTRUCTURE: Memory family =====
final class InMemoryOrderRepository implements OrderRepository {
    private final List<Order> saved = new ArrayList<>();

    @Override
    public void save(Order order) {
        saved.add(Objects.requireNonNull(order, "order"));
    }
}

final class InMemoryAuditTrail implements AuditTrail {
    private final List<String> events = new ArrayList<>();

    @Override
    public void record(String event) {
        events.add(Objects.requireNonNull(event, "event"));
    }
}

// ===== INFRASTRUCTURE: shared file-writing utility =====
final class FileAppend {
    private FileAppend() { }

    static void line(Path file, String content) {
        try {
            Files.write(file,
                    (content + System.lineSeparator()).getBytes(StandardCharsets.UTF_8),
                    StandardOpenOption.CREATE,
                    StandardOpenOption.APPEND);
        } catch (IOException error) {
            throw new UncheckedIOException("Cannot write file: " + file, error);
        }
    }
}

// ===== INFRASTRUCTURE: File family =====
final class FileOrderRepository implements OrderRepository {
    private final Path file;

    FileOrderRepository(Path file) {
        this.file = Objects.requireNonNull(file, "file");
    }

    @Override
    public void save(Order order) {
        Objects.requireNonNull(order, "order");
        FileAppend.line(file, order.id + "|" + order.item);
    }
}

final class FileAuditTrail implements AuditTrail {
    private final Path file;

    FileAuditTrail(Path file) {
        this.file = Objects.requireNonNull(file, "file");
    }

    @Override
    public void record(String event) {
        FileAppend.line(file, Objects.requireNonNull(event, "event"));
    }
}

// ===== OUTER BOUNDARY: abstract factory for the two port types =====
// In this example, only bootstrap depends on this interface.
interface InfrastructureFactory {
    OrderRepository createOrderRepository();
    AuditTrail createAuditTrail();
}

final class MemoryInfrastructureFactory implements InfrastructureFactory {
    @Override
    public OrderRepository createOrderRepository() {
        return new InMemoryOrderRepository();
    }

    @Override
    public AuditTrail createAuditTrail() {
        return new InMemoryAuditTrail();
    }
}

final class FileInfrastructureFactory implements InfrastructureFactory {
    private final Path directory;

    FileInfrastructureFactory(Path directory) {
        this.directory = Objects.requireNonNull(directory, "directory");
        try {
            Files.createDirectories(directory);
        } catch (IOException error) {
            throw new UncheckedIOException("Cannot create directory: " + directory, error);
        }
    }

    @Override
    public OrderRepository createOrderRepository() {
        return new FileOrderRepository(directory.resolve("orders.txt"));
    }

    @Override
    public AuditTrail createAuditTrail() {
        return new FileAuditTrail(directory.resolve("audit.log"));
    }
}

// ===== BOOTSTRAP / COMPOSITION ROOT =====
final class ApplicationBootstrap {
    private ApplicationBootstrap() { }

    static OrderService assemble(String profile, Path dataDirectory) {
        String choice = Objects.requireNonNull(profile, "profile")
                .trim().toLowerCase(Locale.ROOT);
        InfrastructureFactory factory;

        switch (choice) {
            case "memory":
                factory = new MemoryInfrastructureFactory();
                break;
            case "file":
                factory = new FileInfrastructureFactory(dataDirectory);
                break;
            default:
                throw new IllegalArgumentException(
                        "Unsupported profile: " + profile);
        }

        // Only one factory is selected for the entire dependency set.
        OrderRepository repository = factory.createOrderRepository();
        AuditTrail audit = factory.createAuditTrail();
        return new OrderService(repository, audit);
    }
}

// Entry point: selects profile and invokes the use case.
public final class InfrastructureBoundaryDemo {
    public static void main(String[] args) {
        String profile = args.length > 0 ? args[0] : "memory";
        Path directory = Paths.get(
                args.length > 1 ? args[1] : "demo-infrastructure-data");

        OrderService service = ApplicationBootstrap.assemble(profile, directory);
        service.placeOrder("ORD-001", "Keyboard");
        System.out.println("Selected profile: " + profile);
    }
}
```

### Running the Program

In the directory containing the Java file:

```bash
javac -encoding UTF-8 InfrastructureBoundaryDemo.java
java InfrastructureBoundaryDemo memory
java InfrastructureBoundaryDemo file demo-infrastructure-data
```

Each valid run is expected to print:

```text
Recorded order ORD-001
Selected profile: memory
```

Running with `file` prints `Selected profile: file` and creates or appends to:

```text
demo-infrastructure-data/
  orders.txt     -> ORD-001|Keyboard
  audit.log      -> ORDER_CREATED|ORD-001
```

The files are written **in append mode**: running again may add another matching line, as there is no duplicate-ID check in the example. The `memory` profile creates no files because the directory is only initialized by `FileInfrastructureFactory`. Passing another profile, such as `cloud`, causes bootstrap to throw `IllegalArgumentException` rather than silently using an unspecified adapter.

### Which Part of the Example Is the Abstract Factory?

`InfrastructureFactory` declares two methods creating two product types:

```java
interface InfrastructureFactory {
    OrderRepository createOrderRepository();
    AuditTrail createAuditTrail();
}
```

The two concrete factories create two **adapter families**; the return methods use only **port types**, without exposing `FileOrderRepository` or `InMemoryAuditTrail` in the API signature. `OrderService` does not know `InfrastructureFactory` exists, because bootstrap already turned the factory's products into concrete dependencies of the service.

### Which Part Is the Infrastructure Boundary?

`OrderService` depends only on `OrderRepository` and `AuditTrail`. These two interfaces describe **the capabilities the use case needs** (saving orders and recording audits), while details like `List` or `Files.write` remain inside the adapters. The exact same `OrderService` works with both configurations without an `if (profile.equals("file"))` branch.

## 5. Package Organization in a Real Project

When splitting out of the single-file example, you can structure packages as follows:

```text
com.example.orders
├── domain
│   └── Order.java
├── application
│   ├── OrderService.java
│   └── port
│       ├── OrderRepository.java
│       └── AuditTrail.java
├── infrastructure
│   ├── memory
│   │   ├── InMemoryOrderRepository.java
│   │   └── InMemoryAuditTrail.java
│   ├── file
│   │   ├── FileOrderRepository.java
│   │   └── FileAuditTrail.java
│   └── factory
│       ├── MemoryInfrastructureFactory.java
│       └── FileInfrastructureFactory.java
└── bootstrap
    ├── InfrastructureFactory.java
    ├── ApplicationBootstrap.java
    └── Main.java
```

This is just **one way to organize**; factory classes can live in an infrastructure-configuration module or inside each adapter's directory to match project conventions. The essential point is that **the application module does not import the infrastructure or bootstrap packages**.

With a multi-module project, the dependency rules can be expressed as:

```text
domain           <- application
application      <- infrastructure
application      <- bootstrap
infrastructure   <- bootstrap
```

Arrows here mean **the module on the right is allowed to reference the module on the left**. Bootstrap sits on the outside, depending on both application and infrastructure to construct the object graph. There is no `application → infrastructure` direction.

In a Spring, Micronaut, or Jakarta CDI application, bean/configuration providers can act as the composition root and concrete factories. The essence of the separation does not change: port interfaces are what the service uses; external configuration code decides the implementations. There is no need to create a ceremonial `InfrastructureFactory` class if the dependency injection container already wires the same configuration clearly and consistently.

## 6. Evaluating When to Use an Infrastructure Abstract Factory

**Consider Abstract Factory** when:

- The system frequently swaps **an entire suite of adapters** by environment, provider, or protocol, rather than swapping individual adapters independently.
- Adapters within a family need **shared configuration or resources**: data path, tenant, endpoint, credentials, or a designed unit of work.
- Manual wiring is repetitive and risks mixing incompatible members.
- Adapters must satisfy the same set of ports stably enough to run contract checks.

**Direct constructor injection per port can be simpler** when:

- The use case has only one dependency, so no meaningful "product family" exists.
- Repository and audit are selected **independently** by architectural requirements; a combined factory would create an artificial coupling.
- The DI container already configures each port clearly and changes rarely happen in groups.

The key criterion is not the number of classes. If two ports are grouped into one factory with no compatibility rule or shared configuration relationship, the design can become more complex with no benefit gained.

## 7. Four Integration Risks to Handle Outside the Factory

### 7.1. Two Adapters in the Same Family Do Not Imply One Transaction

In the example, `orders.save(order)` writes first, then `audit.record(...)` writes. If saving the order succeeds but recording the audit fails, the system can end up in a state where **the order exists without an audit record**.

Abstract Factory **does not automatically create an atomic transaction** across these two actions. When all-or-nothing execution is required, the system must design an appropriate mechanism, such as a shared transaction if both operations share a transactional resource, or a **transactional outbox** / compensating action and error handling across multiple resources. Never assume two adapters from the same factory automatically guarantee transactional consistency.

### 7.2. Object Lifecycles Must Be Explicit

`MemoryInfrastructureFactory` currently creates a new repository on every `createOrderRepository()` call. If bootstrap assembles multiple independent `OrderService` instances, the data in these repositories **is not automatically shared**.

Depending on the use case, the factory can create fresh instances, return configured instances, or use a shared resource. You must clearly define the scope: per application, per request, per tenant, or per task. Adapters holding connections, files, or sockets need explicit closing and resource-release policies, not just `create...()` methods.

### 7.3. Wrong Environment or Mixing Families

The following compiles cleanly yet violates the single-suite selection rule:

```java
OrderRepository orders =
        new FileInfrastructureFactory(Paths.get("data-a")).createOrderRepository();
AuditTrail audit =
        new MemoryInfrastructureFactory().createAuditTrail();
```

If the requirement dictates that repository and audit share the same profile, this wiring is wrong. The composition root should select the profile **once**, then obtain all adapters from the corresponding factory. At the same time, concrete factories must actually return products from the right family; interface signatures alone do not stop a concrete factory from mistakenly returning an adapter from another family.

### 7.4. Real-World Contracts Are Broader Than Java Interfaces

The interface `OrderRepository.save(Order)` does not fully describe aspects like idempotency, consistency, retries, timeouts, error codes, concurrency, and data deletion policies. The `Memory` and `File` adapters in the example can differ in durability and multi-threaded behavior. If the application implicitly relies on a condition that one adapter fails to satisfy, swapping the two adapters can cause business bugs even though the compiler accepts it.

Therefore, **shared contract tests** for adapters are needed in addition to tests for real integrations. This demo does not implement transactions, record retrieval, duplicate-write prevention, data format escaping, or concurrent synchronization; you should not use the `File` adapter suite as a production order-storage mechanism.

## 8. Testing Boundaries and Configuration

A testing strategy can be divided into the following layers:

| Test level | What to verify | Suggestion |
| --- | --- | --- |
| Application unit test | `OrderService` calls `OrderRepository` and `AuditTrail` properly after validating the order | Pass fakes/stubs of the two ports; no real files needed |
| Port contract test | Each implementation fulfills the exact semantics of `save`, `record`, and published invariants | Share one test suite across Memory and File |
| Factory contract test | Each concrete factory creates both ports completely and returns adapters for the right profile | Verify `create...()` methods, non-null results, and shared config |
| Bootstrap integration test | `memory` selects Memory; `file` selects File; invalid profiles are rejected | Assemble via `ApplicationBootstrap.assemble(...)` |
| Infrastructure integration test | Actual file writes, IO error handling, and write permissions | Run in a temporary directory; clean up resources after tests |

A very brief application-level test example without instantiating a real factory:

```java
// Can be placed inside a unit test for OrderService.
List<Order> savedOrders = new ArrayList<>();
List<String> auditEvents = new ArrayList<>();

OrderRepository repository = savedOrders::add;
AuditTrail audit = auditEvents::add;
OrderService service = new OrderService(repository, audit);

service.placeOrder("ORD-T1", "Mouse");

if (savedOrders.size() != 1
        || !savedOrders.get(0).id.equals("ORD-T1")
        || !auditEvents.contains("ORDER_CREATED|ORD-T1")) {
    throw new AssertionError("Use case did not invoke outbound ports properly");
}
```

Both interfaces in the example have a single abstract method, so lambdas work on Java 8. This test evaluates **application flow**. It does not prove the factory creates the right adapters or that file operations work; those two behaviors are checked in their respective test layers.

## 9. Common Mistakes When Applying Abstract Factory at the Infrastructure Boundary

| Mistake | Consequence | How to fix |
| --- | --- | --- |
| `OrderService` calls `new FileOrderRepository(...)` | Application depends on infrastructure implementations | Depend only on ports; inject from the composition root |
| Passing `InfrastructureFactory` into every service even when it only needs one port | Business API becomes coupled to instantiation mechanics | Inject the needed `OrderRepository` or `AuditTrail` directly |
| Placing ports only inside the infrastructure module | Core is forced to import an outer module to use contracts | Define ports in application/core or a suitable abstraction module |
| Choosing Memory for repository and File for audit without an intentional requirement | Violates single-adapter-family convention | Select the factory once in bootstrap for the scope requiring synchronization |
| Assuming using the same factory automatically guarantees transactions | May succeed in saving one place and fail in another | Design transactions/outbox or appropriate error handling |
| Each factory call creates a new resource while the application assumes sharing | State is not shared and connections may be wasted | Explicitly specify lifecycle, scope, and resource ownership |
| Adding a new infrastructure family without re-running contract tests | New adapters may have wrong semantics or missing capabilities | Run the same test suite across all families plus integration tests |

## 10. Practice Exercises

**Question 1.** In the example above, should `OrderService` import `FileInfrastructureFactory` to decide where orders are stored? Why or why not?

**Suggested answer:** No. The service only knows `OrderRepository` and `AuditTrail`. Profile selection and concrete adapter instantiation belong to bootstrap/composition root.

**Question 2.** If a `DatabaseInfrastructureFactory` family is added, which parts need to change?

**Suggested answer:** Implement `DatabaseOrderRepository` and `DatabaseAuditTrail` (or adapters matching the new family's rules), create a factory implementing `InfrastructureFactory`, and register the option in bootstrap. `OrderService` and the ports need no changes if the contracts remain expressive enough.

**Question 3.** Does using a `FileInfrastructureFactory` guarantee that `orders.save()` and `audit.record()` either both succeed or both fail?

**Suggested answer:** No. The factory only assists with creating the adapter suite. The two file-write calls are independent in the example; a dedicated transactional consistency mechanism must be designed when business logic requires it.

**Question 4.** When should two outbound ports not be merged into one Abstract Factory?

**Suggested answer:** When the two ports are chosen independently, have no compatibility constraint or shared configuration, or when direct DI of each dependency is simpler. Do not invent a "family" merely because a service uses two interfaces.

**Hands-on exercise.** Add a `NotificationSender` port and implement it for both profiles. Before adding `createNotificationSender()` to `InfrastructureFactory`, answer: must notifications always belong to the same profile as the repository and audit? If **yes**, add the product to every factory and expand tests. If **no**, you can select the notification adapter separately at bootstrap and inject it into the service that uses it.

## Conclusion

In **layered** or **ports and adapters** architectures, Abstract Factory shines when you need to **select and create a set of related infrastructure implementations** at the boundary outside the application. Use cases depend on ports like `OrderRepository` and `AuditTrail`; concrete adapters handle details of files, memory, databases, or external services; the composition root selects a concrete factory, retrieves the adapters, and injects them into the application. This design keeps dependencies pointing toward the core's contracts, enabling infrastructure families to be swapped without touching business logic. However, the factory only solves **instantiation and family-selection consistency**; transactions, resource lifecycles, port semantics, and integration testing must still be designed and verified separately.
