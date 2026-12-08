# Separating Protocols, Use Cases, Domain, and External Integrations

## Lesson Objectives

In Microservices design, a well-structured service must clarify which part receives requests over HTTP, gRPC, or messaging; which part orchestrates a use case; where the core business rules live; and which code communicates with the database, payment systems, email, or other services.

If everything is mixed into a controller, handler, or an oversized Service class, every change to a protocol, provider, storage structure, or business rule easily triggers edits across unrelated parts. That makes the code hard to test and couples it tightly to infrastructure. Conversely, splitting into many layers while still letting the domain depend directly on HTTP, ORM, or third-party SDKs does not solve the problem either.

This lesson focuses on four groups of responsibilities:

1. **Protocol (inbound adapter):** communicates with the outside world and translates data between the transport protocol and application commands.
2. **Use case (application):** orchestrates the workflow to fulfill a user or system goal.
3. **Business domain (domain):** represents concepts, behaviors, and invariants that must always hold true.
4. **External integration (outbound adapter / infrastructure):** implements access to databases, brokers, other services, third-party providers, and infrastructure.

After this lesson, you will be able to:
- Distinguish the responsibilities of each layer in a Spring Boot service.
- Design a unidirectional dependency flow through ports and adapters.
- Identify where to place validation, authorization, transactions, idempotency, retries, DTO mapping, and error handling.
- Design use cases that can be invoked from REST, a message consumer, or a scheduler without duplicating business logic.
- Explain how the boundary of a Microservice differs from the layer boundaries inside a Microservice.
- Apply an ordering and payment integration example to organize code so it is testable and adaptable to change.

## 1. The Core Question: What Is Each Part Responsible For?

Consider the operation “customer places a purchase order.”

An HTTP request is sent to the API:

~~~http
POST /orders
Content-Type: application/json
Idempotency-Key: request-123

{
  "customerId": "cus-17",
  "items": [
    {"sku": "SKU-01", "quantity": 2}
  ]
}
~~~

The system needs to validate the request structure, determine whether the user is authorized to create an order, evaluate ordering conditions, lock in prices and stock according to policy, persist state, and initiate follow-up tasks. Some work may happen synchronously, while some requires communicating with external services or asynchronous processing.

Do not turn the controller into a dumping ground for all rules. Nor should you put everything into a single `OrderService` class that parses JSON, calls an SDK, saves a JPA entity, and returns a `ResponseEntity`. A clean separation looks like this:

| Component | Question It Answers | Examples |
| --- | --- | --- |
| Inbound protocol | How does the request arrive and in what protocol is the result returned? | REST controller, Kafka listener, gRPC handler |
| Use case | To complete the operation, how must the business steps and dependencies be orchestrated? | `PlaceOrderUseCase`, `CancelOrderUseCase` |
| Business domain | Which rules must hold regardless of who calls and where data is stored? | `Order`, `OrderLine`, valid state transitions |
| Outbound integration | Which technology executes the interaction with the outside world? | Postgres repository, Payment HTTP client, Kafka producer |

This separation is about **responsibilities inside a logical service**. It does not require each layer to run in its own process or become a separate Microservice.

## 2. Processing Flow Diagram and Dependency Direction

The Port and Adapter / Hexagonal model can be expressed as follows:

~~~text
           ACTORS / INBOUND PROTOCOLS
       +-----------+-----------+-----------+
       | REST API  | gRPC      | Message   |
       | Controller| Handler   | Listener  |
       +-----+-----+-----+-----+-----+-----+
             |           |           |
             v           v           v
       +-----------------------------------+
       |         Application layer         |
       | PlaceOrder / CancelOrder use case |
       | Input command / Output result     |
       +--------------+--------------------+
                      |
               calls domain
                      v
       +-----------------------------------+
       |             Domain                |
       | Order, invariants, domain rules   |
       +-----------------------------------+

       Application needs external capabilities via PORT
              /             |             \
             v              v              v
      OrderRepository  PaymentPort     EventPublisher
             ^              ^              ^
             | implements   | implements   | implements
      +------+-----+  +-----+--------+  +---+-----------+
      | Postgres    |  | PSP/HTTP     |  | Outbox/Kafka  |
      | adapter     |  | adapter      |  | adapter       |
      +-------------+  +--------------+  +---------------+
                 OUTBOUND INTEGRATIONS
~~~

The **runtime call flow** may go from the controller to the use case, then to the domain and the database adapter. However, **source code dependency direction** must be managed differently: the domain should not import Spring MVC or database drivers; the use case depends on abstract contracts for external capabilities; infrastructure adapters depend on ports to implement communication.

In practice, there are many variations of package layout and interface placement. What matters is that dependencies are chosen deliberately, keeping business rules sufficiently independent of transport and technology.

### 2.1. Distinguishing Call Flow from Source Dependency

For example:

~~~text
Runtime call:
OrderController → PlaceOrderUseCase → OrderRepositoryAdapter → Database

Compile-time dependency:
OrderController → Application API
PlaceOrderUseCase → OrderRepository port
OrderRepositoryAdapter → OrderRepository port + JPA
Domain → only pure, necessary dependencies
~~~

The use case calls the port's `save()` method. The adapter executes the SQL query, but the application does not need to import `EntityManager` or `JdbcTemplate` to express its business intent.

## 3. Inbound Protocol Layer: Translating Requests into Application Intent

The protocol layer is where the system meets the rules of HTTP, gRPC, message brokers, WebSockets, or schedulers. It must understand **the transport mechanism**, but it should not own the entire business behavior.

### 3.1. Appropriate Responsibilities

- Declaring HTTP routes, methods, status codes, content types, and response headers.
- Deserialization, schema validation, and format checks at the boundary.
- Reading identity, correlation ID, trace context, idempotency key, and technical request metadata.
- Mapping the request DTO to a command/query for the application.
- Invoking the appropriate use case.
- Translating application results and errors into protocol-compliant responses.
- For message consumers: decoding events, handling envelopes/headers, and acknowledging or negatively acknowledging according to transport policy.
- For gRPC: mapping requests, responses, metadata, and status codes.
- For schedulers: dispatching application commands on schedule without duplicating business rules.

### 3.2. What Should Not Live in a Controller or Listener

- Calculating prices, discounts, and inventory reservation rules.
- Deciding on its own whether an order may transition from `PAID` to `CANCELLED`.
- Executing JPA queries directly for a complex workflow sequence when those queries are persistence details.
- Calling a Payment SDK and embedding arbitrary business retries directly inside an endpoint.
- Letting REST error names dictate the nature of a domain exception.
- Copy-pasting the same rules into both a REST controller and a Kafka listener.

A good sign: you can add a gRPC handler by writing little more than mapping code and calling the same use case; the business logic does not need to be rewritten.

### 3.3. Two Different Kinds of Validation

Consider `quantity` sent from a client:

- **Protocol validation:** Is the `quantity` field present? Is the JSON field a valid integer? Does the payload exceed the size limit?
- **Business validation:** Is `quantity` allowed to be greater than 0? Does it exceed the purchase limit under policy? Is the customer's status eligible to place an order?

Important business rules must be **protected in the domain or application according to ownership**, rather than relying solely on Bean Validation on a REST DTO. The reason is that the same use case may be invoked via messaging, CLI, tests, or another adapter.

Bean Validation remains useful for rejecting malformed requests early. Basic constraints can also be reinforced in value objects to protect invariants at the point of domain model creation.

### 3.4. Authentication and Authorization

- **Authentication:** determines who the caller is; typically performed in a security filter/gateway or protocol adapter.
- **Authorization at the application layer:** determines whether the caller has permission to execute the use case; this may rely on role, tenant, ownership, or business state policies.
- **Domain rule:** rules such as “only orders in `DRAFT` status may be confirmed” should not be turned into an HTTP-specific rule.

Identity information is passed into the use case behind a suitable abstraction, such as `ActorContext` or `PrincipalId`. Avoid having the domain import `HttpServletRequest` or `SecurityContextHolder` unless truly necessary.

## 4. Application Layer: Use Cases That Orchestrate Work

A use case answers “what will the system do to achieve this goal?” For example:

- `PlaceOrder`: accepts an order-creation command.
- `ConfirmPayment`: applies a verified payment outcome.
- `CancelOrder`: evaluates cancellation eligibility and commands a state transition.
- `ReserveStock`: requests reserving inventory according to the business contract.
- `GetOrderDetails`: combines data into a view for the user.

### 4.1. Typical Structure of a Use Case

~~~text
Input command / Query
          |
          v
Check identity and use-case-level preconditions
          |
          v
Load data via port or repository
          |
          v
Invoke domain model to evaluate rules and transition state
          |
          v
Persist and record integration intent/event
          |
          v
Return application result or categorized business error
~~~

Use cases should be specific enough, with clear inputs and outputs. Goal-oriented naming helps avoid a “God Service” containing hundreds of unrelated methods.

### 4.2. Use Cases Own Orchestration; the Domain Owns Invariants

For example:
- The use case loads the current order, checks authorization, calls `Order.cancel()`, and saves.
- The domain method `Order.cancel()` checks which statuses can transition to `CANCELLED`, records the cancellation reason, and protects invariants.

If the same state-transition rule appears across three use cases, consider moving it into the appropriate domain entity or policy. If logic only concerns the order of calling ports, transactions, or the actor's permissions within the flow, it usually belongs in the application layer.

### 4.3. Do You Need One Use Case per Endpoint?

Not necessarily. A use case is a **business-meaningful action**, not merely a URL or a message topic. Two endpoints over different protocols can invoke the same use case; a large endpoint may need to orchestrate multiple steps through one use case. However, do not create a generic `executeEverything()` use case that strips away the meaning of the action.

### 4.4. Should Application Services Depend on Spring?

Some projects use `@Service`, `@Transactional`, and DI directly in the application layer for pragmatism. Other projects keep the application layer in pure Java and place transactions in a decorator or adapter. Both approaches can work if dependency rules are clearly defined.

What must be avoided is forcing the application layer to know about HTTP responses, JPA entity binding, or class names from an external payment SDK. Framework annotations are not automatically a problem; **coupling that makes change difficult** is what must be controlled.

## 5. Domain Layer: Expressing the Model and Protecting Invariants

The domain contains business-specific concepts and rules:

- Entities with identity and behavior.
- Immutable value objects representing values such as `Money`, `Address`, `Quantity`.
- Aggregates and aggregate roots protecting invariants within an appropriate transaction boundary.
- Domain services/policies for business rules that do not naturally belong to a single entity.
- Domain events describing something that has happened in business terms.

For example, an order in `PAID` status must not transition backward to `DRAFT`. That is a rule of the Ordering domain and must apply across every entry path, regardless of whether the request comes from REST or Kafka.

### 5.1. Example of a Behavior-Focused Entity

~~~java
public enum OrderStatus {
    DRAFT, CONFIRMED, CANCELLED
}

public final class Order {
    private final String id;
    private OrderStatus status;

    public Order(String id) {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException("order id is required");
        }
        this.id = id;
        this.status = OrderStatus.DRAFT;
    }

    public void confirm() {
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException(
                    "Only draft orders may be confirmed");
        }
        status = OrderStatus.CONFIRMED;
    }

    public void cancel() {
        if (status == OrderStatus.CANCELLED) {
            return; // idempotent per illustrative rule
        }
        if (status == OrderStatus.CONFIRMED) {
            throw new IllegalStateException(
                    "Confirmed orders require a separate cancellation flow");
        }
        status = OrderStatus.CANCELLED;
    }

    public String id() { return id; }
    public OrderStatus status() { return status; }
}
~~~

This example only illustrates state invariants. In a real system, transition choices, versioning, and rollback must come from domain experts; whether calling `cancel()` multiple times should be idempotent or raise an error is also a business decision.

### 5.2. The Domain Should Not Know About Transport Technology

Forms of coupling to avoid:
- `Order.confirm(HttpServletRequest request)`.
- `PricingPolicy.apply(StripePaymentIntent paymentIntent)`.
- `Order.onEvent(KafkaConsumerRecord record)`.
- `Inventory.reserve(JpaRepository entityRepository)`.
- A domain entity throwing `ResponseStatusException` to assign HTTP 409 itself.

Instead, the use case or adapter translates transport and SDK data into value objects, commands, or domain types. The domain can throw exceptions or return results with business meaning; the protocol adapter decides how to map them to HTTP/gRPC statuses.

### 5.3. Domain Events Differ from Integration Events

A domain event such as `OrderConfirmed` can be emitted from the model to describe a business outcome. An integration event such as `order.confirmed.v1` is a **public contract between services**, requiring versioning, schema, compatibility guarantees, and minimal data.

Do not serialize raw domain events or entities directly onto Kafka by default. A mapper/publisher in the application or adapter should deliberately translate the internal model into the external contract.

## 6. External Integration Layer: Implementing Technical Contracts

Whenever a use case needs to call anything outside the core logic, consider describing that capability with a port:

- `OrderStore` / `OrderRepository`: loads and saves aggregates.
- `InventoryReservationPort`: reserves or releases stock.
- `PaymentProviderPort`: requests creating a payment transaction.
- `NotificationPort`: sends emails or push notifications.
- `EventPublisher` / `OutboxPort`: records or publishes events.
- `Clock`, `IdGenerator`, `FraudCheckPort` when time, IDs, or fraud-checking services need to be controlled.

**Outbound adapters** implement ports using concrete technology:
- `JpaOrderRepositoryAdapter`, `JdbcOrderRepositoryAdapter`.
- `PaymentHttpAdapter`.
- `KafkaEventPublisher` or `OutboxRepository`.
- `S3ObjectStorageAdapter`.
- `SmtpNotificationAdapter`.

### 6.1. Why Does the Interface Belong to the Side Needing the Capability?

The application should be able to say “I need to save an `Order`” without knowing whether PostgreSQL, MongoDB, or an internal API executes it. Therefore, the `OrderRepository` interface is typically placed in the appropriate domain/application module, and the infrastructure adapter implements it.

Do not force an interface to mirror a vendor's CRUD or SDK shape if the use case only needs a business-meaningful operation like `reserveInventory()`. A good port reflects **internal needs**, without leaking the design of an external tool.

### 6.2. Anti-Corruption Layer for External Integrations

Suppose a payment provider returns statuses:
- `Succeeded`
- `RequiresAction`
- `Processing`
- `Failed`

Your system's Payments domain might use statuses:
- `PAYMENT_PENDING`
- `PAYMENT_AUTHORIZED`
- `PAYMENT_REJECTED`

Internal entities should not store raw vendor enums directly when their semantics do not align. The adapter is responsible for translating:

~~~text
Payment provider response
    |
    v
Vendor DTO / SDK model
    |
    v
Translation / Anti-Corruption Layer
    |
    v
PaymentAuthorizationResult (internal contract)
    |
    v
Application use case / Domain
~~~

If you switch from provider A to B, many differences can be isolated inside the adapter. However, an adapter cannot hide every difference: if B has a fundamentally different hold-and-settlement model, you may need to explicitly update the contract and business workflow.

### 6.3. Where Do Timeouts, Retries, and Circuit Breakers Live?

- The adapter understands technical errors such as connection timeouts, HTTP 503, gRPC unavailable, and how to interact with the partner's API.
- The application decides whether an operation can be retried in business terms, intermediate states, and recovery steps.
- The domain enforces invariants that must hold even across retries or duplicate messages.
- Infrastructure provides deadlines, bounded retries, jitter, circuit breakers, rate limits, and observability.

For example, retrying an idempotent `GET` is usually safer than retrying a payment `POST` without an idempotency key. An adapter must not silently retry a transaction-creation operation if it is unclear whether the partner might execute it twice.

## 7. Packaging a Spring Boot Microservice by Responsibility

One way to organize packages:

~~~text
order-service/
  src/main/java/com/example/orders/
    domain/
      model/
        Order.java
        OrderLine.java
        OrderStatus.java
      policy/
      event/
    application/
      port/in/
        PlaceOrderUseCase.java
        GetOrderUseCase.java
      port/out/
        OrderRepository.java
        InventoryReservationPort.java
        OutboxPort.java
      command/
        PlaceOrderCommand.java
      result/
        PlaceOrderResult.java
      service/
        PlaceOrderService.java
    adapter/
      in/
        rest/
          OrderController.java
          PlaceOrderRequest.java
          OrderResponse.java
          RestExceptionHandler.java
        messaging/
          InventoryEventListener.java
      out/
        persistence/
          JpaOrderRepositoryAdapter.java
          OrderJpaEntity.java
          SpringDataOrderRepository.java
        inventory/
          InventoryHttpAdapter.java
          InventoryApiDto.java
        messaging/
          OutboxJpaAdapter.java
    config/
      BeanConfiguration.java
      SecurityConfiguration.java
~~~

This is an example of an **Ordering service**; package names or grouping may differ. You can organize by feature first, then separate domain/application/adapter inside each feature. What matters is not a single folder template, but keeping dependency boundaries protected.

### 7.1. When to Use a Multi-Module Build

For large systems or when you want to enforce import restrictions at compile time, you can use multiple Gradle modules:
- `orders-domain`: no dependency on Spring Web, drivers, or SDKs.
- `orders-application`: depends on domain and ports.
- `orders-adapters`: depends on application/domain and the corresponding technologies.
- `orders-bootstrap`: initializes configuration, wiring, and executable entry point.

However, do not split into many Gradle modules just to look “clean” on a diagram. For small services, package boundaries and architecture tests may suffice. What matters is preventing developers from accidentally using infrastructure classes in the domain or leaking transport details into use cases.

### 7.2. External Service Boundaries Are Still a Separate Question

`order-service` can contain all four layers inside a single JAR. It is not the case that the REST controller is one Microservice, `OrderUseCase` is a second Microservice, and the database adapter is a third Microservice. Splitting an application into multiple processes must be based on business capabilities, ownership, data, and independent deployment needs.

## 8. Java Example: From REST to Application and Domain

Let us build a small example of creating an `Order` in `DRAFT` status, saving it, and returning its ID.

### 8.1. Use Case Command and Result

~~~java
package com.example.orders.application;

public record PlaceOrderCommand(
        String customerId,
        String productId,
        int quantity) {}

public record PlaceOrderResult(
        String orderId,
        String status) {}

public interface PlaceOrderUseCase {
    PlaceOrderResult place(PlaceOrderCommand command);
}
~~~

The command describes the input for a business goal; it contains no `HttpServletRequest`, `ResponseEntity`, or transport annotations. The domain enforces quantity and status invariants at the appropriate point.

### 8.2. Storage and ID Generation Ports

~~~java
package com.example.orders.application.port;

import com.example.orders.domain.Order;
import java.util.Optional;

public interface OrderRepository {
    void save(Order order);
    Optional<Order> findById(String id);
}

public interface IdGenerator {
    String newOrderId();
}
~~~

The application does not specify whether it writes to MySQL, PostgreSQL, or a document store; the adapter implements that detail.

### 8.3. Orchestrating Use Case

~~~java
package com.example.orders.application;

import com.example.orders.application.port.IdGenerator;
import com.example.orders.application.port.OrderRepository;
import com.example.orders.domain.Order;

public final class PlaceOrderService implements PlaceOrderUseCase {
    private final OrderRepository orders;
    private final IdGenerator ids;

    public PlaceOrderService(OrderRepository orders, IdGenerator ids) {
        this.orders = orders;
        this.ids = ids;
    }

    @Override
    public PlaceOrderResult place(PlaceOrderCommand command) {
        if (command.customerId() == null ||
                command.customerId().isBlank()) {
            throw new IllegalArgumentException(
                    "customerId is required");
        }

        Order order = Order.draft(
                ids.newOrderId(),
                command.customerId(),
                command.productId(),
                command.quantity());

        orders.save(order);
        return new PlaceOrderResult(order.id(), order.status().name());
    }
}
~~~

In this example, `Order.draft(...)` is a **domain factory** that must validate quantity, product, and the invariants of a draft order. The example focuses on dependency paths, not full production application code.

### 8.4. REST Controller Mapping Only Transport

~~~java
package com.example.orders.adapter.in.rest;

import com.example.orders.application.PlaceOrderCommand;
import com.example.orders.application.PlaceOrderResult;
import com.example.orders.application.PlaceOrderUseCase;
import jakarta.validation.Valid;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.*;

record PlaceOrderRequest(
        @NotBlank String customerId,
        @NotBlank String productId,
        @Min(1) int quantity) {}

@RestController
@RequestMapping("/orders")
public final class OrderController {
    private final PlaceOrderUseCase placeOrder;

    public OrderController(PlaceOrderUseCase placeOrder) {
        this.placeOrder = placeOrder;
    }

    @PostMapping
    @ResponseStatus(HttpStatus.CREATED)
    public PlaceOrderResult place(@Valid @RequestBody PlaceOrderRequest r) {
        return placeOrder.place(new PlaceOrderCommand(
                r.customerId(), r.productId(), r.quantity()));
    }
}
~~~

The controller knows the REST route, input validation, and response status. It does not know about the `orders` table, the database type, or state transition logic. In a real system, it is advisable to keep protocol response DTOs separate from application results when external contracts need independent versioning.

### 8.5. Persistence Adapter Mapping Between Model and Database

~~~java
package com.example.orders.adapter.out.persistence;

import com.example.orders.application.port.OrderRepository;
import com.example.orders.domain.Order;
import java.util.Optional;

public final class JpaOrderRepositoryAdapter implements OrderRepository {
    private final SpringDataOrderJpaRepository jpa;

    public JpaOrderRepositoryAdapter(SpringDataOrderJpaRepository jpa) {
        this.jpa = jpa;
    }

    @Override
    public void save(Order order) {
        OrderJpaEntity row = OrderJpaMapper.toEntity(order);
        jpa.save(row);
    }

    @Override
    public Optional<Order> findById(String id) {
        return jpa.findById(id).map(OrderJpaMapper::toDomain);
    }
}
~~~

`OrderJpaEntity` is the storage-mapping class, not necessarily the domain entity itself. The adapter is responsible for mapping and ORM details. If you choose to make the domain entity double as the JPA entity, you need to understand the accepted coupling and its impact on modeling and testing.

### 8.6. Wiring the Components

~~~java
@Configuration
public class OrderApplicationConfiguration {
    @Bean
    PlaceOrderUseCase placeOrderUseCase(
            OrderRepository repository,
            IdGenerator idGenerator) {
        return new PlaceOrderService(repository, idGenerator);
    }
}
~~~

The adapter uses Spring DI to wire objects together. The requirement is that each port has a suitable implementation, persistence configuration is enabled, and transaction boundaries are defined. The `@Configuration` annotation is only an example of an assembly point, not a rigid architectural requirement.

## 9. A Single Use Case Invoked from Multiple Protocols

Suppose the same order-creation behavior can originate from:
- A REST request from the web application.
- A message from an offline ordering channel.
- A scheduler processing pre-imported orders.

All three inbound adapters can call `PlaceOrderUseCase` after resolving identity, authorization, and mapping the data into a common command.

~~~text
POST /orders -----------------------+
                                    |
Kafka order.requested --------------+----> PlaceOrderUseCase
                                    |           |
Scheduled import job ---------------+           v
                                              Domain
                                                 |
                                                 v
                                          OrderRepository
~~~

These adapters **should not** copy-paste separate `Order` creation logic. However, they have different delivery semantics:
- REST has timeouts and returns a synchronous response.
- Kafka may deliver duplicates (at-least-once), deliver late, or deliver out of expected order.
- A scheduler may be re-run after a failure.

Therefore, the use case or business layer needs an appropriate **idempotency contract**, rather than assuming every adapter invokes it strictly once. Transport adapters handle receiving and ACKing; application and persistence protect business effects against duplication.

### 9.1. Message Listener Example

~~~java
@Component
public final class OrderRequestListener {
    private final PlaceOrderUseCase placeOrder;

    public OrderRequestListener(PlaceOrderUseCase placeOrder) {
        this.placeOrder = placeOrder;
    }

    @KafkaListener(topics = "order.requests.v1")
    public void onMessage(OrderRequestedEvent event) {
        placeOrder.place(new PlaceOrderCommand(
                event.customerId(),
                event.productId(),
                event.quantity()));
    }
}
~~~

This example only illustrates mapping. A real application must:
- Use `eventId`/`commandId` or a business key to prevent duplicate processing.
- Determine the schema/version of `OrderRequestedEvent`.
- Distinguish retryable errors from non-retryable errors.
- Acknowledge the message only after processing effects have reached the required commitment.
- Define dead-letter queues, backoff, and event ordering if the business requires them.

Designing the application contract to handle duplicate commands must account for database persistence; adding an in-memory `Map` of `eventId`s is insufficient across multiple instances or after restarts.

## 10. Separating Transactions, Side Effects, and Distributed Integration

Inside a Microservice, a local database transaction protects data changes within the scope supported by that DB. However, that transaction does not automatically encompass an HTTP request to Inventory, a payment PSP, or a Kafka publish.

### 10.1. Avoiding Confusing One Transaction with a Cross-Service Business Process

Consider an ordering flow consisting of:
1. Creating an `Order` in `PENDING` status.
2. Asking Inventory to reserve stock.
3. Asking Payments to initiate payment.
4. Transitioning state after receiving the results.

If you execute all of this inside an HTTP controller with `@Transactional` wrapping the wait for two external services, the DB transaction may stay open for a long time, hold locks, and still fail to roll back effects that already happened at the PSP. An internal transaction annotation does not turn a network call into a distributed ACID transaction.

Depending on business needs, a design may use:
- A state machine or saga orchestrating states and compensating actions.
- A transactional outbox to tie state changes and the intent to publish an event into the same local transaction.
- An idempotency key for commands that may be re-delivered.
- A correlation ID to link events across multiple systems.
- Timeouts, bounded retries, and `UNKNOWN`/`PENDING` states when an external dependency's outcome is not yet known.

### 10.2. Outbox Example

~~~text
POST /orders
     |
     v
PlaceOrderUseCase
     |
     +-- within the same local DB transaction:
     |      save Order(PENDING)
     |      save OutboxEvent(OrderPlaced)
     |
     v
HTTP 202 / 201 per order-creation contract
     |
     v
Outbox relay → Broker → Inventory/Payments consumers
                                |
                                v
                         emit outcomes
                                |
                                v
                        Order workflow update
~~~

An outbox increases the likelihood of durable event publishing after the transaction commits, though the relay may still send duplicates; consumers must be idempotent. Whether to return `201` or `202` depends on the meaning of the created resource and when the system confirms the action; do not claim “paid” when only `PENDING` has been persisted.

### 10.3. Where to Place the Transaction Boundary

- The application use case or a decorator around the use case can define the transaction for saving `Order` + `OutboxEvent`.
- The domain enforces rules and mutates state within that transaction, without needing to start a database transaction itself.
- The repository adapter executes the persistence commands.
- The message publisher/relay interacts with the broker after the transaction.
- The inbound adapter expresses the outcome over the protocol.

You can place `@Transactional` on an application service in a Spring Boot application. The rule belongs to the **business transaction boundary**, and does not necessarily require splitting the technical annotation into a separate class for every project.

## 11. Mapping Errors Across the Four Layers

Each layer should use an **error language aligned with its responsibility**.

For example, when cancelling an already shipped order:

~~~text
Domain:
  OrderAlreadyShipped / CancellationNotAllowed

Application:
  Returns use-case failure meaning "cannot cancel due to state"

REST adapter:
  Maps per API contract → 409 Conflict or appropriate status

gRPC adapter:
  Maps → FAILED_PRECONDITION for example

Message adapter:
  Records business rejection, routes to appropriate handling flow
~~~

The same business error should not be tied to `ResponseStatusException` from the domain. Each inbound adapter expresses the error according to its own contract.

For integration errors:

~~~text
HTTP client adapter:
  Connection timeout / vendor 503

Outbound port:
  ExternalServiceUnavailable or "unknown" outcome

Application:
  Decides whether retry is safe, records PENDING status,
  or returns an incomplete outcome

Inbound adapter:
  Returns corresponding HTTP/gRPC/message outcome
~~~

Distinguish **deterministic business errors** (insufficient stock, non-cancellable order) from **potentially transient technical errors** (timeout, unresponsive broker). A payment timeout does not automatically mean the transaction was declined; the PSP may have succeeded while the response was lost.

### Suggested Error Ownership Table

| Situation | Primary Detection Point | Handling Decision |
| --- | --- | --- |
| Invalid JSON | Inbound adapter | Return format error per protocol |
| Caller lacks permission | Security/application | Reject use case per policy |
| `Quantity <= 0` | Domain value object / rule | Protect invariant |
| Order already shipped | Domain | Disallow invalid transition |
| Database connection timeout | Persistence adapter | Surface categorized technical error to application |
| PSP returns decline code | Payment adapter translates status | Application/domain applies payment status |
| Duplicate message | Inbox/idempotency mechanism | Protect business effect per delivery contract |
| DTO mapping error | Inbound/outbound adapter | Identify invalid data/contract |

## 12. External Contracts Differ from Internal Models

In Microservices, the contract between services is a critical boundary of change. Avoid exposing raw domain entities or JPA entities directly in APIs or events.

### 12.1. Clearly Categorizing Models

| Kind | Who Uses It? | Example |
| --- | --- | --- |
| Transport request DTO | REST/gRPC/message adapter | `PlaceOrderRequest` |
| Application command/query | Use case | `PlaceOrderCommand` |
| Domain model | Business rules and state | `Order`, `OrderLine` |
| Persistence model | Database adapter | `OrderJpaEntity` |
| External API DTO | Adapter calling another service | `InventoryReserveRequest` |
| Integration event | Consumers in other systems | `order.placed.v1` |

Some models may share the same shape and be intentionally combined in small systems. Semantically, however, they have different reasons to change: changing a database column does not have to alter the public API; changing an API version must not silently alter `Order` invariants.

### 12.2. Contract Versioning

If a REST API, gRPC schema, or event has multiple consumers, apply compatibility principles:
- Add optional fields with clear defaults and semantics.
- Avoid changing the meaning of an existing field while keeping the same name.
- Support older consumers during staggered-version deployments.
- Define handling for unknown enums and missing fields.
- Maintain contract tests for important interactions.
- When breaking compatibility, introduce a new version and a migration plan.

This is the responsibility of the integration boundary and contract governance; do not force the domain to carry annotations solely to serve a specific transport's serializer.

## 13. Integration Between Microservices and Domain Boundaries

The four layers inside a service **do not replace** solving bounded contexts, data ownership, and deployment boundaries.

For example:
- Ordering has the `Order` domain and place/cancel order use cases.
- Inventory has the `StockItem` domain and reserve/release stock use cases.
- Payments has the `PaymentAttempt` domain and confirm-payment use cases.

If Ordering needs to reserve stock, it calls the outbound port `InventoryReservationPort`; the adapter implements the port using the Inventory service's public contract.

~~~text
Ordering service
+-----------------------------------------------+
| REST → PlaceOrderUseCase → Order domain       |
|                       |                       |
|                       v                       |
|             InventoryReservationPort          |
|                       ^                       |
|                       |                       |
|              InventoryHttpAdapter             |
+-----------------------+-----------------------+
                        |
                    Network
                        |
                        v
Inventory service
+-----------------------------------------------+
| Inventory REST/gRPC adapter                   |
|           ↓                                   |
| ReserveInventoryUseCase → StockItem domain    |
|           ↓                                   |
|        InventoryRepository                    |
+-----------------------------------------------+
~~~

Each service has its own protocol, use cases, domain, and adapters. **Ordering's outbound adapter must not read directly from Inventory's private database** if the goal is autonomous data ownership and independent deployment.

When both contexts still reside in a modular monolith, the adapter can be an internal module interface call. When split into separate deployments, the adapter switches to HTTP/gRPC or messaging without the use case needing to learn transport syntax. Nevertheless, error semantics and consistency change due to the network boundary; the application must update its handling contract accordingly, not merely swap a URL.

## 14. Splitting Sync and Async to Match Business Needs

### 14.1. Synchronous When an Immediate Answer Is Needed

HTTP/gRPC suits queries or commands that need an immediate response within a bounded latency budget.

Examples:
- A user viewing order details.
- The system querying a pricing quote policy needed to finalize checkout.
- A user requesting cancellation and needing to know immediately whether it was accepted.

Define timeouts, retry safety, fallbacks, and how to handle uncertainty about whether downstream executed the operation.

### 14.2. Asynchronous When Completion Can Happen Later

A message broker or queue suits:
- Sending an email when an order is confirmed.
- Generating documents or reports.
- Synchronizing search projections.
- Orchestrating long-running multi-step workflows or ones prone to transient errors.

However, async introduces eventual consistency and intermediate states. You need event contracts, consumer idempotency, DLQs, observability, and a way to query progress.

### 14.3. Protocol Choice Does Not Change the Domain Model

The same `ConfirmPayment` use case can be invoked when a valid webhook arrives over HTTP or when a verified event arrives on the broker. Adapters translate the transport payload into a unified application command. The domain still decides which payment state transitions are valid.

Note: webhooks can be forged; signature verification and replay windows belong to the transport/security layer. Verifying that an incoming event is authentic does not replace business idempotency for the confirmation operation.

## 15. Placing Cross-Cutting Concerns in the Right Spot

Some capabilities span multiple layers, but their code should not be scattered arbitrarily.

| Concern | Typical Appropriate Responsibility | What to Avoid |
| --- | --- | --- |
| Authentication | Gateway/security filter/inbound adapter | Domain parsing JWTs directly |
| Use case authorization | Application/domain policy as needed | Checking only in REST and skipping consumers |
| Logging, tracing | Middleware/interceptor/adapter and use case with context | Putting trace SDK calls into business entities |
| Metrics | Protocol/service/infra instrumentation | Tying business decision logic to metric names |
| Transaction | Application boundary or decorator | Keeping DB transactions open across long network calls |
| Retry / timeout | Outbound adapter + app policy | Unbounded retries on non-idempotent commands |
| Cache | Query adapter or application policy | Caches violating business invariants |
| Serialization | Inbound/outbound adapters | Forcing the domain to depend on vendor JSON/Avro types |
| Config, secrets | Runtime/bootstrap/infra | Hardcoding tokens in domain or controllers |
| Feature flags | Application decision / configuration | Scattering random conditionals across entities and adapters |
| Audit | Use case/domain event + persistence adapter | Relying solely on HTTP logs as reliable audit trails |

There is no single “one place” for every concern. For example, identity is authenticated at the protocol layer, yet resource access rights must still be enforced when the application is invoked from different entry points.

## 16. Testing Strategy Along the Boundaries

A clear division of responsibilities makes tests align closer to behavior.

### 16.1. Domain Tests: Verifying Rules

You do not need an HTTP server or database just to verify that `Order.confirm()` transitions from `DRAFT` to `CONFIRMED` while `CANCELLED` is rejected. These are fast tests for invariants.

### 16.2. Application Use-Case Tests: Faking Ports

Use a fake/in-memory `OrderRepository` and a fake `IdGenerator` to verify:
- The use case invokes the right rules.
- It does not persist when business preconditions fail.
- It writes the expected result and state.
- It handles categorized errors according to policy.

~~~java
// Illustrative use-case test (pseudo-fixture).
OrderRepository fakeOrders = new InMemoryOrderRepository();
IdGenerator fixedIds = () -> "ord-test-1";

PlaceOrderUseCase useCase =
        new PlaceOrderService(fakeOrders, fixedIds);

PlaceOrderResult result =
        useCase.place(new PlaceOrderCommand("cus-1", "sku-1", 2));

assertEquals("ord-test-1", result.orderId());
assertTrue(fakeOrders.findById(result.orderId()).isPresent());
~~~

If data operations require concurrency or transaction semantics, fakes cannot replace integration tests against a real database.

### 16.3. Protocol Adapter Tests: Verifying Input/Output Contracts

For REST:
- Routes, validation, status codes, headers, error mapping.
- Security and actor-based authorization.
- Serialization, field names, and malformed payloads.
- Version compatibility if applicable.

MVC/`WebTestClient` tests can stub out the use case to focus on the protocol, supplemented by integration tests for critical routes.

### 16.4. Outbound Adapter Tests: Verifying Real Integrations

- Persistence adapters: mappings and transactions with an appropriate database.
- HTTP clients: timeouts, status handling, schemas, and error translation.
- Kafka producers/consumers: event format, headers, ACK, duplicate behavior.
- Outbox relays: retries, ordering, and at-least-once guarantees per contract.

A fake payment gateway in unit tests does not prove a real PSP handles timeouts properly. Integration/contract tests at real boundaries are needed; the scope of staging/sandbox testing depends on the provider.

### 16.5. Selective End-to-End Tests

Test critical journeys such as placing an order and confirming payment, especially asynchronous states and cross-service failures. Avoid putting all business logic into slow, hard-to-isolate E2E tests; domain/application tests should cover detailed rules.

## 17. Common Design Mistakes

### 17.1. Fat Controller

The controller reads the database, calculates prices, calls the PSP, publishes events, and directly returns domain entities.

**Consequence:** switching from REST to gRPC forces rewriting business logic; tests require both network and database; errors are hard to distinguish.

**Fix:** controllers only map transport → command; use cases orchestrate; the domain protects rules; adapters handle external communication.

### 17.2. Extreme Anemic Domain

All rules reside in `ApplicationService`; the domain consists solely of getters and setters.

**Consequence:** an invariant must be duplicated across multiple use cases; there is no centralized point protecting state.

**Fix:** move state rules and invariants into aggregates, value objects, or domain policies where they have clear meaning.

Not every simple CRUD application needs a complex domain model. Increase structure only in proportion to business complexity.

### 17.3. Domain Depending on Infrastructure

The domain instantiates `KafkaTemplate`, accesses `EntityManager`, or imports a PSP SDK.

**Consequence:** changing vendors or running unit tests pulls in unrelated technical configuration.

**Fix:** push connection details into outbound adapters; let the domain describe data and rules in pure types.

### 17.4. Use Case Returning `ResponseEntity`

The application layer becomes locked to HTTP statuses and headers, making reuse from a message consumer difficult.

**Consequence:** business logic leaks HTTP semantics.

**Fix:** return application results or errors carrying business meaning; the REST adapter maps them to an appropriate `ResponseEntity`.

### 17.5. Every Endpoint Implementing Its Own Business Logic

REST, Kafka, and a scheduler each re-implement order confirmation rules.

**Consequence:** the same action produces different outcomes depending on the entry channel.

**Fix:** share the use case and domain; let adapters handle delivery differences.

### 17.6. Ports Mirroring Raw Vendor APIs

`PaymentPort` exposes a batch of methods with vendor-specific DTOs, coupling the application to the PSP's structure.

**Fix:** design ports around goals like `authorizePayment()` or `capturePayment()`; let the adapter translate SDK types into domain/application results.

### 17.7. Splitting Into Too Many Pointless Layers

A tiny CRUD flow goes `Controller → Facade → Manager → Service → Handler → Repository`, where every layer merely forwards the call.

**Consequence:** increases navigation overhead without creating real responsibility boundaries.

**Fix:** create abstractions only to protect real axes of change. You do not need an interface for every class when there is no distinct contract or clear testing/architectural reason.

### 17.8. Network Calls Inside Overly Long Transactions

Holding database locks while waiting for the PSP or Inventory; timeouts cause backlogs and state cannot be rolled back globally.

**Fix:** define local transaction boundaries, business states, idempotency, and outbox/sagas where appropriate.

### 17.9. Sharing Database Entities Across Services

Multiple services share a JPA entity library and write to the same table.

**Consequence:** schema changes require coordinated multi-service deployments; data ownership becomes unclear.

**Fix:** separate domain models, contracts, and data ownership; integrate through meaningful APIs/events.

### 17.10. Treating HTTP 500 Errors as Business Failures

When Inventory times out, the application immediately marks “insufficient stock.”

**Consequence:** corrupted business state and unsafe retries.

**Fix:** distinguish `unavailable`/`unknown` from `rejected`; maintain deliberate state machines and reconciliation paths.

## 18. Process for Refactoring a Service with Mixed Responsibilities

Suppose you currently have a 600-line `OrderController`: parsing requests, calling JPA repositories, checking statuses, calling Inventory REST, processing payments, and publishing to Kafka.

You can improve it in this sequence:

1. **Map behaviors:** identify concrete use cases, invariants to protect, external systems called, and which data is authoritative.
2. **Create input commands/results:** convert protocol data into internal contracts; define clear response and error mappings.
3. **Extract rules into the domain:** create aggregates, value objects, and domain policies wherever true invariants exist.
4. **Create application use cases:** move step sequencing and workflow decisions into them.
5. **Define outbound ports:** describe required capabilities, then wrap DAOs, SDKs, and HTTP clients inside adapters.
6. **Slim down the controller:** keep routing, protocol validation, and result mapping; verify existing behavior.
7. **Define transactions and side effects:** keep long network calls out of DB transactions; use explicit states and an outbox where appropriate.
8. **Test boundaries:** domain tests, use-case tests, contract/integration tests, then E2E for critical paths.
9. **Measure before/after:** verify that latency, error rates, and business effects are preserved, and that changing transport or vendor becomes easier.

This can be done one use case at a time; rewriting the entire service at once is not required. Preserving existing API contracts and data during the transition is essential.

## 19. Microservice Design Checklist

Use these questions when writing new code or reviewing structure:

- [ ] Can every endpoint/message be mapped to a clear use case?
- [ ] Does the controller/listener focus on transport, mapping, and response/ACK handling?
- [ ] Does the application use case orchestrate achieving the goal without depending on transport or vendor SDKs?
- [ ] Does the domain protect critical invariants in the right place?
- [ ] Are protocol DTOs, application commands, domain models, and persistence models semantically separated?
- [ ] Are external dependencies represented by ports tailored to application needs?
- [ ] Do outbound adapters handle mapping, timeouts, retries, and technical error translation?
- [ ] Can business errors be presented across REST, gRPC, and messaging without duplicating rules?
- [ ] Do transaction boundaries avoid wrapping unnecessary network calls?
- [ ] Have idempotency, duplicate events, outbox, and asynchronous states been addressed for distributed flows?
- [ ] Do databases and cross-service contracts have concrete ownership?
- [ ] Can the domain and use cases be tested without starting an HTTP server or a real PSP?
- [ ] Are module/layer diagrams being mistaken for a diagram of how many Microservices to deploy?

## 20. Scenario Exercises

### Exercise 1 — Separating Responsibilities

A `POST /orders` endpoint currently:
1. Checks whether the JSON is missing `quantity`.
2. Checks whether the `Order` is locked under business policy.
3. Saves the order to PostgreSQL.
4. Calls the PSP over HTTP with an idempotency key.
5. Returns `201 Created` with the `orderId`.

Identify which layer each step primarily belongs to.

**Hint:** Step 1 is inbound protocol; step 2 is domain/application depending on where the rule sits; step 3 goes through a repository port and persistence adapter; step 4 goes through a payment port and HTTP adapter with workflow controlled by the application; step 5 is inbound protocol mapping. You also need to design transactions and payment states further, since a purely linear example does not handle all distributed failures.

### Exercise 2 — Adding a Kafka Consumer

Previously orders were only created via REST; now `order.requested.v1` must be consumed from Kafka. The team plans to copy all logic from `OrderController` into the listener.

**Question:** Why is that undesirable? What structure allows reusing the business logic properly?

**Hint:** The listener maps schema/event → common command → `PlaceOrderUseCase`; the domain protects the rules. Add inbox/idempotency per message delivery semantics instead of duplicating business logic.

### Exercise 3 — Changing Payment Providers

The system switches from PSP A to PSP B. PSP A returns `SUCCESS`/`ERROR`, whereas PSP B returns `AUTHORIZED`/`CAPTURED`/`REJECTED`/`PENDING`.

**Question:** Which parts should change, and which parts might need deliberate updates?

**Hint:** The adapter and ACL translate the PSP contract; the application/domain may need updates if the payment lifecycle genuinely differs. Do not force semantically different states into a single boolean `success`.

### Exercise 4 — Cross-Service Transaction

`PlaceOrderService` opens `@Transactional`, holds a DB lock, and calls Inventory and Payment over HTTP; Payment times out, yet later sends a webhook reporting success.

**Question:** Why can a local transaction not roll back the PSP? Which states and verification mechanisms would you use to prevent incorrect recording?

**Hint:** Local ACID only protects data within the same transactional resource. Use `PENDING`/`UNKNOWN`, idempotency keys, verified webhooks, reconciliation, an outbox, and appropriate orchestration/saga patterns.

### Exercise 5 — Distinguishing Layers from Services

A Spring Boot JAR contains a REST controller, `PlaceOrderUseCase`, the `Order` domain, and a Postgres adapter. The team wants to split the four parts into four containers to be “true Microservices.”

**Question:** What risks exist and what information is missing before deciding?

**Hint:** Internal layer decomposition is not equivalent to bounded context decomposition and deployment units. Examine business capabilities, data, transactions, ownership, release cadence, workload, fault isolation, and network/operational costs. All four responsibilities can remain in a single service with clear code boundaries.

## 21. Conclusion

Inside a Microservice, **protocols** handle talking to external actors; **use cases** orchestrate achieving goals; the **domain** holds the model and invariants; and **external integrations** execute access to databases, brokers, and other systems. Ports and adapters allow these responsibilities to interact without locking core logic into HTTP, JPA, or a specific vendor SDK.

This separation enables a business behavior to be reused across multiple channels, simplifies testing, eases swapping transport or storage, and clarifies where to handle timeouts, idempotency, transactions, and distributed failures. Complexity should match real needs: a small service does not need many layers just to look good on a diagram, yet key boundaries must still be protected. **A single Microservice can contain all four responsibility groups within one deployment unit.**
