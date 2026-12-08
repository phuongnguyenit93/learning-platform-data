# Hexagonal Architecture: Ports, Adapters, and Boundaries with External Systems

A domain model can be designed very clearly yet quickly become coupled to a web framework, database, message broker, or vendor service if those technologies penetrate directly into the core. When the UI changes, the team must modify business logic; when the database changes, domain rules are affected; when testing, the team must start multiple external systems just to invoke a simple behavior.

**Hexagonal Architecture**, also known as **Ports and Adapters**, is a way of organizing an application so the core remains independent of external actors and technologies. The core defines ports representing how it receives requests and what capabilities it needs from outside. Adapters at the boundary implement those ports using specific protocols and technologies.

In Domain-Driven Design (DDD), this organization helps protect the domain model and the language of the bounded context. It enables the team to change communication, storage, or integration mechanisms without rewriting core business rules. This lesson presents the concept, components, dependency flow, Java examples, testing, and decisions to consider when applying it.

## 1. The Problem Hexagonal Architecture Solves

Imagine an ordering application initially built with a web framework and a relational database. Controllers receive HTTP requests, validate data, calculate totals, check inventory, save orders, and call a payment gateway. Over time, the team adds an admin interface, order processing via a message queue, and a scheduled job to expire orders automatically.

If every path directly calls controllers, ORMs, SDKs, and vendor APIs, business logic becomes scattered across many places. Several issues can arise:

- Order confirmation rules are duplicated across REST controllers, consumers, and background jobs.
- Domain entities extend ORM classes or carry persistence framework annotations.
- Domain services directly call HTTP clients or payment SDKs.
- Testing a single rule requires standing up a database, message broker, and external services.
- Changing protocols from REST to messaging or switching vendors forces changes to the core.
- A bug in a framework or external system leaks into business logic.

The root problem is inverted dependencies: the business logic serving the organization depends on how a specific technology works. Hexagonal architecture puts the core at the center and requires external details to adapt to it.

## 2. Core Idea: The Core and the Boundary

In hexagonal architecture, the hexagon is merely an illustration. It emphasizes that an application can have many types of communication and many adapters around it, not literally six components or six ports.

The core contains application capabilities and business rules that must be protected. Outside are the actors and technologies that can interact with the core, for example:

- Users via a web UI or mobile app.
- Other systems calling a REST API or GraphQL.
- A message broker delivering events or commands.
- A scheduler triggering tasks on a schedule.
- A database storing and retrieving state.
- Payment, shipping, or identity services provided externally.
- Command-line tools or test suites directly invoking use cases.

These actors do not need to know how the core is organized. They communicate through clearly defined ports. The core likewise does not need to know details of HTTP, SQL, JSON, Kafka, or vendor SDKs.

```text
        REST / Web UI        Message Consumer       Scheduler
              \                    |                   /
               \                   |                  /
                v                  v                 v
          +------------------------------------------------+
          |          Primary / Driving Adapters            |
          +--------------------------+---------------------+
                                     |
                                     v
          +------------------------------------------------+
          |              INPUT PORTS                       |
          |       Use cases / Application API              |
          +--------------------------+---------------------+
                                     |
                                     v
          +------------------------------------------------+
          |               APPLICATION CORE                 |
          |     Application services + Domain Model        |
          +--------------------------+---------------------+
                                     |
                                     v
          +------------------------------------------------+
          |              OUTPUT PORTS                      |
          |       Repository / Payment / Event API         |
          +--------------------------+---------------------+
                                     |
                                     v
          +------------------------------------------------+
          |          Secondary / Driven Adapters           |
          +--------------------------+---------------------+
                    |                 |                 |
                    v                 v                 v
                Database         Payment API        Message Broker
```

The diagram illustrates the high-level communication flow. An application can have multiple input ports and output ports, and one port can have multiple adapters implementing or using it depending on the goal.

## 3. What Is a Port?

A **Port** is a communication point defined according to the needs or capabilities of the application. A port expresses a contract: what someone can ask of the application, or what the application needs from an external component.

Ports should be named in the language and purpose of the core, not after the technology currently in use. For example:

- `PlaceOrderUseCase`: the application provides the capability to place an order.
- `CancelOrderUseCase`: the application provides the capability to cancel an order.
- `OrderRepository`: the application needs the capability to load and save orders.
- `PaymentPort`: the application needs the capability to capture or refund money.
- `NotificationPort`: the application needs the capability to send notifications.

A port is typically represented by an interface or equivalent contract, though not every interface in a codebase is a port. An interface only becomes a port in the architectural sense when it defines a communication boundary between the core and an external actor or system.

### 3.1. Input Port: What Capabilities Does the Application Provide?

An **input port** (also called a primary port or driving port) defines the behaviors the application allows external actors to request. It represents the application's API at the use-case level.

For example:

```java
public interface PlaceOrderUseCase {
    PlaceOrderResult placeOrder(PlaceOrderCommand command);
}
```

This contract does not say whether the request arrives from HTTP, a mobile UI, a message, or a command line. It only describes the business capability the application provides.

### 3.2. Output Port: What Capabilities Does the Application Need from Outside?

An **output port** (also called a secondary port or driven port) defines the capabilities the core needs an external component to supply. For example, the application needs to save an aggregate, call a payment service, or publish a notification.

```java
public interface OrderRepository {
    Optional<Order> findById(OrderId id);
    void save(Order order);
}

public interface PaymentPort {
    PaymentResult authorize(PaymentRequest request);
}
```

The application service uses these contracts without needing to know which adapter will fulfill them. An adapter may use JPA, JDBC, a REST client, or a fake in tests.

### 3.3. Where Are Ports Defined?

Ports are typically defined on the inside of the boundary they serve, because the contract must reflect the core's needs. Input ports describe use cases the application provides. Output ports describe what the application needs from outside.

Specific package placement depends on project organization. An output port accessing an aggregate may belong to the application layer or domain layer depending on the repository contract and rules. What matters is that the interface does not depend on adapter data types or frameworks.

## 4. What Is an Adapter?

An **Adapter** is a component outside a port responsible for connecting a specific technology or actor to the contract understood by the core.

An adapter translates between an external protocol and the application's model. It may map an HTTP request to a command, convert database data into an aggregate, or turn an internal request into a payment service request.

There are two main groups of adapters.

### 4.1. Primary Adapter: Driving Requests Into the Application

A primary adapter is also called a driving adapter or inbound adapter. It receives an external trigger, converts data to the input port's contract, and invokes the use case.

Examples:

- A REST controller receiving an HTTP request.
- A GraphQL resolver receiving a query or mutation.
- A message consumer receiving a message from a broker.
- A CLI command receiving arguments from a terminal.
- A scheduler triggering a use case on a schedule.

A primary adapter should not contain core business rules. It can perform protocol authentication, input structure validation, data type mapping, and translating application errors into appropriate responses.

### 4.2. Secondary Adapter: Fulfilling What the Application Needs

A secondary adapter is also called a driven adapter or outbound adapter. It implements an output port using a specific technology.

Examples:

- A JPA adapter implementing `OrderRepository` using an ORM.
- A JDBC adapter saving aggregates into a relational database.
- An HTTP adapter calling a payment service.
- A message publisher sending integration events to a broker.
- A file adapter reading or writing data in a partner's format.

A secondary adapter does not decide business rules. It fulfills the contract requested by the core and converts results back into data types understood by the core.

## 5. Driving and Driven: Understanding Communication Direction

The two terms driving and driven describe roles in an interaction:

- **Driving side:** the actor initiating the interaction and asking the application to execute a use case. Primary adapters sit on this side.
- **Driven side:** the component called by the application to fulfill a use case's need. Secondary adapters sit on this side.

For example, when a customer places an order via the web:

1. The browser sends an HTTP request.
2. The REST controller is the primary adapter, converting the request into `PlaceOrderCommand`.
3. The controller calls the input port `PlaceOrderUseCase`.
4. The application service executes the use case and calls `OrderRepository` and `PaymentPort`.
5. The JPA adapter and payment adapter implement the output ports.
6. The result is returned to the application service, and the controller converts it into an HTTP response.

When a message consumer triggers the same use case, it is another primary adapter. The core does not need to create a separate version of order placement logic for messaging.

## 6. Dependency Direction: Details Point Inward to the Core

An important principle of hexagonal architecture is that **source code dependencies point inward toward the core**. Adapters may depend on ports and the core's data types. The core should not depend on adapter implementations.

```text
Primary adapter  ----->  Input port  ----->  Application core

Application core ----->  Output port <-----  Secondary adapter
```

On the output branch, the application core calls an interface it defines; the secondary adapter implements that interface. Although at runtime calls go from the core out to the adapter, dependencies in source code still point inward toward the inner abstraction.

This makes it possible to:

- Replace REST with messaging or CLI without changing the use case.
- Replace JPA with JDBC or another data store without modifying the domain model.
- Swap payment providers with a new adapter if the business contract still fits.
- Test use cases with fakes or stubs instead of real systems.
- Keep the domain model free from framework annotations, exceptions, and types.

Dependency Injection is commonly used to bind interfaces to implementations at the composition root. The framework can instantiate controllers, application services, and adapters, but it is only an assembly mechanism. The architectural dependency rule must still be preserved in source code.

## 7. Java Example: Order Placement Use Case Through Ports

Suppose an application allows customers to place orders. Upon receiving a request, the system needs to validate data, create an order, request payment, and save the order status. We want the use case to be independent of HTTP, JPA, or the payment gateway SDK.

### 7.1. Suggested Package Structure

```text
com.example.order
├── application
│   ├── port
│   │   ├── in
│   │   │   ├── PlaceOrderUseCase.java
│   │   │   ├── PlaceOrderCommand.java
│   │   │   └── PlaceOrderResult.java
│   │   └── out
│   │       ├── OrderRepository.java
│   │       └── PaymentPort.java
│   └── service
│       └── PlaceOrderService.java
├── domain
│   ├── model
│   │   ├── Order.java
│   │   └── OrderId.java
│   └── value
│       └── Money.java
└── adapter
    ├── in
    │   └── web
    │       └── OrderController.java
    └── out
        ├── persistence
        │   └── JpaOrderRepositoryAdapter.java
        └── payment
            └── HttpPaymentAdapter.java
```

This is a reference layout. Projects may split modules or packages differently, provided dependency boundaries remain clear.

### 7.2. Defining the Input Port

```java
public interface PlaceOrderUseCase {
    PlaceOrderResult placeOrder(PlaceOrderCommand command);
}

public record PlaceOrderCommand(
        String customerId,
        List<PlaceOrderLine> lines,
        String paymentToken
) {}

public record PlaceOrderLine(
        String productId,
        int quantity
) {}

public record PlaceOrderResult(
        String orderId,
        String status
) {}
```

The command is input data for the use case. It should not carry `HttpServletRequest`, `ResponseEntity`, or web-framework-specific types. Results should also be defined in application terms so multiple primary adapters can use them.

### 7.3. Defining Output Ports

```java
public interface OrderRepository {
    void save(Order order);
}

public interface PaymentPort {
    PaymentResult authorize(PaymentRequest request);
}

public record PaymentRequest(
        String paymentToken,
        Money amount
) {}

public record PaymentResult(
        boolean approved,
        String reference
) {}
```

These contracts express the needs of the use case. `PaymentPort` does not state which provider or protocol the application uses. The adapter handles those details.

### 7.4. Implementing the Application Service

```java
public final class PlaceOrderService implements PlaceOrderUseCase {
    private final OrderRepository orderRepository;
    private final PaymentPort paymentPort;

    public PlaceOrderService(
            OrderRepository orderRepository,
            PaymentPort paymentPort
    ) {
        this.orderRepository = orderRepository;
        this.paymentPort = paymentPort;
    }

    @Override
    public PlaceOrderResult placeOrder(PlaceOrderCommand command) {
        Order order = Order.create(command.customerId(), command.lines());

        PaymentResult payment = paymentPort.authorize(
                new PaymentRequest(command.paymentToken(), order.total())
        );

        if (!payment.approved()) {
            order.markPaymentRejected();
            orderRepository.save(order);
            return new PlaceOrderResult(
                    order.id().value(),
                    "PAYMENT_REJECTED"
            );
        }

        order.markPaymentAuthorized(payment.reference());
        orderRepository.save(order);

        return new PlaceOrderResult(order.id().value(), "CONFIRMED");
    }
}
```

This code illustrates dependency flow, not a complete payment policy. In a real application, you must clearly define when the order is confirmed, when inventory is reserved, how transactions are recorded, how network errors are handled, and how compensation works when one step succeeds and another fails. Never assume a database transaction can span a transaction with an external payment gateway.

### 7.5. Primary Adapter: REST Controller

```java
@RestController
@RequestMapping("/orders")
public class OrderController {
    private final PlaceOrderUseCase placeOrderUseCase;

    public OrderController(PlaceOrderUseCase placeOrderUseCase) {
        this.placeOrderUseCase = placeOrderUseCase;
    }

    @PostMapping
    public ResponseEntity<PlaceOrderResponse> placeOrder(
            @RequestBody PlaceOrderRequest request
    ) {
        PlaceOrderCommand command = new PlaceOrderCommand(
                request.customerId(),
                request.lines().stream()
                        .map(line -> new PlaceOrderLine(
                                line.productId(), line.quantity()))
                        .toList(),
                request.paymentToken()
        );

        PlaceOrderResult result = placeOrderUseCase.placeOrder(command);
        return ResponseEntity.ok(new PlaceOrderResponse(
                result.orderId(), result.status()
        ));
    }
}
```

The controller only converts the HTTP request into a command, invokes the input port, and maps the result to an HTTP response. `PlaceOrderRequest` and `PlaceOrderResponse` belong to the web adapter; they do not need to appear in the domain model.

### 7.6. Secondary Adapters: Persistence and Payment

A JPA adapter implementing `OrderRepository`:

```java
@Repository
public class JpaOrderRepositoryAdapter implements OrderRepository {
    private final SpringDataOrderRepository repository;
    private final OrderPersistenceMapper mapper;

    public JpaOrderRepositoryAdapter(
            SpringDataOrderRepository repository,
            OrderPersistenceMapper mapper
    ) {
        this.repository = repository;
        this.mapper = mapper;
    }

    @Override
    public void save(Order order) {
        repository.save(mapper.toEntity(order));
    }
}
```

A payment adapter implementing `PaymentPort` via an HTTP client or SDK:

```java
@Component
public class HttpPaymentAdapter implements PaymentPort {
    private final PaymentApiClient client;

    public HttpPaymentAdapter(PaymentApiClient client) {
        this.client = client;
    }

    @Override
    public PaymentResult authorize(PaymentRequest request) {
        ProviderPaymentResponse response = client.authorize(
                new ProviderPaymentRequest(
                        request.paymentToken(),
                        request.amount().amount(),
                        request.amount().currency().getCurrencyCode()
                )
        );

        return new PaymentResult(
                response.approved(),
                response.transactionReference()
        );
    }
}
```

`SpringDataOrderRepository`, `OrderPersistenceMapper`, `PaymentApiClient`, and the `Provider...` types are technical components of the adapters. They should not be pulled into the core merely for convenience when calling.

## 8. Composition Root: Wiring Adapters and Ports

Ports and adapters must be connected when the application starts. The place where this is done is commonly called the **composition root**. This is where Dependency Injection is configured, implementations are instantiated, and they are supplied to application services.

With Spring, the framework can wire components automatically via constructor injection and component scanning. For small applications or command-line tools, the team can instantiate objects manually in a bootstrap class.

```java
public class ApplicationBootstrap {
    public static void main(String[] args) {
        OrderRepository orderRepository = createOrderRepository();
        PaymentPort paymentPort = createPaymentPort();

        PlaceOrderUseCase placeOrderUseCase =
                new PlaceOrderService(orderRepository, paymentPort);

        startHttpServer(new OrderController(placeOrderUseCase));
    }
}
```

The `create...` and `startHttpServer` methods are illustrative only. The key point to remember is that decisions about selecting concrete adapters are made in the assembly layer, not scattered inside the domain model or use cases.

## 9. Testing Thanks to Ports

A major benefit of hexagonal architecture is the ability to test the core without starting the entire infrastructure. Because the application service depends on ports, tests can supply fake implementations to control outcomes.

### 9.1. Unit Testing Use Cases with Fake Adapters

```java
class PlaceOrderServiceTest {
    @Test
    void savesOrderWhenPaymentIsApproved() {
        InMemoryOrderRepository orders = new InMemoryOrderRepository();
        PaymentPort approvedPayment = request ->
                new PaymentResult(true, "pay-123");

        PlaceOrderService service = new PlaceOrderService(
                orders,
                approvedPayment
        );

        PlaceOrderResult result = service.placeOrder(
                new PlaceOrderCommand(
                        "customer-1",
                        List.of(new PlaceOrderLine("product-1", 2)),
                        "token-test"
                )
        );

        assertEquals("CONFIRMED", result.status());
        assertEquals(1, orders.savedOrders().size());
    }
}
```

`InMemoryOrderRepository` is a fake that stores aggregates in memory; `approvedPayment` is a fake adapter returning a deterministic result. These objects allow verifying use-case behavior without needing a real database or payment gateway.

### 9.2. Testing Adapters Separately

Adapters must be tested against the technology they connect to:

- Persistence adapters are tested with a database or test container to verify mapping, queries, and transactions.
- HTTP adapters are tested with a mock server or sandbox to verify requests, responses, timeouts, and errors.
- Message adapters are tested for schema, serialization, and appropriate broker behavior.
- REST adapters are tested to verify HTTP statuses, validation, serialization, and error mapping.

Separating tests helps identify whether a bug lies in use-case rules, the adapter, or the external protocol.

### 9.3. Contract Tests and Integration Tests

Unit tests do not prove an adapter is compatible with a real system. When integrating with another service or bounded context, contract tests help verify that both sides agree on schema and behavior. Integration tests verify the wiring of components in a realistic environment.

There is no need to route every test through the entire system. Choose the right level of testing to catch bugs at an appropriate cost.

## 10. Transactions and Consistency with External Systems

Hexagonal architecture clarifies communication boundaries but does not automatically solve distributed transactions. A use case may need to save an order to the database and simultaneously call a payment gateway. If payment succeeds but the database write fails, or the database saves successfully but the payment response times out, the system needs a clear handling policy.

The team needs to determine:

- The sequence of steps and the moment business state is confirmed.
- Whether requests can be safely retried or require an idempotency key.
- How uncertain outcomes caused by timeouts are reconciled.
- When a step fails, whether inventory reservations must be released, transactions voided, or refunds issued.
- Whether the workflow requires a saga/process manager or outbox to coordinate asynchronous steps.
- Which intermediate states must be modeled and displayed.

For example, if the application saves `OrderCreated` and needs to publish a message, a Transactional Outbox can help save business changes and the message within the same database transaction; a separate process sends the message afterward. If payment, inventory, and shipping must be coordinated across multiple steps, a saga or process manager can coordinate actions and compensation. These are supplementary mechanisms, not mandatory components of every hexagonal architecture.

Avoid placing the entire distributed workflow inside one adapter just to keep the application service short. Rules about state, ordering, and compensation need a clear owner in the appropriate application/domain model.

## 11. Distinguishing Hexagonal Architecture from Layered Architecture and Clean Architecture

These architectures share the goal of reducing coupling to technical details, though their phrasing and emphasis differ.

| Approach | Focus | Points to Watch |
| --- | --- | --- |
| Layered Architecture | Divides the system into layers such as presentation, application, domain, infrastructure | If calls simply go top-down, the domain can still depend backward on infrastructure through types or frameworks |
| Hexagonal Architecture | Defines ports at the boundary and adapters to connect actors/systems | Clarifies what is driving, what is driven, and dependency direction into the core |
| Clean Architecture | Organizes dependency rings pointing inward toward business rules, often describing entities, use cases, interface adapters, and frameworks | Shares the same dependency rule spirit; emphasizes rings and responsibility boundaries |

The approaches can be combined. An application can organize packages by layers, define ports and adapters following hexagonal architecture, and apply Clean Architecture's dependency rule. Do not debate naming instead of checking actual dependencies.

## 12. Organizing Modules and Packages

There are many ways to organize code. A common approach is grouping by bounded context or feature first, then placing ports and adapters within that scope.

```text
order
├── domain
│   ├── model
│   ├── value
│   └── event
├── application
│   ├── port
│   │   ├── in
│   │   └── out
│   └── service
└── adapter
    ├── in
    │   ├── web
    │   ├── messaging
    │   └── scheduler
    └── out
        ├── persistence
        ├── payment
        └── messaging
```

For large systems, teams can split into separate build modules to restrict dependencies. For example, the `order-domain` module does not depend on Spring; `order-application` depends on domain and defines ports; `order-adapter-web` depends on application; `order-adapter-persistence` depends on application/domain plus persistence frameworks; the bootstrap module wires everything together.

There is no single package structure fitting every project. Choose an organization that makes boundaries easy for readers to recognize and allows dependencies to be verified via builds or architecture tests.

## 13. Common Mistakes

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Defining protocol-named ports like `HttpOrderPort` in the core | The use case becomes tied to a specific communication method | Name ports after business capabilities or needs |
| Letting domain models import web frameworks or ORMs | Domain rules depend on infrastructure | Move annotations and technical types to adapters when possible |
| Putting business logic into controllers | Different adapters may execute different rules | Place behavior in the appropriate domain model or use case |
| Calling external SDKs directly from domain services | Vendors dictate the model and testing becomes hard | Define an output port and implement an adapter |
| Treating every interface as a port | Architectural boundaries become confusing | Only call something a port when it defines a contract across a boundary |
| Creating too many ports and adapters with no value | Increases class count and code navigation overhead | Create abstractions when there is a real boundary or reason to change |
| Passing adapter DTOs into use cases | The core depends on communication structure | Use commands/results or stable internal types |
| Assuming hexagonal architecture solves distributed transactions | Data may be lost or duplicate transactions created | Design idempotency, outbox, sagas, and reconciliation when needed |
| Testing use cases only with mocks | Fails to catch mapping bugs or integration contract mismatches | Test adapters, contracts, and integrations at the appropriate level |

A sign to revisit the design is when changing a framework forces the team to edit business rules, or when adding a new way to trigger a use case requires duplicating logic. When that happens, port/adapter boundaries may not be placed properly.

## 14. Process for Applying Hexagonal Architecture

You can apply the following steps to a specific bounded context or use case.

### Step 1: Identify Use Cases and Domain Rules

Describe the behaviors the application must provide, actors, outcomes, and invariants. Identify which parts are business logic that must remain stable when technologies change.

### Step 2: Identify Input Ports

Define the contracts the application exposes. Use commands, queries, or data types tailored to the use case. Do not put HTTP requests, message envelopes, or vendor DTOs into the contract if they do not belong to the application's language.

### Step 3: Identify Output Ports

List the external capabilities the use case needs: saving aggregates, reading data, collecting payment, sending notifications, or publishing events. Define minimal contracts meeting the core's needs.

### Step 4: Implement Application Services and Domain Behavior

Application services orchestrate the use case through ports. Rules and invariants belonging to the domain model are placed in the appropriate entities, value objects, aggregates, or domain services.

### Step 5: Write Primary Adapters

Choose the required triggers such as REST, message consumer, CLI, or scheduler. Adapters convert communication data into commands/queries and invoke the input port.

### Step 6: Write Secondary Adapters

Implement output ports using databases, APIs, brokers, or external systems. Translate data at the boundary and keep technological details outside the core.

### Step 7: Wire at the Composition Root

Connect ports to adapters through Dependency Injection or bootstrap code. Avoid instantiating concrete implementations inside the domain model or use cases.

### Step 8: Test the Boundaries

Test use cases with fakes, test adapters with their respective technologies, and test contracts/integrations where needed. Verify dependency direction using module boundaries or architecture tests if the project is at an appropriate scale.

### Step 9: Monitor and Adjust

When adding protocols, swapping vendors, or changing business rules, check whether ports still accurately reflect the core's needs. Do not keep an old abstraction merely because it exists if the contract no longer fits.

## 15. Practical Guidelines

When applying hexagonal architecture in DDD, the team should maintain the following principles:

- **Let the core define contracts.** Ports express capabilities the application provides or needs it requires, rather than copying framework APIs.
- **Place adapters at the boundary.** HTTP, SQL, brokers, SDKs, and protocols belong in their corresponding translation components.
- **Keep dependencies pointing inward.** Adapters depend on ports and internal models; domain models do not depend on adapters.
- **Put rules in the right place.** Controllers translate requests, application services orchestrate use cases, domain models protect invariants, and adapters handle technical communication.
- **Do not create useless abstractions.** Ports should reflect an actual boundary or reason to change.
- **Assemble in the composition root.** Concrete implementation choices are centralized at bootstrap or in DI configuration.
- **Test along boundaries.** Use fakes for use cases and test adapters against the systems they connect to.
- **Design for distributed consistency.** When multiple systems are involved, handle idempotency, outboxes, retries, and compensation according to business needs.
- **Preserve the bounded context language.** Ports and commands/results should use the terminology agreed upon by domain experts and the development team.

Hexagonal architecture creates a clear boundary between the application model and the outside world. Ports describe contracts, adapters translate between contracts and specific technologies, and the core retains responsibility for executing use cases and protecting domain rules. When dependency direction is maintained properly and boundaries are designed around real needs, the application can change communication and storage mechanisms without losing its business model.

## 16. Self-Check Questions

1. What problems does hexagonal architecture solve when the core directly depends on frameworks and external systems?
2. What is a port? Why is not every interface a port?
3. Distinguish between an input port and an output port using an ordering example.
4. How do a primary adapter and a secondary adapter differ in role?
5. Why must source-code dependencies point inward toward the core even though the application service invokes secondary adapters at runtime?
6. Which responsibilities should a REST controller perform, and which rules belong in a use case or domain model?
7. Why should an output port be named after the application's need rather than the technical vendor?
8. What is the responsibility of the composition root in hexagonal architecture?
9. Which types of tests are appropriate for use cases, adapters, and integration contracts?
10. Why cannot a database transaction alone guarantee atomicity when a use case calls an external payment gateway?
11. Distinguish the focus of Layered Architecture, Hexagonal Architecture, and Clean Architecture.
12. Choose a use case in your system, identify its input port, output port, primary adapter, and secondary adapter, and draw the dependency direction between them.
