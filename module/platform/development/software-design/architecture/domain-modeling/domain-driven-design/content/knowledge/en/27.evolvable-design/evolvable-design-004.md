# Reducing Dependencies So Components Can Be Understood Independently

A small change to a fee calculation rule sometimes forces the development team to modify dozens of classes: controllers, services, repositories, mappers, reporting modules, and even components not directly involved. The root cause is rarely the difficulty of the math itself. Components have become too tightly coupled to one another's structure, data, or implementation details, causing a single change to ripple across the entire system.

Evolvable design requires keeping each part understandable, testable, and replaceable within a clear scope. In Domain-Driven Design (DDD), Bounded Contexts define model and language boundaries; Aggregates protect invariants; Application Services orchestrate use cases; repositories and ports isolate the domain from infrastructure details. These mechanisms help reduce dependencies, but they work effectively only when contracts and ownership are clearly designed.

**Reducing dependencies does not mean eliminating every connection.** Components still must collaborate to fulfill business workflows. The goal is to make connections intentional, small, stable, and observable so that internal changes inside one component do not force other components to understand its implementation details.

After this lesson, you will be able to:

- Explain coupling and cohesion, and their impact on modifiability.
- Identify source-code, data, control, temporal, and deployment dependencies.
- Design dependency direction toward stable abstractions and contracts.
- Use the Dependency Inversion Principle and Ports and Adapters to protect the domain model.
- Organize packages/modules by business capability and Bounded Context.
- Choose between direct calls, events, and integration APIs based on consistency requirements.
- Detect dependency cycles, shared database coupling, and brittle contracts.
- Verify architecture through tests, module boundaries, and realistic change scenarios.

## 1. Coupling and cohesion

Two fundamental concepts for evaluating a design's modifiability are **coupling** (the degree of interdependence between components) and **cohesion** (how tightly the responsibilities within a component belong together).

### Coupling

Two components are coupled when one relies on or must know something about the other in order to function. For example:

- Order Service directly calls a concrete class of a Payment Provider.
- A Controller reads an Aggregate's internal fields directly.
- A Reporting module queries tables private to Inventory.
- One module imports an unpublished implementation package of another module.
- A consumer relies on event ordering or payload structure without an explicit contract.

Not all coupling is bad. A use case needing to call a repository is a justified dependency. Problems arise when dependencies are unnecessary, overly broad, change frequently, or require one component to know how another works internally.

### Cohesion

Cohesion describes how well the elements inside a module serve a single clear purpose. A highly cohesive module typically holds rules, data, and behaviors that change together for the same business reason.

For example, Sales may own `Order`, order acceptance policies, and the order confirmation workflow. If a single module holds `Order`, email-sending logic, HR reporting queries, and server configuration operations simply because those classes happen to be called from the same controller, cohesion will be low.

### The relationship between the two concepts

A well-structured design generally aims for:

- High cohesion inside each component: related responsibilities live close together.
- Low coupling between components: interactions pass through small, clear, stable contracts.

Do not optimize these two metrics mechanically. Splitting one module into too many tiny services can increase call counts, configuration, and contracts without creating useful business boundaries. Evaluate based on understandability, modifiability, testability, and deployability.

## 2. How does a change propagate?

Suppose Sales needs to change how an order's total amount is calculated. If multiple modules read directly from `Order`'s internal structure and compute totals themselves, the change can spread widely:

~~~text
Order
  |
  +--> SalesController
  +--> InvoiceService
  +--> ShippingService
  +--> CustomerDashboard
  +--> DataExportJob
  +--> NotificationService
~~~

Those components might be:

- Reading the `OrderLine` list directly.
- Computing discounts or taxes themselves.
- Assuming certain fields always exist.
- Sharing the same internal enum.
- Writing directly to the `Order` table.

When Sales changes how finalized prices are stored or updates promotional rules, every caller may have to change.

A design with better boundaries lets Sales own the rules and expose an appropriate contract:

~~~text
                 +----------------------+
                 |     Sales Context    |
                 |                      |
                 | Order + Pricing Rule |
                 |                      |
                 | Public Contract      |
                 +----------+-----------+
                            |
                 stable API / event
                            |
          +-----------------+-----------------+
          |                 |                 |
          v                 v                 v
       Billing          Fulfillment        Customer View
~~~

Billing, Fulfillment, and Customer View depend only on the data published by Sales. Sales can reorganize its classes or internal storage without forcing consumers to change, provided the contract maintains its promised meaning.

## 3. Common types of coupling

Identifying the exact form of dependency helps choose how to reduce it. A component can exhibit multiple types of coupling at once.

| Coupling type | Description | Example | How to reduce |
|---|---|---|---|
| Content coupling | A component accesses or modifies another's internals | Mutating private fields via reflection or updating internal tables directly | Encapsulate state; use behaviors and contracts |
| Common coupling | Multiple components share global mutable data | Global mutable configuration or static registry | Pass dependencies explicitly; restrict ownership |
| Control coupling | Caller passes flags to control callee's internal branches | `processOrder(order, mode=3)` | Split meaningful behaviors into explicit use cases/operations |
| Stamp coupling | Passing a large structure when caller/callee only needs a slice | Passing the whole `Order` Aggregate just to get a shipping address | Use minimal, focused input/output contracts |
| Data coupling | Components exchange needed data via explicit parameters | Passing `OrderId` and `Quantity` | Usually manageable if contracts stay stable |
| Temporal coupling | Components must be called in a specific order or timing | Calling `create` before `initialize` or failing silently | Model state, transactions, or workflows explicitly |
| Deployment coupling | One change forces multiple modules to build/deploy together | Sharing incompatible internal libraries | Contract versioning and clear deployment boundaries |
| Semantic coupling | Two sides rely on the same implicit interpretation | The number `100` means VND in one place and percentage in another | Use domain types and specific terminology |

### Data coupling is often underestimated

Two modules may import none of each other's classes yet still be tightly coupled if both read and write the same table. For instance, Sales and Inventory both update the `Stock` table to adjust quantities. When the schema or reservation rules change, both must coordinate.

This is coupling via data ownership. A good boundary clarifies which module owns the data and invariants; other modules interact through APIs or event contracts.

### Temporal coupling is also coupling

If Payment only works after another job warms a cache, or if a consumer must receive event A before event B even though the contract does not guarantee ordering, the system has temporal coupling. Make states and readiness conditions explicit instead of relying on implicit assumptions.

## 4. Organizing responsibilities for high cohesion

A component should group behaviors and data that change together. DDD provides several boundaries for organizing this.

### Aggregates own invariants

The Aggregate Root is the primary entry point for changing state inside the Aggregate. If `OrderLine` belongs to the `Order` Aggregate, callers should ask `Order` to change a line's quantity rather than updating `OrderLine` directly from another module.

~~~java
public class Order {
    private final List<OrderLine> lines;
    private OrderStatus status;

    public void changeLineQuantity(OrderLineId lineId, Quantity quantity) {
        ensureEditable();

        OrderLine line = findLine(lineId);
        line.changeQuantity(quantity);
        recalculateTotals();
    }

    private void ensureEditable() {
        if (status != OrderStatus.DRAFT) {
            throw new OrderCannotBeEditedException();
        }
    }
}
~~~

`Order` holds the rules needed to update line items and totals. Callers do not need to know how `Order` locates lines or recalculates totals.

### Bounded Contexts own models

Sales may view an `Order` as an accepted customer order. Fulfillment may treat the received data as a fulfillment preparation request. Both contexts can share `OrderId` without needing to share the same `Order` class.

Each context maintains a model suited to its own language and invariants. Sharing one large class across multiple contexts typically locks everyone to the same model and release cadence.

### Modules own business capabilities

In a modular monolith, packages or modules can be organized by capabilities such as Sales, Inventory, Payment, and Fulfillment. Each module contains its own domain model, application use cases, and adapters. Other modules interact only through its defined public API.

## 5. Dependency direction matters more than dependency count

An architecture can have many dependencies and still remain easy to change if dependency direction is controlled. A common rule is that modules holding business policy should not depend directly on volatile infrastructure details.

For example, the Order Application Service needs to send a payment request. If it depends directly on a specific provider's class, switching providers can force changes to application logic.

~~~text
Order Application Service
        |
        v
StripePaymentClient
        |
        v
Stripe SDK / HTTP
~~~

This design points dependencies from application logic toward external details.

You can invert the direction using an abstraction owned by the application/domain boundary:

~~~text
Order Application Service
        |
        v
PaymentGateway (port)
        ^
        |
StripePaymentAdapter
        |
        v
Stripe SDK / HTTP
~~~

The Application Service depends on the `PaymentGateway` contract. Stripe's adapter implements that contract. If the provider changes, a new adapter can be written without introducing the new SDK into application logic.

## 6. Dependency Inversion Principle

The Dependency Inversion Principle (DIP) is one of the SOLID principles. Stated concisely:

- High-level policy should not depend on low-level details.
- Both should depend on abstractions.
- Abstractions should not depend on details; details should implement abstractions.

In the payment example:

- High-level policy: confirming an `Order` and requesting payment.
- Low-level detail: calling a provider's REST API.
- Abstraction: the `PaymentGateway` contract expressing the behavior the use case requires.

Java example:

~~~java
public interface PaymentGateway {
    PaymentResult authorize(PaymentRequest request);
}
~~~

Application Service:

~~~java
public class ConfirmOrderService {
    private final OrderRepository orders;
    private final PaymentGateway paymentGateway;

    public ConfirmOrderService(
            OrderRepository orders,
            PaymentGateway paymentGateway) {
        this.orders = orders;
        this.paymentGateway = paymentGateway;
    }

    public ConfirmOrderResult execute(ConfirmOrderCommand command) {
        Order order = orders.findById(command.orderId())
            .orElseThrow(OrderNotFoundException::new);

        order.ensureCanBeConfirmed();

        PaymentResult payment = paymentGateway.authorize(
            PaymentRequest.forOrder(order)
        );

        if (!payment.isAuthorized()) {
            return ConfirmOrderResult.paymentRejected();
        }

        order.confirm(payment.reference());
        orders.save(order);
        return ConfirmOrderResult.confirmed(order.id());
    }
}
~~~

Adapter:

~~~java
public class AcquirerPaymentAdapter implements PaymentGateway {
    private final AcquirerHttpClient client;

    public AcquirerPaymentAdapter(AcquirerHttpClient client) {
        this.client = client;
    }

    @Override
    public PaymentResult authorize(PaymentRequest request) {
        AcquirerResponse response = client.authorize(
            request.reference(),
            request.amount(),
            request.currency()
        );

        return PaymentResult.from(response);
    }
}
~~~

This is a simplified example illustrating dependency direction. A real payment integration also requires idempotency keys, handling timeouts/unknown outcomes, transaction boundaries, and reconciliation workflows. Avoid holding a database transaction open while calling an external provider whenever possible.

### Abstractions must belong to the side that needs them

Do not create interfaces simply so every class has an interface. `PaymentGateway` is valuable because it describes the exact capability the use case needs and shields application logic from a concrete SDK.

If the interface simply mirrors every SDK method—such as `authorizeV1`, `authorizeV2`, `createProviderSession`, `mapProviderStatus`—the abstraction remains bound to the provider. Design the contract in the application's language.

## 7. Ports and Adapters

Ports and Adapters (also known as Hexagonal Architecture) organizes an application around a business core and ports representing how the core communicates with the outside world.

- **Inbound port (driving port):** describes actions external actors can ask the application to perform, such as `PlaceOrderUseCase`.
- **Inbound adapter:** translates external protocols into port calls, such as a REST controller, message consumer, or CLI.
- **Outbound port (driven port):** describes capabilities the application needs from outside, such as `OrderRepository` or `PaymentGateway`.
- **Outbound adapter:** implements a port using a database, HTTP client, message broker, or filesystem.

~~~text
       REST Controller       Message Consumer
              |                    |
              +---------+----------+
                        v
              +-------------------+
              | Application Core  |
              |                   |
              | PlaceOrderUseCase |
              | Domain Model      |
              +-------------------+
                 |             |
          output port      output port
                 |             |
                 v             v
          OrderRepository  PaymentGateway
                 ^             ^
                 |             |
          JPA Adapter    HTTP Adapter
                 |             |
                 v             v
              Database     Payment Provider
~~~

This diagram illustrates design-time dependency direction: the core defines the ports it needs; adapters implement those ports. At runtime, calls flow from the core out to adapters, yet source-code dependencies point inward toward abstractions owned by the core.

## 8. Decoupling the domain from frameworks and infrastructure

The domain model should represent business concepts and rules. If a domain Entity directly extends a framework base class, carries persistence annotations, invokes HTTP clients, or reads environment variables, it becomes harder to test and migrate.

One possible package structure:

~~~text
sales/
  domain/
    model/
    policy/
    event/
    port/
  application/
    command/
    query/
    service/
  adapter/
    in/
      web/
      messaging/
    out/
      persistence/
      payment/
~~~

The domain can define required interfaces when those abstractions belong to the domain language. The application layer orchestrates use cases. Adapters translate between internal contracts and concrete technologies.

Not every project needs many subpackages. What matters is clear dependency boundaries: the domain does not import controllers, ORM repository implementations, or vendor SDKs.

### Mapping between domain objects and persistence objects

You can use the same class for both domain and persistence if the framework does not overly constrain the model. For complex domains, you can separate persistence records/entities from domain Aggregates and map between them inside the adapter.

| Shared class | Separate domain and persistence models |
|---|---|
| Less mapping, less code | Clear boundaries and minimal framework coupling in domain |
| Fits simpler domains | Fits when persistence schema diverges from domain model |
| Annotations can leak into domain | Requires mapping and keeping two representations in sync |
| Easier initial setup | Easier to evolve independently if mapping is well managed |

Do not separate models out of dogma. Base the decision on domain complexity, coupling risk, and the practical benefit of independence.

## 9. Organizing packages by business capability

A technical-layer structure puts all controllers in one place, all services in another, and all repositories in another:

~~~text
com.example.app
  controller/
  service/
  repository/
  entity/
  dto/
~~~

As a project grows, a change inside the Sales capability can touch many shared directories. Package names fail to show which module owns which rules.

A feature- or Bounded-Context-oriented organization:

~~~text
com.example.app
  sales/
    api/
    application/
    domain/
    infrastructure/
  inventory/
    api/
    application/
    domain/
    infrastructure/
  payment/
    api/
    application/
    domain/
    infrastructure/
~~~

Benefits:

- Changes within the same business capability stay close together.
- Ownership of rules and data is easy to find.
- Each module can define an explicit public API.
- It is straightforward to check which module depends on which.
- Modules can be extracted into separate services if deployment needs arise.

However, packaging by context does not automatically create boundaries. If classes in Sales still import internal implementations of Inventory, or if two modules mutate the same table, coupling still exists.

## 10. Designing small, stable public contracts

A module should expose only what callers genuinely need. It should not expose all of its internal classes, repositories, and entities to other modules.

Example contract for Inventory:

~~~java
public interface StockReservation {
    ReservationResult reserve(
        ReservationRequest request
    );
}
~~~

Request:

~~~java
public record ReservationRequest(
    String reservationReference,
    List<ReservationLine> lines
) {}

public record ReservationLine(
    String sku,
    int quantity
) {}
~~~

Result:

~~~java
public sealed interface ReservationResult
        permits ReservationAccepted, ReservationRejected {
}

public record ReservationAccepted(
    String reservationReference
) implements ReservationResult {}

public record ReservationRejected(
    String reasonCode
) implements ReservationResult {}
~~~

Callers only need to know how to request a stock reservation and inspect the result. They do not need to know which tables Inventory uses, which fields its Aggregate contains, or which ORM implements its repository.

### Contracts should not mirror internal implementations

An overly wide contract that returns an entire internal object graph couples consumers to many details. Instead:

- Accept only the data needed for the action.
- Return enough outcome information for the caller to decide the next step.
- Use stable identifiers and terminology.
- Never return ORM entities or internal Aggregates across module boundaries.
- Never use framework exceptions as public contracts.
- Maintain compatibility rules when contracts evolve.

## 11. Data ownership and avoiding shared database coupling

One of the hardest forms of coupling to untangle occurs when multiple modules own and mutate data in the same schema.

For example:

~~~text
Sales Module --------+
                     |
Inventory Module ---+----> stock table
                     |
Reporting Module ---+
~~~

Sales may deduct stock upon ordering; Inventory also updates stock on replenishment; Reporting queries the table directly. It becomes unclear who has authority to enforce quantity invariants and who is responsible when data goes wrong.

A clearer design:

~~~text
Sales
  | request reservation
  v
Inventory API / Event Contract
  |
  v
Inventory owns Stock and Reservation
  |
  +--> Inventory database
  +--> StockReserved / StockUnavailable
~~~

Inventory owns stock and reservation rules. Sales does not update Inventory tables directly. Reporting can use a provided read model or a managed data pipeline.

### A shared physical database is not always wrong

In a modular monolith, multiple modules may share a single physical database to reduce operational overhead. What must be preserved is logical and data ownership at the module level:

- Other modules do not write directly to internal tables.
- Schemas or tables are treated as private unless exposed by contract.
- Cross-module access goes through defined APIs or query contracts.
- Migrations are owned by the module owner.
- Architecture tests prevent unauthorized access.

A shared physical database can be acceptable; shared write ownership and shared implicit assumptions are the dangerous sources of coupling.

## 12. Synchronous vs. asynchronous communication

Reducing coupling does not mean always using a message broker. Choose the communication mechanism based on business requirements.

### Synchronous calls

Appropriate when the caller needs an immediate answer to proceed with a decision—such as checking a policy or executing a brief operation within the same application.

Advantages:

- Flow is easy to trace.
- Caller receives the result directly.
- Easy to map errors and coordinate transactions in one process.

Risks:

- Caller depends on callee availability at call time.
- Callee latency directly affects caller latency.
- Can create deep call chains.
- Over a network, timeouts can produce unknown outcomes.

### Asynchronous events or messages

Appropriate when consumers can process later and the domain accepts intermediate states. For example, Sales publishes `OrderAccepted` so Fulfillment can continue processing.

Advantages:

- Producer does not need to know specific consumers.
- Consumers can scale or deploy independently.
- Queues can absorb load spikes.

Risks:

- Eventual consistency.
- Duplicates, retries, and ordering issues.
- Contract/schema evolution.
- Harder tracing without correlation IDs.
- Requires an outbox or durable message delivery mechanism.

### Selection table

| Question | Synchronous call | Event/message |
|---|---|---|
| Need an immediate result to decide? | Usually suitable | May require waiting for response events, adding complexity |
| Can delayed processing be tolerated? | Does not leverage main benefit | Suitable |
| Does consumer need to know producer? | Direct dependency via contract | Can reduce producer-consumer coupling |
| Need immediate transaction? | Easy to coordinate within same resource | Usually requires modeling intermediate states |
| Need retry/duplicate handling? | Yes if network call is unreliable | Always requires explicit design |

Do not use events merely to avoid a simple dependency inside the same module. Conversely, do not make direct synchronous network calls to another service if the business allows asynchronous processing and operational independence is needed.

## 13. Avoiding dependency cycles

A dependency cycle occurs when module A depends on B, B depends on C, and C in turn depends on A:

~~~text
Sales ---> Inventory
  ^           |
  |           v
  +-------- Billing
~~~

Cycles make build order, ownership, and logic placement unclear. A small change can ripple across the entire cluster of modules. They also make extracting or deploying modules independently much harder.

### Ways to break cycles

- Place a stable contract on the module that owns the requested capability.
- Invert a dependency using a port defined by the caller when appropriate.
- Use events when reactions can happen asynchronously.
- Extract a genuinely shared concept into its own module if it has clear ownership and lifecycle.
- Avoid creating a `Common` module holding every shared class.

For example, if Sales needs Inventory to reserve stock, Sales calls Inventory's public API or sends a command via contract. Inventory does not need to import the `Order` Aggregate; it only needs a reservation request containing SKU, quantity, and reference.

Do not break a cycle by moving all classes into a `shared` package. That usually hides coupling rather than removing it.

## 14. Limiting Shared Kernel and Common Modules

DDD defines the **Shared Kernel**: two teams or contexts agree to share a small portion of the model and accept joint responsibility for changing it. A Shared Kernel can be helpful, but requires strict governance:

- Very small scope with clear business justification.
- Shared ownership and change-control process.
- Both sides understand the impact when schemas or semantics change.
- Versioning and compatibility testing.
- Not used as a dumping ground for shared DTOs, helpers, and enums.

Primitive types or ubiquitous concepts such as `UUID` and `Instant` can be shared without creating a shared domain model. However, an enum like `OrderStatus` should not be shared between Sales and Fulfillment if the two contexts have different order lifecycles.

Bloated `common` modules often become dependency bottlenecks for the entire system, forcing every module to build and upgrade versions together.

## 15. Dependency Injection and the Composition Root

Dependency Injection (DI) supplies dependencies to a component instead of letting the component instantiate concrete implementations itself.

Example using constructor injection:

~~~java
public class PlaceOrderService {
    private final OrderRepository orders;
    private final StockReservation stockReservation;

    public PlaceOrderService(
            OrderRepository orders,
            StockReservation stockReservation) {
        this.orders = orders;
        this.stockReservation = stockReservation;
    }
}
~~~

The Application Service does not instantiate `JpaOrderRepository` or `HttpInventoryClient`. A place at the edge of the application, often called the **Composition Root**, wires implementations:

~~~java
@Configuration
public class SalesConfiguration {
    @Bean
    PlaceOrderService placeOrderService(
            OrderRepository orders,
            StockReservation stockReservation) {
        return new PlaceOrderService(orders, stockReservation);
    }
}
~~~

DI frameworks can auto-discover beans and wire them. What matters is that application and domain code do not pull dependencies from a global container or service locator inside every method.

### Why is constructor injection useful?

- Dependencies are visible right in the constructor.
- Objects cannot be constructed missing required dependencies.
- Unit tests can pass fakes or stubs easily.
- Adapters can be swapped without modifying business logic.
- The dependency graph is easy to analyze for cycles.

DI alone does not make a design good. If a service has 18 dependencies, constructor injection simply makes the problem visible. That is often a sign the service holds too many responsibilities or the use case needs splitting.

## 16. Do not overuse abstractions

Abstractions are valuable when they protect a boundary likely to change or clarify a contract. Creating an interface for every class makes code harder to navigate without actually reducing coupling.

For example, a class with only one implementation, no boundary, and no reason for substitution probably does not need a separate interface. Conversely, a payment gateway, repository, clock, or message publisher sits at a clear boundary and benefits from abstraction.

Before creating an interface, ask:

- Are there consumers that need this contract?
- Can implementations vary independently?
- Does the interface speak the caller's language?
- Does it hide real details rather than just renaming methods?
- Who owns the contract and who is responsible for compatibility?

Avoid abstractions like `GenericManager`, `BaseService`, or `UniversalRepository` if they do not express a clear business or technical capability.

## 17. Coupling through contracts and how to evolve contracts

Even when two modules communicate only via interfaces, they remain coupled if the contract changes frequently or carries ambiguous semantics.

A good contract should have:

- Clear names and field meanings.
- Explicit units of measure and currencies.
- Defined nullability and defaults.
- Published error and result semantics.
- Documented retry/idempotency rules if side effects exist.
- Compatibility and versioning rules when needed.

For example, an `amount` field is ambiguous as to pre-tax or post-tax. A clearer contract uses `subtotal`, `taxAmount`, `totalAmount`, and `currency`.

### Compatible changes

Backward compatibility can often be preserved by adding optional fields with safe defaults that older consumers can ignore. Removing fields, changing types, altering units, or changing meanings are typically breaking changes.

When a contract change is breaking:

1. Identify existing consumers.
2. Introduce a new version or transition mechanism.
3. Have the producer publish both old and new contracts during migration if necessary.
4. Upgrade consumers on a planned schedule.
5. Monitor usage before retiring the old contract.

Do not use versioning to justify breaking changes for every minor tweak. Versions are needed only when semantics or schemas cannot evolve compatibly.

## 18. Using Value Objects to reduce semantic coupling

Primitive obsession leads multiple modules to pass `String`, `int`, or `BigDecimal` while interpreting them differently.

For example:

- One `int` is a quantity.
- Another `int` is a percentage.
- One `BigDecimal` is VND.
- Another `BigDecimal` is USD.
- One `String` is a SKU; another `String` is a customer identifier.

The compiler cannot catch accidentally swapping values of the same primitive type.

Value Objects give names to meanings:

~~~java
public record Quantity(int value) {
    public Quantity {
        if (value <= 0) {
            throw new IllegalArgumentException(
                "Quantity must be positive"
            );
        }
    }
}

public record Sku(String value) {
    public Sku {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("SKU is required");
        }
    }
}
~~~

Value Objects make contracts more expressive and centralize validation. However, do not create new types for every primitive if it carries no distinct semantics or rules.

### Do not share Value Objects merely because they share a name

`Money` in Sales and `Money` in Accounting may have different precision, rounding, currency conversion, and policies. A highly stable value type can be shared if both contexts genuinely agree on its semantics. Otherwise, translate across an explicit contract rather than forcing one shared class.

## 19. Reducing coupling in tests

A component is easy to test independently when its dependencies are explicitly declared and have small contracts.

Example of testing an Application Service with fakes:

~~~java
class InMemoryOrderRepository implements OrderRepository {
    private final Map<OrderId, Order> data = new HashMap<>();

    @Override
    public Optional<Order> findById(OrderId id) {
        return Optional.ofNullable(data.get(id));
    }

    @Override
    public void save(Order order) {
        data.put(order.id(), order);
    }
}
~~~

Tests can use `FakePaymentGateway` to simulate outcomes:

~~~java
class FakePaymentGateway implements PaymentGateway {
    private PaymentResult nextResult;

    public void returnNext(PaymentResult result) {
        this.nextResult = result;
    }

    @Override
    public PaymentResult authorize(PaymentRequest request) {
        return nextResult;
    }
}
~~~

If testing a domain rule requires starting a database, message broker, and HTTP server, the domain likely depends too heavily on infrastructure. Conversely, if tests only verify wiring and mock everything to the point that real contracts go untested, tests can give a false sense of security.

### Testing levels

| Test type | Objective | Appropriate dependencies |
|---|---|---|
| Domain unit test | Invariants and Aggregate behavior | Pure domain objects |
| Application unit test | Use case orchestration | Fakes/mocks for ports |
| Adapter integration test | Mapping and technology interaction | Test database, broker, or HTTP server |
| Contract test | Producer/consumer contract alignment | Schema or provider contract |
| Architecture test | Module and dependency rules | Bytecode/package graph |
| End-to-end test | Complete business flow | Near-production integrated system |

Each test type verifies a different boundary. You do not need end-to-end tests to replace all unit and integration tests.

## 20. Enforcing dependencies with module boundaries

In Java, packages are primarily a way to organize source code. If every package is public and any module can import any other module's packages, boundaries exist mostly on paper.

You can strengthen boundaries with:

- Java Platform Module System (JPMS) using `exports`/`requires` where suitable.
- Separate Gradle/Maven modules.
- Package-private visibility to restrict internal access.
- Architecture tests checking package dependencies.
- Conventions that only public APIs may be imported across modules.
- Clear code review and ownership.

JPMS example:

~~~java
module com.example.sales {
    requires com.example.shared.contracts;

    exports com.example.sales.api;
}
~~~

Unexported domain and infrastructure packages cannot be directly accessed by other modules through the module system. JPMS has its own constraints and configuration requirements; it does not fit every project, yet it illustrates how architectural boundaries can become technical constraints.

### Dependency rules can be checked automatically

Useful rules include:

- Domain does not depend on web, persistence adapters, or messaging frameworks.
- Sales does not import internal packages of Inventory.
- Modules access only public APIs of other modules.
- Adapters must not become dependencies of the domain.
- No dependency cycles between business modules.

Architecture tests should enforce rules with lasting value, not turn every minor package detail into a rigid law that makes harmless refactoring painful.

## 21. Swapping an adapter without changing the domain

Suppose the application initially uses PostgreSQL. Later, the team needs to move part of storage to a document database. If the Application Service depends on a repository interface and the domain model contains no database-specific annotations or SQL, a new adapter can be implemented:

~~~text
Before:
OrderRepository port
       ^
       |
PostgresOrderRepository

After:
OrderRepository port
       ^
       +---------------------+
       |                     |
PostgresOrderRepository  DocumentOrderRepository
~~~

The Application Service continues using the same contract. However, changing databases is not always just swapping an adapter: transactions, query semantics, consistency, locking, and mapping may differ. If a use case relies on PostgreSQL-specific behavior, the contract may be leaking storage assumptions.

The goal is for the domain/application to depend on needed semantics while making trade-offs explicit if a new adapter cannot support identical semantics.

## 22. Signs that coupling is too high

Review the design when these warning signs appear:

- A small change forces edits across many unrelated modules.
- Modules must import numerous internal classes from other modules.
- A module cannot build or be tested without booting the entire application.
- Multiple modules write to the same table or share ownership of a status enum.
- API DTOs and domain entities are used interchangeably across all layers.
- A service has excessive dependencies or numerous behavior-switching flags.
- Dependency cycles exist between packages or modules.
- Switching an external vendor forces changes in business logic.
- Tests must mock a large object graph just to call a single method.
- A failure in an auxiliary system breaks a use case that should not depend on it.
- Teams must release together because internal contracts are unmanaged.

A single symptom alone does not prove a bad design. Look for the root cause and real cost: sprawling edits, cascading failures, painful testing, or slowed delivery.

## 23. Process for decoupling a business flow

When improving a tightly coupled flow, follow these steps:

**Step 1: Pick one specific use case.** For example, `PlaceOrder` or `ReserveStock`. Avoid refactoring the entire system at once.

**Step 2: Map current dependencies.** List the modules, classes, tables, and external services the use case touches.

**Step 3: Identify owners.** Which Aggregate owns the invariants? Which Bounded Context owns the data and rules?

**Step 4: Extract the contract.** Determine the data and behavior the caller truly needs. Avoid returning whole implementation objects.

**Step 5: Place abstractions on the right side.** Ports belong to the side needing the capability; adapters implement ports with specific technology.

**Step 6: Choose the communication mechanism.** Synchronous calls when an immediate answer is required; events/messages when asynchronous processing is acceptable.

**Step 7: Define consistency and failure behavior.** Transactions, timeouts, retries, idempotency, event ordering, and compensation.

**Step 8: Migrate incrementally.** Keep the old contract during transition if consumers exist; switch callers to the new API and remove old dependency paths once safe.

**Step 9: Add architectural checks.** Prevent dependency cycles, internal imports, and out-of-ownership data access.

**Step 10: Measure results.** Check the file change scope for a typical modification, test runtime, independent module buildability, and failure propagation.

## 24. Comprehensive example: Sales depending on Inventory

An initial design lets Sales update the stock table directly:

~~~java
public class PlaceOrderService {
    private final JdbcTemplate jdbc;

    public void place(Order order) {
        jdbc.update(
            "UPDATE stock SET quantity = quantity - ? WHERE sku = ?",
            order.quantity(),
            order.sku()
        );
        // Save Order...
    }
}
~~~

Problems:

- Sales knows Inventory's internal schema.
- Sales decides on its own how stock is deducted.
- There is no single authority protecting available-quantity invariants.
- Changing the schema or reservation rules forces edits to Sales.
- Concurrent updates may not be controlled properly.

Redesigned with a contract:

~~~java
public interface StockReservation {
    ReservationResult reserve(ReservationRequest request);
}
~~~

Sales Application Service:

~~~java
public class PlaceOrderService {
    private final OrderRepository orders;
    private final StockReservation stockReservation;

    public PlaceOrderService(
            OrderRepository orders,
            StockReservation stockReservation) {
        this.orders = orders;
        this.stockReservation = stockReservation;
    }

    public PlaceOrderResult place(PlaceOrderCommand command) {
        Order order = Order.create(command);

        ReservationResult result = stockReservation.reserve(
            ReservationRequest.from(order)
        );

        if (result instanceof ReservationRejected rejected) {
            return PlaceOrderResult.stockUnavailable(
                rejected.reasonCode()
            );
        }

        order.markStockRequested();
        orders.add(order);
        return PlaceOrderResult.accepted(order.id());
    }
}
~~~

If `StockReservation` is a synchronous call, Sales still depends on Inventory availability and must handle timeouts/unknown outcomes. If the business allows asynchronous processing, Sales can persist `Order` in a `PendingStock` state and dispatch the request via an outbox; Inventory emits `StockReserved` or `StockUnavailable`, and a Process Manager tracks the outcome.

The key point is that Inventory owns the stock reservation decision. Sales no longer mutates Inventory's internal data directly. The contract expresses the exact capability Sales requires, allowing both contexts to evolve independently within the contract.

## 25. Design review checklist

- [ ] Every module has a clear purpose and owner.
- [ ] Rules that change together are placed close together.
- [ ] Aggregates protect their own invariants.
- [ ] Bounded Contexts own their models and data.
- [ ] Other modules access only public contracts.
- [ ] No direct access to internal fields, tables, or packages of another module.
- [ ] High-level dependencies do not depend on concrete implementations.
- [ ] Ports describe capabilities in the caller's language.
- [ ] Adapters isolate framework and vendor details.
- [ ] No unnecessary dependency cycles exist.
- [ ] Shared Kernel / Common modules are small and have clear ownership.
- [ ] Contracts have explicit semantics, units, nullability, and error behavior.
- [ ] Synchronous vs. asynchronous communication matches consistency requirements.
- [ ] Timeouts, retries, idempotency, and duplicate handling are designed.
- [ ] Queries/reporting do not illegally access internal data.
- [ ] Appropriate unit, integration, contract, and architecture tests exist.
- [ ] Adapters can be replaced without rewriting domain policies.
- [ ] Routine changes do not ripple across unrelated modules.

## 26. Self-check exercise

An e-commerce system has Sales, Inventory, Payment, and Notification modules. Currently:

- Sales queries the `stock` table directly to check quantities.
- Sales directly calls `PaymentProviderClient`.
- Notification imports the `Order` Entity to read full order information.
- Payment and Sales both modify the `paymentStatus` field in the `Order` table.
- Reporting reads internal tables from all four modules.

Answer:

1. Which types of coupling are occurring?
2. Which module should own stock quantities and reservation rules?
3. What contract does Sales need to request stock reservations?
4. Which side should define the `PaymentGateway` port and where should the adapter live?
5. Does Notification need the entire `Order` Aggregate or a small message/DTO?
6. Who owns payment status? How should Sales learn payment outcomes?
7. What projection/read model can Reporting use to avoid querying every table directly?
8. When should synchronous calls be used vs. events?
9. How can dependency cycles be detected and internal package imports prevented?
10. Which tests prove the new boundaries actually work?

Hints:

| Issue | Design direction |
|---|---|
| Sales reads `stock` table | Inventory owns Stock; expose a `reserve` API/command |
| Sales depends on `PaymentProviderClient` | Define `PaymentGateway` port for use-case needs; adapter calls provider |
| Notification imports `Order` Entity | Use a notification contract or Integration Event with required data |
| Sales and Payment both edit `paymentStatus` | Payment owns payment status; Sales receives `PaymentAuthorized`/`PaymentFailed` or uses a query contract |
| Reporting reads all tables | Use a managed projection/data pipeline with clear ownership |
| Communication | Synchronous when immediate outcome is needed; events when intermediate states are acceptable |
| Architecture guard | Module boundaries, package visibility, JPMS, or architecture tests |
| Testing | Domain unit tests, application tests with fake ports, adapter integration tests, contract tests, and architecture tests |

## Conclusion

Evolvable design requires high cohesion inside components and intentional coupling between them. DDD helps clarify who owns models, data, and invariants; Dependency Inversion and Ports and Adapters keep business logic depending on stable contracts rather than infrastructure details. Small public APIs, semantically clear Value Objects, dependency injection, and module boundaries allow components to be understood and tested independently.

No single technique eliminates every dependency. Synchronous calls, events, shared kernels, or shared databases can each fit under specific conditions. Choose based on consistency requirements, ownership, resilience, and operational cost. When a change can be carried out inside one module without forcing unrelated modules to change alongside it, the system has achieved a healthier boundary for evolution.
