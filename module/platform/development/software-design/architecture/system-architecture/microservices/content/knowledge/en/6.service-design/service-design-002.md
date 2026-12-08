# Applying Layered Architecture and Ports and Adapters Within Each Microservice

## 1. Why Does a Microservice Still Need Internal Architecture?

Microservices is a way of dividing a **system** into services with distinct responsibilities, data, deployment lifecycles, and communication contracts. However, the fact that a service runs in an independent process or container says nothing about how the **source code inside** that service is organized.

A service can be small in code size and still be very hard to modify if controllers call the database directly, business rules are scattered across SQL queries, error handling lives in every layer, or switching a message broker provider requires editing dozens of use cases. Conversely, a service with clear modules and dependency management is usually easier to test, deploy, and maintain.

Two useful organizational styles are:

- **Layered Architecture:** divides source code by role—such as presentation, application, domain, and infrastructure/persistence—and regulates which layer may call which.
- **Ports and Adapters (Hexagonal Architecture):** places business logic and use cases at the core, defines interactions through interfaces (ports), and attaches adapters for REST, databases, brokers, or external systems.

Both apply **inside each service**, without requiring the entire system to use the same framework or package layout. A simple microservice may only need a few clear classes; a service owning complex business rules may need a rich domain model and multiple ports. What matters is **keeping business logic, use-case orchestration, and technical details in their proper places**.

### Learning Objectives

After studying this lesson, the reader will be able to:

1. Distinguish microservice boundaries from internal layer/module boundaries.
2. Diagram the dependency directions of Layered Architecture and Ports and Adapters.
3. Assign responsibilities to REST controllers, application services, domain models, repositories, message adapters, and technical components.
4. Design use cases that can run and be tested without starting a web server or a real database.
5. Choose just enough architectural complexity, recognize signs of inverted dependencies, and refactor code incrementally.

## 2. Three Kinds of Boundaries to Keep Separate

| Boundary | Question Answered | Examples |
| --- | --- | --- |
| Service boundary | Which business capability is the service responsible for, and which data does it own? | Inventory owns stock quantities and reservations; Order owns the order lifecycle |
| Application boundary | Which use case coordinates which steps to fulfill a business command? | `ReserveStock`, `ReleaseReservation`, `GetAvailableStock` |
| Technology boundary | How does the system communicate and persist data? | HTTP/JSON, Kafka, PostgreSQL, Redis, gRPC |

Do not use splitting into many classes or controllers as a substitute for defining a **bounded context**. If Order and Inventory both update the stock table, a neat package diagram does not guarantee data ownership. Likewise, do not confuse “one layer = one microservice”: splitting the web layer, business layer, and database layer into separate microservices typically introduces chatty network coupling and ambiguous business ownership.

A useful rule of thumb: **first determine what the service is responsible for; then organize its internals so that responsibility is easy to understand and test**.

## 3. Layered Architecture Within a Service

### 3.1. Layers and Responsibilities

A common structure in Java/Spring Boot applications:

| Layer | What It Contains | What to Avoid |
| --- | --- | --- |
| Presentation / API | REST controllers, request/response DTOs, input validation, HTTP status mapping | Core business rules, SQL, long transaction management |
| Application / Use cases | Operation orchestration, use-case authorization, transaction boundaries, coordination of domain and dependencies | Becoming the home for all domain rules or raw HTTP/JPA code |
| Domain | Entities, value objects, aggregates, domain services, invariants, and state transitions | Importing Spring MVC, JPA, broker clients, HTTP responses |
| Infrastructure | Repository implementations, ORM mappings, broker producers/consumers, REST clients, filesystem, config | Making business policy decisions that belong to domain/application |

Simple call-flow diagram:

```mermaid
flowchart TB
    C["REST controller / Message consumer"] --> A["Application service / Use case"]
    A --> D["Domain model"]
    A --> R["Persistence gateway / Repository"]
    R --> DB[("Database")]
    A --> G["External client / Event gateway"]
    G --> E["Broker / External API"]
```

This is a **runtime call-flow diagram**, not a compile-time dependency diagram. If the application directly imports a concrete JPA repository, changing the database affects the application layer. For small, simple systems, that can be an acceptable trade-off; when you need swappable adapters and easy testing, move to a core-owned port interface.

### 3.2. Two Ways to Interpret Layering

**Traditional layered:** presentation calls application/service; service calls repository; repository talks to the database. Dependencies generally point from upper layers down to lower layers. Easy to adopt and well suited to many CRUD services.

**Layered with inward-pointing dependency rules:** presentation and infrastructure depend on interfaces/use cases defined by application/domain, while the domain knows nothing about adapters. This aligns closely with Clean Architecture and Ports and Adapters.

Package names do not determine architecture. A project with `controller`/`service`/`repository` folders where controllers call repositories directly everywhere only has layers in name.

### 3.3. Which Layers Does a Request Traverse?

Example API **`POST /reservations`**:

1. The controller receives JSON, validates format and parameters such as `quantity` greater than 0, and maps it to a command.
2. The application service executes the `ReserveStock` use case and coordinates a local transaction.
3. The domain aggregate `Stock` decides whether enough stock exists to reserve and protects its invariants.
4. The repository persists the change; the outbox records the message to publish within the same transaction if the design emits events.
5. The controller maps the use case result to HTTP `201`/`200`/`409`/`422`, according to the published API contract.

**What must stay stable:** the domain does not depend on JSON formats or HTTP statuses; the controller does not run an ad-hoc SQL statement to update `stock.available` and bypass invariants.

## 4. Ports and Adapters: Dependencies Pointing Toward the Core

Ports and Adapters is often drawn as a hexagon, though its essence does not depend on the shape. **Application/domain is the core**, communicating with the outside world through contracts defined by the core.

- **Inbound port / driving port:** a capability exposed by the core, typically a use case interface such as `ReserveStockUseCase`. REST controllers, gRPC handlers, CLIs, or message consumers call this port.
- **Outbound port / driven port:** a capability the core requires from its environment, such as `StockRepositoryPort`, `ClockPort`, `PaymentGatewayPort`. JPA adapters, HTTP clients, or in-memory fakes implement this port.
- **Inbound adapter:** translates an external protocol into commands/use cases; do not place business invariants here.
- **Outbound adapter:** translates calls from a port into a specific technology, handling serialization, networking, database mapping, and technical errors.

```mermaid
flowchart LR
    subgraph OutsideIn["Inbound adapters"]
      HTTP["REST controller"]
      Event["Message consumer"]
      CLI["CLI / Scheduler"]
    end
    subgraph Core["Application + Domain"]
      In["Inbound port: ReserveStockUseCase"]
      App["ReserveStockService"]
      Dom["Stock aggregate / Domain rules"]
      Repo["Outbound port: StockRepositoryPort"]
      Outbox["Outbound port: OutboxPort"]
      In --> App
      App --> Dom
      App --> Repo
      App --> Outbox
    end
    subgraph OutsideOut["Outbound adapters"]
      Jpa["JpaStockAdapter"]
      Db[("PostgreSQL")]
      EventStore["JpaOutboxAdapter"]
      Relay["Outbox relay / Broker"]
      Jpa --> Db
      EventStore --> Db
      EventStore -. "relay sends later" .-> Relay
    end
    HTTP --> In
    Event --> In
    CLI --> In
    Jpa -. "implements" .-> Repo
    EventStore -. "implements" .-> Outbox
```

**Common point of confusion:** runtime call arrows and source-code dependencies can point in opposite directions. The application *calls* the repository port, yet the persistence adapter *imports and implements* that interface. As a result, the application's source code does not need to import `JpaRepository`, `EntityManager`, or `WebClient`.

### 4.1. Dependency Direction Matters More Than Layer Count

An easy-to-remember rule:

- **Domain** does not import code from application, HTTP controllers, Spring Data, ORMs, or message brokers.
- **Application** imports domain and required port interfaces; it does not import concrete adapter classes.
- **Adapters** import use cases/ports or enough domain types to translate data; adapters may use external frameworks.
- **Composition root / configuration** wires implementations to interfaces via dependency injection.

When the domain uses standard Java types such as `BigDecimal`, `UUID`, or `LocalDateTime`/`Instant` as appropriate semantically, that does not violate the dependency rule. Avoid turning this rule into a ritual of creating an interface for every class: an interface is valuable when it represents a communication boundary or a concrete need for substitution.

## 5. Folder/Package Organization Inside a Microservice

Both options below can be reasonable.

### 5.1. Packaging by Technical Layer

```text
inventory-service/
  src/main/java/com/example/inventory/
    api/
      ReservationController.java
      ReservationRequest.java
    application/
      ReserveStockService.java
      ReserveStockCommand.java
    domain/
      Stock.java
      Reservation.java
    persistence/
      StockJpaRepository.java
      StockJpaEntity.java
    messaging/
      StockEventPublisher.java
```

Easy to start with, but as the service grows to cover many business capabilities, large packages such as `service`, `controller`, and `repository` can end up holding hundreds of unrelated classes.

### 5.2. Packaging by Feature, with Layers Inside Each Feature

```text
inventory-service/
  src/main/java/com/example/inventory/
    reservation/
      domain/
        Stock.java
        Reservation.java
      application/
        port/in/ReserveStockUseCase.java
        port/out/StockRepositoryPort.java
        port/out/ReservationRepositoryPort.java
        port/out/OutboxPort.java
        ReserveStockService.java
      adapter/in/web/
        ReservationController.java
      adapter/in/messaging/
        ReleaseReservationConsumer.java
      adapter/out/persistence/
        StockJpaAdapter.java
        StockJpaEntity.java
        ReservationJpaAdapter.java
        OutboxJpaAdapter.java
    availability/
      application/
      adapter/in/web/
      adapter/out/persistence/
    config/
      InventoryWiring.java
```

This is **package by feature** combined with Ports and Adapters. It reflects use cases and domains more clearly and reduces the number of places you need to open when modifying a feature. Not every feature must contain all folders; empty directories or meaningless interfaces only make the code harder to read.

### 5.3. Choose the Smallest Package Structure That Serves the Goal

A microservice with only a few CRUD endpoints, simple business rules, and no need to swap persistence can use three or four layered packages. Once the domain starts accumulating invariants, external integrations, asynchronous jobs, or fast-testing needs, introducing inbound/outbound ports becomes worthwhile.

Do not split every port into its own Maven/Gradle module. Only separate compilation modules when you want the compiler to enforce dependencies, teams manage multiple bounded contexts, or stricter dependency control is needed.

## 6. Java Example: `ReserveStock` Use Case with Ports and Adapters

Suppose the Inventory service receives a request to reserve stock for an order. Business requirements:

- Quantity must be positive.
- Cannot reserve more than available stock.
- A `reservationId` must be processed only once in business terms.
- Updating the stock quantity and writing to the outbox must **commit together** in one database transaction.
- The broker receives the `StockReserved` event after the transaction succeeds, via the outbox relay.

The snippets below illustrate **contracts and responsibility assignment**. For a production application, you must add persistence mappings, exception mapping, transaction configuration, and concurrency handling as described below.

### 6.1. Domain Unaware of REST or JPA

```java
package com.example.inventory.reservation.domain;

public final class Stock {
    private final String sku;
    private int available;

    public Stock(String sku, int available) {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("SKU required");
        }
        if (available < 0) {
            throw new IllegalArgumentException("Negative stock");
        }
        this.sku = sku;
        this.available = available;
    }

    public void reserve(int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }
        if (available < quantity) {
            throw new InsufficientStockException(sku, quantity);
        }
        available -= quantity;
    }

    public String sku() {
        return sku;
    }

    public int available() {
        return available;
    }
}
```

The domain enforces the invariant **non-negative `available`**. It does not care whether the request arrived via REST, a message broker, or a CLI tool. The business exception `InsufficientStockException` is a domain type (defined separately); the API adapter will translate it into an appropriate response code.

### 6.2. Inbound Port Describing Application Capabilities

```java
package com.example.inventory.reservation.application.port.in;

public record ReserveStockCommand(
    String reservationId,
    String sku,
    int quantity
) {}

public record ReserveStockResult(
    String reservationId,
    String status
) {}

public interface ReserveStockUseCase {
    ReserveStockResult reserve(ReserveStockCommand command);
}
```

The core specifies commands and results using protocol-independent types. Do not let HTTP request DTOs reach down into the domain; if gRPC or Kafka invokes the same use case, they also map their payloads into the internal command.

### 6.3. Outbound Ports Describing Use-Case Needs

```java
package com.example.inventory.reservation.application.port.out;

import com.example.inventory.reservation.domain.Stock;
import java.util.Optional;

public interface StockRepositoryPort {
    Optional<Stock> findForUpdate(String sku);
    void save(Stock stock);
}

public interface ReservationRepositoryPort {
    boolean exists(String reservationId);
    void record(String reservationId, String sku, int quantity);
}

public interface OutboxPort {
    void append(String eventId, String type, String aggregateId,
                String payloadJson);
}
```

**`findForUpdate`** expresses the use case's need for locking/preventing lost overwrites; the JPA adapter decides specifically whether to use a pessimistic lock, an optimistic version, or an atomic conditional update statement. `OutboxPort` does not promise successful delivery to Kafka: it only records a pending event in the local transactional store.

These ports should have clear contracts regarding not-found cases, version conflicts, infrastructure errors, and transaction semantics. Never let a port named `save()` silently call an external system that cannot be rolled back.

### 6.4. Application Service Orchestrates, Domain Decides Rules

```java
package com.example.inventory.reservation.application;

import com.example.inventory.reservation.application.port.in.*;
import com.example.inventory.reservation.application.port.out.*;
import com.example.inventory.reservation.domain.Stock;

public final class ReserveStockService implements ReserveStockUseCase {
    private final StockRepositoryPort stocks;
    private final ReservationRepositoryPort reservations;
    private final OutboxPort outbox;

    public ReserveStockService(
        StockRepositoryPort stocks,
        ReservationRepositoryPort reservations,
        OutboxPort outbox
    ) {
        this.stocks = stocks;
        this.reservations = reservations;
        this.outbox = outbox;
    }

    @Override
    public ReserveStockResult reserve(ReserveStockCommand cmd) {
        if (cmd.reservationId() == null
                || cmd.reservationId().isBlank()) {
            throw new IllegalArgumentException("Reservation ID required");
        }

        // Retried commands return the prior result for the same reservationId.
        if (reservations.exists(cmd.reservationId())) {
            return new ReserveStockResult(
                cmd.reservationId(), "ALREADY_RESERVED");
        }

        Stock stock = stocks.findForUpdate(cmd.sku())
            .orElseThrow(() -> new UnknownSkuException(cmd.sku()));

        stock.reserve(cmd.quantity());

        stocks.save(stock);
        reservations.record(
            cmd.reservationId(), cmd.sku(), cmd.quantity());

        String payload = StockReservedPayload.serialize(
            cmd.reservationId(), cmd.sku(), cmd.quantity());
        outbox.append(
            cmd.reservationId(), "StockReserved", cmd.sku(), payload);

        return new ReserveStockResult(
            cmd.reservationId(), "RESERVED");
    }
}
```

In this snippet, **`UnknownSkuException`** and **`StockReservedPayload`** are two supporting types that must be implemented separately. The `serialize` function can be replaced by an event mapper abstraction to keep JSON formatting out of the application layer if there are many message types. Details are separated here to keep the dependency flow clear.

**A note on concurrency:** checking `exists` before writing is **not enough** to prevent duplicates when two requests run concurrently. The database needs a unique constraint on `reservationId`, along with locking or conditional updates on stock quantities; if a transaction conflicts, all changes in that transaction must roll back and the caller can re-read the recorded outcome. The stock update, reservation record, and outbox record must all belong to the same transaction.

### 6.5. Inbound REST Adapter Translates HTTP to Command

```java
package com.example.inventory.reservation.adapter.in.web;

@RestController
@RequestMapping("/reservations")
public class ReservationController {
    private final ReserveStockUseCase useCase;

    public ReservationController(ReserveStockUseCase useCase) {
        this.useCase = useCase;
    }

    @PostMapping
    public ResponseEntity<ReservationResponse> reserve(
            @Valid @RequestBody ReservationRequest request) {

        ReserveStockResult result = useCase.reserve(
            new ReserveStockCommand(
                request.reservationId(),
                request.sku(),
                request.quantity()));

        ReservationResponse body = new ReservationResponse(
            result.reservationId(), result.status());
        return ResponseEntity.status(HttpStatus.CREATED).body(body);
    }
}
```

In real code, add Spring MVC/Validation imports and define `ReservationRequest`/`ReservationResponse`. The controller validates JSON structure, required fields, and type conversions. Application/domain continue protecting business invariants because the use case may be called from a message consumer, not just REST.

An API contract might choose `201` for a newly created reservation and `200` for an idempotent replay; the example above uses `201` for illustration. To distinguish clearly, the result should carry a typed enum for `Created`/`AlreadyExists` and let the adapter map the corresponding status. Avoid hardcoding status strings across layers.

### 6.6. Outbound Persistence Adapter Hides JPA

An illustrative adapter:

```java
package com.example.inventory.reservation.adapter.out.persistence;

@Repository
public class StockJpaAdapter implements StockRepositoryPort {
    private final EntityManager entityManager;

    public StockJpaAdapter(EntityManager entityManager) {
        this.entityManager = entityManager;
    }

    @Override
    public Optional<Stock> findForUpdate(String sku) {
        StockJpaEntity row = entityManager.find(
            StockJpaEntity.class,
            sku,
            LockModeType.PESSIMISTIC_WRITE);
        if (row == null) {
            return Optional.empty();
        }
        return Optional.of(new Stock(row.getSku(), row.getAvailable()));
    }

    @Override
    public void save(Stock stock) {
        StockJpaEntity row = entityManager.find(
            StockJpaEntity.class, stock.sku());
        row.setAvailable(stock.available());
    }
}
```

Here `StockJpaEntity` is the JPA entity managing persistence and `Stock` is the domain object. The adapter translates data between them. Depending on design, you could use a Spring Data repository or conditional SQL updates. The example uses `PESSIMISTIC_WRITE` to illustrate the intent of serializing modifications for the same SKU.

**Do not treat this adapter in isolation as a complete transaction:** a transaction must wrap the entire use case, and it must share the same database source and transaction manager. If the outbox resides in a different database, a JPA `@Transactional` annotation does not automatically guarantee an atomic commit across two sources.

### 6.7. Placing the Transaction Boundary

There are two common approaches:

- Place the framework's transaction annotation directly on the application service, accepting a light Spring dependency in the application layer to reduce boilerplate classes.
- Keep the application layer in pure Java and use a **transactional decorator**/proxy in infrastructure, delegating commit/rollback responsibility to the adapter.

Decorator example:

```java
@Service
public class TransactionalReserveStockHandler
        implements ReserveStockUseCase {

    private final ReserveStockService delegate;

    public TransactionalReserveStockHandler(ReserveStockService delegate) {
        this.delegate = delegate;
    }

    @Override
    @Transactional
    public ReserveStockResult reserve(ReserveStockCommand command) {
        return delegate.reserve(command);
    }
}
```

In dependency injection configuration, the controller must receive the transaction-wrapped implementation; do not accidentally inject `delegate` directly and bypass the transaction. The Stock, Reservation, and Outbox adapters must participate in the same database transaction. When using Spring proxies, avoid self-invocation that bypasses the proxy. Depending on the framework, transactions can also be created programmatically with `TransactionTemplate` at the composition root.

### 6.8. Wiring Ports to Adapters in the Composition Root

```java
@Configuration
public class ReservationConfiguration {
    @Bean
    ReserveStockService reserveStockService(
            StockRepositoryPort stocks,
            ReservationRepositoryPort reservations,
            OutboxPort outbox) {
        return new ReserveStockService(stocks, reservations, outbox);
    }
}
```

Spring creates `StockJpaAdapter`, `ReservationJpaAdapter`, and `OutboxJpaAdapter` via dependency injection if they are declared as beans. The controller receives a `ReserveStockUseCase`, which in this example is the transactional handler. If multiple implementations of an interface exist, use `@Qualifier` or explicit wiring to avoid ambiguity.

Core idea: **the framework instantiates dependencies, while the domain decides the business rules**.

## 7. A Simpler Example: Layered CRUD Still Has Its Place

Not every endpoint needs rich behavioral entities, three outbound ports, and a decorator. Consider a service managing an internal postal-code catalog with simple create/update/delete rules, a fixed database, and no domain events. A lightweight layered structure may suffice:

```text
postal-code-service/
  api/PostalCodeController.java
  application/PostalCodeService.java
  domain/PostalCode.java
  persistence/PostalCodeRepository.java
```

Guiding principles to keep:

1. The controller handles HTTP/DTO tasks and does not query the DB directly.
2. The service organizes use cases, rather than mechanically forwarding every repository method.
3. Data rules belong to domain/value objects or a clearly defined place.
4. The repository hides data-access details from the controller.
5. When multiple databases, message brokers, or database-free testing needs arise, ports can be extracted incrementally without a full rewrite.

Do not create an `IPostalCodeService` interface just to have an interface over a single implementation with no swap, testing, or dependency-isolation value. Introduce abstractions when there is a real boundary worth protecting.

## 8. Responsibilities for Data Validation and Error Handling

### 8.1. Distinguishing Three Layers of Validation

| Validation Type | Appropriate Place | Examples |
| --- | --- | --- |
| Syntax / protocol | Inbound adapter | Valid JSON, required fields, numeric types, payload size |
| Use-case rules | Application | Caller authorized to reserve for this warehouse, command already processed, operational policies |
| Business invariants | Domain | Positive quantity; non-negative available stock; valid state transitions |

Do not rely solely on Bean Validation on REST DTOs to protect the domain: message consumers or batch jobs must also respect the rules. The domain should reject invalid states even when invoked directly in unit tests.

### 8.2. Translating Errors Across Boundaries

- The domain throws meaningful errors such as `InsufficientStock`, `InvalidReservationState`.
- The application can convert them into strongly typed business outcomes or let the exception propagate upward.
- The REST adapter maps business errors to HTTP `409`/`422` or codes matching the API contract; never return raw JPA errors.
- The messaging adapter decides retry, dead-letter, pause/alert, or acknowledgment behavior based on error type and processing guarantees.
- Outbound adapters translate HTTP timeouts, unique constraints, and SQL states into deliberate infrastructure errors; never disguise every failure as “out of stock.”

Distinguish **business rejections** (a request invalid under business rules) from **technical failures** (database connection lost, broker unavailable). Business rejections generally should not be retried indefinitely, whereas transient failures require retries with backoff and idempotency.

## 9. Data and Transactions in a Microservice

Microservices should have **clear data ownership**; each service decides and writes to its domain's data store. Database-per-service is a useful deployment pattern, yet ownership boundaries matter more than the count of database servers.

Within a single service:

- A use case can use multiple repository ports participating in **one local transaction**.
- Domain aggregates protect invariants that must hold on commit.
- Application orchestrates operation order; persistence adapters handle mapping and concurrency control.
- Outbox records and business changes should be written in the same transaction when reliable event publishing is needed.
- Published events may be delivered multiple times; consumers need idempotent processing and version/event tracking as needed.

Across services:

- Do not stretch a local ACID transaction across HTTP and hold database locks while waiting for another service.
- Long-running business processes need intermediate states, idempotency, timeouts, bounded retries, and compensation/reconciliation mechanisms when appropriate.
- APIs and events are public contracts; schema changes require compatibility plans.
- Outbound adapters **must not decide** saga steps or refund policies on their own: the application/process manager retains orchestration responsibility, and the domain protects domain rules.

### 9.1. Transaction Scope Aligned with Service Boundaries

In the `ReserveStock` example, the three writes—stock, reservation, and outbox—must commit together. If the outbox adapter published directly to Kafka before the stock committed, downstream consumers could observe an event for a transaction that ultimately rolled back. If stock committed and the application crashed before publishing, external systems would miss the event. The outbox bridges the two phases more reliably, though it does not create absolute “exactly once” delivery on its own.

Ensure the outbox, reservation, and stock tables share the same transaction manager when relying on local atomicity. Multi-store scenarios require different protocols or adjusted business requirements.

## 10. Adapters for HTTP, gRPC, and Message Brokers

A single use case can be triggered from multiple channels:

```mermaid
flowchart LR
    REST["HTTP POST /reservations"] --> UseCase["ReserveStockUseCase"]
    Consumer["StockReserveRequested consumer"] --> UseCase
    Job["Scheduled reconciliation"] --> UseCase
    UseCase --> Core["Application + Domain"]
    Core --> StockPort["StockRepositoryPort"]
    Core --> OutPort["OutboxPort"]
    StockAdapter["JPA/SQL adapter"] -.implements.-> StockPort
    OutAdapter["Outbox adapter"] -.implements.-> OutPort
```

**Inbound adapters** own the protocol and delivery rules. For example, a message consumer must:

1. Deserialize the event and check the schema version.
2. Extract `messageId`/`correlationId` and map to a command.
3. Invoke the inbound port.
4. Ack only when processing aligns with broker semantics; classify retryable errors.
5. Never update the database directly outside the use case.

**Outbound adapters** own timeouts, serialization, transport-level retry policies, authentication with external systems, and call metrics. Whether a business command can be retried must match its idempotency guarantees; an adapter must never automatically repeat a charge operation without an idempotency key.

### 10.1. Do Not Hide Semantic Differences Between Channels

REST requests typically expect a response within a few hundred milliseconds or a few seconds. Asynchronous event processing can tolerate delays, retries, and dead-letter queues. Both can call the same use case, yet **each adapter must preserve its own channel semantics**.

If a use case only makes sense for one kind of trigger, do not force every adapter behind a single shared interface. You can design distinct inbound ports such as `StartReservation`, `ConfirmReservation`, and `ReconcileReservation` to express business capabilities more clearly.

## 11. Testing Along Ports and Adapters Boundaries

A major benefit is testing business logic without real external dependencies.

### 11.1. Domain Unit Tests

```java
@Test
void cannotReserveMoreThanAvailable() {
    Stock stock = new Stock("SKU-1", 3);

    assertThrows(
        InsufficientStockException.class,
        () -> stock.reserve(4));

    assertEquals(3, stock.available());
}
```

This test starts no HTTP server, initializes no Spring Context, and connects to no PostgreSQL instance. It verifies the invariant right where it is enforced.

### 11.2. Application Service Tests with Fake Ports

```java
@Test
void reserveStockWritesReservationAndOutbox() {
    InMemoryStockRepository stocks =
        new InMemoryStockRepository(new Stock("SKU-1", 10));
    InMemoryReservationRepository reservations =
        new InMemoryReservationRepository();
    InMemoryOutbox outbox = new InMemoryOutbox();

    ReserveStockService useCase = new ReserveStockService(
        stocks, reservations, outbox);

    ReserveStockResult result = useCase.reserve(
        new ReserveStockCommand("R-100", "SKU-1", 2));

    assertEquals("RESERVED", result.status());
    assertEquals(8, stocks.get("SKU-1").available());
    assertTrue(reservations.exists("R-100"));
    assertEquals(1, outbox.size());
}
```

Fake adapters are small test classes implementing the same ports without needing to mock every method. This lets you verify use-case flows quickly and repeatedly.

However, in-memory fakes do not accurately simulate transaction isolation, unique constraints, locking, or network errors. Those properties require proper integration tests.

### 11.3. Adapter Integration Tests

Verify against a real production-compatible database or Testcontainers:

- `StockJpaAdapter` maps domain ↔ entity correctly.
- A committed transaction updates stock, reservation, and outbox together; a rollback leaves no partial writes.
- Two concurrent requests cannot drive quantities negative or create the same `reservationId` twice.
- Unique constraints, locks, transaction timeouts, and migrations behave properly.
- Queries do not inadvertently cause N+1 issues or overly broad locks.

For the HTTP adapter, use slice tests to verify JSON, status codes, authentication, and error mapping. For message adapters, verify schemas, duplicates, retry/ack semantics, and routing to the proper inbound port.

### 11.4. Contract Tests at Service Boundaries

Contract tests between microservices ensure that REST/gRPC/event schemas remain compatible and both sides agree on semantics. These are **inter-service** tests complementing internal unit and integration tests. Do not force every unit test to spin up the entire distributed system just to verify a local invariant.

## 12. When to Choose Layered vs. Ports and Adapters?

| Situation | Simple Layered | Ports and Adapters |
| --- | --- | --- |
| CRUD with few rules, one fixed persistence store | Often sufficient, less boilerplate | May introduce unnecessary abstraction |
| Domain with many invariants and state transitions | Needs a clear domain layer | Well suited to isolate the domain from frameworks |
| Multiple inbound channels: HTTP, events, batch | Must prevent logic duplication across controllers/consumers | Inbound ports provide a natural shared entry point |
| Integrating multiple databases/APIs/brokers | Services can become coupled to infrastructure SDKs | Outbound ports reduce SDK coupling |
| Testing logic without booting the environment | Achievable if dependencies are minimal | Easy to build fake adapters and pure unit tests |
| Small team, rapidly changing requirements | Easy to maintain while still simple | Introduce select high-value ports first |
| Mandatory infrastructure technology migration | Requires modifying application if coupled to concrete classes | Swap the adapter if the port keeps stable semantics |
| Very small use cases just forwarding to repository | 2–3 layers may be reasonable | Easily degenerates into needless interfaces |

**There is no rule that every microservice must use Hexagonal Architecture.** The choice should depend on business complexity, number of external integrations, testing needs, team size, and maintenance cost.

You can start with layered architecture and incrementally increase “inward dependency orientation” by extracting interfaces for dependencies that genuinely need to be swapped or isolated.

## 13. Common Anti-Patterns

### 13.1. Fat Controller

The controller calls the ORM, checks stock, decides order status, and sends messages. As a result, REST becomes the center of business logic; it is hard to reuse from consumers and impossible to test purely in the domain.

**Fix:** controllers map DTOs to commands and invoke use cases; move invariants into the domain and storage/messaging mechanics into adapters.

### 13.2. Accidental Anemic Domain

Entities only contain getters/setters while all important rules live in multi-thousand-line application services. Invariants are easily bypassed across different write paths.

**Fix:** move state-protecting rules into meaningful domain methods like `reserve`, `release`, `confirm`, `cancel`. However, for simple CRUD, a thin domain model can be appropriate; do not force artificial behavior.

### 13.3. Domain Importing Spring/JPA/HTTP

The domain returns `ResponseEntity`, uses `@RestController`, or depends directly on `EntityManager`. Testing business rules requires booting the framework, and swapping adapters has a wide blast radius.

**Fix:** let the domain express business semantics using pure types; adapters handle conversion. Some persistence annotations can be tolerated if the team understands the trade-off and the domain is truly simple, but do not accidentally couple the core to the entire ORM.

### 13.4. Interfaces in the Wrong Place

The application imports `InventoryJpaRepository` while the persistence adapter owns its own interface; switching databases still forces changes in the application layer.

**Fix:** place outbound ports in the appropriate application/domain package. Adapter implementations depend on the interface, not the reverse. Package names are not proof; inspect actual imports.

### 13.5. Generic Repository or Monolithic Service

A `BaseRepository<T>` or `GenericService<T>` forces every use case into CRUD, causing operations like `reserve`, `settle`, and `cancel` to fight the abstraction and leak business conditions.

**Fix:** define ports around use-case needs: `findForUpdate`, `appendOutbox`, `saveReservation`, `loadOutstandingPayments`. Not every entity needs full CRUD.

### 13.6. HTTP Calls Inside Domain Entities

A domain method calls the payment gateway directly to confirm an order, turning a business decision into a network call exposed to timeouts and partial failures.

**Fix:** application services orchestrate the call through `PaymentPort`; the domain decides whether state transitions are allowed given the result. For long-running processes, use an appropriate process manager/saga.

### 13.7. Transactions Spanning the Network

Holding a DB transaction open while calling an external API and waiting a long time. This holds locks, lowers throughput, increases deadlocks, and cannot roll back side effects on the receiver's side.

**Fix:** separate local transactions from asynchronous workflows when the business allows, adding outbox, idempotency, and reconciliation. Atomic invariants must remain close to the data owner making the decision.

### 13.8. Adapters Bypassing Use Cases

A controller calls the repository directly or a consumer runs a manual `UPDATE` on a table because it is “just modifying one field.” This is a common way invariants end up inconsistently enforced across channels.

**Fix:** every business-meaningful state change path goes through the same use case/domain. Dedicated administrative data tools may exist, but they must be strictly controlled and not form secret write backdoors.

### 13.9. Too Many Pass-Through Layers

An HTTP controller calls `facade → manager → service → handler → delegate → repository`, where every layer merely passes the same parameters along. Code becomes hard to navigate without adding independence.

**Fix:** keep layers that hold distinct responsibilities, and remove pass-through wrappers if they provide no transaction, authorization, mapping, or testing value.

## 14. Step-by-Step Refactoring of a Service with Tangled Responsibilities

Suppose a project currently has a `ReservationController` calling `JpaRepository` directly and publishing to Kafka. You can evolve it safely step by step:

1. **Pick one important use case**, such as `ReserveStock`, and document the invariants, error paths, and data it owns.
2. **Extract domain operations**: move quantity checks and state transitions into `Stock.reserve`; write pure unit tests.
3. **Create an application service**: group the orchestration sequence inside `ReserveStockService`, returning business-meaningful results.
4. **Reduce the controller to an adapter**: parse/validate requests, construct commands, and map responses only.
5. **Extract high-value outbound ports**: first technology-dependent repositories, then outbox/gateways as real needs dictate.
6. **Move JPA/Kafka into adapters**: keep mappings explicit; wire dependency injection in the composition root.
7. **Define transaction boundaries**: ensure writes belonging to the same local transaction genuinely commit and roll back together.
8. **Verify with appropriate tests**: domain unit tests, use-case tests with fakes, JPA integration tests, and API contract tests. Measure change/performance metrics as needed.
9. **Repeat for the next use case** where concrete value exists; do not force restructuring the whole service in one sweep.

Ensure existing API and event behavior is preserved during internal refactoring. Internal structural changes do not automatically permit breaking client or cross-microservice contracts.

## 15. Where Do Operations and Observability Live?

**Inbound adapters** are the right place to generate/propagate correlation IDs, record request metrics, handle protocol-level authentication/authorization, and enforce payload limits. **Application** can create trace spans per use case and log major business events at appropriate levels. **Outbound adapters** measure database/broker/HTTP latency, timeouts, retries, and translation errors.

Do not inject loggers, tracers, or metrics SDKs into every domain entity just to measure; observe domain behavior at the application boundary. Internal domain events can feed audit logs or the outbox, governed by strict policies for sensitive data.

Beyond layering, a microservice needs independent operational capabilities:

- Health checks and readiness probes that do not leak sensitive details.
- Timeouts and circuit breakers for outbound calls where appropriate.
- Configuration and secrets separated from the domain and injected via adapters.
- Idempotency for commands with side effects under retries.
- SLOs, traces, logs, metrics, and alerts aligned with critical use cases.
- Contract versioning, database migrations, and rollback plans.

These operational aspects support internal architecture, though they do not replace good business boundaries.

## 16. Architectural Decision Template for a Service

Before choosing a structure, write down briefly:

| Question | Required Data / Answer |
| --- | --- |
| What business capability does the service own? | One or a few related bounded contexts / use cases |
| Core invariants? | Conditions that must hold and where they are checked atomically |
| Inbound channels? | HTTP, gRPC, messaging, scheduler, CLI |
| Outbound dependencies? | Database, broker, cache, gateway, external APIs |
| Which dependencies need swapping / isolated testing? | Basis for creating outbound ports |
| Domain complexity? | Number of states, rules, transactions, and concurrency level |
| Which transaction guarantees are needed? | Local transactions, outbox, idempotency, reconciliation |
| Testing focus? | Pure domain tests, fake-port tests, integration and contract tests |
| Future points of independence? | Framework, DB, broker, or protocol |

Decision example:

> The Inventory service has an invariant not to reserve beyond available stock, receives HTTP and events, persists to PostgreSQL, and publishes `StockReserved` via an outbox. We choose Ports and Adapters for `ReserveStock` to shield the domain from HTTP/JPA/Kafka; create three outbound ports (`StockRepository`, `ReservationRepository`, `Outbox`); wrap the use case in a transaction decorator; and enforce a unique constraint on `reservationId`. Simple read-only endpoints can continue using a layered structure.

This is a **service-level** decision and does not require every other service to copy the exact pattern if their needs differ.

## 17. Implementation Checklist

- [ ] Business responsibilities and data ownership of the service are clearly defined.
- [ ] Controllers/consumers primarily translate protocols to commands and responses.
- [ ] Use cases reside in the application layer rather than being duplicated across adapters.
- [ ] The domain protects invariants without direct dependencies on HTTP/JPA/brokers.
- [ ] Import/dependency directions consistently follow the chosen Layered or Ports and Adapters style.
- [ ] Outbound ports express business/application needs without leaking SDK details.
- [ ] Adapters perform translation, persistence, and communication without inventing separate business policies.
- [ ] Transaction boundaries are explicit; `@Transactional` is not assumed to span multiple services.
- [ ] Concurrency, unique constraints, idempotency, and outbox handling are addressed where needed.
- [ ] Business errors and technical failures are distinguished and mapped appropriately in each inbound adapter.
- [ ] Domain and use cases can be unit-tested quickly without an HTTP server or database.
- [ ] Persistence/HTTP/message adapters have integration and contract tests for key properties.
- [ ] Package structure makes feature code easy to locate without creating zero-value intermediate layers.
- [ ] Logging, tracing, metrics, timeouts, and secrets are handled at appropriate boundaries.
- [ ] External API/event contracts remain preserved while refactoring internal architecture.

## 18. Conclusion

**Microservices define deployment boundaries and business ownership; Layered Architecture or Ports and Adapters defines how to keep source code inside those boundaries understandable, testable, and adaptable.**

Layered architecture is a solid choice when a service is simple, has few integrations, and responsibilities across controller, service, and repository are clear. Ports and Adapters fits when business rules are complex, there are multiple entry channels, numerous external dependencies exist, or frameworks/persistence may need to change without impacting the core.

Whichever style you choose, keep **the domain deciding rules**, **the application orchestrating use cases**, **adapters handling technology**, and **transactions and data under clear ownership**. The number of packages, interfaces, and adapters is only a means to an end; the quality of your boundaries shows in whether changing one part forces unrelated parts to change as well.