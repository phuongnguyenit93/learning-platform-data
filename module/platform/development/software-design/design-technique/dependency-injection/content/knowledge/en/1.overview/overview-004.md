# Separating Object Graph Construction from Business Execution

In a Java application, a feature rarely operates in isolation. For instance, order processing requires a payment gateway, an order store, and possibly a notification service. Those objects in turn may depend on an HTTP client, configuration, or database connections. The collection of objects along with the dependency relationships among them is called an **object graph**.

A core principle of **Dependency Injection (DI)** is: **business execution code receives pre-assembled collaborating objects; application startup code is responsible for selecting, creating, and wiring those objects together**. This is how Inversion of Control (IoC) is applied to dependency management. We can practice this principle in plain Java without needing a DI container yet.

After this lesson, you will be able to:

- Distinguish the *object graph construction/wiring* phase from the *business execution* phase.
- Identify where to place initialization code (the composition root) and use constructor injection to wire dependencies.
- Understand why this separation makes testing, swapping implementations, and lifecycle management easier.
- Recognize common design mistakes when a business object creates or looks up the services it needs on its own.

## 1. Two Different Jobs Often Mixed into One Class

Suppose there is an order checkout feature. `CheckoutService` needs a `PaymentGateway` to charge money and an `OrderRepository` to save the result.

The following way of writing makes `CheckoutService` decide both **using** and **creating** its dependencies:

~~~java
final class CheckoutService {
    private final PaymentGateway paymentGateway = new DemoPaymentGateway();
    private final OrderRepository orderRepository = new InMemoryOrderRepository();

    // The checkout(...) method will invoke the two objects above.
}
~~~

This snippet illustrates the design issue, not a complete payment implementation. `CheckoutService` knows the concrete implementation classes and is tightly coupled to how they are created. When you want to use a real payment gateway, swap storage, or pass fake objects for testing, you have to modify the business-processing class itself.

Mixing the two responsibilities also leads to other consequences:

- **Scattered configuration:** API endpoints, connection details, and retry policies risk appearing across multiple services.
- **Hard-to-control lifecycles:** multiple places might instantiate expensive clients or connections on their own, even though the application only needs to share a single instance.
- **Late wiring errors:** missing configuration or invalid dependency instantiation may only surface when a user performs a specific action.
- **Tests tied to infrastructure:** a service bound directly to the network or database becomes difficult to test for its own logic.

**Separating responsibilities** means `CheckoutService` only describes *what capabilities it needs* and *how it uses those capabilities*. The application startup layer decides *which implementations to provide*.

## 2. Object Graph, Composition Root, and Business Flow

Consider two phases that differ in timing and responsibility:

| Phase | Questions to answer | Typical tasks |
| --- | --- | --- |
| **Initialization and wiring** | Which implementation to use? Who owns it? Create one or multiple instances? | Read configuration, create adapters, wire dependencies via constructors, decide scope and lifecycle |
| **Business execution** | Given a request, what checks and operations are needed? | Validate input, call collaborators through interfaces, handle results and business rules |

The **composition root** is the centralized place where objects are wired together at the application startup boundary. In a console program, that is usually the `main` method; in a web application, it may be bootstrap code coordinated by the application or framework.

~~~mermaid
flowchart TB
    subgraph Build["Initialization: composition root"]
        Root["main / bootstrap"] -->|"creates"| Gateway["PaymentGateway implementation"]
        Root -->|"creates"| Repo["OrderRepository implementation"]
        Root -->|"constructor injection"| Service["CheckoutService"]
        Gateway -.->|"passed into"| Service
        Repo -.->|"passed into"| Service
    end

    Request["Checkout request"] -->|"calls checkout(order)"| Service
    Service -->|"charge(order)"| Gateway
    Service -->|"save(order, receipt)"| Repo
~~~

The edges in the *initialization* section show who creates and wires objects. The `charge` and `save` calls in the *execution* section show how already-provided objects are used. Distinguishing these two kinds of relationships helps keep wiring code out of the business flow.

**An object graph is transitive.** For example, `CheckoutService` needs `PaymentGateway`; `HttpPaymentGateway` in turn needs `HttpClient`; `HttpClient` may need TLS configuration. The composition root must ensure the entire dependency chain is validly supplied, even though `CheckoutService` only knows the `PaymentGateway` interface.

## 3. Constructor Injection with Plain Java

The example below is a complete Java 17+ program. The `Order` and `Receipt` records represent data; two interfaces define collaboration capabilities; `CheckoutService` does not create `PaymentGateway` or `OrderRepository` itself.

~~~java
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;

record Order(String id, long amountInCents) {}
record Receipt(String transactionId) {}

interface PaymentGateway {
    Receipt charge(Order order);
}

interface OrderRepository {
    void save(Order order, Receipt receipt);
}

// Business layer: receives dependencies from outside.
final class CheckoutService {
    private final PaymentGateway paymentGateway;
    private final OrderRepository orderRepository;

    CheckoutService(
            PaymentGateway paymentGateway,
            OrderRepository orderRepository) {
        this.paymentGateway =
                Objects.requireNonNull(paymentGateway, "paymentGateway");
        this.orderRepository =
                Objects.requireNonNull(orderRepository, "orderRepository");
    }

    Receipt checkout(Order order) {
        if (order == null || order.amountInCents() <= 0) {
            throw new IllegalArgumentException("Amount must be greater than 0");
        }

        Receipt receipt = paymentGateway.charge(order);
        orderRepository.save(order, receipt);
        return receipt;
    }
}

// Simulated adapter to run the example; does NOT charge real money.
final class DemoPaymentGateway implements PaymentGateway {
    @Override
    public Receipt charge(Order order) {
        return new Receipt("demo-" + order.id());
    }
}

// In-memory store to run the example.
final class InMemoryOrderRepository implements OrderRepository {
    private final Map<String, Receipt> receipts = new HashMap<>();

    @Override
    public void save(Order order, Receipt receipt) {
        receipts.put(order.id(), receipt);
    }

    Receipt findReceipt(String orderId) {
        return receipts.get(orderId);
    }
}

// Composition root: selects implementations, creates, and wires the object graph.
public class Main {
    public static void main(String[] args) {
        PaymentGateway gateway = new DemoPaymentGateway();
        InMemoryOrderRepository repository = new InMemoryOrderRepository();

        CheckoutService checkoutService =
                new CheckoutService(gateway, repository);

        Order order = new Order("ORD-001", 125_000);
        Receipt receipt = checkoutService.checkout(order);

        System.out.println(receipt.transactionId());
        System.out.println(
                repository.findReceipt(order.id()).transactionId());
    }
}
~~~

Save the code to `Main.java`, then run:

~~~bash
javac Main.java
java Main
~~~

Sample output:

~~~text
demo-ORD-001
demo-ORD-001
~~~

Notice the clear responsibility boundary:

1. **`Main` creates the objects** `DemoPaymentGateway` and `InMemoryOrderRepository`, then passes them into `CheckoutService`'s constructor. This is when the object graph is wired.
2. **`CheckoutService` uses the objects** through interfaces: validates the amount, calls `charge`, saves the receipt. It does not know where the payment gateway was created.
3. **To swap implementations**, the composition root can pass a different class implementing `PaymentGateway` or `OrderRepository` without modifying the checkout algorithm.

Constructor injection also makes **required** dependencies explicit: creating `CheckoutService` requires providing both objects. Checking for `null` directly in the constructor helps catch wiring errors at initialization time.

In this example, `DemoPaymentGateway` does not call a payment API and `InMemoryOrderRepository` does not write to a database. They merely serve to observe the DI structure. Deploying to a real environment will require adapters with proper behavior, error handling, and data consistency guarantees according to system requirements.

## 4. No DI Container Needed to Practice Inversion of Control

DI is **a way of supplying dependencies** to an object; a DI container is **a tool that can automate** creating, wiring, and managing those dependencies.

In the example above:

- `CheckoutService` declares the contracts it needs via interfaces and its constructor.
- `Main` selects the implementations and provides them.
- Authority over how dependencies are created has moved out of the business class. This is an expression of IoC in object wiring.

Later on, a container can read configuration or metadata to perform a similar wiring step. However, a container does not turn a tightly coupled design into a good one on its own. Understanding and practicing a composition root in plain Java first helps you see what a container is actually doing.

**Not every `new` operator is wrong.** A service can still create short-lived business values, such as `new Order(...)` or a pure data result object. What needs to be separated is selecting, configuring, and managing **collaborating services** that have their own dependencies and lifecycles—especially network clients, repositories, adapters, or other services.

## 5. Testing Business Logic Without Starting Infrastructure

Because `CheckoutService` receives two interfaces via its constructor, we can pass simple fakes to verify behavior. The following example reuses `Order`, `Receipt`, `CheckoutService`, `PaymentGateway`, and `OrderRepository` from `Main.java`.

~~~java
final class FakePaymentGateway implements PaymentGateway {
    int callCount;
    Order chargedOrder;

    @Override
    public Receipt charge(Order order) {
        callCount++;
        chargedOrder = order;
        return new Receipt("fake-transaction");
    }
}

final class RecordingOrderRepository implements OrderRepository {
    Order savedOrder;
    Receipt savedReceipt;

    @Override
    public void save(Order order, Receipt receipt) {
        savedOrder = order;
        savedReceipt = receipt;
    }
}

public class CheckoutServiceTest {
    public static void main(String[] args) {
        FakePaymentGateway gateway = new FakePaymentGateway();
        RecordingOrderRepository repository = new RecordingOrderRepository();
        CheckoutService service = new CheckoutService(gateway, repository);

        Order order = new Order("TEST-001", 50_000);
        Receipt receipt = service.checkout(order);

        if (gateway.callCount != 1
                || !order.equals(gateway.chargedOrder)
                || !order.equals(repository.savedOrder)
                || !receipt.equals(repository.savedReceipt)) {
            throw new AssertionError("Checkout did not invoke dependencies correctly");
        }

        System.out.println("PASS");
    }
}
~~~

Save to `CheckoutServiceTest.java` in the same directory, then run:

~~~bash
javac Main.java CheckoutServiceTest.java
java CheckoutServiceTest
~~~

Output: `PASS`.

The test checks only **the coordination rules of `CheckoutService`**: calling the payment gateway once, passing the right order, and saving the right receipt. No HTTP, database, or DI framework is needed. This is a direct benefit of separating object graph construction from business execution code.

The test above does not prove that a real payment adapter or real repository works correctly. Those components require separate integration tests. At the same time, charging and then saving an order can fail partway through; transaction strategies, idempotency, or compensating actions are business concerns that must be solved independently of DI.

## 6. Scope and Lifecycle Belong to the Wiring Layer

When creating objects at the composition root, we must also decide **how long an instance is used** and **who is responsible for releasing resources**.

| Lifecycle pattern | Suitable example | Points to note |
| --- | --- | --- |
| Shared for the application's lifetime | Stateless services without mutable state, safely shareable clients | Must be thread-safe when accessed concurrently by multiple threads |
| One object per request | Request context or data tied to a single request | Do not retain a request context inside an object that outlives the request |
| Created fresh per operation | A dedicated state accumulator for a single task | Avoid accidentally sharing state between operations |

In plain Java, the composition root can create and pass objects as needed; in larger systems, DI containers typically support similar scopes. **Scope is not an inherent property of an interface**: the same interface can be backed by a shared object or a freshly created object depending on how it is wired.

The `Main` example creates one `InMemoryOrderRepository` and shares it with `CheckoutService`. The `HashMap`-backed version in the lesson is only suitable for a single-threaded console example; if concurrent requests share it, thread safety must be addressed or an appropriate storage implementation substituted.

If a dependency holds resources such as files, sockets, or connections, the place that owns its creation must clearly specify when it is closed. For `AutoCloseable` resources created by the composition root, `try-with-resources` can be used at the corresponding lifecycle boundary. A service should not arbitrarily close a shared object that was merely passed to it for use.

## 7. Coding Patterns That Blur the Boundary

| Sign | Problem | Remedy |
| --- | --- | --- |
| `new ConcreteRepository(...)` or instantiating an HTTP client inside a service | Business logic decides infrastructure implementation | Pass the dependency from the composition root via constructor |
| `ServiceLocator.get(PaymentGateway.class)` inside each method | Dependency is hidden, hard to see when reading the constructor | Declare `PaymentGateway` as a constructor parameter |
| Service receives the DI container and calls `container.get(...)` itself | Service still has to know the wiring mechanism | Use the container only in the bootstrap or configuration layer |
| Every class holds a shared stateful object | Risk of data leakage across requests, concurrency bugs | Choose scope based on actual state and lifecycle |
| Constructor has too many unrelated dependencies | The class may be carrying too many responsibilities | Revisit business boundaries before adding DI machinery |
| Creating a dependency cycle `A → B → A` | Graph is difficult or impossible to construct via constructors | Adjust responsibility division and extract appropriate contracts |

Another subtle mistake is **turning the composition root into a place that executes business logic**. `Main` should create, configure, wire objects, and hand control over to the application layer. It should not calculate fees, confirm orders, or execute rules that `CheckoutService` is supposed to handle.

Nor is it necessary to construct *every* object right at application startup. Some dependencies can be created lazily or on demand. The boundary remains the same: lifecycle-coordinating code handles creation, while business code consumes dependencies through clear contracts.

## 8. How to Refactor an Existing Service

1. **List actual dependencies:** inspect which adapters, repositories, and clients the service creates and what transitive dependencies each object has.
2. **Identify required contracts:** declare interfaces or suitable abstract types at the business boundary; avoid mechanically creating interfaces just to wrap every class.
3. **Move dependencies to the constructor:** pass required objects, store them in `final` fields, and check for `null` as needed.
4. **Create and wire at the composition root:** choose implementations for the runtime environment, configure them, and decide scope/lifecycle here.
5. **Verify with fakes or stubs:** test a business scenario without starting network/database; then test real adapters at the integration level.
6. **Review the boundary:** the business class no longer looks up or instantiates infrastructure; bootstrap code contains no business rules.

### Self-Check

**Scenario A:** `CheckoutService` needs `PaymentGateway` and receives it through its constructor. Inside `checkout()`, the service creates a `Receipt` from the returned data. Does this violate DI?

No. Creating a data value for business processing differs from choosing and instantiating an infrastructure service with an independent lifecycle.

**Scenario B:** A shared `HttpPaymentGateway` has mutable state holding information about the most recently processed order. The composition root creates a single instance for all requests. What problem could happen?

Requests can overwrite each other's state. Either make the adapter safe for sharing or move per-request state into an object with an appropriate scope. DI helps manage lifecycle, but does not automatically guarantee thread safety.

**Scenario C:** Should switching from `DemoPaymentGateway` to `RealPaymentGateway` force modifying `CheckoutService`?

No, provided both classes adhere to the `PaymentGateway` contract and the necessary business conditions. Changes typically belong in the configuration/wiring layer and the corresponding integration tests.

**Rule to keep:** the composition root answers **"How are objects created, connected, and managed?"**; a business service answers **"How do the provided objects collaborate to fulfill a request?"** When these two responsibilities are clear, constructor injection, scope management, and scaling up to a DI container become easy to understand and verify.
