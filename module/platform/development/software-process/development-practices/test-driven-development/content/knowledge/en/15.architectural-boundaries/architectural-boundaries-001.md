# Identifying Boundaries Between Domain, Application, and Infrastructure

When building software with Test-Driven Development (TDD), identifying the right architectural boundaries helps the team know which rules need independent testing, which workflows need application-level testing, and which integrations require a real environment. A common separation is **domain**, **application**, and **infrastructure**.

The domain describes the concepts, rules, and states that are meaningful to the organization's operations. The application layer orchestrates use cases, determines the sequence of work, and connects domain rules with the necessary dependencies. The infrastructure layer provides technical details such as databases, networking, message brokers, frameworks, and external services. These three parts work together to execute behavior, yet each has different reasons to change and different ways of being tested.

## 1. Why Do Architectural Boundaries Matter?

A system might start from a single service class. Over time, that class ends up validating order rules, calculating totals, querying the database, calling the inventory service, sending emails, and converting JSON. When a requirement changes, developers must understand and modify multiple types of responsibilities at once. Testing also becomes heavy because checking a simple rule requires spinning up a database, mocking HTTP, and configuring a framework.

Architectural boundaries help:

- Keep business rules close to the concepts they govern.
- Separate the sequence of a use case from specific storage or communication mechanisms.
- Replace databases, external services, or frameworks with minimal impact on domain rules.
- Choose the appropriate level of testing and maintain fast feedback during the Red–Green–Refactor cycle.
- Clarify where responsibility lies for transforming data between external models and internal models.

Boundaries are not about creating as many packages or interfaces as possible. A boundary is valuable when it separates parts with different reasons to change, reduces unnecessary dependencies, or enables testing a behavior independently.

## 2. Three Main Areas of Responsibility

### 2.1. Domain

The domain contains the model and rules that answer the question: **what does the business allow, and what must always hold true?** Depending on complexity, the domain may include:

- **Entity:** An object with identity and lifecycle, such as `Order`, `Account`, or `Subscription`.
- **Value object:** A value defined by its attributes and usually immutable, such as `Money`, `EmailAddress`, or `DateRange`.
- **Aggregate:** A cluster of objects with a consistency boundary and an aggregate root controlling changes.
- **Domain service:** A business rule that does not naturally belong to a specific entity or value object.
- **Domain event:** An event expressing something meaningful that happened in the domain, such as `OrderConfirmed`.

For example, a sales domain might specify:

- An order must have at least one order line before confirmation.
- The quantity of each line must be greater than 0.
- Unit prices and totals must not be negative.
- Only confirmed orders can transition to the paid state.
- A canceled order cannot continue to be shipped.

These rules do not need to know whether the application uses PostgreSQL or MySQL, calls an inventory service over HTTP or a message broker, or is triggered from a REST API or a command-line interface. Therefore, the domain typically does not depend on web frameworks, ORMs, HTTP clients, or deployment configuration.

### 2.2. Application

The application layer contains **use cases**: what work does the system perform when it receives a request from an external actor? This layer orchestrates steps, manages appropriate transaction boundaries, invokes the domain, and asks dependencies to perform external work.

For example, a `PlaceOrder` use case might:

1. Receive an order placement command from a customer.
2. Retrieve product and pricing information through a catalog access port.
3. Create the order using the domain model.
4. Request stock reservation through an inventory port.
5. Save the order through a repository port.
6. Return the order ID and result to the caller.

The application decides the **sequence** and coordination of steps. It should not re-implement business formulas that belong to the domain, nor should it contain SQL statements or specific HTTP details. Operations requiring external interaction are usually expressed via interfaces/ports defined by the application layer or business core.

The application may handle use-case concerns such as authorization, transaction orchestration, idempotency, command/result mapping, and boundary error handling. Rules like "an order must have at least one line" should still be enforced inside the domain so every call path complies.

### 2.3. Infrastructure

Infrastructure contains implementations of the technical details that the application or domain needs to use:

- Storage adapters using JPA, JDBC, MongoDB, or the file system.
- Adapters calling external services over HTTP, gRPC, or SDKs.
- Adapters sending and receiving messages from a broker.
- Dependency injection, framework, connection pool, and serialization configuration.
- Converters between external data models and internal models.

For example, `JpaOrderRepository` implements the `OrderRepository` interface by mapping the aggregate to a persistence entity and calling the ORM. `HttpInventoryAdapter` implements `InventoryPort` by sending requests to the inventory service. The domain and application only need to know the contracts they use; technical details live inside the adapters.

## 3. Boundary Diagram and Dependency Direction

An important principle of dependency-oriented architecture is that **details should depend on more stable policies**, rather than forcing business rules to depend on a specific framework or vendor. Interfaces can be placed inside the boundary, while concrete adapters outside implement those interfaces.

```mermaid
flowchart TB
    subgraph Outer["Outside / Infrastructure"]
        API["REST Controller"]
        DB["JPA / Database Adapter"]
        HTTP["HTTP Inventory Adapter"]
    end
    subgraph App["Application"]
        UC["PlaceOrder Use Case"]
        PORTS["Ports: OrderRepository, InventoryPort"]
    end
    subgraph Core["Domain"]
        ORDER["Order Aggregate"]
        RULES["Business Rules / Value Objects"]
    end
    API --> UC
    UC --> PORTS
    UC --> ORDER
    ORDER --> RULES
    DB -. "implements" .-> PORTS
    HTTP -. "implements" .-> PORTS
```

The diagram shows that the runtime call flow can go from controller through use case to port and then to adapter, while source-code dependencies point inward toward stable contracts. Adapters depend on interfaces to implement them; interfaces do not need to import adapter classes.

There is no single rule forcing every port to live in the application layer. A port serving a use case usually makes sense in the application layer. If an abstraction is a domain concept and is needed to express domain rules, it can belong to the domain. What matters is that placement reflects contract ownership and keeps the domain free of infrastructure details.

## 4. Distinguishing Domain Rules from Application Workflow

Two kinds of logic are frequently mixed together: domain rules and use-case orchestration.

| Question | Domain | Application |
|---|---|---|
| What drives behavior? | Business rules and state | Requests/use cases and coordination sequence |
| Primary data | Entity, value object, aggregate | Command, query, DTO, use case result |
| Example | Do not confirm an empty order | Receive command, fetch price, invoke domain, save order |
| Dependencies | Prefer no external technology dependencies | Depends on domain and ports needed for the use case |
| Typical testing | Unit tests with real objects | Use-case tests with fakes/stubs/mocks at ports |

A quick check: if the rule still holds true even when changing the interface from REST to a batch job, it likely belongs in the domain. If the logic describes the order of calling catalog, inventory, and repository to fulfill a specific request, it usually belongs in the application.

For instance, "every order must have at least one line before confirmation" is a domain rule. "Upon receiving an order command, fetch current prices before creating the order and save the result after reserving inventory" is an application flow. "Send an HTTP POST to `/reservations` with specific JSON" is an infrastructure detail.

## 5. End-to-End Example: Placing an Order Across Boundaries

Suppose the system needs to implement an order placement use case. The business assumptions of the example are:

- An order has at least one order line.
- Each order line has a positive quantity and a non-negative unit price.
- The total amount is calculated from the order lines.
- The order is saved only after checking and reserving inventory succeeds.
- The inventory port is an external system; the order database belongs to infrastructure.

### 5.1. Domain Expresses the Rules

```java
import java.util.List;

public final class Order {
    private final String id;
    private final List<OrderLine> lines;

    private Order(String id, List<OrderLine> lines) {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException("Order id is required");
        }
        if (lines == null || lines.isEmpty()) {
            throw new IllegalArgumentException("An order needs at least one line");
        }
        this.id = id;
        this.lines = List.copyOf(lines);
    }

    public static Order place(String id, List<OrderLine> lines) {
        return new Order(id, lines);
    }

    public String id() {
        return id;
    }

    public List<OrderLine> lines() {
        return lines;
    }

    public long total() {
        long total = 0L;
        for (OrderLine line : lines) {
            total = Math.addExact(total, line.subtotal());
        }
        return total;
    }
}
```

```java
public record OrderLine(String sku, long unitPrice, int quantity) {
    public OrderLine {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("SKU is required");
        }
        if (unitPrice < 0) {
            throw new IllegalArgumentException("Unit price cannot be negative");
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }
    }

    public long subtotal() {
        return Math.multiplyExact(unitPrice, quantity);
    }
}
```

The domain does not import JPA annotations, Spring components, HTTP clients, or JUnit. Invariants are protected immediately upon object creation; `List.copyOf` prevents callers from mutating the list after the aggregate is created. `Math.addExact` and `Math.multiplyExact` detect arithmetic overflow instead of silently producing an incorrect total. In a real monetary system, a `Money` value object with well-defined currency and rounding rules should be used.

### 5.2. Application Defines Ports and Orchestrates the Use Case

```java
import java.util.List;

public interface InventoryPort {
    boolean reserve(List<ReservationLine> lines);
}

public interface OrderRepository {
    void save(Order order);
}

public record ReservationLine(String sku, int quantity) {}

public record PlaceOrderCommand(String orderId, List<RequestedLine> lines) {}

public record RequestedLine(String sku, int quantity) {}

public record PlaceOrderResult(String orderId, long total) {}
```

The use case converts the command into the domain model, calls the inventory port, and saves the aggregate:

```java
import java.util.List;

public final class PlaceOrderHandler {
    private final ProductCatalog catalog;
    private final InventoryPort inventory;
    private final OrderRepository orders;

    public PlaceOrderHandler(
        ProductCatalog catalog,
        InventoryPort inventory,
        OrderRepository orders
    ) {
        this.catalog = catalog;
        this.inventory = inventory;
        this.orders = orders;
    }

    public PlaceOrderResult handle(PlaceOrderCommand command) {
        List<OrderLine> lines = command.lines().stream()
            .map(request -> {
                ProductPrice price = catalog.currentPrice(request.sku());
                return new OrderLine(
                    request.sku(), price.amount(), request.quantity()
                );
            })
            .toList();

        Order order = Order.place(command.orderId(), lines);

        List<ReservationLine> reservation = lines.stream()
            .map(line -> new ReservationLine(line.sku(), line.quantity()))
            .toList();

        if (!inventory.reserve(reservation)) {
            throw new InventoryUnavailableException();
        }

        orders.save(order);
        return new PlaceOrderResult(order.id(), order.total());
    }
}
```

`ProductCatalog`, `ProductPrice`, and `InventoryUnavailableException` are illustrative types to be defined in application/domain matching the project's contracts. The key point is that the handler coordinates the work and depends on ports; it knows nothing about SQL, URLs, JSON, or concrete implementation class names.

An important design note: the example above illustrates a simple flow and does not yet address distributed consistency. If inventory was reserved but saving the order fails, the system needs a policy to release the reservation or a compensating workflow. A standard database transaction cannot automatically roll back side effects that already occurred in an external HTTP service. Real systems may require expiring reservations, a saga/process manager, idempotent retries, or an outbox depending on requirements.

### 5.3. Infrastructure Implements the Ports

The persistence adapter can use JPA:

```java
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
}
```

The inventory adapter can use an HTTP client:

```java
public final class HttpInventoryAdapter implements InventoryPort {
    private final InventoryHttpClient client;

    public HttpInventoryAdapter(InventoryHttpClient client) {
        this.client = client;
    }

    @Override
    public boolean reserve(List<ReservationLine> lines) {
        ReservationResponse response = client.reserve(lines);
        return response.accepted();
    }
}
```

Types like `SpringDataOrderRepository`, `OrderMapper`, `InventoryHttpClient`, and `ReservationResponse` represent framework- or vendor-specific components. They belong to infrastructure. Adapters translate between internal contracts and external formats; do not let vendor data types leak into the domain without a clear reason.

## 6. Using TDD to Test Each Boundary

Once boundaries are identified, you can design appropriate Red–Green–Refactor cycles and test levels for each area.

### 6.1. Domain: Unit Tests with Real Objects

The domain can usually be tested quickly without starting a framework or database. For example:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.List;
import org.junit.jupiter.api.Test;

class OrderTest {
    @Test
    void calculatesTotalFromItsLines() {
        Order order = Order.place("ORDER-1", List.of(
            new OrderLine("SKU-A", 10_000L, 2),
            new OrderLine("SKU-B", 5_000L, 1)
        ));

        assertEquals(25_000L, order.total());
    }

    @Test
    void rejectsAnOrderWithoutLines() {
        assertThrows(
            IllegalArgumentException.class,
            () -> Order.place("ORDER-2", List.of())
        );
    }
}
```

These tests verify invariants and calculations in the domain. There is no need to mock `OrderLine` or create a fake database because those components are not part of the behavior under test.

### 6.2. Application: Testing Use Cases Through Ports

Use cases are typically tested using fakes or stubs for ports. For example, a fake repository stores aggregates in memory, and a fake inventory returns a configurable result:

```java
import java.util.HashMap;
import java.util.Map;

final class InMemoryOrderRepository implements OrderRepository {
    private final Map<String, Order> stored = new HashMap<>();

    @Override
    public void save(Order order) {
        stored.put(order.id(), order);
    }

    Order find(String id) {
        return stored.get(id);
    }
}

final class AlwaysAvailableInventory implements InventoryPort {
    @Override
    public boolean reserve(List<ReservationLine> lines) {
        return true;
    }
}
```

With fakes, tests can assert the use case result and that the order was saved into the in-memory repository. If a critical requirement is **do not call save when inventory rejects**, a mock can verify the forbidden interaction or a fake repository can confirm no order exists. Choose whichever expresses the contract most clearly.

There is no need to mock individual domain methods. Use real aggregates so application tests verify how the use case orchestrates the domain and ports.

### 6.3. Infrastructure: Integration Tests with Real Technology or Compatible Environments

JPA adapters should be tested against a test database to confirm mappings, queries, transactions, and constraints work. HTTP adapters should be tested against a mock HTTP server or sandbox to confirm serialization, URLs, headers, timeouts, and response code handling.

A mock of `SpringDataOrderRepository` only verifies that the adapter called the expected method on the mock; it does not prove that real SQL, mappings, or schemas work. A mock `InventoryHttpClient` likewise does not check the actual JSON sent over the wire. Use integration tests for those risks.

### 6.4. Checking Dependency Rules

Beyond behavioral tests, architecture tests can protect dependency direction. For example, a convention might require that the domain package never imports infrastructure packages or web frameworks. Tools like ArchUnit can automatically verify package/import rules.

Architecture tests do not replace design reviews. They simply enforce structural rules already agreed upon by the team, such as "domain does not depend on Spring" or "adapters only call published ports."

## 7. Boundary Matrix and Testing Strategy

| Area | Responsibility | Allowed Dependencies | Preferred Testing |
|---|---|---|---|
| Domain | Invariants, calculations, state transitions, business rules | Domain concepts and stable core libraries | Fast unit tests with real objects; property-based tests if many data cases exist |
| Application | Use case orchestration, transactions, access control, port coordination | Domain and interfaces/ports needed by the use case | Use case unit tests with fakes/stubs/mocks at boundaries |
| Infrastructure | Storage, HTTP, message brokers, frameworks, serialization | Application/domain contracts and specific technologies | Integration tests, contract tests, test containers, or sandboxes |
| Inbound adapter | Receiving requests from REST, CLI, messages, or UI | Application input ports/use cases | Web/API/adapter tests and selected system tests |
| Composition root | Wiring implementations and configuration | Concrete modules needed for startup | Configuration smoke tests and selected end-to-end tests |

There is no need to run end-to-end tests for every rule. Put the majority of business examples in domain unit tests, verify use-case sequencing in application tests, and reserve integration/system tests for boundaries with high technical or business risk.

## 8. How to Identify Boundaries in Existing Code

When reading a codebase without clear layering, you can trace through the following questions:

1. **Would this rule still hold if the technology changed?** If yes, it likely belongs to domain or application. If it talks about how to use a specific ORM, HTTP, or broker, it belongs to infrastructure.
2. **Does this rule answer what is permitted in the business?** If it checks invariants or state transitions, consider the domain.
3. **Which steps of a request is this code coordinating?** If it decides the order of calling components to complete a use case, consider the application.
4. **Does the code know about URLs, SQL, ORM annotations, JSON, or SDKs?** This is a sign of infrastructure or an adapter.
5. **Is there conversion between two data models?** Mappers at the boundary usually belong in adapters; conversion rules carrying business meaning may need to live in the domain.
6. **Who or what can cause this part to change?** If a business policy change forces modifying an adapter, the boundary may be leaking.

### Signs of Infrastructure Leaking into the Domain

- Entities carry ORM annotations or import framework classes solely to be persisted.
- Business rules directly call concrete repositories or HTTP clients.
- Domain models contain `HttpServletRequest`, `ResponseEntity`, `JpaRepository`, or vendor SDK types.
- Testing a simple rule requires starting a Spring context or database.
- Switching databases forces changes across many business rules.

Not every annotation or library makes a design wrong. Some systems accept ORM annotations in the domain to reduce mapping overhead. Evaluate the trade-offs: degree of coupling, replaceability, model clarity, and operational needs. The principle is to understand the dependencies being accepted rather than applying dogma.

## 9. Ports and Adapters and Clean Architecture

Two common architectural descriptions help model the boundaries above:

- **Hexagonal Architecture (Ports and Adapters):** The application/domain core exposes ports for required interactions. External adapters implement ports to connect databases, HTTP, UI, or brokers. The same port can have a real adapter, a fake, or a test adapter.
- **Clean Architecture:** Inner rings hold more stable policies; outer rings hold details. The dependency rule points inward, so frameworks and databases do not drive the domain model.

Both approaches share much common ground and do not mandate a specific folder structure. One project might place use cases and ports in an application module, domain in a separate module, and adapters in an infrastructure module; another project might organize by feature and split domain/application/adapter inside each feature.

What matters is that boundaries are reflected in the source code and tested, not merely drawn in documentation diagrams.

## 10. Common Layering Mistakes

| Mistake | Consequence | How to Improve |
|---|---|---|
| Putting all logic in application services | Bloated services; domain model reduced to plain data | Move business invariants and behavior to entities/value objects/domain services. |
| Letting domain directly call database or HTTP | Rules become tied to technology and hard to test independently | Define appropriate ports on the inside and implement adapters on the outside. |
| Putting everything into the domain | Domain contains orchestration, DTOs, or communication details | Separate business rules from workflow and mapping. |
| Creating an interface for every class | Many meaningless abstractions, hard to navigate code | Create ports at volatile boundaries or where substitution is needed. |
| Controllers containing business rules | REST, CLI, and batch may behave inconsistently | Controllers only forward requests to input ports/use cases. |
| Repositories returning ORM entities into domain | Domain model depends on persistence model | Use mappers or separate persistence models when coupling causes issues. |
| Using mocks instead of any integration tests | Fails to catch mapping, serialization, or real configuration bugs | Add integration/contract tests at boundaries. |
| Assuming a single DB transaction rolls back external services | Remote side effects may already have occurred | Design retries, idempotency, compensation, or an outbox as needed. |

## 11. Workflow for Applying TDD When Designing Boundaries

1. **Start from user behavior:** Write an example for the use case, inputs, outputs, and significant side effects.
2. **Extract domain rules:** Identify invariants, calculations, and state transitions; write unit tests with real domain objects.
3. **Define the workflow:** Describe the steps to coordinate; write application tests through ports with minimal fakes/stubs/mocks.
4. **Define port contracts:** Only create an interface when the use case needs an external capability or needs to isolate technical volatility.
5. **Implement adapters:** Write adapters for the database, HTTP, or broker; test using appropriate integration environments.
6. **Preserve dependency direction:** Ensure the domain does not import infrastructure details; add architecture tests if this rule needs automated protection.
7. **Refactor based on evidence:** When a new example shows an awkward boundary, move responsibilities and re-run relevant tests.

In each Red–Green–Refactor cycle, favor one small behavior. There is no need to design every module upfront before the first example; nor should you let a single large service accumulate every rule just because it feels easier to write at first.

## 12. Practice Exercise

A scheduling system has the following requirements: users may only book available time slots; a time slot cannot have two confirmed appointments; upon successful booking, the system saves the appointment and sends a notification.

Perform the following:

1. List the domain invariants regarding time slots, appointment states, and time conflicts.
2. Identify what steps and ports the `BookAppointment` use case needs to coordinate.
3. Point out infrastructure adapters that may be needed for the database, external calendar service, and email.
4. Write unit tests for domain rules covering invalid time slots and appointment states.
5. Write application tests using a fake calendar and fake repository to verify the booking flow.
6. Identify which interactions need verification, such as not sending an email when the slot is already taken.
7. Propose integration tests for the repository and notification adapter.
8. Draw the dependency direction and explain why the domain should not import email client classes or ORM entities.

When finished, explain which area a business policy change affects versus which area switching the email provider affects. This is a way to verify whether your boundaries accurately reflect reasons to change.

## Conclusion

The domain protects concepts, invariants, and business rules; the application orchestrates use cases through contracts; infrastructure realizes connections to databases, networks, frameworks, and external services. When boundaries are clear and dependencies point toward stable contracts, TDD can test the domain quickly, test workflows using test doubles, and verify adapters with integration tests. Choose boundaries according to actual responsibilities and reasons to change, then use tests and reviews to keep them clear as the system evolves.
