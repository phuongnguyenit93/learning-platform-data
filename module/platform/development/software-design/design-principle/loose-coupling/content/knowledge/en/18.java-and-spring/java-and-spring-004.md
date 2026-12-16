# Constructor Dependency Injection in Plain Java

Dependency Injection (DI) does not require Spring, Guice, or a container. In plain Java, an object can receive its required dependencies directly through its constructor. The component using the dependency does not look up or instantiate the implementation itself; the application startup point is responsible for constructing the object graph and passing the right objects in.

Constructor injection fits dependencies that are required throughout an object's lifecycle. It clarifies the initialization contract, prevents the object from existing in a state missing its dependencies, and enables testing with fakes or stubs. When combined with business-meaningful interfaces and Dependency Inversion, this approach keeps high-level policies from depending directly on databases, SDKs, or frameworks.

This lesson focuses on implementing DI via constructors using standard Java language features and libraries, assembling the application manually, testing in isolation, and common mistakes. This is the foundation for understanding Spring's DI container: the container automates object creation and wiring, while the design principles remain the same.

## 1. DI Is a Design Technique, Not a Framework-Specific Feature

A class needs collaborators to fulfill its responsibilities. For example, `PlaceOrderService` needs to persist orders and request payments. There are two different ways to organize this.

### 1.1. Instantiating Dependencies Inside the Service

```java
final class PlaceOrderService {
    private final JdbcOrderRepository orders =
        new JdbcOrderRepository();
    private final AcmePaymentClient payments =
        new AcmePaymentClient();

    OrderResult place(PlaceOrderCommand command) {
        // Validate order, charge payment, and save result...
        return OrderResult.accepted(command.orderId());
    }
}
```

The service chooses the storage mechanism and payment provider itself. It depends directly on two concrete classes while also taking on infrastructure initialization and configuration responsibilities. When changing databases or payment providers, the service may have to be modified. In unit tests, it is also hard to swap the two dependencies for test doubles.

### 1.2. Receiving Dependencies from the Constructor

```java
final class PlaceOrderService {
    private final OrderRepository orders;
    private final PaymentGateway payments;

    PlaceOrderService(
        OrderRepository orders,
        PaymentGateway payments
    ) {
        this.orders = orders;
        this.payments = payments;
    }
}
```

The class does not create its dependencies. The caller supplies them when constructing `PlaceOrderService`. If the parameters are suitable abstractions, the service does not need to know which concrete implementation is used.

**Dependency Injection** answers the question: how are dependencies supplied to an object? **Dependency Inversion** answers the question: which abstractions should high-level and low-level modules depend on? Passing a `JdbcOrderRepository` via constructor is still DI, yet the service still depends on a concrete class. The two ideas are often combined, though they are not synonymous.

## 2. Identifying Dependencies Through Business Contracts

Before writing the constructor, identify what the service actually needs to do. `PlaceOrderService` needs to save orders and collect payment; it does not need to know JDBC, HTTP, JSON, or provider SDKs.

```java
public interface OrderRepository {
    void save(Order order);
}

public interface PaymentGateway {
    PaymentResult charge(PaymentRequest request);
}
```

Interfaces should express the consumer's needs. `OrderRepository` describes the order-saving operation; `PaymentGateway` describes a payment request and an outcome meaningful to the business. They should not leak `Connection`, `ResultSet`, vendor-specific requests/responses, or SDK exceptions.

Some simple data types for the example:

```java
public record PlaceOrderCommand(
    String orderId,
    String sku,
    int quantity,
    long totalInVnd
) {}

public record PaymentRequest(String orderId, long amountInVnd) {}

public record PaymentResult(boolean approved, String reference) {}

public record Order(
    String id,
    String sku,
    int quantity,
    String paymentReference
) {}

public record OrderResult(String orderId, String status) {
    public static OrderResult accepted(String id) {
        return new OrderResult(id, "ACCEPTED");
    }

    public static OrderResult rejected(String id) {
        return new OrderResult(id, "PAYMENT_REJECTED");
    }
}
```

`record` has been available since Java 16. If the project uses an older Java version, it can be replaced by an immutable class with a constructor, `private final` fields, and corresponding accessors.

## 3. Writing the Service with Constructor Injection

The service holds dependencies in `private final` fields. The constructor validates required dependencies and initializes the object in a valid state.

```java
import java.util.Objects;

public final class PlaceOrderService {
    private final OrderRepository orders;
    private final PaymentGateway payments;

    public PlaceOrderService(
        OrderRepository orders,
        PaymentGateway payments
    ) {
        this.orders = Objects.requireNonNull(orders, "orders");
        this.payments = Objects.requireNonNull(payments, "payments");
    }

    public OrderResult place(PlaceOrderCommand command) {
        Objects.requireNonNull(command, "command");
        if (command.quantity() <= 0 || command.totalInVnd() <= 0) {
            throw new IllegalArgumentException("Invalid order details");
        }

        PaymentResult payment = payments.charge(
            new PaymentRequest(command.orderId(), command.totalInVnd())
        );

        if (!payment.approved()) {
            return OrderResult.rejected(command.orderId());
        }

        Order order = new Order(
            command.orderId(),
            command.sku(),
            command.quantity(),
            payment.reference()
        );
        orders.save(order);
        return OrderResult.accepted(command.orderId());
    }
}
```

In this example:

- `OrderRepository` and `PaymentGateway` are required dependencies because the use case cannot complete without them.
- `Objects.requireNonNull` surfaces configuration errors immediately when creating the service instead of throwing a confusing `NullPointerException` at some later point of use.
- `private final` prevents external code from swapping collaborators after the constructor completes.
- The service knows only the contracts; implementations are chosen elsewhere.

This example focuses on how dependencies are injected. A real system must explicitly decide the ordering between charging payment and saving the order, handle cases where payment succeeds but saving fails, ensure idempotency, and apply appropriate transactions or compensating workflows.

## 4. Assembling the Application Manually with a Composition Root

When not using a DI container, an initialization point at the edge of the application creates implementations and wires them together. This point is commonly called the **composition root**. It can be `main`, an application bootstrap class, or a top-level factory.

```java
import java.net.http.HttpClient;
import javax.sql.DataSource;

public final class Application {
    public static void main(String[] args) {
        DataSource dataSource = createDataSource();
        HttpClient httpClient = HttpClient.newHttpClient();

        OrderRepository orders = new JdbcOrderRepository(dataSource);
        PaymentGateway payments = new AcmePaymentAdapter(httpClient);

        PlaceOrderService placeOrder =
            new PlaceOrderService(orders, payments);

        OrderController controller = new OrderController(placeOrder);
        controller.start();
    }

    private static DataSource createDataSource() {
        // Read configuration and create DataSource for the current environment.
        throw new UnsupportedOperationException("Configuration example");
    }
}
```

`JdbcOrderRepository`, `AcmePaymentAdapter`, `OrderController`, and the configuration part are illustrative classes showing the assembly location; implementation details depend on the application's libraries and environment. The key point is that only the composition root needs to know the concrete classes to build the object graph.

```mermaid
flowchart TD
    A[Application / Composition Root] -->|creates and injects| S[PlaceOrderService]
    A --> R[JdbcOrderRepository]
    A --> P[AcmePaymentAdapter]
    S -->|OrderRepository| R
    S -->|PaymentGateway| P
```

The diagram illustrates two perspectives: the composition root creates implementations and passes them into the service; the service calls through the interfaces it needs. At runtime, calls flow from the service to the adapters. In terms of source code structure, the policy depends on abstractions, and the adapters implement those abstractions.

### 4.1. Do Not Scatter `new` for Implementations Throughout the Application

Creating objects is a normal operation. There is no need to eliminate every `new` keyword. What needs to be constrained is where the choice of implementation for a changeable dependency is made.

Internal value objects such as `PaymentRequest`, `Order`, or `Money` can be instantiated directly inside business logic. Infrastructure adapters such as JDBC repositories or payment clients should be created in the composition root/factory and passed into consumers.

### 4.2. Do Not Turn the Composition Root into a Service Locator

The composition root is responsible for assembling the object graph; it should not be passed into every service so that services call `get(PaymentGateway.class)` when needed. That hides dependencies and makes the dependency structure appear only at runtime. Pass the exact required dependencies via the constructor.

## 5. Testing in Isolation with Fake Implementations

Because the service depends on interfaces, tests can supply small in-memory implementations. There is no need to start Spring, a database, or a network connection to verify business policies.

```java
import java.util.ArrayList;
import java.util.List;

final class InMemoryOrderRepository implements OrderRepository {
    private final List<Order> saved = new ArrayList<>();

    @Override
    public void save(Order order) {
        saved.add(order);
    }

    List<Order> savedOrders() {
        return List.copyOf(saved);
    }
}

final class FakePaymentGateway implements PaymentGateway {
    private final boolean approved;
    private PaymentRequest lastRequest;

    FakePaymentGateway(boolean approved) {
        this.approved = approved;
    }

    @Override
    public PaymentResult charge(PaymentRequest request) {
        lastRequest = request;
        return new PaymentResult(approved, "test-payment-001");
    }

    PaymentRequest lastRequest() {
        return lastRequest;
    }
}
```

A plain Java test can construct the object graph for the test and verify outcomes with simple assertions:

```java
public final class PlaceOrderServiceTest {
    public static void main(String[] args) {
        InMemoryOrderRepository repository = new InMemoryOrderRepository();
        FakePaymentGateway gateway = new FakePaymentGateway(true);
        PlaceOrderService service =
            new PlaceOrderService(repository, gateway);

        PlaceOrderCommand command = new PlaceOrderCommand(
            "order-100", "SKU-01", 2, 150_000
        );

        OrderResult result = service.place(command);

        if (!"ACCEPTED".equals(result.status())) {
            throw new AssertionError("Order must be accepted");
        }
        if (repository.savedOrders().size() != 1) {
            throw new AssertionError("Order must be saved exactly once");
        }
        if (!"order-100".equals(gateway.lastRequest().orderId())) {
            throw new AssertionError("Payment request has wrong order ID");
        }
    }
}
```

This is a standalone example that does not depend on JUnit. In real projects, JUnit or mocking libraries can be used to organize tests, but DI does not require those libraries.

### 5.1. Testing Failure Branches

Create `FakePaymentGateway(false)` and verify that the service returns `PAYMENT_REJECTED` and the repository does not save the order. This test verifies the policy when payment is declined without calling a provider sandbox.

### 5.2. Fakes, Stubs, and Mocks

- **Stub:** returns preconfigured results to test a processing branch.
- **Fake:** a simplified yet working implementation, such as a repository backed by a list.
- **Mock:** records calls and allows verifying expected interactions.

Choose the type of test double based on what needs to be verified. Do not over-verify internal call ordering details if the business contract does not guarantee that order.

## 6. Constructor Injection Protects Initialization State

An object can run into problems if it is instantiated first and configured with dependencies later via setters:

```java
final class ReportService {
    private ReportRepository repository;

    void setRepository(ReportRepository repository) {
        this.repository = repository;
    }

    Report load(String id) {
        return repository.find(id); // May be null if the setter was forgotten.
    }
}
```

Between the moment the default constructor finishes and the setter is called, `ReportService` exists but is not ready. If the object is shared or an initialization path forgets to call the setter, the error only surfaces at runtime.

Constructor injection supplies required dependencies at creation time:

```java
final class ReportService {
    private final ReportRepository repository;

    ReportService(ReportRepository repository) {
        this.repository = Objects.requireNonNull(repository);
    }

    Report load(String id) {
        return repository.find(id);
    }
}
```

Once the constructor returns, the object already has its repository. This simplifies initialization invariants and permits using `final`.

## 7. Which Dependencies Should Go into the Constructor?

The constructor should receive collaborators that the object needs throughout its lifecycle. Do not pass every per-operation input into the constructor.

| Kind of data | Appropriate supply mechanism | Example |
|---|---|---|
| Required, long-lived dependency | Constructor injection | Repository, gateway, policy |
| Data that varies per call | Method parameter | `PlaceOrderCommand`, `RequestContext` |
| Fixed configuration of the object | Constructor or immutable config object | Retry policy, endpoint, default locale |
| Genuinely optional dependency | Setter/factory or no-op implementation | Optional telemetry if business rules permit |
| Short-lived resource | Factory/provider or per-operation parameter | Transaction, file handle, request-scoped object |

If a constructor has too many parameters, that may indicate the class has multiple responsibilities or dependencies spanning unrelated concerns. Review cohesion and boundaries before bundling everything into a generic `ServiceDependencies` object.

## 8. Object Lifecycles in Plain Java

Without a DI container, lifecycles are determined by the code that initializes and owns the object graph. You must know how many times an object is created, who holds references to it, and when resources must be released.

- **Application-scoped:** created once at application startup, e.g., stateless services or thread-safe clients.
- **Request-scoped:** created per request or task; do not store request data in mutable singletons.
- **Transient:** created fresh as needed, such as a builder or short-lived processing object.
- **Resource-owning:** objects owning files, connections, or executors should expose a `close()` method and be managed by an owner with a clear lifecycle.

Java does not automatically call `close()` on an object simply because it is no longer referenced. If the object graph holds off-heap resources, the composition root or a lifecycle owner must close them when the application shuts down.

Do not inject a short-lived object into a singleton and retain it beyond its valid lifecycle. For per-request dependencies, create the service per request, use a factory/provider, or pass context and collaborators at the method level depending on the need.

## 9. Handling Optional Dependencies

Constructor injection should be the default choice for required dependencies. For optional dependencies, specify the behavior when they are absent.

For example, if auditing is merely supplemental telemetry and the use case remains valid without recording audit entries, a no-op implementation can be supplied:

```java
interface AuditSink {
    void record(String action, String subjectId);
}

final class NoOpAuditSink implements AuditSink {
    @Override
    public void record(String action, String subjectId) {
        // Intentionally do not record.
    }
}
```

The composition root always passes an `AuditSink`, either a real implementation or a no-op. The service does not have to check for null on every use. However, if auditing is a mandatory compliance requirement, never silently use a no-op; require a real implementation and fail fast if configuration is missing.

## 10. Avoiding Constructor Dependency Cycles

Suppose `OrderService` needs `CustomerService`, and `CustomerService` also needs `OrderService`. When both only have constructors taking the other object, the object graph cannot be constructed directly:

```text
OrderService needs CustomerService
CustomerService needs OrderService
```

This is usually a sign that responsibilities or contracts have not been separated properly. Do not convert one dependency to a setter just to bypass initialization errors. Consider:

1. Extracting shared rules into a domain service or policy with an independent responsibility.
2. Having a third application service coordinate both capabilities if a use case genuinely needs both.
3. Using events when one side only needs to notify that something happened rather than calling back directly.
4. Narrowing interfaces so each side depends only on the behavior it needs.

Constructor injection exposes dependency cycles right when designing the object graph, making architectural issues easier to catch.

## 11. Package Structure and Dependency Direction

A common organization places ports near the business module that uses them and adapters in infrastructure packages:

```text
com.example.orders
  PlaceOrderService.java
  OrderRepository.java       // port
  PaymentGateway.java        // port
  Order.java

com.example.infrastructure.persistence
  JdbcOrderRepository.java   // implements OrderRepository

com.example.infrastructure.payment
  AcmePaymentAdapter.java    // implements PaymentGateway

com.example.bootstrap
  Application.java           // composition root
```

Package names are only examples. What matters is that the business module defines contracts according to its needs, and the infrastructure module implements those contracts. Avoid letting business ports import JDBC or payment SDK types, because that makes abstractions depend on details.

## 12. Does Constructor Injection Require an Interface for Every Dependency?

No. DI and interfaces are two distinct decisions. You can inject a concrete class if that class is stable, has clear behavior, and does not tie the consumer to volatile details. Interfaces are useful when they establish a meaningful boundary, allow swapping implementations, or help test a dependency with external effects.

Do not create a one-to-one interface for every class just to increase abstraction count. Prioritize interfaces at boundaries that can vary independently: databases, external services, clocks, filesystems, message publishers, or policies with multiple variants.

If a concrete class is a value object or pure helper, direct constructor injection may suffice. The goal is to make dependencies explicit and reduce cascading coupling, not to eliminate every relationship between classes.

## 13. Common Mistakes When Using Plain DI

| Mistake | Consequence | Remedy |
|---|---|---|
| Service calls `new` on infrastructure adapters | Consumer is tied to a concrete implementation | Create implementations in the composition root and inject them |
| Injecting a concrete class despite multiple implementations | Hard to swap technologies or test independently | Define a port based on consumer needs |
| Not checking required dependencies for null | Errors surface late when calling methods | Use `Objects.requireNonNull` in the constructor |
| Using setters for core dependencies | Object can exist in an incomplete initialization state | Use constructors and `final` fields |
| Passing the container into services | Dependencies are hidden behind a service locator | Pass the required collaborators directly |
| Overly long constructors | Class may have multiple responsibilities | Split use cases or review cohesion |
| Creating an interface for every class | Adds indirection with no benefit | Only create abstractions at meaningful boundaries |
| Not managing resource lifecycles | Connections/files/clients may leak or close at the wrong time | Establish an owner and lifecycle cleanup |
| Constructor dependency cycles | Object graph cannot be assembled cleanly | Split responsibilities or change contracts |

## 14. Process for Applying Constructor Injection in a Project

1. **Identify the class's responsibility.** Clearly state the use case or role the class takes on.
2. **List required collaborators.** Include only dependencies needed by the object's primary operations.
3. **Choose appropriate contracts.** Use business-need interfaces when implementations need isolation.
4. **Write a clear constructor.** Accept dependencies via parameters, check for null, and assign to `private final` fields.
5. **Keep implementation instantiation at the edge.** Use `main`, a factory, or a bootstrap class as the composition root.
6. **Build the production object graph.** Wire adapters, repositories, gateways, and services by environment.
7. **Build a separate object graph for tests.** Pass fakes/stubs to verify policies without real infrastructure.
8. **Check lifecycles.** Determine who closes resources and whether dependency scopes match the consumer.
9. **Review dependency direction.** Ensure business modules do not import implementation types merely to instantiate objects.

## 15. Self-Assessment Checklist

- Are required dependencies passed through the constructor?
- Does the constructor validate against null and leave the object in a valid state?
- Can dependency fields be `private final`?
- Does the service avoid instantiating adapters, repositories, or infrastructure clients itself?
- Do interfaces express consumer needs and avoid vendor/ORM types?
- Does the composition root centralize implementation selection and wiring?
- Can unit tests pass fakes without starting a database or network?
- Is per-request data passed via method parameters rather than stored in singletons?
- Do dependency lifecycles and resources have clear owners?
- Are there dependency cycles or oversized constructors that call for reviewing responsibilities?

## Conclusion

In plain Java, constructor injection requires only constructors, appropriate interfaces or classes, and a place to assemble the object graph. Required dependencies are supplied at object creation, stored in `private final` fields, and validated early. The composition root creates concrete implementations and passes them through the contracts services need. As a result, business logic does not instantiate infrastructure itself, can be tested with fakes, and is less affected when implementations change. Spring's DI container can automate this wiring process, but understanding and mastering manual assembly keeps dependency design clear even without a framework.
