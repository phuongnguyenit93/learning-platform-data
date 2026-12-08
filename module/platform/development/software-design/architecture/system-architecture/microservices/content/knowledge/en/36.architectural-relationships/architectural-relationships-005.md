# Applying Hexagonal, Clean, and Onion Architecture Inside Each Microservice

Microservices partition a system into services with relatively independent business responsibilities and lifecycles. However, splitting an application into multiple services does not automatically make the code inside each service easy to maintain. A service can still become tightly coupled to Spring MVC, JPA, a database schema, a message broker, or an external provider. When a framework or storage mechanism changes, business logic must change alongside it; when testing, teams have to spin up heavy infrastructure just to verify a simple rule.

**Hexagonal Architecture, Clean Architecture, and Onion Architecture** are three approaches to organizing source code so the business core remains independent of technical details. All three emphasize inward-pointing dependencies, using abstractions to shield the domain/application from frameworks and infrastructure. They have different terminology and points of emphasis, yet they can be combined inside a Microservice when boundaries are clearly defined.

This article focuses on applying these ideas **inside each service** using Java and Spring: Order Service, Inventory Service, or Payment Service can each own its own domain model, use cases, communication ports, and adapters. APIs, databases, and brokers are external details; they must not dictate the core business structure.

This lesson belongs to the **Architectural Relationships** group under the Microservices system architecture topic.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain Hexagonal, Clean, and Onion Architecture along with their commonalities and differences.
- Distinguish domain, application/use case, port, adapter, and infrastructure.
- Understand the dependency rule and why source code dependencies must point inward.
- Design inbound ports, outbound ports, and adapters for a Java Microservice.
- Organize Spring Boot packages so the domain does not depend on Spring/JPA/Web.
- Place transaction boundaries properly in application use cases and persistence adapters.
- Test domain/use cases without booting a database or web server.
- Apply the architecture to REST, messaging, scheduled jobs, and external integrations.
- Recognize anti-patterns such as pass-through service layers, redundant interfaces, anemic domains, and framework leakage.
- Choose an appropriate level of abstraction, avoiding turning architecture into layers of ceremony.
- Refactor an existing service incrementally without a full rewrite.

## 2. Why Does a Microservice Need Internal Architecture?

Suppose Order Service handles order creation. A controller receives JSON, calls a JPA repository, updates state, and makes an HTTP call to Payment. If everything sits in one class:

~~~text
OrderController
  |
  +--> validate request
  +--> calculate total
  +--> query database
  +--> reserve inventory
  +--> call payment gateway
  +--> update order
  +--> publish event
~~~

This class is responsible for HTTP, business rules, persistence, network integration, and messaging. Swapping frameworks makes testing difficult; adding a Kafka consumer risks duplicating logic; when Payment times out, business-state handling gets tangled with HTTP code.

An organization with clear boundaries:

~~~text
REST Controller ----+
                    |
Message Listener ---+--> Application Use Case
                    |          |
Scheduled Job ------+          v
                               Domain
                                  |
                                  v
                           Outbound Ports
                                  |
                    +-------------+-------------+
                    |             |             |
                JPA Adapter   HTTP Adapter   Broker Adapter
                    |             |             |
                 Database    External API    Message Broker
~~~

Adapters translate protocols and technologies. Use cases coordinate work; the domain protects business rules. If GraphQL, a Kafka consumer, or a batch job is added later, it can invoke the same use case rather than rewriting logic.

## 3. What Do the Three Architectures Have in Common?

### 3.1. Hexagonal Architecture

Hexagonal Architecture, also called Ports and Adapters, models an application as a core that interacts with the outside world through **ports**. Adapters implement concrete connections: REST, CLI, message listeners, JPA, HTTP clients, or file systems.

The hexagon is merely a visual metaphor for multiple interaction directions; it does not mean an application must have exactly six interfaces.

~~~text
               REST Controller
                     |
                     v
              Inbound Port
                     |
       +---------------------------+
       |      Application Core     |
       |       Domain Model        |
       |       Use Cases           |
       +---------------------------+
          |          |          |
          v          v          v
       DB Port    Payment Port  Event Port
          |          |          |
          v          v          v
       JPA Adapter HTTP Adapter Broker Adapter
          |          |          |
          v          v          v
       Database   Payment API  Message Broker
~~~

Key ideas:

- The core defines the capabilities it needs from the outside through ports.
- Adapters convert requests/responses or messages to and from internal models.
- Adapters can be swapped without the domain knowing the implementation.
- Multiple adapters can invoke the same inbound port.

### 3.2. Clean Architecture

Clean Architecture describes concentric rings/layers. Source code dependencies must point toward the center. Outer layers know about inner layers; inner layers know nothing about frameworks, databases, or UIs.

~~~text
+---------------------------------------------+
| Frameworks & Drivers                        |
| Spring MVC, JPA, Kafka, DB, HTTP clients     |
|   +-------------------------------------+   |
|   | Interface Adapters                   |   |
|   | Controllers, Presenters, Gateways    |   |
|   |   +-----------------------------+   |   |
|   |   | Application Business Rules  |   |   |
|   |   | Use Cases                   |   |   |
|   |   |   +---------------------+   |   |   |
|   |   |   | Enterprise Rules    |   |   |   |
|   |   |   | Entities / Domain   |   |   |   |
|   |   |   +---------------------+   |   |   |
|   |   +-----------------------------+   |   |
|   +-------------------------------------+   |
+---------------------------------------------+
       Dependencies point toward the center
~~~

Names may vary across references and implementations. What matters is that business rules do not depend on external details; interface adapters convert between external formats and use-case/domain models.

### 3.3. Onion Architecture

Onion Architecture places the domain model at the center. Surrounding rings contain domain services, application services, interfaces, and infrastructure. Dependencies point toward the core; the domain knows nothing about persistence, UI, or frameworks.

~~~text
+------------------------------------------+
| Infrastructure                           |
| Spring, JPA, REST, Broker, External APIs |
|   +----------------------------------+   |
|   | Application Services              |   |
|   | Use cases / coordination           |   |
|   |   +--------------------------+     |   |
|   |   | Domain Services          |     |   |
|   |   | Domain Model / Entities  |     |   |
|   |   | Value Objects            |     |   |
|   |   +--------------------------+     |   |
|   +----------------------------------+   |
+------------------------------------------+
       Source dependencies point inward
~~~

Onion typically emphasizes the domain model and domain behavior at the center. Application services coordinate use cases, while infrastructure sits at the outermost layer.

## 4. Comparing Hexagonal, Clean, and Onion

| Aspect | Hexagonal | Clean | Onion |
|---|---|---|---|
| Primary metaphor | Core, ports, and adapters | Concentric rings/layers | Layers wrapping the domain |
| Emphasis | Communicating via ports, swappable adapters | Dependency rule, use cases, and boundaries | Domain model at the center |
| Core | Application/domain core | Entities and use cases | Domain model/domain services |
| Integration | Ports implemented by adapters | Interface adapters/gateways | Interfaces/repositories in inner rings, implementations outside |
| Frameworks | External adapters/drivers | Frameworks & drivers in outermost ring | Infrastructure in outermost ring |
| Goal | Core independent of specific protocols | Business rules independent of details | Domain independent of infrastructure |
| Shared principles | Dependency inversion, testability, separation | Dependency inversion, testability, separation | Dependency inversion, testability, separation |

There is no rule requiring you to pick one of the three and forbid the other two. A service can use Hexagonal ports/adapters, organize packages along Clean layers, and center the domain following Onion principles.

**What to avoid is mixing terminology without enforcing a clear dependency rule.** If Domain imports Spring Data JPA, or use cases depend directly on `RestClient`, the service remains coupled regardless of packages named `domain`, `application`, and `infrastructure`.

## 5. The Dependency Rule: The Most Important Principle

The core rule: **source code dependencies point from outside to inside**.

- Controllers know about use cases/inbound ports.
- Use cases know about the domain model and outbound ports.
- The domain knows nothing about Controllers, JPA, Spring, Kafka, or HTTP.
- Persistence adapters know about domain/application ports to implement them.
- HTTP adapters know about outbound ports to call external systems.
- Frameworks are used in the composition root to wire components together.

~~~text
Outer layer ---> Inner layer

REST Adapter ---> Application Port
JPA Adapter  ---> Repository Port
HTTP Adapter ---> Payment Port

Domain -X-> Spring/JPA/HTTP/Kafka
~~~

Arrows indicate source code dependency direction. Runtime data flows in both directions: a use case calls an outbound port and the adapter executes the external call. That does not reverse source code dependencies.

### 5.1. Dependency Inversion Principle

The Dependency Inversion Principle (DIP) states that high-level modules should not depend directly on low-level modules; both should depend on abstractions. Abstractions should not depend on details; details should depend on abstractions.

In our example:

- The Order use case needs to check or reserve stock.
- It defines `InventoryPort` with the methods it requires.
- An HTTP adapter implements the port by calling Inventory Service.
- Tests can swap the adapter for a fake implementation.

Order does not need to know about HTTP clients, URLs, headers, serialization, or Spring Cloud.

### 5.2. Creating an Interface Does Not Automatically Mean DIP

If an interface simply mirrors a single implementation class without establishing a meaningful boundary, it only adds boilerplate. Ports should express application/domain needs and live on the side owning that need. Adapters are implementation details.

## 6. Running Example: Order Service

Suppose Order Service has a `PlaceOrder` use case:

1. Receive an order placement request.
2. Validate data and calculate total using a trusted pricing snapshot.
3. Save a `PENDING` order.
4. Send a reservation request to Inventory.
5. Request Payment authorization.
6. Confirm or cancel the order based on outcomes.
7. Emit events for consumers.

To focus on internal service architecture, this example depicts Order Service as a standalone application. Inventory and Payment remain independent services with their own databases and contracts. Order does not access their databases.

### 6.1. Package Structure

~~~text
order-service/
  src/main/java/com/example/order/
    OrderApplication.java

    domain/
      model/
        Order.java
        OrderId.java
        OrderLine.java
        Money.java
        OrderStatus.java
      service/
        OrderPricingPolicy.java
      event/
        OrderPlaced.java

    application/
      port/
        in/
          PlaceOrderUseCase.java
          GetOrderUseCase.java
        out/
          OrderRepository.java
          InventoryPort.java
          PaymentPort.java
          OrderEventPublisher.java
      command/
        PlaceOrderCommand.java
      result/
        PlaceOrderResult.java
      service/
        PlaceOrderService.java

    adapter/
      in/
        web/
          OrderController.java
          PlaceOrderRequest.java
          OrderResponse.java
        messaging/
          OrderCommandListener.java
      out/
        persistence/
          JpaOrderRepositoryAdapter.java
          OrderJpaEntity.java
          SpringDataOrderRepository.java
        inventory/
          InventoryHttpAdapter.java
        payment/
          PaymentHttpAdapter.java
        messaging/
          OutboxOrderEventPublisher.java

    config/
      OrderConfiguration.java
~~~

This structure expresses Hexagonal clearly:

- `adapter/in` holds inbound adapters.
- `application/port/in` holds use cases invoked from outside.
- `application/port/out` holds capabilities needed by the application.
- `adapter/out` holds outbound adapters.
- `domain` holds models and business rules.

Packages can be named `core`, `usecase`, `infrastructure`, or follow project conventions. Avoid creating excessive empty packages merely to match a diagram.

## 7. Pure Java Domain Model

The domain model holds business rules and invariants. For example:

~~~java
public enum OrderStatus {
    PENDING,
    CONFIRMED,
    CANCELLED
}
~~~

~~~java
public record OrderId(String value) {
    public OrderId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Order ID is required");
        }
    }
}
~~~

~~~java
public record Money(long amountMinor, String currency) {
    public Money {
        if (amountMinor < 0) {
            throw new IllegalArgumentException("Amount cannot be negative");
        }
        if (currency == null || currency.isBlank()) {
            throw new IllegalArgumentException("Currency is required");
        }
    }

    public Money add(Money other) {
        if (!currency.equals(other.currency)) {
            throw new IllegalArgumentException("Currency mismatch");
        }
        return new Money(
            Math.addExact(amountMinor, other.amountMinor),
            currency
        );
    }
}
~~~

~~~java
public record OrderLine(
    String sku,
    int quantity,
    Money unitPrice
) {
    public OrderLine {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("SKU is required");
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }
    }

    public Money subtotal() {
        return new Money(
            Math.multiplyExact(unitPrice.amountMinor(), quantity),
            unitPrice.currency()
        );
    }
}
~~~

The `Order` aggregate protects its rules:

~~~java
public final class Order {
    private final OrderId id;
    private final String customerId;
    private final List<OrderLine> lines;
    private final Money total;
    private OrderStatus status;

    private Order(
            OrderId id,
            String customerId,
            List<OrderLine> lines,
            Money total,
            OrderStatus status) {
        this.id = id;
        this.customerId = customerId;
        this.lines = List.copyOf(lines);
        this.total = total;
        this.status = status;
    }

    public static Order pending(
            OrderId id,
            String customerId,
            List<OrderLine> lines) {

        if (customerId == null || customerId.isBlank()) {
            throw new IllegalArgumentException("Customer is required");
        }
        if (lines == null || lines.isEmpty()) {
            throw new IllegalArgumentException("Order must contain items");
        }

        Money total = lines.stream()
            .map(OrderLine::subtotal)
            .reduce((left, right) -> left.add(right))
            .orElseThrow();

        return new Order(
            id, customerId, lines, total, OrderStatus.PENDING
        );
    }

    public void confirm() {
        if (status != OrderStatus.PENDING) {
            throw new IllegalStateException(
                "Only pending orders can be confirmed"
            );
        }
        status = OrderStatus.CONFIRMED;
    }

    public void cancel() {
        if (status == OrderStatus.CONFIRMED) {
            throw new IllegalStateException(
                "Confirmed order requires cancellation workflow"
            );
        }
        if (status == OrderStatus.CANCELLED) {
            return;
        }
        status = OrderStatus.CANCELLED;
    }

    public OrderId id() { return id; }
    public String customerId() { return customerId; }
    public List<OrderLine> lines() { return lines; }
    public Money total() { return total; }
    public OrderStatus status() { return status; }
}
~~~

This is an illustrative domain model. A real application must define currency policies, price snapshots, taxes, discounts, shipments, and detailed transitions. The domain imports no JPA annotations or Spring stereotypes.

### 7.1. Why Not Put `@Entity` Directly in the Domain?

Some projects use JPA entities directly as domain models to reduce mapping code. That is a valid trade-off if the team accepts framework coupling and designs entities to enforce invariants. However, if the goal is an independent domain per Hexagonal/Clean/Onion, separate persistence representations from the domain model.

There is no single mandatory rule for every application; what matters is being explicit about which coupling the team accepts and how it affects testability and refactoring.

## 8. Inbound Port: Application Use Cases

Inbound ports describe behavior the application exposes to the outside. REST controllers, message listeners, or scheduled jobs can all invoke the same use case.

~~~java
public interface PlaceOrderUseCase {
    PlaceOrderResult execute(PlaceOrderCommand command);
}
~~~

The command is an application data type:

~~~java
public record PlaceOrderCommand(
    String customerId,
    List<PlaceOrderLineCommand> lines
) {}

public record PlaceOrderLineCommand(
    String sku,
    int quantity,
    long unitPriceMinor,
    String currency
) {}
~~~

The result also belongs to the application boundary:

~~~java
public record PlaceOrderResult(
    String orderId,
    String status,
    long totalMinor,
    String currency
) {}
~~~

Commands do not have to match request JSON. The controller maps API DTOs to commands; a message listener can map a different event/command into the same use case. This keeps the application independent of REST.

### 8.1. Use Cases Are Not Controllers

Controllers handle HTTP concerns such as paths, headers, status codes, format validation, and serialization. Use cases handle business behavior. If a controller calculates totals, calls repositories, and orchestrates Payment, the application boundary is broken.

## 9. Outbound Ports: Capabilities the Application Needs

The Order use case needs to persist orders and may call Inventory/Payment:

~~~java
public interface OrderRepository {
    Optional<Order> findById(OrderId id);
    Optional<Order> findByIdempotencyKey(String key);
    void save(Order order);
}
~~~

~~~java
public interface InventoryPort {
    ReservationResult reserve(
        ReserveInventoryRequest request
    );
}
~~~

~~~java
public interface PaymentPort {
    AuthorizationResult authorize(
        AuthorizePaymentRequest request
    );
}
~~~

~~~java
public interface OrderEventPublisher {
    void publish(OrderPlaced event);
}
~~~

Types like `ReserveInventoryRequest`, `AuthorizationResult`, and event contracts must be defined cleanly at the application/contract boundary. Avoid leaking HTTP client classes or external service internal DTOs into the domain.

### 9.1. Ports Are Owned by the Consumer

Order needs the stock-reservation capability, so Order defines the interface tailored to its needs. The Inventory adapter implements it. This prevents Order from being forced to depend on Inventory's object model or SDK.

If the interface is placed in a provider-controlled shared library forcing all consumers to upgrade together, the benefits of dependency inversion can be lost.

## 10. Application Service Orchestrating Use Cases

Simple example:

~~~java
@Service
public class PlaceOrderService implements PlaceOrderUseCase {
    private final OrderRepository orders;
    private final OrderIdGenerator ids;

    public PlaceOrderService(
            OrderRepository orders,
            OrderIdGenerator ids) {
        this.orders = orders;
        this.ids = ids;
    }

    @Override
    @Transactional
    public PlaceOrderResult execute(PlaceOrderCommand command) {
        Order order = Order.pending(
            ids.next(),
            command.customerId(),
            command.lines().stream()
                .map(line -> new OrderLine(
                    line.sku(),
                    line.quantity(),
                    new Money(
                        line.unitPriceMinor(),
                        line.currency()
                    )
                ))
                .toList()
        );

        orders.save(order);

        return new PlaceOrderResult(
            order.id().value(),
            order.status().name(),
            order.total().amountMinor(),
            order.total().currency()
        );
    }
}
~~~

This example only creates the Order in a local transaction. Once Inventory/Payment are involved, design explicit workflows and transaction boundaries. Never hold a database transaction open while awaiting HTTP requests to other services. A suitable approach is saving the order/saga/outbox together and dispatching commands after commit, or using asynchronous orchestration.

### 10.1. Application Services vs. Domain Services

Application services orchestrate use cases: load aggregates, invoke domain behavior, save changes, and interact through ports. Domain services contain business rules that do not naturally belong to a specific entity or value object.

Do not push all business logic into the application service as a script calling repositories repeatedly; likewise, do not place HTTP/broker orchestration inside domain services.

## 11. Inbound Adapter: REST Controller

The controller translates HTTP requests into application commands:

~~~java
@RestController
@RequestMapping("/api/v1/orders")
class OrderController {
    private final PlaceOrderUseCase placeOrder;

    OrderController(PlaceOrderUseCase placeOrder) {
        this.placeOrder = placeOrder;
    }

    @PostMapping
    ResponseEntity<OrderResponse> create(
            @Valid @RequestBody PlaceOrderRequest request) {

        PlaceOrderResult result = placeOrder.execute(
            new PlaceOrderCommand(
                request.customerId(),
                request.items().stream()
                    .map(item -> new PlaceOrderLineCommand(
                        item.sku(),
                        item.quantity(),
                        item.unitPriceMinor(),
                        item.currency()
                    ))
                    .toList()
            )
        );

        return ResponseEntity.status(HttpStatus.CREATED)
            .body(new OrderResponse(
                result.orderId(),
                result.status(),
                result.totalMinor(),
                result.currency()
            ));
    }
}
~~~

Request/response DTOs belong to `adapter/web`:

~~~java
public record PlaceOrderRequest(
    String customerId,
    List<PlaceOrderItemRequest> items
) {}

public record PlaceOrderItemRequest(
    String sku,
    int quantity,
    long unitPriceMinor,
    String currency
) {}

public record OrderResponse(
    String orderId,
    String status,
    long totalMinor,
    String currency
) {}
~~~

In a real commerce app, unit prices must not be trusted from the client; the example retains this field solely to illustrate mapping. The API adapter should fetch verified prices from a Pricing/Catalog capability or accept backend-signed/verified snapshots.

### 11.1. One Use Case with Multiple Inbound Adapters

~~~text
REST Controller -------+
Kafka Command Listener -+--> PlaceOrderUseCase
Admin CLI --------------+
Scheduled Job ----------+
~~~

Each adapter handles its own format and authentication while invoking the same application behavior. Do not create a new use case merely because input arrives from Kafka instead of HTTP if the business meaning is identical.

## 12. Outbound Adapter: JPA Persistence

Domain repository port:

~~~java
public interface OrderRepository {
    Optional<Order> findById(OrderId id);
    void save(Order order);
}
~~~

Adapter using Spring Data JPA:

~~~java
interface SpringDataOrderRepository
        extends JpaRepository<OrderJpaEntity, String> {
}
~~~

Persistence entity:

~~~java
@Entity
@Table(name = "orders")
class OrderJpaEntity {
    @Id
    private String id;

    private String customerId;

    @Enumerated(EnumType.STRING)
    private OrderStatus status;

    private long totalMinor;

    private String currency;

    protected OrderJpaEntity() {}

    static OrderJpaEntity fromDomain(Order order) {
        OrderJpaEntity entity = new OrderJpaEntity();
        entity.id = order.id().value();
        entity.customerId = order.customerId();
        entity.status = order.status();
        entity.totalMinor = order.total().amountMinor();
        entity.currency = order.total().currency();
        return entity;
    }

    Order toDomain() {
        // Reconstruct the aggregate using persisted state.
        // The real mapper must also load order lines and versions.
        return Order.reconstitute(
            new OrderId(id),
            customerId,
            status,
            new Money(totalMinor, currency)
        );
    }
}
~~~

Adapter:

~~~java
@Repository
class JpaOrderRepositoryAdapter implements OrderRepository {
    private final SpringDataOrderRepository repository;

    JpaOrderRepositoryAdapter(SpringDataOrderRepository repository) {
        this.repository = repository;
    }

    @Override
    public Optional<Order> findById(OrderId id) {
        return repository.findById(id.value())
            .map(OrderJpaEntity::toDomain);
    }

    @Override
    public void save(Order order) {
        repository.save(OrderJpaEntity.fromDomain(order));
    }
}
~~~

These mappings are illustrative; a `reconstitute` method must be designed in the domain and the persistence mapper must save/load the entire aggregate, including order lines, version, and required fields. Never expose Spring Data repositories outside the adapter.

### 12.1. Is Mapping Always Necessary?

Mapping between domain and persistence adds code, yet allows changing schemas/ORMs without leaking details into the domain. If a service is small, its model is simple, and the team accepts coupling, using a JPA entity as the domain entity can be reasonable. Document the trade-off and avoid arbitrarily mixing both styles within the same aggregate.

## 13. Outbound Adapter: HTTP Client to Inventory

Port:

~~~java
public interface InventoryPort {
    ReservationResult reserve(ReserveInventoryRequest request);
}
~~~

Adapter:

~~~java
@Component
class InventoryHttpAdapter implements InventoryPort {
    private final RestClient client;

    InventoryHttpAdapter(RestClient.Builder builder) {
        this.client = builder
            .baseUrl("http://inventory-service")
            .build();
    }

    @Override
    public ReservationResult reserve(ReserveInventoryRequest request) {
        return client.post()
            .uri("/api/v1/reservations")
            .header("Idempotency-Key", request.idempotencyKey())
            .body(request)
            .retrieve()
            .body(ReservationResult.class);
    }
}
~~~

In production, configure connect/read/response timeouts, authentication, error mapping, tracing, bounded retries, and idempotency. The adapter is responsible for translating HTTP errors into stable results or application exceptions. The domain should never handle `RestClientResponseException`.

Base URLs must come from trusted configuration or service discovery, never directly from client input.

## 14. Spring Configuration and Composition Root

Spring dependency injection wires ports to adapters:

~~~java
@Configuration
class OrderConfiguration {
    @Bean
    PlaceOrderUseCase placeOrderUseCase(
            OrderRepository orders,
            OrderIdGenerator ids) {
        return new PlaceOrderService(orders, ids);
    }
}
~~~

If adapters are annotated with `@Component`/`@Repository`, Spring can instantiate beans automatically. Use constructor injection and explicit bean configuration. The **composition root** is where the framework assembles the object graph; the domain should never look up dependencies from `ApplicationContext`.

Do not use static service locators or call `ApplicationContext.getBean()` inside the domain. That hides dependencies and hinders testing.

### 14.1. Package Dependency and Module Enforcement

For larger services, use Java modules, Gradle modules, or ArchUnit to enforce:

- `domain` does not import `adapter`/`infrastructure`.
- `application` does not import web/JPA/broker clients.
- `adapter` can import `application`/`domain`.
- Cross-bounded-context dependencies go through published contracts.

Automated checks help when multiple teams edit code and package conventions risk eroding over time.

## 15. Mapping Hexagonal, Clean, and Onion to Spring Boot

Concepts can map as follows:

| Concept | Example Package | Typical Technology |
|---|---|---|
| Domain/Entities | `domain.model` | Plain Java |
| Domain services | `domain.service` | Plain Java |
| Application/use cases | `application.service` | Java, optionally Spring at boundary |
| Inbound ports | `application.port.in` | Interfaces + commands/results |
| Outbound ports | `application.port.out` | Interfaces |
| Inbound adapters | `adapter.in.web/messaging` | Spring MVC, Kafka listener |
| Outbound adapters | `adapter.out.persistence/http` | Spring Data JPA, RestClient |
| Configuration | `config` | Spring DI/composition root |

This organization aligns with all three styles, though it is not the only valid mapping. Clean Architecture may name application layers `use cases` and `interface adapters`; Onion may distinguish `application services`/`domain services` differently; Hexagonal emphasizes `ports`/`adapters`.

## 16. Transaction Boundaries: Where Do They Belong?

Transactions should align with **use cases and service-owned data**. For example, `PlaceOrder` persists the order and outbox row within the same Order DB transaction. When calling other services, do not keep that transaction open while waiting on the network.

~~~text
Order Service transaction:
  save Order
  save Saga state
  save Outbox command
  COMMIT
       |
       v
Outbox relay publishes command
       |
       v
Inventory Service transaction
  reserve stock
  save Reservation
  save Outbox event
  COMMIT
~~~

Each service maintains local transactions. Multi-service workflows can use sagas and compensation. Application use cases can be annotated with `@Transactional` at the application service layer; the annotation is a framework concern applied at the boundary to define transaction scope.

### 16.1. Do Not Let Transactions Span Ports

A port may call an external service, yet an Order database transaction should not wrap a slow network call. A timeout will not roll back side effects already committed in Inventory or Payment. Use outboxes, idempotency, and sagas for distributed outcomes.

## 17. Domain Events and Integration Events

Domain events express occurrences inside the domain, such as `OrderConfirmed`. Integration events are contracts published outside the context/service. Their payloads may resemble one another, though they do not have to be the same class.

~~~text
Domain action
    |
    v
Order domain event
    |
    v
Application maps to integration event
    |
    v
Outbox / Broker
~~~

Keep domain events free of Kafka headers or schema registry coupling. Adapters/publishers translate them to integration contracts. This shields the domain from knowing about brokers, partitions, or serialization formats.

### 17.1. Outbox in a Ports-and-Adapters Architecture

An application use case can depend on `OutboxPort` or a similar abstraction; the persistence adapter writes the outbox record in the same transaction as the aggregate. A publisher adapter dispatches messages to the broker. CDC/polling details stay outside the domain.

## 18. Testing Along Architectural Boundaries

A major advantage of Hexagonal/Clean/Onion is testing the domain and use cases without booting the full Spring context.

### 18.1. Domain Unit Tests

~~~java
@Test
void confirmsOnlyPendingOrder() {
    Order order = Order.pending(
        new OrderId("order-1"),
        "customer-1",
        List.of(
            new OrderLine(
                "SKU-1",
                2,
                new Money(1000, "VND")
            )
        )
    );

    order.confirm();

    assertEquals(OrderStatus.CONFIRMED, order.status());
}
~~~

~~~java
@Test
void rejectsEmptyOrder() {
    assertThrows(
        IllegalArgumentException.class,
        () -> Order.pending(
            new OrderId("order-2"),
            "customer-1",
            List.of()
        )
    );
}
~~~

Domain tests require no Spring, database, or broker. That is a good sign business rules can be verified independently.

### 18.2. Application Use Case Tests with Fake Ports

~~~java
final class FakeOrderRepository implements OrderRepository {
    private final Map<String, Order> orders = new HashMap<>();

    @Override
    public Optional<Order> findById(OrderId id) {
        return Optional.ofNullable(orders.get(id.value()));
    }

    @Override
    public void save(Order order) {
        orders.put(order.id().value(), order);
    }
}
~~~

A fake `InventoryPort` can return either a successful reservation or a rejection. Use case tests verify Order handles outcomes accurately without running a real Inventory service.

Do not mock every object just to inflate test counts. Fakes work well when simulating port contracts; integration tests must still verify real adapters.

### 18.3. Adapter Integration Tests

- JPA adapters with Testcontainers or a compatible database.
- REST adapters with MockWebServer/WireMock or an appropriate test server.
- Kafka adapters with a broker test container or embedded test infrastructure.
- JSON/schema serialization tests.
- Security/authentication tests at boundaries.

### 18.4. Architecture Tests

ArchUnit can enforce dependency direction:

~~~java
@AnalyzeClasses(packages = "com.example.order")
class ArchitectureTest {

    @ArchTest
    static final ArchRule domainMustNotDependOnSpring =
        noClasses()
            .that().resideInAPackage("..domain..")
            .should().dependOnClassesThat()
            .resideInAnyPackage(
                "org.springframework..",
                "jakarta.persistence.."
            );

    @ArchTest
    static final ArchRule domainMustNotDependOnAdapters =
        noClasses()
            .that().resideInAPackage("..domain..")
            .should().dependOnClassesThat()
            .resideInAPackage("..adapter..");
}
~~~

Adjust syntax and imports to match your ArchUnit version and project layout. Add rules ensuring `application` does not depend on `adapter` and adapters do not directly access another service's internal packages.

## 19. Testing a Multi-Service Workflow

Domain unit tests cannot prove an entire Order–Inventory–Payment flow. Multiple test layers are needed:

1. Domain tests: Order/Reservation/Payment invariants.
2. Use case tests: coordination based on port outcomes.
3. Adapter tests: HTTP/DB/message mappings.
4. Contract tests: producer/consumer compatibility.
5. Integration tests: services and brokers running together.
6. Workflow tests: saga completion, compensation, duplicates, timeouts.
7. Resilience tests: slow/down dependencies, restarts, backlogs.

Critical cases:

- When Inventory rejects, Payment is not called.
- When Payment declines, reservation is released.
- When Payment times out after the gateway authorized, reconciliation resolves the outcome.
- Outbox publisher restarts still deliver events.
- Duplicate events do not cause duplicate side effects.
- Stale events do not regress Order state.
- Database adapters roll back cleanly when invariants fail.

## 20. When Should Each Architecture Be Used?

### 20.1. Hexagonal Fits Well When

- A service has multiple entry points: REST, messaging, CLI, scheduled jobs.
- A service has multiple outbound dependencies: DBs, brokers, external APIs.
- Adapters need to be swappable or faked in tests.
- The boundary between the core and external technology must be explicit.

### 20.2. Clean Architecture Fits Well When

- Use cases are complex and enterprise rules must be separated from application rules.
- Multiple adapters invoke the same use cases.
- Teams need explicit dependency policies to guard business logic.
- Large projects or multiple teams benefit from a clear layered structure.

### 20.3. Onion Architecture Fits Well When

- The domain model and business invariants hold high value/complexity.
- Domain-centric design is needed with infrastructure kept on the outside.
- Domain services, aggregates, and value objects play central roles.
- Persistence or frameworks may change without disrupting the domain core.

### 20.4. They Can Be Combined

A single service can use:

- Onion to place the domain model at the center.
- Clean to express concentric layers and the dependency rule.
- Hexagonal to define ports and adapters at communication edges.

Do not create three separate layer sets for the three names. A single consistent layout with `domain`, `application`, `ports`, `adapters`, and `infrastructure` suffices to embody all three.

## 21. When Are Heavy Abstraction Layers Unnecessary?

Not every CRUD service needs layers of interfaces, mappers, factories, and packages.

If a service has one simple use case, one database, and minimal rules, a lean layout works:

~~~text
product/
  ProductController
  ProductService
  ProductRepository
  ProductEntity
~~~

Once the domain develops complex rules, multiple inbound/outbound adapters, or independent testability needs, evolve toward:

~~~text
product/
  domain/
  application/
  adapter/
  config/
~~~

Do not create a port for every class merely to follow a template. Abstractions should protect meaningful boundaries: an external dependency, a capability, a contract, or a likely point of variation.

## 22. Common Anti-Patterns

| Anti-pattern | Consequence | Remedy |
|---|---|---|
| Domain importing Spring/JPA | Framework upgrades drag the domain along | Keep domain pure when independence is needed |
| Controllers containing business logic | Hard to reuse from messages/jobs | Invoke inbound use cases |
| Application service just forwarding to repository without clear use cases | Extra layer without real boundary | Name by business behavior |
| Interface for every class | Boilerplate and indirection | Create ports only at meaningful boundaries |
| Domain models with only getters/setters | Business rules leak into services | Move invariants/behavior into aggregates |
| Exposing JPA entities in APIs | Persistence schema becomes public contract | Use DTOs and mapping in adapters |
| Use cases depending on `RestClient` | Application knows HTTP details | Define outbound ports |
| Adapters holding business policies | Logic locked into framework | Move rules to domain/application |
| Shared repositories across services | Breaks data ownership | Each service owns its persistence |
| Using `ApplicationContext` as a service locator | Hidden dependencies, hard to test | Constructor injection |
| Transactions wrapping network calls | Long locks, unrolled-back external effects | Local transactions + sagas/outboxes |
| Three sets of layers for three architectures | Code and conceptual duplication | Combine principles in one structure |
| Over-engineered mappers for small CRUD | Disproportionate maintenance cost | Match abstraction level to complexity |
| Tests relying solely on mocks | Real adapters may fail contracts | Add integration/contract tests |

## 23. Incrementally Refactoring an Existing Service

You do not need a complete rewrite to establish inward dependency direction.

### Step 1 — Pick One Use Case

For example, `PlaceOrder` or `ReserveInventory`. Do not move every package at once.

### Step 2 — Extract Domain Rules

Move invariants—such as positive quantities, confirming only when `PENDING`, and single-currency totals—into the domain model.

### Step 3 — Separate Request/Response DTOs

Stop using JPA entities directly as API contracts. Place mapping inside controllers/adapters.

### Step 4 — Move Orchestration into an Application Use Case

Controllers should only parse/auth/validate input at the boundary and call the use case. The use case coordinates the domain and ports.

### Step 5 — Extract Outbound Dependencies

If the use case calls `RestClient` or Spring Data directly, define an appropriate port and move the implementation into an adapter.

### Step 6 — Set Transaction Boundaries

Keep transactions scoped to the service's own data. Never hold DB transactions open across external service calls.

### Step 7 — Add Tests

Start with domain and use-case tests. Then add adapter integration tests and contract tests.

### Step 8 — Enforce Dependencies

Use code reviews or ArchUnit to prevent `domain`/`application` from importing `adapter`/`infrastructure`.

### Step 9 — Route Other Entry Points

Message listeners, scheduled jobs, or admin endpoints should call the same use case when business behavior matches.

### Step 10 — Evolve Based on Evidence

If an adapter grows complex, split it into its own module. If a service stays simple, keep the structure lean. Architecture should reflect current needs and realistic directions of change.

## 24. Relationship Between Internal Service Architecture and Microservices

Hexagonal/Clean/Onion address **how a single service is organized internally**. They do not decide:

- How many Microservices to create.
- Which bounded contexts belong in which service.
- Whether a service gets a separate database.
- Whether communication uses REST, gRPC, or events.
- System-wide sagas, consistency, or data ownership.
- How infrastructure is deployed, autoscaled, or partitioned.

Those decisions belong to system architecture, domain design, and operations. Nonetheless, a service with an independent core is easier to align with contracts, test, and adapt when external integration changes.

~~~text
Microservice A                  Microservice B
+--------------------+          +--------------------+
| Domain A           |          | Domain B           |
| Application A     |--API---->| Application B     |
| Ports/Adapters A   |          | Ports/Adapters B   |
| Database A         |          | Database B         |
+--------------------+          +--------------------+
~~~

Each service owns its own core and adapters. Never share domain entities or internal repositories across services. Cross-service contracts are public interfaces; internal domain models may differ.

## 25. Example Application: Inventory Service

Inventory has a critical invariant: available stock must never go negative. The domain model can define `reserve` behavior:

~~~java
public final class Stock {
    private final String sku;
    private int available;
    private int reserved;

    public Stock(String sku, int available, int reserved) {
        if (available < 0 || reserved < 0) {
            throw new IllegalArgumentException("Stock cannot be negative");
        }
        this.sku = sku;
        this.available = available;
        this.reserved = reserved;
    }

    public void reserve(int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }
        if (available < quantity) {
            throw new InsufficientStockException(sku);
        }
        available -= quantity;
        reserved += quantity;
    }

    public void release(int quantity) {
        if (quantity <= 0 || reserved < quantity) {
            throw new IllegalStateException("Invalid release quantity");
        }
        reserved -= quantity;
        available += quantity;
    }
}
~~~

Use case:

~~~java
public interface ReserveStockUseCase {
    ReservationResult reserve(ReserveStockCommand command);
}
~~~

Outbound repository port:

~~~java
public interface StockRepository {
    Stock loadForUpdate(String sku);
    void save(Stock stock);
}
~~~

Application service:

~~~java
@Service
class ReserveStockService implements ReserveStockUseCase {
    private final StockRepository stocks;

    ReserveStockService(StockRepository stocks) {
        this.stocks = stocks;
    }

    @Override
    @Transactional
    public ReservationResult reserve(ReserveStockCommand command) {
        Stock stock = stocks.loadForUpdate(command.sku());
        stock.reserve(command.quantity());
        stocks.save(stock);

        return new ReservationResult(
            command.reservationId(),
            command.sku(),
            command.quantity(),
            "RESERVED"
        );
    }
}
~~~

The code above illustrates dependency structure. The repository adapter must enforce appropriate database locking or optimistic versioning so two concurrent requests do not read the same available quantity and overwrite each other. Domain invariants must also be protected at transaction/persistence concurrency levels; Java methods alone do not solve distributed race conditions.

## 26. Example Application: Payment Service

Payment Service can be structured as:

- Domain: `Payment`, `Money`, `PaymentStatus`, `Authorization`, `Refund`.
- Application: `AuthorizePayment`, `CapturePayment`, `VoidAuthorization`, `RefundPayment`.
- Inbound adapters: REST controller, message listener.
- Outbound ports: `PaymentRepository`, `PaymentGateway`, `EventPublisher`.
- Outbound adapters: JPA, gateway HTTP/SDK, outbox/broker.

`PaymentGateway` port:

~~~java
public interface PaymentGateway {
    GatewayAuthorization authorize(AuthorizationRequest request);
    GatewayResult capture(String reference, Money amount);
    GatewayResult voidAuthorization(String reference);
    GatewayResult refund(String reference, Money amount);
}
~~~

The application use case depends on this port without knowing which provider is used. The adapter handles authentication, idempotency headers, timeouts, response mapping, and provider errors.

If the gateway times out after processing an authorization, the domain/application must represent an `UNKNOWN` state and reconcile; never turn every timeout into `DECLINED`. That is business behavior, not an HTTP detail.

## 27. Clean Boundaries with Spring Security

Authentication and authorization typically happen at adapters/boundaries:

- Spring Security filters validate tokens.
- Adapters extract needed principals/claims.
- The application receives explicit actor/tenant context.
- The domain enforces permission-related business rules if they are domain invariants.

Do not let the domain read `SecurityContextHolder` or fetch usernames from thread-locals. That couples the domain to Spring Security and complicates testing. Pass `actorId`/`tenantId` as explicit inputs to use cases.

Nor should all authorization decisions live solely in controllers; resource-ownership rules should be verified inside application/domain layers so they are not bypassed when use cases are called from message listeners or batch jobs.

## 28. Where Does Validation Belong?

Distinguish three kinds:

| Validation Type | Example | Appropriate Layer |
|---|---|---|
| Transport/input shape | Missing JSON field, invalid format | API adapter |
| Application preconditions | Caller authorized for use case, valid idempotency key | Application/boundary |
| Domain invariants | Positive quantity, order cannot confirm twice | Domain |

Do not rely solely on Bean Validation annotations on request DTOs and assume the domain is safe. Use cases may be called from multiple inbound adapters; the domain must guard its critical invariants.

## 29. Configuration and Framework Leakage

Details that commonly leak into the core:

- Spring `Page`/`Pageable`.
- `HttpStatus`/`ResponseEntity`.
- JPA `Page`/`EntityManager`.
- Kafka `ConsumerRecord`.
- Provider-specific SDK responses.
- Framework exceptions.
- Servlet requests/sessions.
- `ApplicationContext` or stateful static utilities.

If a use case accepts Spring Data's `Pageable`, the core already depends on the framework. Define plain-Java `PageRequest`/`PageResult` types and let adapters map to Spring Data. You do not need to avoid every utility library at all costs; just keep external dependencies at intentional boundaries.

### 29.1. The Composition Root Knows the Framework

The Spring Boot main application and configuration classes can know all adapters and beans. That is the role of the composition root: constructing the object graph. The core should never instantiate adapters itself or reach into the framework container.

## 30. Choosing Between REST and Messaging Is Independent of Hexagonal

Hexagonal lets inbound/outbound adapters use any protocol. Choosing REST, gRPC, or message brokers depends on semantics:

| Need | Typically Suitable Option |
|---|---|
| Query needing immediate response | REST/gRPC |
| Command needing immediate outcome | REST/gRPC with timeouts and idempotency |
| Long-running workflow or eventual consistency | Messaging |
| Fan-out to multiple consumers | Event broker |
| Continuous streaming | Streaming protocol/broker |
| Scheduled operations | Scheduler adapter invoking use cases |

Regardless of protocol, application ports express business capabilities while adapters handle transport. Never let REST DTOs become your domain model just because REST was the first inbound adapter.

## 31. Design Questions Before Creating a Port

Before creating an interface, ask:

1. Is this a boundary between the core and an external technology?
2. Who owns this need: the application or the provider?
3. Are multiple implementations or test fakes genuinely valuable?
4. Can the contract be expressed in business language?
5. Does the interface leak adapter DTOs or frameworks?
6. Can the implementation be swapped while keeping the use case unchanged?
7. Is the port overly broad, mixing unrelated capabilities?
8. Does the interface merely duplicate one method without creating a meaningful boundary?

Good ports are focused and express exact needs. For example, Order needs stock reservation—it does not need a 40-method `InventoryService` interface covering all of Inventory's features.

## 32. Checklist for Applying Inside a Microservice

### Domain and Application

- [ ] Domain model contains critical invariants and behavior.
- [ ] Domain does not depend on Spring, JPA, HTTP, or brokers.
- [ ] Application use cases are named after business behaviors.
- [ ] Application coordinates domain and ports.
- [ ] Commands/results do not depend on transport DTOs.
- [ ] Business rules are not embedded inside controllers/adapters.

### Ports and Adapters

- [ ] Inbound ports express service capabilities.
- [ ] Outbound ports express application/domain needs.
- [ ] Ports are defined by the consuming side where appropriate.
- [ ] Adapters handle mapping and protocol/framework concerns.
- [ ] Adapters contain no core business policies.
- [ ] Adapters can be swapped with fakes/test implementations in use-case tests.

### Persistence and Transactions

- [ ] Service owns its database and repositories.
- [ ] Persistence entities do not accidentally become public APIs.
- [ ] Domain/persistence mapping conventions are explicit.
- [ ] Transactions sit at sensible use-case/local boundaries.
- [ ] DB transactions are never held open during network calls.
- [ ] Concurrency control protects invariants under concurrent requests.

### Spring and Operations

- [ ] Spring DI/composition root wires adapters and use cases.
- [ ] No service locator usage inside the domain.
- [ ] Security context is converted into explicit inputs.
- [ ] Timeouts, retries, idempotency, and error mapping sit at proper boundaries.
- [ ] Logs, metrics, tracing, and health checks follow platform conventions.
- [ ] Runbooks, versioning, and migration policies exist.

### Testing and Architecture Enforcement

- [ ] Domain has unit tests needing no Spring context.
- [ ] Application has tests using fake ports.
- [ ] Persistence/HTTP/broker adapters have integration tests.
- [ ] API/event contracts have compatibility tests.
- [ ] Workflow tests cover distributed failures.
- [ ] Architecture tests protect dependency direction where appropriate.

## 33. Practice Exercise A: Class Classification

For Order Service, classify the following components:

- Order aggregate.
- `PlaceOrderUseCase`.
- `PlaceOrderRequest`.
- `OrderController`.
- `OrderRepository` port.
- `JpaOrderRepositoryAdapter`.
- `PaymentGateway` port.
- `ExternalPaymentGatewayAdapter`.
- `SpringDataOrderRepository`.
- `OrderConfirmed` integration event.
- Kafka listener.

Explain whether each belongs to domain, application, inbound adapter, outbound adapter, or contract boundary. State the rationale and dependency direction.

## 34. Practice Exercise B: Refactoring a Coupled Service

Given an existing `OrderService`:

~~~java
@Service
class OrderService {
    private final OrderJpaRepository repository;
    private final RestClient paymentClient;

    OrderService(
            OrderJpaRepository repository,
            RestClient paymentClient) {
        this.repository = repository;
        this.paymentClient = paymentClient;
    }

    @Transactional
    Order create(OrderEntity entity) {
        repository.save(entity);
        paymentClient.post()
            .uri("/payments")
            .body(entity)
            .retrieve()
            .toBodilessEntity();
        return entity.toDomain();
    }
}
~~~

Tasks:

1. Identify framework/database/network coupling.
2. Define `PlaceOrderUseCase` and command/result types.
3. Create a domain `Order` with proper invariants.
4. Define `OrderRepository` and `PaymentPort`.
5. Move JPA/HTTP into adapters.
6. Determine transaction boundaries and avoid holding transactions across Payment calls.
7. Add outbox/saga if the workflow has distributed side effects.
8. Write unit tests for domain/use cases and adapter integration tests.
9. Add architecture rules preventing domain from importing infrastructure.

The starter code is merely an illustrative scenario, not a complete implementation.

## 35. Practice Exercise C: Choosing Architecture for a Small Service

A service has only three CRUD endpoints, one database table, and minimal business rules. The team proposes implementing all 6 layers, 15 ports, and 20 mappers.

Evaluate:

- Which boundaries genuinely need abstraction?
- Is an independent domain model needed, or does a simple entity suffice?
- Which adapters are likely to change?
- Which tests deliver the most value?
- Does the maintenance cost of those interfaces exceed their benefits?
- Can you start lean and evolve as the domain grows complex?

There are no bonus points for layer counts or interface counts. Quality comes from boundaries that make change and testing easier.

## 36. Conclusion

Hexagonal, Clean, and Onion Architecture all aim to **protect the domain and application from external details**. Hexagonal clarifies ports and adapters; Clean emphasizes the dependency rule and use-case/interface-adapter/framework layers; Onion places the domain model at the center with inward dependencies. A Microservice can combine these ideas through a consistent structure of domain, application, inbound/outbound ports, adapters, and infrastructure.

In Java/Spring, Controllers, Spring Data JPA, `RestClient`, and Kafka listeners belong in adapters. Use cases coordinate application behavior. The domain protects invariants and business rules. Outbound ports express capabilities the application needs; adapters handle connections to databases or external services. Spring DI wires everything in the composition root.

You do not need abstractions for every class. Build boundaries only when they shield business logic from external churn, enable meaningful tests, or allow swapping implementations. When dependency directions stay clear, each Microservice can evolve internally with greater independence while inter-service contracts remain stable and verifiable.
