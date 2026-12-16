# Ports and Adapters for Protecting Internal Logic from External Technology

An application may need to accept requests over HTTP, read data from a database, call a payment service, publish events to a message broker, and send notifications. If business logic directly calls frameworks, ORMs, SDKs, or protocols of those systems, business decisions become tied to concrete technologies. When switching databases, changing providers, or adding a new communication channel, changes can ripple deep into the core.

The **Ports and Adapters** architecture (also known as Hexagonal Architecture) organizes an application around its internal logic and collaboration contracts. A **Port** describes a capability or need that the core exposes or consumes. An **Adapter** translates an external technology or protocol into interactions matching that port.

The core focuses on rules and use cases. Adapters handle data translation, framework calls, and communicating with external systems. Consequently, the core does not need to know whether a request arrived from a browser, a CLI tool, or a message broker; nor does it need to know whether data is stored in PostgreSQL, files, or a remote service.

The goal of this model is to control dependency direction and where change occurs. It does not require creating an interface for every class or removing all technology from the application.

## 1. Core Idea: The Inside and the Outside

Consider an ordering system. Users can place orders via a REST API; staff can create orders from an internal tool; a partner system can send order commands via messages. Regardless of input channel, requests must obey the same ordering rules.

The core should provide a business capability such as `PlaceOrder`. It receives data in the application's model, validates conditions, and coordinates needs like persisting the order or collecting payment. Adapters convert each external protocol into the contract the core understands.

~~~mermaid
flowchart TB
    subgraph OUT["External Sides"]
        HTTP[REST Controller]
        CLI[Command Line]
        MSG[Message Consumer]
        DB[(Database)]
        PAY[Payment Provider]
        BUS[Message Broker]
    end
    subgraph CORE["Application Core"]
        IN[Inbound Port / Use Case]
        APP[Application Service]
        DOMAIN[Domain Model and Policies]
        OUTPORTS[Outbound Ports]
        IN --> APP
        APP --> DOMAIN
        APP --> OUTPORTS
    end
    HTTP --> IN
    CLI --> IN
    MSG --> IN
    OUTPORTS --> DB
    OUTPORTS --> PAY
    OUTPORTS --> BUS
~~~

The diagram shows multiple adapters calling the same use case, and one use case using multiple ports to request external capabilities. In code, outbound adapters implement ports defined by the core. Thus, technical details depend on internal contracts, while internal logic does not depend on specific SDKs or frameworks.

The hexagon in Hexagonal Architecture is simply an illustration of a core with multiple communication faces. The number of sides does not represent the number of ports, nor does it mean a system must be split into exactly six parts.

## 2. What Is a Port?

A port is a contract describing a meaningful interaction point. It specifies what the core provides or requires, using semantics and data types suited to the application.

There are two main groups of ports:

### Inbound Port (Driving Port)

An inbound port describes capabilities the core provides to the outside. It typically represents a use case or application action:

- Place an order.
- Cancel an order.
- Retrieve order details.
- Confirm payment.
- Calculate a quote.

An inbound adapter such as an HTTP controller, CLI handler, or message consumer invokes this port. The core does not need to know who called or which protocol carried the request.

### Outbound Port (Driven Port)

An outbound port describes capabilities the core needs an external component to provide:

- Save and read orders.
- Request payment.
- Send notifications.
- Read current time.
- Publish events.

The core defines the contract around its own needs. Adapters in infrastructure implement that contract using concrete databases, SDKs, HTTP clients, or brokers.

| Port Type | Who Owns the Contract? | Who Uses or Implements It? | Example |
| --- | --- | --- | --- |
| Inbound | Application/core | Inbound adapter calls; application service provides the capability | `PlaceOrderUseCase` |
| Outbound | Application/core | Application service calls; outbound adapter implements | `OrderRepository`, `PaymentPort` |

Inbound/outbound terminology varies slightly across architecture texts. What must stay consistent is identifying which need the port serves, who owns the contract, and how calls cross the boundary.

## 3. What Is an Adapter?

An adapter connects a port to a specific technology, protocol, or system. It is responsible for converting data shapes and semantics required at the boundary.

### Inbound Adapter

An inbound adapter receives external requests, validates protocol structure, converts inputs into internal commands/queries, and invokes an inbound port. For example:

- A REST controller converts JSON and HTTP headers into `PlaceOrderCommand`.
- A CLI handler converts command-line arguments into a command.
- A message consumer decodes an event and calls a use case.
- A desktop UI calls an application service via a module API.

An inbound adapter should not contain full business rules. It can validate HTTP formatting or transport-level permissions, while business decisions belong to the core.

### Outbound Adapter

An outbound adapter receives calls from the core and executes them using a specific technology:

- `JpaOrderRepository` saves orders via an ORM.
- `ProviderPaymentAdapter` calls a payment SDK.
- `KafkaEventPublisher` publishes events to Kafka.
- `SmtpNotificationAdapter` sends emails.
- `SystemClockAdapter` provides system time.

Adapters also convert external technology results and errors into internal contract types and errors. Never allow ORM entity types, SDK exceptions, or provider HTTP responses to leak back into the domain.

## 4. End-to-End Example: Order Placement Use Case

Suppose the application needs to receive an order placement request, save the order, and request payment. We start with the inbound contract:

~~~java
public record PlaceOrderCommand(
        CustomerId customerId,
        List<OrderLineRequest> lines,
        PaymentRequestId paymentRequestId
) {}

public interface PlaceOrderUseCase {
    PlaceOrderResult place(PlaceOrderCommand command);
}
~~~

The use-case result uses internal language:

~~~java
public record PlaceOrderResult(
        OrderId orderId,
        OrderStatus status
) {}
~~~

The core needs order persistence and payment capabilities, so it defines outbound ports:

~~~java
public interface OrderRepository {
    void save(Order order);
    Optional<Order> findById(OrderId id);
}

public interface PaymentPort {
    PaymentOutcome collect(
            OrderId orderId,
            Money amount,
            PaymentRequestId requestId
    );
}
~~~

The application service orchestrates the use case:

~~~java
public final class PlaceOrderService implements PlaceOrderUseCase {
    private final OrderRepository orders;
    private final PaymentPort payments;

    public PlaceOrderService(
            OrderRepository orders,
            PaymentPort payments
    ) {
        this.orders = orders;
        this.payments = payments;
    }

    @Override
    public PlaceOrderResult place(PlaceOrderCommand command) {
        Order order = Order.create(
                command.customerId(),
                command.lines()
        );

        orders.save(order);

        PaymentOutcome outcome = payments.collect(
                order.id(),
                order.total(),
                command.paymentRequestId()
        );

        order.applyPaymentOutcome(outcome);
        orders.save(order);

        return new PlaceOrderResult(order.id(), order.status());
    }
}
~~~

This example shows a simplified flow to highlight boundaries. In a real system, determine transaction scopes, idempotency, and state if payment succeeded while the second write fails. Never assume a database transaction can span an external payment provider. Distributed workflows may need pending states, outbox, reconciliation, or sagas.

The HTTP inbound adapter converts requests into commands:

~~~java
@RestController
public final class OrderController {
    private final PlaceOrderUseCase placeOrder;

    public OrderController(PlaceOrderUseCase placeOrder) {
        this.placeOrder = placeOrder;
    }

    @PostMapping("/orders")
    public ResponseEntity<PlaceOrderResponse> create(
            @RequestBody CreateOrderRequest request
    ) {
        PlaceOrderCommand command = new PlaceOrderCommand(
                CustomerId.parse(request.customerId()),
                request.lines().stream()
                        .map(OrderLineRequest::from)
                        .toList(),
                PaymentRequestId.parse(request.paymentRequestId())
        );

        PlaceOrderResult result = placeOrder.place(command);
        return ResponseEntity.ok(PlaceOrderResponse.from(result));
    }
}
~~~

The controller knows HTTP, JSON, and API DTOs. It does not need to know whether orders are stored via JPA or which provider handles payment.

An outbound adapter implements the port using a database:

~~~java
public final class JpaOrderRepository implements OrderRepository {
    private final SpringDataOrderRepository repository;
    private final OrderMapper mapper;

    public JpaOrderRepository(
            SpringDataOrderRepository repository,
            OrderMapper mapper
    ) {
        this.repository = repository;
        this.mapper = mapper;
    }

    @Override
    public void save(Order order) {
        repository.save(mapper.toEntity(order));
    }

    @Override
    public Optional<Order> findById(OrderId id) {
        return repository.findById(id.value())
                .map(mapper::toDomain);
    }
}
~~~

Another adapter implements payments:

~~~java
public final class ProviderPaymentAdapter implements PaymentPort {
    private final ProviderClient client;

    public ProviderPaymentAdapter(ProviderClient client) {
        this.client = client;
    }

    @Override
    public PaymentOutcome collect(
            OrderId orderId,
            Money amount,
            PaymentRequestId requestId
    ) {
        ProviderResponse response = client.charge(
                orderId.value(),
                amount.toProviderAmount(),
                requestId.value()
        );

        return switch (response.status()) {
            case "APPROVED" -> PaymentOutcome.approved(
                    PaymentReference.from(response.reference())
            );
            case "PENDING" -> PaymentOutcome.pending();
            case "DECLINED" -> PaymentOutcome.declined();
            default -> throw new UnknownProviderStatusException(
                    response.status()
            );
        };
    }
}
~~~

The adapter converts provider data types and statuses into `PaymentOutcome`. The core does not import `ProviderClient` or `ProviderResponse`. In a real implementation, map statuses based on the provider's contract semantics; do not infer that `APPROVED` always means settled if the provider only confirms authorization.

## 5. Dependency Direction: The Core Defines Needs, Adapters Depend on the Core

A central goal of Ports and Adapters is inverting source-code dependencies at the boundary:

- Application services depend on outbound ports.
- Outbound adapters implement those ports.
- Inbound adapters invoke inbound ports.
- Domain models do not depend on frameworks or transport technologies.
- The composition root knows both core and adapters in order to wire them together.

~~~mermaid
flowchart LR
    subgraph CORE["Inside: Application Core"]
        USE[PlaceOrderUseCase]
        SVC[PlaceOrderService]
        REPO[OrderRepository Port]
        PAY[PaymentPort]
        SVC -. "implements" .-> USE
        SVC --> REPO
        SVC --> PAY
    end
    WEB[HTTP Controller] --> USE
    CLI[CLI Adapter] --> USE
    JPA[JpaOrderRepository] -. "implements" .-> REPO
    PROVIDER[ProviderPaymentAdapter] -. "implements" .-> PAY
~~~

Arrows in the diagram should be read as contract relationships: the service calls the port; the adapter implements the port; the inbound adapter calls the use case. Even though adapters at the outer edge use concrete technologies, the contracts they implement belong to the core.

This is an application of the Dependency Inversion Principle. High-level policies do not reference low-level details directly. Both meet at abstractions carrying application semantics.

## 6. Composition Root Wires Ports and Adapters

Ports and adapters do not connect themselves merely because interfaces exist. An application needs a composition root to choose implementations and assemble the object graph.

~~~java
DataSource dataSource = createDataSource(config.database());
ProviderClient providerClient = createProviderClient(config.payment());

OrderRepository orders = new JpaOrderRepository(
        new SpringDataOrderRepositoryImpl(dataSource),
        new OrderMapper()
);
PaymentPort payments = new ProviderPaymentAdapter(providerClient);

PlaceOrderUseCase placeOrder =
        new PlaceOrderService(orders, payments);

OrderController controller = new OrderController(placeOrder);
~~~

In applications using a DI container, bean registration replaces manual wiring. Either way, choosing implementations belongs to the initialization boundary. Do not let domain services look up beans or instantiate SDKs themselves.

The composition root also defines lifecycles: HTTP clients and connection pools are usually shared at application scope; request contexts or units of work may have shorter lifetimes. Ensure dependencies have compatible lifecycles and close cleanly on application shutdown.

## 7. Designing Ports Around Core Needs

A good port reflects internal consumer needs rather than copying an external library's API. When designing a port, consider:

### Use Domain or Use-Case Language

A payment port should accept `OrderId`, `Money`, and `PaymentRequestId` if those are concepts owned by the application. Do not force an application service to build a `ProviderChargeRequest` just to call an interface.

### Keep Contracts Small and Purposeful

If a use case only needs to save an order, it should not depend on a massive repository interface containing dozens of unrelated administrative methods. Split ports by consumer needs as long as each port still represents a meaningful capability.

### Specify Semantics and Errors

The contract must clarify which statuses an operation can return, which errors can occur, and post-failure state. Adapters are responsible for translating technical errors into contract errors.

### Avoid Leaking Technology Details

Keep `EntityManager`, `HttpResponse`, `ProviderException`, `KafkaRecord`, or ORM entities out of core ports. If a consumer needs a subset of data, map it into an appropriate internal type.

### Avoid Over-Abstraction

There is no need to create a separate port for every helper or pure function. Simple, side-effect-free calculations can live directly in domain models or policies. Ports are most valuable at boundaries with resources, external systems, or replaceable implementations.

## 8. Adapters Do More Than Rename Methods

An adapter adds value when it translates or isolates differences between two contracts:

- Mapping external DTOs to internal commands or domain objects.
- Converting money, dates/times, identifiers, and statuses.
- Normalizing SDK or driver exceptions into contract errors.
- Applying timeouts, retries, authentication, or idempotency per integration policy.
- Converting message schemas or transport protocols.
- Managing technical resource lifecycles.

If an adapter merely receives a call and forwards identical parameters and results to another object—hiding no decisions or differences—it may be a pass-through wrapper. Keep adapters when they protect a real boundary or serve as meaningful port implementations; avoid adding classes just to increase layer count.

For example, `ProviderPaymentAdapter` can hide:

| Provider Difference | Internal Contract |
|---|---|
| `APPROVED`/`PENDING`/`DECLINED` status codes | `PaymentOutcome` |
| Amounts in minor currency units | `Money` |
| Provider transaction ID | `PaymentReference` |
| Timeouts and SDK exceptions | `PaymentUnavailable` or `PaymentResultUnknown` |
| Request/response structure | `PaymentPort` |

Translation must preserve semantics. If a provider distinguishes "authorized" from "settled", the internal contract must express that difference rather than collapsing them into one generic status.

## 9. Multiple Adapters for the Same Port

One benefit of Ports and Adapters is that a single port can have multiple adapters:

- PostgreSQL adapter and in-memory adapter for `OrderRepository`.
- Provider A and Provider B for `PaymentPort`.
- HTTP controller and message consumer both invoking `PlaceOrderUseCase`.
- Email senders and notification gateways implementing distinct notification ports.

This helps when swapping technologies, running tests, or supporting multiple protocols. However, adapters implementing the same port must honor the same contract. If two providers behave differently, adapters must normalize differences or the contract must express the states consumers genuinely need.

Never assume swapping adapters never requires business changes. If a new implementation has different semantics, reliability, or constraints, assess its impact on the contract and consumers.

## 10. Testing at Each Boundary

Ports and Adapters creates distinct testing boundaries:

| Test Type | Target | Example |
|---|---|---|
| Domain/unit test | Verify rules and invariants without I/O | `Order` rejects invalid line items |
| Application test | Verify use case coordinates ports properly | `PlaceOrderService` saves order and calls `PaymentPort` |
| Adapter test | Verify data and error translation | Provider response maps accurately to `PaymentOutcome` |
| Contract test | Confirm adapters comply with port | Real repository and fake share identical observable behavior |
| Integration test | Verify connectivity with real technology | JPA adapter against test database |
| End-to-end test | Verify flow across major boundaries | HTTP request creates order and returns expected response |

Application tests can use fakes:

~~~java
final class InMemoryOrderRepository implements OrderRepository {
    private final Map<OrderId, Order> data = new HashMap<>();

    @Override
    public void save(Order order) {
        data.put(order.id(), order);
    }

    @Override
    public Optional<Order> findById(OrderId id) {
        return Optional.ofNullable(data.get(id));
    }
}

final class FakePaymentPort implements PaymentPort {
    private PaymentOutcome nextOutcome = PaymentOutcome.approved(
            PaymentReference.from("test-payment")
    );

    @Override
    public PaymentOutcome collect(
            OrderId orderId,
            Money amount,
            PaymentRequestId requestId
    ) {
        return nextOutcome;
    }
}
~~~

With per-test fakes, you can control outcomes and state without calling real databases or providers. Application service tests should focus on use-case behavior; separate adapter tests verify translation and technology interaction.

There is no need to mock everything. If domain objects are real, pure, and lightweight, use them directly. Choose test doubles based on testing goals and the contract being verified.

## 11. Handling Transactions and Side Effects

Separating ports does not automatically solve consistency across multiple systems. For instance, an order-placement use case might save an order in the database and then call a payment provider. If payment succeeds while saving updated status fails, the two systems can drift out of sync.

Before choosing transaction boundaries, determine:

- Which changes reside within the same transaction-capable resource?
- Are any remote calls happening inside a transaction?
- On timeout, might the external side effect already have executed?
- Is there an idempotency key for safe retries?
- Are pending states, reconciliation, or compensation needed?

A common pattern is recording order changes and events to emit in an outbox table within the same database transaction. A separate worker reads the outbox and publishes to a broker. A core port can express the intent to record events, while the adapter handles outbox storage and a dispatcher handles broker communication.

Do not pretend a local database transaction spans an HTTP provider or message broker when those systems do not participate in distributed transactions. Ports and Adapters isolates technology; consistency policies must still be designed around business needs and system characteristics.

## 12. Common Pitfalls

| Pitfall | Consequence | Remedy |
|---|---|---|
| Domain imports frameworks or SDKs | Internal logic becomes bound to technology | Move technology types into adapters |
| Ports copy provider APIs verbatim | Internal contracts are dictated by vendors | Design ports around consumer needs |
| Controllers hold business rules | Multiple adapters duplicate conflicting rules | Move decisions into application/domain |
| Pass-through adapters with no responsibility | Extra indirection without insulating change | Remove redundant layers or add real translation |
| Creating an interface for every class | Dependency graph becomes noisy and hard to navigate | Create ports at boundaries needing substitution |
| Overly wide ports | Consumers depend on unneeded methods | Split ports by meaningful capabilities |
| Assuming all adapters are equivalent | Semantic differences get hidden | Contract tests and semantic verification |
| Assuming port separation solves transactions | State can diverge across systems | Outbox, idempotency, saga, or reconciliation |

A multi-layered diagram does not guarantee a loosely coupled architecture. Evaluate whether the core is truly independent of external technology, whether ports have stable semantics, and whether adapters absorb differences cleanly.

## 13. Process for Applying Ports and Adapters

When designing or refactoring a use case, follow these steps:

1. **Define core behavior.** Write down the use case and business rules owned by the application.
2. **List interaction points.** Do inputs arrive from HTTP, CLI, messages, or schedules? Which services must the core save to, read from, or call?
3. **Define inbound ports.** Express actions offered by the application core via internal commands/queries and result types.
4. **Define outbound ports.** Describe only capabilities the use case truly needs, in internal language.
5. **Write application/domain logic.** Keep the core free of frameworks, ORMs, or SDKs.
6. **Build inbound adapters.** Translate external protocols into port calls and map outcomes into appropriate responses.
7. **Build outbound adapters.** Implement ports with concrete technologies and map data/errors at the boundary.
8. **Wire at the composition root.** Select implementations and manage lifecycles.
9. **Test each boundary.** Unit, application, adapter, contract, and integration tests proportional to risk.
10. **Review change and operations.** Verify transactions, retries, idempotency, logging, and adapter substitutability.

Before finishing, ask:

- Does the core import any framework, ORM, SDK, or protocol data types?
- Do inbound ports accurately express the use cases offered by the application?
- Do outbound ports reflect core needs rather than provider APIs?
- Do adapters translate schemas, statuses, and errors at the boundary?
- Is the composition root the explicit place selecting implementations?
- Can adapters be tested independently and swapped behind the same contract?
- Do multi-step side effects have proper transaction or recovery policies?

## 14. Conclusion

Ports and Adapters protects internal logic by placing collaboration contracts at boundaries. Inbound ports describe use cases offered by the core; outbound ports describe capabilities required by the core; adapters translate between those contracts and HTTP, databases, SDKs, brokers, or other technologies.

When contracts are owned by the core, adapters depend on contracts, and the composition root handles wiring, external technologies can change with minimal impact on business rules. The value of the architecture lies in meaningful boundaries, small and stable contracts, and tests verifying behavior. Use enough ports and adapters to isolate genuine points of variation without turning the design into pointless forwarding layers.
